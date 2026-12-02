"""
Operational log persistence (application events + backend errors).

The smallest mechanism that makes the Logs screen possible: rows in
the same PostgreSQL database, written through two helpers.

    record_app_log(...)   — normal application activity (INFO/WARNING)
    record_error_log(...) — backend/terminal failures (ERROR/CRITICAL),

Both are non-throwing by design: a logging failure must never crash a
worker run or an API request. Used by the JD Analyzer agent, the
scraper worker, and the API layer.
"""

import sys
from datetime import datetime
from typing import Any

from sqlalchemy import String as _String, func as _func, or_, select

from shared.models import LogEntry


def _resolve_session(db: Any):
    """Use the provided session, or open (and commit/close) our own."""
    if db is not None:
        return db, False

    from shared.db import SessionLocal

    return SessionLocal(), True


def record_log(
    level: str,
    component: str,
    message: str,
    *,
    kind: str = "app",
    run_id: int | None = None,
    detail: str | None = None,
    db: Any = None,
) -> LogEntry | None:
    """
    Persist one log row. Never raises (returning None on failure).
    """
    session, owns = _resolve_session(db)

    try:
        entry = LogEntry(
            created_at=datetime.now().astimezone(),
            level=level,
            kind=kind,
            component=component,
            run_id=run_id,
            message=str(message)[:2000],
            detail=(str(detail)[:8000] if detail is not None else None),
        )
        session.add(entry)
        session.commit()
        session.refresh(entry)
        return entry
    except Exception:  # noqa: BLE001 — logging must not break workers
        try:
            session.rollback()
        except Exception:  # noqa: BLE001
            pass
        return None
    finally:
        if owns:
            session.close()


def record_app_log(
    component: str,
    message: str,
    *,
    level: str = "INFO",
    run_id: int | None = None,
    detail: str | None = None,
    db: Any = None,
) -> LogEntry | None:
    return record_log(
        level,
        component,
        message,
        kind="app",
        run_id=run_id,
        detail=detail,
        db=db,
    )


def record_error_log(
    component: str,
    message: str,
    *,
    level: str = "ERROR",
    run_id: int | None = None,
    detail: str | None = None,
    db: Any = None,
) -> LogEntry | None:
    return record_log(
        level,
        component,
        message,
        kind="error",
        run_id=run_id,
        detail=detail,
        db=db,
    )


def log_to_dict(entry: LogEntry) -> dict:
    return {
        "id": entry.id,
        "created_at": entry.created_at.isoformat(),
        "level": entry.level,
        "kind": entry.kind,
        "component": entry.component,
        "run_id": entry.run_id,
        "message": entry.message,
        "detail": entry.detail,
    }


def _exception_detail(exc: BaseException) -> str:
    """
    Technical detail string for error rows: type, message and — when
    the exception is being handled — the traceback.
    """
    parts = [f"{type(exc).__name__}: {exc}"]

    tb = sys.exc_info()[2]
    if tb is not None:
        import traceback

        parts.append(
            "".join(traceback.format_exception(type(exc), exc, tb))[-6000:]
        )

    return "\n".join(parts)


def query_logs(
    db,
    *,
    kind: str | None = None,
    level: str | None = None,
    component: str | None = None,
    run_id: int | None = None,
    search: str | None = None,
    since: datetime | None = None,
    limit: int = 100,
    offset: int = 0,
) -> dict:
    """
    Filtered log query for GET /analysis/logs.

    kind: "app" | "error" | None (both).
    level: exact INFO / WARNING / ERROR / CRITICAL, or None.
    search: case-insensitive substring over message + detail.
    since: tz-aware lower bound on created_at (a calendar-day start).
    Returns {"items": [...], "total": int}.
    """
    from shared.models import LogEntry as _LE

    statement = select(_LE)
    count_statement = select(_func.count(_LE.id))

    filters = []
    if kind in ("app", "error"):
        filters.append(_LE.kind == kind)
    if level:
        filters.append(_LE.level == level.upper())
    if component:
        filters.append(_LE.component == component)
    if run_id is not None:
        filters.append(_LE.run_id == run_id)
    if since is not None:
        filters.append(_LE.created_at >= since)
    if search:
        needle = f"%{search.strip()}%"
        filters.append(
            or_(
                _LE.message.ilike(needle),
                _LE.detail.ilike(needle),
                _func.cast(_LE.run_id, _String).ilike(needle),
            )
        )

    for condition in filters:
        statement = statement.where(condition)
        count_statement = count_statement.where(condition)

    statement = statement.order_by(_LE.created_at.desc(), _LE.id.desc()).limit(
        min(max(limit, 1), 500)
    ).offset(max(offset, 0))

    items = list(db.scalars(statement).all())
    total = db.scalar(count_statement)

    return {
        "items": [log_to_dict(entry) for entry in items],
        "total": total or 0,
    }
