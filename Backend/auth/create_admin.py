"""
Bootstrap the first JobLens admin account.

Invites need a sender — this script breaks that chicken-and-egg for
the very first account, then all further accounts are created via
admin-issued invitation links (POST /api/auth/invites).

Usage:
  python create_admin.py --email you@example.com --password 'S3cret!'
  python create_admin.py --email you@example.com --password 'S3cret!' \\
      --yes   # skip confirmation prompt

Also promotes an EXISTING user to admin (idempotent). Passwords are
argon2-hashed; the plaintext is never stored or logged.
"""

import argparse
import sys

from auth.core import bootstrap_admin, get_user_by_email
from shared.db import SessionLocal


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Create or promote a JobLens admin."
    )
    parser.add_argument("--email", required=True)
    parser.add_argument("--password", required=True)
    parser.add_argument("--name", default=None)
    parser.add_argument("--yes", action="store_true")
    args = parser.parse_args()

    if len(args.password) < 8:
        print("Password must be at least 8 characters.", file=sys.stderr)
        return 2

    if not args.yes:
        confirm = input(f"Create/promote admin {args.email}? [y/N] ")
        if confirm.strip().lower() != "y":
            print("Cancelled.")
            return 1

    db = SessionLocal()
    try:
        user = bootstrap_admin(db, args.email, args.password)
        if args.name and not user.name:
            user.name = args.name
            db.commit()
        existing = get_user_by_email(db, user.email)
        print(
            f"Done. {existing.email} admin={existing.is_admin} "
            f"scopes={existing.scopes}"
        )
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
