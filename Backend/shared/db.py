from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from shared.config import Config
from shared.base import Base


if Config.DATABASE_URL is None:
    raise RuntimeError(
        "JOB_SCRAPER_DATABASE_URL is not set. In production "
        "(APP_ENV=production) it is mandatory; in development copy "
        ".env.example to .env at the repository root and set it there."
    )

engine = create_engine(
    Config.DATABASE_URL,
    pool_pre_ping=True,
)

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()


def create_tables() -> None:
    Base.metadata.create_all(bind=engine)


# Columns added to `jobs` by the Job Intelligence upgrade.
# (column_name, DDL type fragment)
_JOBS_INTELLIGENCE_COLUMNS = (
    ("analysis_status", 'VARCHAR(50) NOT NULL DEFAULT \'pending\''),
    ("analysis_version", "INTEGER"),
    ("analysis_attempts", "INTEGER NOT NULL DEFAULT 0"),
    ("analysis_error", "TEXT"),
    ("analyzed_at", "TIMESTAMP WITH TIME ZONE"),
    ("category", "VARCHAR(100)"),
    ("role", "VARCHAR(300)"),
    ("seniority", "VARCHAR(50)"),
    ("employment_type", "VARCHAR(50)"),
    ("work_mode", "VARCHAR(50)"),
    ("city", "VARCHAR(200)"),
    ("state", "VARCHAR(200)"),
    ("country", "VARCHAR(200)"),
    ("education_level", "VARCHAR(100)"),
    ("degree", "VARCHAR(200)"),
    ("education_field", "VARCHAR(300)"),
    ("education_requirement", "VARCHAR(50)"),
    ("experience_min_years", "INTEGER"),
    ("experience_max_years", "INTEGER"),
    ("experience_requirement", "VARCHAR(50)"),
    ("jd_fetch_status", "VARCHAR(50)"),
    ("jd_fetch_error", "TEXT"),
)

# Columns added to `jobs` by the MCP JD/application-tracking upgrade.
_JOBS_PIPELINE_COLUMNS = (
    ("is_not_interested", "BOOLEAN NOT NULL DEFAULT FALSE"),
    ("application_source", "VARCHAR(20)"),
    ("applied_at", "TIMESTAMP WITH TIME ZONE"),
    ("jd_fetched_at", "TIMESTAMP WITH TIME ZONE"),
    ("jd_page_url", "VARCHAR(1000)"),
)

# Columns added to `users` by the Settings/preferences upgrade.
_USERS_PREFERENCE_COLUMNS = (
    ("preferences", "JSON NOT NULL DEFAULT '{}'::json"),
)

# Columns added to `analyzer_runs` by the JD Analyzer upgrade.
_ANALYZER_RUNS_COLUMNS = (
    ("date_filter", "VARCHAR(100)"),
)

# Columns added to `jobs` by the Job Alert scraper upgrade (Phase 2).
_JOBS_PHASE2_COLUMNS = (
    ("job_type", "VARCHAR(20)"),
    ("contact_email", "VARCHAR(320)"),
    ("contact_phone", "VARCHAR(30)"),
    ("contact_extra", "TEXT"),
    ("post_urn", "VARCHAR(128)"),
    ("raw_source", "VARCHAR(64)"),
)

_SCHEMA_COLUMN_UPGRADES = (
    ("jobs", _JOBS_INTELLIGENCE_COLUMNS),
    ("jobs", _JOBS_PIPELINE_COLUMNS),
    ("jobs", _JOBS_PHASE2_COLUMNS),
    ("users", _USERS_PREFERENCE_COLUMNS),
    ("analyzer_runs", _ANALYZER_RUNS_COLUMNS),
)


def ensure_intelligence_schema() -> None:
    """
    Non-destructive schema upgrades.

    `Base.metadata.create_all` never alters existing tables, so new
    columns on tables that already exist must be added explicitly.
    Postgres supports `ADD COLUMN IF NOT EXISTS`, making this safe to
    run repeatedly. Existing rows are preserved; new columns appear
    as NULL/default.

    For newly created databases this is a no-op (columns already exist).
    """
    if engine.dialect.name != "postgresql":
        # The DDL fragments are Postgres-specific (ADD COLUMN IF NOT
        # EXISTS, ::json casts). SQLite dev/test databases come from
        # create_all with the current models, so nothing to upgrade.
        return

    from sqlalchemy import inspect

    with engine.begin() as connection:
        for table, columns in _SCHEMA_COLUMN_UPGRADES:
            for column, ddl in columns:
                connection.exec_driver_sql(
                    f"ALTER TABLE {table} "
                    f"ADD COLUMN IF NOT EXISTS {column} {ddl}"
                )
        # Index on raw_source for fast per-account lookups
        connection.exec_driver_sql(
            "CREATE INDEX IF NOT EXISTS ix_jobs_raw_source "
            "ON jobs (raw_source)"
        )
        # Check constraint: job_type must be one of the valid values
        inspector = inspect(connection)
        existing_constraints = {
            c["name"] for c in inspector.get_check_constraints("jobs")
        }
        if "chk_job_type" not in existing_constraints:
            connection.exec_driver_sql(
                "ALTER TABLE jobs ADD CONSTRAINT "
                "chk_job_type CHECK (job_type IN ('listing','post'))"
            )