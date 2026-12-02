"""Auth package façade.

The reorganization moved the previous top-level model/service surface
into auth/core.py; the package re-exports the public helpers so callers
(and the test suite) can keep using `auth.create_user`,
`auth.create_access_token`, `auth.touch_token`, … exactly as before the
reorganization. Named tokens/claims internals stay behind `auth.core`.
"""

from auth.core import (
    TokenError,
    authenticate_user,
    bootstrap_admin,
    consume_invite,
    create_access_token,
    create_user,
    decode_access_token,
    get_user_by_email,
    hash_password,
    hash_token,
    issue_invite,
    issue_mcp_token,
    issue_refresh,
    list_tokens,
    new_token,
    revoke_refresh,
    revoke_token,
    rotate_refresh,
    touch_token,
    validate_mcp_token,
    verify_password,
)

__all__ = [
    "TokenError",
    "authenticate_user",
    "bootstrap_admin",
    "consume_invite",
    "create_access_token",
    "create_user",
    "decode_access_token",
    "get_user_by_email",
    "hash_password",
    "hash_token",
    "issue_invite",
    "issue_mcp_token",
    "issue_refresh",
    "list_tokens",
    "new_token",
    "revoke_refresh",
    "revoke_token",
    "rotate_refresh",
    "touch_token",
    "validate_mcp_token",
    "verify_password",
]
