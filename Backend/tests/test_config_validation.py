"""
Production configuration validation tests.

Config.validate_deployment() (see shared/config.py) is the startup
hard gate for APP_ENV=production deployments:

- development values are never validated (local defaults stay usable);
- production with missing/invalid values fails clearly and lists every
  problem in one pass;
- production with all hard requirements satisfied passes.

See Docs/operations/deployment-readiness-execution-plan.md Phase 2 and
.env.example for the required/optional variable classes.
"""

import pytest

from shared.config import Config


# Reference production-shaped values. Every test patches Config
# attributes directly (same monkeypatch style as the auth/API suites)
# so no real secrets or environment state are needed.
PROD_VALUES = {
    "APP_ENV": "production",
    "IS_PRODUCTION": True,
    "DATABASE_URL": "postgresql+psycopg://joblens:pw@db.internal:5432/joblens",
    "JWT_SECRET": "unit-test-secret-" + "x" * 32,
    "CORS_ORIGINS": ["https://app.example.com"],
    "MCP_ALLOWED_HOSTS": ["api.example.com"],
    "COOKIE_DOMAIN": "example.com",
    "COOKIE_SAMESITE": "lax",
}


def _patch_prod(monkeypatch, **overrides):
    values = {**PROD_VALUES, **overrides}
    for name, value in values.items():
        monkeypatch.setattr(Config, name, value, raising=False)
    return values


def test_development_values_are_never_validated(monkeypatch):
    """Missing DB URL / JWT secret must not fail a development process."""
    for name, value in [
        ("APP_ENV", "development"),
        ("IS_PRODUCTION", False),
        ("DATABASE_URL", None),
        ("JWT_SECRET", None),
        ("MCP_ALLOWED_HOSTS", []),
        ("COOKIE_DOMAIN", ""),
        ("COOKIE_SAMESITE", "lax"),
    ]:
        monkeypatch.setattr(Config, name, value, raising=False)
    Config.validate_deployment()  # must not raise


def test_production_missing_everything_fails_listing_all_problems(monkeypatch):
    _patch_prod(
        monkeypatch,
        DATABASE_URL=None,
        JWT_SECRET=None,
        CORS_ORIGINS=[],
        MCP_ALLOWED_HOSTS=[],
        COOKIE_DOMAIN="",
    )
    with pytest.raises(ValueError) as excinfo:
        Config.validate_deployment()
    message = str(excinfo.value)
    for needle in [
        "JOB_SCRAPER_DATABASE_URL",
        "JWT_SECRET",
        "JOB_SCRAPER_CORS_ORIGINS",
        "MCP_ALLOWED_HOSTS",
        "AUTH_COOKIE_DOMAIN",
    ]:
        assert needle in message, needle
    assert "5 problems" in message


def test_production_valid_configuration_passes(monkeypatch):
    _patch_prod(monkeypatch)
    Config.validate_deployment()  # must not raise


def test_production_rejects_short_jwt_secret(monkeypatch):
    _patch_prod(monkeypatch, JWT_SECRET="too-short")
    with pytest.raises(ValueError) as excinfo:
        Config.validate_deployment()
    assert "32 bytes" in str(excinfo.value)


def test_production_rejects_localhost_cors(monkeypatch):
    _patch_prod(
        monkeypatch,
        CORS_ORIGINS=["http://localhost:5173", "https://app.example.com"],
    )
    with pytest.raises(ValueError) as excinfo:
        Config.validate_deployment()
    message = str(excinfo.value)
    assert "localhost" in message
    assert "http://localhost:5173" in message


def test_production_rejects_invalid_cookie_samesite(monkeypatch):
    _patch_prod(monkeypatch, COOKIE_SAMESITE="cross-site")
    with pytest.raises(ValueError) as excinfo:
        Config.validate_deployment()
    assert "AUTH_COOKIE_SAMESITE" in str(excinfo.value)
