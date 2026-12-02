Migrations for the JobLens backend.

The baseline revision (`*_baseline_schema.py`) captures the schema as of
the adoption of Alembic: every table created by
`shared.db.create_tables()` including the intelligence/pipeline columns
added by `shared.db.ensure_intelligence_schema()`.

Rules of thumb:
- New model changes are shipped as NEW `revision --autogenerate`
  migrations; review the generated file before committing.
- `create_all()` is not a migration mechanism; app startup keeps it only
  as an idempotent safety net for fresh dev/test databases.
- Never edit a migration that has been applied to any shared database.
