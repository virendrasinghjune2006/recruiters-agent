import email
import imaplib
import sys
import time
from datetime import datetime
from email.header import decode_header
from email.message import Message
from email.utils import parseaddr

from sqlalchemy import select
from sqlalchemy.exc import OperationalError, PendingRollbackError
from sqlalchemy.orm import Session

from shared.config import Config
from Scraper.models import ProcessedEmail, WorkerRun
from Scraper.parser import extract_urls, get_parser
from core.service import JobService
from shared.db import SessionLocal


# Ensure UTF-8 output on Windows consoles to prevent encoding errors
# on symbols like â‚¹.
if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass


class JobScraper:
    def __init__(self, db: Session):
        from auth.preferences import effective_runtime_prefs, gmail_credentials

        self.db = db
        self.job_service = JobService(self.db)

        # Runtime settings from the Settings UI (DB) with .env fallback.
        self.prefs = effective_runtime_prefs(self.db)
        self.gmail_email, self.gmail_password = gmail_credentials(self.prefs)
        self.mail_delete_after_extract = bool(
            self.prefs.get("mail_delete_after_extract")
        )

        # Only require the env credentials when the DB has none.
        if not (self.gmail_email and self.gmail_password):
            Config.validate()

        self.mail = None
        self.worker_run: WorkerRun | None = None

        self.summary = {
            "emails_found": 0,
            "emails_processed": 0,
            "emails_skipped": 0,
            "emails_failed": 0,
            "jobs_found": 0,
            "jobs_created": 0,
            "jobs_existing": 0,
        }

    # ------------------------------------------------------------------
    # Worker execution
    # ------------------------------------------------------------------

    def _db_retry(self, fn, *, attempts: int = 3):
        """Run a DB operation, recovering from dropped connections.

        Cloud Postgres (Neon) can drop idle connections mid-run; the
        session then refuses further work until rolled back. Retrying
        after a rollback keeps one network blip from failing the run.
        """
        for attempt in range(1, attempts + 1):
            try:
                return fn()
            except (OperationalError, PendingRollbackError):
                try:
                    self.db.rollback()
                except Exception:
                    pass
                if attempt == attempts:
                    raise
                time.sleep(2 * attempt)

    def run(self) -> dict:
        self.worker_run = WorkerRun(
            started_at=datetime.now().astimezone(),
            status="running",
        )

        def _create_run() -> None:
            self.db.add(self.worker_run)
            self.db.commit()
            self.db.refresh(self.worker_run)

        self._db_retry(_create_run)
        self._safe_log(
            "app",
            f"Scraper run #{self.worker_run.id} started "
            f"(mailbox {Config.IMAP_MAILBOX}).",
            run_id=self.worker_run.id,
        )

        try:
            return self._run_mailboxes()
        except Exception as exc:
            self.worker_run.status = "failed"
            self.worker_run.error_message = str(exc)
            try:
                self._finish_worker_run()
            except Exception:
                self.db.rollback()
            self._safe_log(
                "error",
                f"Scraper run #{self.worker_run.id} failed: {exc}",
                run_id=self.worker_run.id,
            )
            raise

    def _run_mailboxes(self) -> dict:
        from auth.preferences import effective_runtime_prefs, gmail_credentials

        self.job_service = JobService(self.db)

        # Runtime settings from the Settings UI (DB) with .env fallback.
        self.prefs = effective_runtime_prefs(self.db)
        self.gmail_email, self.gmail_password = gmail_credentials(self.prefs)
        self.mail_delete_after_extract = bool(
            self.prefs.get("mail_delete_after_extract")
        )

        # Only require the env credentials when the DB has none.
        if not (self.gmail_email and self.gmail_password):
            Config.validate()

        self.mail = None

        self.summary = {
            "emails_found": 0,
            "emails_processed": 0,
            "emails_skipped": 0,
            "emails_failed": 0,
            "jobs_found": 0,
            "jobs_created": 0,
            "jobs_existing": 0,
        }

        # ------------------------------------------------------------------
        # Determine which mailboxes to scan.
        # Priority: 1) MAIL_ACCOUNTS env var (JSON list), 2) DB admin prefs,
        # 3) .env GMAIL_EMAIL / GMAIL_APP_PASSWORD fallback.
        # ------------------------------------------------------------------
        mailboxes: list[dict[str, object]] = []

        # 1) Config.mail_accounts (env var: [{"label","email","password"}, ...])
        if Config.mail_accounts:
            for acct in Config.mail_accounts:
                if isinstance(acct, dict) and acct.get("email") and acct.get("password"):
                    mailboxes.append({
                        "label": acct.get("label", acct.get("email", "unknown")),
                        "email": acct["email"],
                        "password": acct["password"],
                    })
        # 2) DB admin preferences (single account)
        if not mailboxes:
            from sqlalchemy.orm import Session
            from shared.db import SessionLocal
            from auth.preferences import effective_runtime_prefs, gmail_credentials

            db = SessionLocal()
            try:
                prefs = effective_runtime_prefs(db)
                email, password = gmail_credentials(prefs)
                if email:
                    mailboxes.append(
                        {"label": "Primary", "email": email, "password": password}
                    )
            finally:
                db.close()
        # 3) .env fallback (backward-compatible single account)
        if not mailboxes:
            email = Config.GMAIL_EMAIL or os.getenv("GMAIL_EMAIL")
            password = os.getenv("GMAIL_APP_PASSWORD")
            if email and password:
                mailboxes.append(
                    {"label": "Env Fallback", "email": email, "password": password}
                )

        # Ensure we have at least one mailbox
        if not mailboxes:
            self.worker_run.status = "failed"
            self.worker_run.error_message = "No mailboxes configured."
            self._finish_worker_run()
            self._safe_log(
                "error",
                "No mailboxes configured; scraper run aborted.",
                run_id=self.worker_run.id,
            )
            return {
                "worker_run_id": self.worker_run.id,
                **self.summary,
                "status": self.worker_run.status,
            }

        # ------------------------------------------------------------------
        # Per-mailbox iteration
        # ------------------------------------------------------------------
        for mbox in mailboxes:
            mbox_email: str = mbox["email"]
            mbox_password: str = mbox["password"]
            mbox_label: str = mbox["label"]

            try:
                # Connect per mailbox
                self.mail = imaplib.IMAP4_SSL(
                    Config.IMAP_HOST,
                    Config.IMAP_PORT,
                )
                self.mail.login(mbox_email, mbox_password)

                status, _ = self.mail.select(
                    Config.IMAP_MAILBOX,
                )
                if status != "OK":
                    from shared import logs as logstore

                    logstore.record_app_log(
                        "error",
                        f"Unable to open mailbox {mbox_label}: "
                        f"{Config.IMAP_MAILBOX}",
                    )
                    continue  # skip to next mailbox

                # Fetch UIDs for this mailbox
                email_uids = self._get_email_uids()
                self.summary["emails_found"] += len(email_uids)

                print(
                    f"Found {len(email_uids)} email(s) "
                    f"in mailbox {mbox_label}."
                )

                for uid in email_uids:
                    try:
                        result = self._process_email(
                            uid, account=mbox_email
                        )

                        if result == "processed":
                            self.summary["emails_processed"] += 1
                        elif result == "skipped":
                            self.summary["emails_skipped"] += 1
                    except Exception as exc:
                        self.summary["emails_failed"] += 1
                        uid_text = uid.decode(errors="replace")
                        print(
                            f"Failed to process email "
                            f"{uid_text}: {exc}"
                        )
                        from shared import logs as logstore

                        logstore.record_error_log(
                            "scraper",
                            f"Failed to process email {uid_text} "
                            f"in {mbox_label}: {exc}",
                        )

                # Done with this mailbox â€” close and reconnect for the next.
                try:
                    self.mail.close()
                except Exception:
                    pass
                try:
                    self.mail.logout()
                except Exception:
                    pass

            except Exception as e:
                from shared import logs as logstore

                logstore.record_error_log(
                    "error",
                    f"Mailbox {mbox_label} failed entirely: {e}",
                )
                # Continue with next mailbox; don't abort the whole run.
                continue

            finally:
                if self.mail:
                    try:
                        self.mail.close()
                    except Exception:
                        pass
                    try:
                        self.mail.logout()
                    except Exception:
                        pass
                    self.mail = None

        # ------------------------------------------------------------------
        # Final summary & persistence
        # ------------------------------------------------------------------
        self.worker_run.status = "completed"
        self._finish_worker_run()

        self._safe_log(
            "app",
            (
                f"Scraper run #{self.worker_run.id} completed: "
                f"{self.summary['emails_found']} email(s) found, "
                f"{self.summary['emails_processed']} processed, "
                f"{self.summary['emails_skipped']} skipped, "
                f"{self.summary['emails_failed']} failed, "
                f"{self.summary['jobs_found']} job(s) found, "
                f"{self.summary['jobs_created']} created, "
                f"{self.summary['jobs_existing']} existing."
            ),
            run_id=self.worker_run.id,
        )

        return {
            "worker_run_id": self.worker_run.id,
            **self.summary,
            "status": self.worker_run.status,
        }

    def _safe_log(self, kind: str, message: str, **kwargs) -> None:
        """Keep log storage failures from changing the scrape result."""
        try:
            from shared import logs as logstore

            if kind == "error":
                logstore.record_error_log("scraper", message, **kwargs)
            else:
                logstore.record_app_log("scraper", message, **kwargs)
        except Exception:
            pass

    def _finish_worker_run(self) -> None:
        if not self.worker_run:
            return

        def _write() -> None:
            self.worker_run.finished_at = (
                datetime.now().astimezone()
            )

            self.worker_run.emails_found = (
                self.summary["emails_found"]
            )

            self.worker_run.emails_processed = (
                self.summary["emails_processed"]
            )

            self.worker_run.emails_skipped = (
                self.summary["emails_skipped"]
            )

            self.worker_run.emails_failed = (
                self.summary["emails_failed"]
            )

            self.worker_run.jobs_found = (
                self.summary["jobs_found"]
            )

            self.worker_run.jobs_created = (
                self.summary["jobs_created"]
            )

            self.worker_run.jobs_existing = (
                self.summary["jobs_existing"]
            )

            self.db.commit()

        self._db_retry(_write)

    # ------------------------------------------------------------------
    # Gmail connection
    # ------------------------------------------------------------------

    def connect(self) -> None:
        self.mail = imaplib.IMAP4_SSL(
            Config.IMAP_HOST,
            Config.IMAP_PORT,
        )

        self.mail.login(
            self.gmail_email,
            self.gmail_password,
        )

        status, _ = self.mail.select(
            Config.IMAP_MAILBOX,
        )

        if status != "OK":
            raise RuntimeError(
                f"Unable to open mailbox: "
                f"{Config.IMAP_MAILBOX}"
            )

    def close(self) -> None:
        if not self.mail:
            return

        try:
            self.mail.close()
        except imaplib.IMAP4.error:
            pass

        try:
            self.mail.logout()
        except imaplib.IMAP4.error:
            pass

        self.mail = None

    # ------------------------------------------------------------------
    # Email discovery
    # ------------------------------------------------------------------

    def _get_email_uids(self) -> list[bytes]:
        status, data = self.mail.uid(
            "SEARCH",
            None,
            "ALL",
        )

        if status != "OK":
            raise RuntimeError(
                "Unable to search mailbox."
            )

        if not data or not data[0]:
            return []

        return data[0].split()

    # ------------------------------------------------------------------
    # Individual email
    # ------------------------------------------------------------------

    def _process_email(self, uid: bytes, account: str | None = None) -> str:
        email_id = uid.decode()

        if self._is_email_processed(email_id):
            return "skipped"

        message = self._fetch_email(uid)

        sender = self._get_sender(message)

        if not self._is_allowed_sender(sender):
            return "skipped"

        subject = self._get_subject(message)

        print(
            f"Processing email: {subject} "
            f"from {sender}"
        )

        content = self._extract_email_content(message)

        urls = extract_urls(content)

        if not urls:
            print(
                "No URLs found. Email left untouched."
            )
            return "skipped"

        jobs_found = 0
        jobs_created = 0
        jobs_existing = 0

        for url in urls:
            parser = get_parser(url)

            if parser is None:
                continue

            if not parser.is_job_url(url):
                continue

            try:
                job = parser.parse(
                    url,
                    content=content,
                )

                if not job:
                    continue

                # ------------------------------------------------------
                # Persist the job before counting it as found.
                #
                # This ensures jobs_found represents jobs that were
                # successfully accepted by the service/database.
                # ------------------------------------------------------

                saved_job, is_new = self._db_retry(
                    lambda: self.job_service.create_job(job)
                )

                jobs_found += 1

                if is_new:
                    jobs_created += 1
                    status = "NEW"
                else:
                    jobs_existing += 1
                    status = "EXISTING"

                job_info = saved_job.title or url

                if saved_job.company:
                    job_info += (
                        f" at {saved_job.company}"
                    )

                if saved_job.location:
                    job_info += (
                        f" ({saved_job.location})"
                    )

                print(
                    f"[{status}] {job_info}"
                )

            except Exception as exc:
                print(
                    f"Failed to process job URL: "
                    f"{url}\n"
                    f"Reason: {exc}"
                )

        self.summary["jobs_found"] += jobs_found
        self.summary["jobs_created"] += jobs_created
        self.summary["jobs_existing"] += jobs_existing

        # --------------------------------------------------------------
        # Only consider the email successfully processed if at least
        # one job was successfully persisted.
        # --------------------------------------------------------------

        if jobs_found == 0:
            print(
                "No jobs were successfully saved. "
                "Email left untouched."
            )
            return "skipped"

        self._mark_email_processed(
            email_id=email_id,
            account=account,
            sender=sender,
            subject=subject,
        )

        # Settings toggle: delete extracted job mails from Gmail.
        if self.mail_delete_after_extract:
            self._move_to_trash(uid)

        print(
            f"Email {email_id} processed successfully."
        )

        return "processed"

    # ------------------------------------------------------------------
    # Processed emails
    # ------------------------------------------------------------------

    def _is_email_processed(
        self,
        email_id: str,
    ) -> bool:
        statement = select(
            ProcessedEmail.id
        ).where(
            ProcessedEmail.email_uid == email_id
        )

        return self._db_retry(
            lambda: self.db.scalar(statement) is not None
        )

    def _mark_email_processed(
        self,
        *,
        email_id: str,
        account: str | None = None,
        sender: str,
        subject: str,
    ) -> None:
        def _write() -> None:
            # Check if already processed: if account is provided,
            # check both account+uid and legacy uid-only matches.
            if account:
                existing = self.db.scalar(
                    select(ProcessedEmail).where(
                        ProcessedEmail.account == account,
                        ProcessedEmail.email_uid == email_id,
                    )
                )
                if existing:
                    return
            else:
                existing = self.db.scalar(
                    select(ProcessedEmail).where(
                        ProcessedEmail.email_uid == email_id,
                    )
                )
                if existing:
                    return

            processed_email = ProcessedEmail(
                email_uid=email_id,
                account=account,
                sender=sender,
                subject=subject,
                processed_at=datetime.now().astimezone(),
            )

            self.db.add(processed_email)
            self.db.commit()

        self._db_retry(_write)

    # ------------------------------------------------------------------
    # Fetch email
    # ------------------------------------------------------------------

    def _fetch_email(
        self,
        uid: bytes,
    ) -> Message:
        status, data = self.mail.uid(
            "FETCH",
            uid,
            "(RFC822)",
        )

        if status != "OK" or not data:
            raise RuntimeError(
                f"Unable to fetch email "
                f"{uid.decode()}."
            )

        raw_email = None

        for item in data:
            if isinstance(item, tuple):
                raw_email = item[1]
                break

        if raw_email is None:
            raise RuntimeError(
                f"Email content missing for "
                f"{uid.decode()}."
            )

        return email.message_from_bytes(
            raw_email
        )

    # ------------------------------------------------------------------
    # Sender
    # ------------------------------------------------------------------

    @staticmethod
    def _get_sender(
        message: Message,
    ) -> str:
        _, sender = parseaddr(
            message.get("From", "")
        )

        return sender.lower().strip()

    @staticmethod
    def _get_subject(
        message: Message,
    ) -> str:
        raw_subject = message.get(
            "Subject",
            "",
        )

        decoded_parts = decode_header(
            raw_subject
        )

        subject = ""

        for part, encoding in decoded_parts:
            if isinstance(part, bytes):
                subject += part.decode(
                    encoding or "utf-8",
                    errors="replace",
                )
            else:
                subject += part

        return subject.strip()

    def _is_allowed_sender(
        self,
        sender: str,
    ) -> bool:
        """
        Check whether the email sender is allowed.

        JOB_SENDERS can contain either:
        - exact email addresses
        - domains prefixed with @
        """

        if not Config.JOB_SENDERS:
            return True

        sender = sender.lower().strip()

        for allowed in Config.JOB_SENDERS:
            allowed = allowed.lower().strip()

            # Exact email match.
            if sender == allowed:
                return True

            # Domain match.
            if allowed.startswith("@"):
                if sender.endswith(allowed):
                    return True

        return False

    # ------------------------------------------------------------------
    # Email content
    # ------------------------------------------------------------------

    def _extract_email_content(
        self,
        message: Message,
    ) -> str:
        parts = []

        if message.is_multipart():
            for part in message.walk():
                content_type = part.get_content_type()

                if content_type not in (
                    "text/plain",
                    "text/html",
                ):
                    continue

                if (
                    part.get_content_disposition()
                    == "attachment"
                ):
                    continue

                payload = part.get_payload(
                    decode=True
                )

                if not payload:
                    continue

                charset = (
                    part.get_content_charset()
                    or "utf-8"
                )

                parts.append(
                    payload.decode(
                        charset,
                        errors="replace",
                    )
                )

        else:
            payload = message.get_payload(
                decode=True
            )

            if payload:
                charset = (
                    message.get_content_charset()
                    or "utf-8"
                )

                parts.append(
                    payload.decode(
                        charset,
                        errors="replace",
                    )
                )

        return "\n".join(parts)

    # ------------------------------------------------------------------
    # Gmail Trash
    # ------------------------------------------------------------------

    def _move_to_trash(
        self,
        uid: bytes,
    ) -> None:
        """
        Move an email to Gmail Trash.

        Called after a successful extraction when the
        `mail_delete_after_extract` preference is enabled.
        """

        trash_folder = self._find_trash_folder()

        if not trash_folder:
            raise RuntimeError(
                "Unable to find Gmail Trash folder."
            )

        # Gmail supports the MOVE extension.
        status, _ = self.mail.uid(
            "MOVE",
            uid,
            trash_folder,
        )

        if status == "OK":
            return

        # Fallback for servers where MOVE isn't available.
        status, _ = self.mail.uid(
            "COPY",
            uid,
            trash_folder,
        )

        if status != "OK":
            raise RuntimeError(
                "Unable to copy email to Trash."
            )

        status, _ = self.mail.uid(
            "STORE",
            uid,
            "+FLAGS",
            r"(\Deleted)",
        )

        if status != "OK":
            raise RuntimeError(
                "Unable to mark email as deleted."
            )

        self.mail.expunge()

    def _find_trash_folder(
        self,
    ) -> str | None:
        status, data = self.mail.list()

        if status != "OK" or not data:
            return None

        for item in data:
            if not item:
                continue

            decoded = (
                item.decode(
                    "utf-8",
                    errors="replace",
                )
                if isinstance(item, bytes)
                else item
            )

            if (
                "\\Trash" in decoded
                or "Trash" in decoded
            ):
                folder = decoded.split(
                    ' "/" '
                )[-1]

                if (
                    folder.startswith('"')
                    and folder.endswith('"')
                ):
                    folder = folder[1:-1]

                return folder

        return None


# ======================================================================
# Entry point
# ======================================================================


def main() -> None:
    db = SessionLocal()

    try:
        scraper = JobScraper(db)
        result = scraper.run()

        print("\nWorker summary:")
        print(
            f"Run ID: {result['worker_run_id']}"
        )
        print(
            f"Emails found: {result['emails_found']}"
        )
        print(
            f"Emails processed: "
            f"{result['emails_processed']}"
        )
        print(
            f"Emails skipped: "
            f"{result['emails_skipped']}"
        )
        print(
            f"Emails failed: "
            f"{result['emails_failed']}"
        )
        print(
            f"Jobs found: {result['jobs_found']}"
        )
        print(
            f"Jobs created: {result['jobs_created']}"
        )
        print(
            f"Jobs existing: "
            f"{result['jobs_existing']}"
        )
        print(
            f"Status: {result['status']}"
        )

    finally:
        db.close()


if __name__ == "__main__":
    main()
