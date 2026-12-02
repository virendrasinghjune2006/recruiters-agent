from sqlalchemy import inspect
from sqlalchemy.orm import Session


PIPELINE_COLUMNS = {
    "jd_pipeline_status": "VARCHAR(30) NOT NULL DEFAULT 'pending'",
    "raw_html_path": "TEXT",
    "parse_method": "VARCHAR(20)",
    "parser_version": "VARCHAR(100)",
    "source_site": "VARCHAR(255)",
    "fetched_at": "TIMESTAMP WITH TIME ZONE",
    "parsed_at": "TIMESTAMP WITH TIME ZONE",
    "retry_count": "INTEGER NOT NULL DEFAULT 0",
    "failed_stage": "VARCHAR(20)",
    "error_message": "TEXT",
    "last_error": "TEXT",
}


def ensure_pipeline_schema(db: Session) -> None:
    """Apply missing pipeline columns safely without altering existing fields."""
    bind = db.get_bind()
    inspector = inspect(bind)
    if not inspector.has_table("jobs"):
        raise RuntimeError("The jobs table must exist before JD pipeline startup.")

    existing = {column["name"] for column in inspector.get_columns("jobs")}
    quote = bind.dialect.identifier_preparer.quote
    with bind.begin() as connection:
        for name, ddl in PIPELINE_COLUMNS.items():
            if name in existing:
                continue
            connection.exec_driver_sql(
                f"ALTER TABLE {quote('jobs')} ADD COLUMN {quote(name)} {ddl}"
            )
        connection.exec_driver_sql(
            f"CREATE INDEX IF NOT EXISTS {quote('ix_jobs_jd_pipeline_status')} "
            f"ON {quote('jobs')} ({quote('jd_pipeline_status')})"
        )
        connection.exec_driver_sql(
            f"CREATE INDEX IF NOT EXISTS {quote('ix_jobs_source_site_parse_method')} "
            f"ON {quote('jobs')} ({quote('source_site')}, {quote('parse_method')})"
        )
        connection.exec_driver_sql(
            "UPDATE jobs SET parser_version = CASE "
            "WHEN parse_method = 'llm' THEN 'llm-fallback-1' "
            "ELSE 'builtin-1' END "
            "WHERE jd_pipeline_status = 'completed' AND parser_version IS NULL"
        )
        connection.exec_driver_sql(
            "UPDATE jobs SET parsed_at = fetched_at "
            "WHERE jd_pipeline_status = 'completed' AND parsed_at IS NULL "
            "AND fetched_at IS NOT NULL"
        )