"""Adopt the pre-Alembic schema when deploying an existing database.

The project originally created tables with SQLAlchemy ``create_all``.  The
baseline Alembic revision was added later, so an existing database can have
the complete baseline schema without having an ``alembic_version`` row.  In
that specific case, record the baseline as applied before ``alembic upgrade``
runs.  Fresh databases are left untouched and are initialized by Alembic.
"""

from __future__ import annotations

from sqlalchemy import create_engine, inspect, text

from shared.config import Config


BASELINE_REVISION = "a36f63d4b93e"
BASELINE_TABLES = {
    "analyzer_runs",
    "jobs",
    "log_entries",
    "processed_emails",
    "skills",
    "tags",
    "users",
    "worker_runs",
    "auth_tokens",
    "job_skills",
    "job_tags",
    "resumes",
}


def bootstrap_existing_schema() -> None:
    engine = create_engine(Config.DATABASE_URL)
    with engine.begin() as connection:
        tables = set(inspect(connection).get_table_names())

        version_table_exists = "alembic_version" in tables
        if version_table_exists:
            has_revision = connection.execute(
                text("SELECT 1 FROM alembic_version LIMIT 1")
            ).first()
            if has_revision:
                return

        existing_baseline_tables = BASELINE_TABLES & tables
        if not existing_baseline_tables:
            # Fresh database: normal Alembic upgrade will create the schema.
            return

        missing_tables = BASELINE_TABLES - tables
        if missing_tables:
            missing = ", ".join(sorted(missing_tables))
            raise RuntimeError(
                "Existing database has a partial pre-Alembic schema; "
                f"refusing to stamp baseline. Missing tables: {missing}"
            )

        if not version_table_exists:
            connection.execute(
                text(
                    "CREATE TABLE alembic_version ("
                    "version_num VARCHAR(32) NOT NULL PRIMARY KEY"
                    ")"
                )
            )
        connection.execute(
            text(
                "INSERT INTO alembic_version (version_num) VALUES "
                "(:revision)"
            ),
            {"revision": BASELINE_REVISION},
        )
        print(
            "Adopted existing database schema at Alembic revision "
            f"{BASELINE_REVISION}."
        )


if __name__ == "__main__":
    bootstrap_existing_schema()
