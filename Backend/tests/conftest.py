"""
Pytest bootstrap for the JobLens backend test suite.

Layout (final):
    Backend/
        app.py, mcp_tools.py, core/, agent_models.py, …
        auth/, shared/, tests/, Scraper/, job_intelligence/, …

Tests import bare top-level modules (app, auth, shared, models, service,
mcp, Scraper.*, job_intelligence.*) exactly as the
application does — so the Backend/ folder is put on sys.path here, and
tests never depend on the shell's working directory.
"""

import os
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]

if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

# ---------------------------------------------------------------------------
# Test-environment hygiene (applies BEFORE any app module is imported).
#
# The suites build their own in-memory/StaticPool SQLite engines per test
# (see the `client` fixtures). Point the import-time engine and lifespan
# startup at an in-memory SQLite database too, so:
#   - lifespan create_tables()/ensure_intelligence_schema() never touch a
#     developer machine's PostgreSQL (or any configured cloud database);
#   - app.py's background schedulers are skipped (_is_test_db guard);
#   - tests never wait on the startup connection-retry loop.
# PostgreSQL-specific behavior is verified separately (see
# Docs/operations/deployment-readiness-execution-plan.md Phase 3/5).
# ---------------------------------------------------------------------------
os.environ.setdefault("APP_ENV", "development")
os.environ.setdefault("JOB_SCRAPER_DATABASE_URL", "sqlite://")
