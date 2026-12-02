"""
Auth schema models: users and the shared auth_tokens table.

Split from the domain schema (Backend/models.py) so the auth package
is self-contained; both files share the single declarative Base.
"""

from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from shared.base import Base


# ======================================================================
# Auth - User
# ======================================================================

class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    email: Mapped[str] = mapped_column(
        String(320),
        nullable=False,
        unique=True,
    )

    name: Mapped[str | None] = mapped_column(
        String(200),
        nullable=True,
    )

    password_hash: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    is_admin: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.now,
    )

    scopes: Mapped[list] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )

    # Runtime user preferences (settings UI): analyzer knobs, scraper
    # toggles, Gmail/Drive credentials, workspace rules. See
    # auth/preferences.py for the validated contract.
    preferences: Mapped[dict] = mapped_column(
        JSON,
        nullable=False,
        default=dict,
    )


# ======================================================================
# Auth - Tokens
#
# One table serves three token kinds:
#   refresh  - web session refresh token (rotated in families)
#   mcp      - personal access token for MCP clients (Bearer mcp_...)
#   invite   - single-use account-creation invitation token
#
# Only SHA-256 hashes are stored; raw tokens are shown once at creation.
# ======================================================================

class AuthToken(Base):
    __tablename__ = "auth_tokens"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    # NULL for invites (they have no owner until consumed).
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )

    kind: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        index=True,
    )

    # Invite kind only: the invited email (if the admin chose to bind
    # the invitation to one), checked at register time.
    invite_email: Mapped[str | None] = mapped_column(
        String(320),
        nullable=True,
    )

    name: Mapped[str | None] = mapped_column(
        String(200),
        nullable=True,
    )

    token_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        unique=True,
    )

    scopes: Mapped[list] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )

    # Refresh rotation family: all members of one login session share
    # this id so reuse detection can revoke the whole family.
    family_id: Mapped[str | None] = mapped_column(
        String(36),
        nullable=True,
        index=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.now,
    )

    last_used_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    __table_args__ = (
        CheckConstraint(
            "kind IN ('refresh', 'mcp', 'invite')",
            name="ck_auth_tokens_kind",
        ),
    )
