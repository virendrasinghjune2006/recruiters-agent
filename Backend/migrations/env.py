"""
Alembic migration environment for the JobLens backend.

Convention shared with the application:
- Database URL comes from JOB_SCRAPER_DATABASE_URL via shared/config.py
  (which honors APP_ENV production requirements).
- Every model module is imported explicitly so all tables register on
  the one shared Base; add a new import line here when a new model
  module is introduced.
- Run from Backend/: `python -m alembic upgrade head`.
"""

import sys
from pathlib import Path

import sqlalchemy as sa
from alembic import context

# Make bare top-level modules (shared, core, auth, ...) importable the
# same way the application imports them, regardless of working directory.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from shared.config import Config  # noqa: E402
from shared.base import Base  # noqa: E402

# Model registry: every module that declares Base subclasses must be
# imported here. Keep this list in sync with Backend model modules.
import core.models  # noqa: E402,F401
import agent_models  # noqa: E402,F401
import shared.models  # noqa: E402,F401
import auth.models  # noqa: E402,F401
import Scraper.models  # noqa: E402,F401
import resumes.models  # noqa: E402,F401

config = context.config

if config.config_file_name is not None:
    # Optional URL override via alembic -x or ini; otherwise the shared
    # application configuration decides.
    if not config.attributes.get("sqlalchemy.url"):
        if Config.DATABASE_URL is None:
            raise RuntimeError(
                "JOB_SCRAPER_DATABASE_URL is not set; cannot run "
                "migrations. Set it in the environment or .env."
            )
        config.set_main_option("sqlalchemy.url", Config.DATABASE_URL)

target_metadata = Base.metadata


def include_object(object_, name, type_, reflected, compare_to):
    """Ignore alembic's own table and clearly-external tmatches."""
    if type_ == "table" and name == "alembic_version":
        return False
    return True


def run_migrations_offline() -> None:
    """Emit SQL to stdout without a database connection (--sql mode)."""
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        include_object=include_object,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Apply/auto-generate migrations through a live database connection."""
    connectable = config.attributes.get(
        "connection"
    ) or sa.create_engine(
        config.get_main_option("sqlalchemy.url"),
        poolclass=sa.pool.NullPool,
        pool_pre_ping=True,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            include_object=include_object,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
