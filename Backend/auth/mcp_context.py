"""
MCP-side principal plumbing.

The AuthGateMiddleware (auth_middleware.py) validates the Bearer
header and stores the authenticated principal row in a ContextVar;
MCP tool functions read it here. Kept in its own module so MCP code
never imports middleware internals.
"""

from contextvars import ContextVar
from typing import Any

# Active principal for the current ASGI request: the validated
# AuthToken row (kind='mcp') joined with its user. Reads as:
#   {"token": <AuthToken>, "user": <User>}| None
current_principal: ContextVar[dict[str, Any] | None] = ContextVar(
    "mcp_principal",
    default=None,
)


class MCPPincipalError(PermissionError):
    """Raised when a tool runs without an authenticated principal."""


def require_mcp_principal() -> dict[str, Any]:
    """
    Defense-in-depth guard for MCP tools. Returns the principal dict
    {'token', 'user'} or raises. With scopes disabled any valid
    principal has access; the middleware already blocks anonymous
    requests, but tool bodies must not rely on middleware alone.
    """
    principal = current_principal.get()
    if not principal:
        raise MCPPincipalError("MCP request not authenticated")
    return principal


def optional_mcp_principal() -> dict[str, Any] | None:
    """Principal dict or None — for tools that also work pre-auth."""
    return current_principal.get()
