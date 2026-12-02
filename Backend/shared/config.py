import os

from dotenv import load_dotenv


# Load the application's root .env
load_dotenv()


def _is_production() -> bool:
    """True when APP_ENV marks this process as a production deployment."""
    return os.getenv("APP_ENV", "").strip().lower() in {"production", "prod"}


_ENV = os.getenv("APP_ENV", "").strip().lower()
IS_PRODUCTION = _is_production()


class Config:
    # --------------------------------------------------------------
    # Gmail / IMAP
    # --------------------------------------------------------------
    GMAIL_EMAIL = os.getenv("GMAIL_EMAIL")

    GMAIL_APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD")

    IMAP_HOST = os.getenv(
        "IMAP_HOST",
        "imap.gmail.com",
    )

    IMAP_PORT = int(
        os.getenv(
            "IMAP_PORT",
            "993",
        )
    )

    IMAP_MAILBOX = os.getenv(
        "IMAP_MAILBOX",
        "INBOX",
    )

    # --------------------------------------------------------------
    # Mail accounts configuration
    # --------------------------------------------------------------
    # mail_accounts is a JSON list of dicts stored as env var MAIL_ACCOUNTS.
    # Each dict: {"label": str, "email": str, "password": str}
    # Example: [{"label": "Gmail personal", "email": "user@gmail.com", "password": "app"}]
    # If MAIL_ACCOUNTS is not set, mail_accounts defaults to an empty list.
    import json

    # --------------------------------------------------------------
    # Multiple mail accounts (Gmail/IMAP) — Phase 4
    # --------------------------------------------------------------
    # mail_accounts is a JSON list of dicts stored as env var MAIL_ACCOUNTS.
    # Each dict: {"label": str, "email": str, "password": str}
    # BACKWARD-COMPAT: also accepts "email1||email2||email3" style (old format).
    # Example: [{"label":"Gmail personal","email":"user@gmail.com","password":"app"}]
    # Example old style: "user1@gmail.com||user2@gmail.com"
    mail_accounts_env = os.getenv("MAIL_ACCOUNTS")
    if mail_accounts_env:
        # Upgrade path: try JSON first
        try:
            mail_accounts = json.loads(mail_accounts_env)
            # Validate it's a list of dicts with 'email' keys
            if not isinstance(mail_accounts, list):
                mail_accounts = []
            elif mail_accounts and not all(isinstance(a, dict) and "email" in a for a in mail_accounts):
                # Not valid JSON-list format, fall back to || style
                mail_accounts = []
        except (json.JSONDecodeError, ValueError):
            # Fall back to backward-compatible || style
            mail_accounts_list = [a.strip() for a in mail_accounts_env.split("||") if a.strip()]
            parsed = []
            for a in mail_accounts_list:
                if "@" in a:
                    parsed.append({"label": a.split("@")[0].strip() or "Unknown", "email": a, "password": ""})
                else:
                    parsed.append({"label": a.strip() or "Unknown", "email": "", "password": ""})
            mail_accounts = parsed
    else:
        mail_accounts = []

    # --------------------------------------------------------------
    # Job email sources
    # --------------------------------------------------------------
    JOB_SENDERS = [
        sender.strip().lower()
        for sender in os.getenv(
            "JOB_SENDERS",
            "",
        ).split(",")
        if sender.strip()
    ]

    # --------------------------------------------------------------
    # Parser / HTTP
    # --------------------------------------------------------------
    REQUEST_TIMEOUT = int(
        os.getenv(
            "JOB_SCRAPER_REQUEST_TIMEOUT",
            "15",
        )
    )

    # --------------------------------------------------------------
    # JD fetching
    # --------------------------------------------------------------
    JD_FETCH_RETRIES = int(
        os.getenv(
            "JOB_SCRAPER_JD_FETCH_RETRIES",
            "3",
        )
    )

    # --------------------------------------------------------------
    # Job intelligence analysis (job_intelligence)
    # --------------------------------------------------------------
    JD_ANALYSIS_RETRIES = int(
        os.getenv(
            "JOB_SCRAPER_JD_ANALYSIS_RETRIES",
            "3",
        )
    )

    JD_ANALYSIS_BATCH_SIZE = int(
        os.getenv(
            "JOB_SCRAPER_JD_ANALYSIS_BATCH_SIZE",
            "20",
        )
    )

    # Groq provider — used only by the JD Analyzer agent, never by
    # the scraper, the API layer, or MCP.
    GROQ_API_KEY = os.getenv("GROQ_API_KEY")

    GROQ_MODEL = os.getenv(
        "GROQ_MODEL",
        "openai/gpt-oss-20b",
    )

    # --------------------------------------------------------------
    # CORS
    #
    # Comma-separated list of allowed browser origins. Set
    # JOB_SCRAPER_CORS_ORIGINS="" (or "*") to customize; the default
    # covers local frontend development only.
    # --------------------------------------------------------------
    CORS_ORIGINS = [
        origin.strip()
        for origin in os.getenv(
            "JOB_SCRAPER_CORS_ORIGINS",
            "http://localhost:3000,http://localhost:5173,http://localhost:5174,http://127.0.0.1:5173,http://127.0.0.1:5174",
        ).split(",")
        if origin.strip()
    ]

    # --------------------------------------------------------------
    # MCP transport security (DNS rebinding protection)
    #
    # SDK 2.x validates the Host header of MCP requests. Loopback and
    # the TestClient's "testserver" are always allowed; public domains
    # (e.g. "api.domain.com") must be set here in production.
    # --------------------------------------------------------------
    MCP_ALLOWED_HOSTS = [
        host.strip()
        for host in os.getenv("MCP_ALLOWED_HOSTS", "").split(",")
        if host.strip()
    ]

    # --------------------------------------------------------------
    # Deployment mode. "development" (default) keeps every local-dev
    # default usable; "production" (or "prod") switches all production
    # fallbacks off and is enforced by Config.validate_deployment()
    # during application startup — see app.py's lifespan.
    # --------------------------------------------------------------
    APP_ENV = _ENV
    IS_PRODUCTION = _is_production()

    # --------------------------------------------------------------
    # Database
    #
    # The developer-machine fallback (local PostgreSQL on :5432, no
    # credential baked into source) is present ONLY for development
    # ergonomics and must never be relied on for a hosted deployment.
    # In production (APP_ENV=production) this fallback is disabled and
    # the URL becomes REQUIRED.
    # --------------------------------------------------------------
    DATABASE_URL = os.getenv("JOB_SCRAPER_DATABASE_URL") or (
        None
        if _is_production()
        else "postgresql+psycopg://postgres@localhost:5432/job_scraper"
    )

    # --------------------------------------------------------------
    # Auth (JWT + token cookie + lifetimes)
    #
    # JWT_SECRET MUST be set in production (an explicit failure in the
    # auth module guards against booting with the insecure dev
    # default on a public host).
    # --------------------------------------------------------------
    JWT_SECRET = os.getenv("JWT_SECRET")
    JWT_ISSUER = os.getenv("JWT_ISSUER", "joblens")

    ACCESS_TOKEN_MINUTES = int(
        os.getenv("JWT_ACCESS_TOKEN_MINUTES", "15"),
    )

    REFRESH_TOKEN_DAYS = int(
        os.getenv("AUTH_REFRESH_TOKEN_DAYS", "30"),
    )

    MCP_TOKEN_DAYS = int(
        os.getenv("AUTH_MCP_TOKEN_DAYS", "365"),
    )

    INVITE_HOURS = int(
        os.getenv("AUTH_INVITE_HOURS", "72"),
    )

    COOKIE_NAME = os.getenv("AUTH_COOKIE_NAME", "joblens_refresh")

    # Domain for the refresh cookie. Empty = host-only (correct for
    # localhost development). Set the eTLD+1 (e.g. "domain.com") in
    # production so api.domain.com's cookie works for app.domain.com.
    # Render/dashboard copy-paste can leave a trailing newline.  Strip it
    # before Starlette serializes the value into a Set-Cookie header.
    COOKIE_DOMAIN = os.getenv("AUTH_COOKIE_DOMAIN", "").strip()

    # Keep "lax" for same-site app/API subdomains. Use "none" only for a
    # genuinely cross-site deployment; the cookie is always Secure.
    COOKIE_SAMESITE = os.getenv("AUTH_COOKIE_SAMESITE", "lax").strip().lower()

    # Comma-separated admin emails used by create_admin.py.
    ADMIN_EMAILS = [
        email.strip().lower()
        for email in os.getenv("ADMIN_EMAILS", "").split(",")
        if email.strip()
    ]

    # --------------------------------------------------------------
    # Rate limiting (in-memory, per instance)
    # --------------------------------------------------------------
    RATE_LIMIT_AUTH = int(os.getenv("RATE_LIMIT_AUTH", "10"))        # per minute, auth endpoints
    RATE_LIMIT_MCP = int(os.getenv("RATE_LIMIT_MCP", "120"))        # per minute, /mcp endpoint

    # --------------------------------------------------------------
    # Validation
    # --------------------------------------------------------------
    @classmethod
    def validate(cls) -> None:
        missing = []

        if not cls.GMAIL_EMAIL:
            missing.append("GMAIL_EMAIL")

        if not cls.GMAIL_APP_PASSWORD:
            missing.append("GMAIL_APP_PASSWORD")

        if not cls.DATABASE_URL:
            missing.append("JOB_SCRAPER_DATABASE_URL")

        if missing:
            raise ValueError(
                "Missing required environment variables: "
                + ", ".join(missing)
            )

    # --------------------------------------------------------------
    # Production deployment validation
    #
    # Called during application startup (app.py lifespan) BEFORE any
    # DB access or traffic is served. Development defaults stay usable
    # untouched; in production every hard requirement is enforced and
    # ALL violations are reported in one failure so misconfiguration
    # surfaces in a single deploy instead of five restart cycles.
    # --------------------------------------------------------------
    _MIN_JWT_SECRET_BYTES = 32  # RFC 7518 §3.2 minimum for HS256

    @classmethod
    def validate_deployment(cls) -> None:
        if not cls.IS_PRODUCTION:
            return

        errors: list[str] = []

        if not cls.DATABASE_URL:
            errors.append(
                "JOB_SCRAPER_DATABASE_URL is required in production "
                "(no legacy localhost fallback is used)."
            )

        if not cls.JWT_SECRET:
            errors.append(
                "JWT_SECRET is required in production. Generate one: "
                'python -c "import secrets; print(secrets.token_urlsafe(48))"'
            )
        elif len(cls.JWT_SECRET.encode("utf-8")) < cls._MIN_JWT_SECRET_BYTES:
            errors.append(
                "JWT_SECRET is shorter than 32 bytes "
                "(below the HS256 minimum in RFC 7518 §3.2). "
                "Generate a longer secret."
            )

        if not cls.CORS_ORIGINS:
            errors.append(
                "JOB_SCRAPER_CORS_ORIGINS is required in production — "
                "set the real frontend origin(s), not localhost."
            )
        else:
            localhost_origins = [
                o
                for o in cls.CORS_ORIGINS
                if o.startswith("http://localhost")
                or o.startswith("http://127.0.0.1")
            ]
            if localhost_origins:
                errors.append(
                    "JOB_SCRAPER_CORS_ORIGINS contains localhost/dev "
                    "origins in production: " + ", ".join(localhost_origins)
                )

        if not cls.MCP_ALLOWED_HOSTS:
            errors.append(
                "MCP_ALLOWED_HOSTS is required in production — the "
                "public Host header allowlist for the /mcp transport "
                "(e.g. api.example.com). Loopback is exempted so local "
                "tooling and tests still work, never public traffic."
            )

        if not cls.COOKIE_DOMAIN:
            errors.append(
                "AUTH_COOKIE_DOMAIN is required in production — set the "
                "shared parent domain (eTLD+1, no leading dot, e.g. "
                "example.com) so the refresh cookie works across "
                "app/api subdomains. For a truly single-host deployment, "
                "set it to the served domain explicitly."
            )

        if cls.COOKIE_SAMESITE not in {"lax", "strict", "none"}:
            errors.append(
                "AUTH_COOKIE_SAMESITE must be one of: lax, strict, none."
            )

        if errors:
            raise ValueError(
                "Production configuration invalid (" + str(len(errors))
                + " problem" + ("s" if len(errors) != 1 else "") + "):\n  - "
                + "\n  - ".join(errors)
            )
