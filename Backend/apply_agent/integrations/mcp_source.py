#!/usr/bin/env python3
"""
mcp_source.py - the apply agent's window into the hosted Recruiter Agent API.

Jobs are pulled and their status pushed over the hosted MCP server (default
http://127.0.0.1:8000/mcp) - never over a DB connection string (least
privilege: the agent can only list / read / mark, and never touches the
database directly).

If the MCP client stack is unavailable the same operations transparently fall
back to the scraper's REST API. The used path is logged once per call site via
`source_mode()`.

Env:
    SCRAPER_MCP_URL   default http://127.0.0.1:8000/mcp
    SCRAPER_REST_URL  default http://127.0.0.1:8000  (fallback + health checks)
"""
import asyncio
import json
import os
import sys
import time
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).parent.resolve()))

SCRAPER_MCP_URL = os.environ.get("SCRAPER_MCP_URL", "http://127.0.0.1:8000/mcp")
SCRAPER_REST_URL = os.environ.get("SCRAPER_REST_URL", "http://127.0.0.1:8000")

# ------------------------------------------------------------------ auth
# The JobLens backend gates /jobs* behind a JWT and /mcp behind mcp_ personal
# access tokens. The agent carries NO DB credentials: it holds an mcp_ token
# for MCP calls and an agent service account used only to mint short-lived
# JWTs when the REST fallback is hit. Credentials live in _secrets.json
# (gitignored) or env vars - never in code.
_SECRETS_PATH = Path(__file__).parent.parent / "runtime" / "_secrets.json"


def _load_secret(key, env_var):
    val = os.environ.get(env_var, "").strip()
    if val:
        return val
    try:
        return json.loads(_SECRETS_PATH.read_text(encoding="utf-8")).get(key, "")
    except Exception:
        return ""


MCP_TOKEN = _load_secret("mcp_token", "SCRAPER_TOKEN")
AGENT_EMAIL = _load_secret("email", "APPLY_AGENT_EMAIL")
AGENT_PASSWORD = _load_secret("password", "APPLY_AGENT_PASSWORD")
_jwt_cache = {"access_token": None}


def _rest_jwt():
    """Exchange the agent account for a short-lived JWT (cached in-process)."""
    if not _jwt_cache["access_token"]:
        if not (AGENT_EMAIL and AGENT_PASSWORD):
            return None
        body = json.dumps({"email": AGENT_EMAIL,
                           "password": AGENT_PASSWORD}).encode()
        req = Request(SCRAPER_REST_URL + "/api/auth/login", method="POST",
                      headers={"Content-Type": "application/json"},
                      data=body)
        try:
            with urlopen(req, timeout=30) as r:
                _jwt_cache["access_token"] = json.loads(
                    r.read().decode()).get("access_token")
        except Exception as e:
            print(f"[mcp_source] agent JWT login failed: {e}")
            return None
    return _jwt_cache["access_token"]


def _auth_headers(path):
    """Auth header for a REST path; mcp_ token for /mcp, JWT for /jobs*."""
    if path == "/mcp" or path.startswith("/mcp"):
        if MCP_TOKEN:
            return {"Authorization": f"Bearer {MCP_TOKEN}"}
        return {}
    if MCP_TOKEN:
        jwt = _rest_jwt()
        if jwt:
            return {"Authorization": f"Bearer {jwt}"}
        return {"Authorization": f"Bearer {MCP_TOKEN}"}
    return {}

_MODE = {"resolved": False, "want": None}
_mcp_ok = False
try:                                    # the installed SDK exposes this client
    from mcp.client.streamable_http import streamable_http_client  # noqa: F401
    from mcp import ClientSession                                      # noqa: F401
    _mcp_ok = True
except Exception:
    _mcp_ok = False

# Backend known-issue (recorded): with an mcp_ token the MCP transport
# initializes fine but tool execution raises MCPPincipalError - the
# principal contextvar set by auth middleware does not reach the tool
# handler thread (mcp 2.3 + anyio to_thread). REST is the sanctioned
# fallback and mirrors every tool, so default to REST until the backend
# context propagation is fixed. SCRAPER_FORCE_MCP=1 re-enables MCP.


def source_mode() -> str:
    """'mcp' or 'rest' (REST by default: see MCPPincipalError note above)."""
    if not _MODE["resolved"]:
        _MODE["resolved"] = True
        want = "rest"
        if _mcp_ok and os.environ.get("SCRAPER_FORCE_MCP", "").strip() == "1":
            want = "mcp"
        _MODE["want"] = want
    return _MODE["want"]


# ------------------------------------------------------------------ transport

def _rest(path, method="GET", payload=None):
    """Plain JSON call to the scraper REST API (one retry on connection
    resets - uvicorn drops idle keepalives under load)."""
    url = SCRAPER_REST_URL + path
    data = json.dumps(payload).encode() if payload is not None else None
    last = None
    for attempt in (1, 2):
        req = Request(url, method=method, data=data,
                      headers={"Content-Type": "application/json",
                               "Connection": "close",
                               **_auth_headers(path)})
        try:
            with urlopen(req, timeout=30) as r:
                body = r.read().decode("utf-8", errors="replace")
            return json.loads(body) if body.strip() else {}
        except Exception as e:
            last = e
            time.sleep(1.0 if attempt else 0.0)
    raise last


async def _mcp_call(tool, args):
    from mcp.client.streamable_http import streamable_http_client
    from mcp import ClientSession

    # this SDK build (mcp 2.x) accepts a pre-built httpx2 client; pass it
    # with the mcp_ Bearer header attached (falls back to headerless when
    # the client cannot be constructed)
    client = None
    try:
        import httpx2
        client = httpx2.AsyncClient(headers=_auth_headers("/mcp"))
    except Exception:
        client = None
    kw = {"http_client": client} if client is not None else {}
    async with streamable_http_client(SCRAPER_MCP_URL, **kw) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool(tool, args or {})
    if getattr(result, "structuredContent", None):
        return result.structuredContent
    texts = []
    for block in (result.content or []):
        if getattr(block, "text", None):
            texts.append(block.text)
    if len(texts) == 1 and texts[0].strip().startswith("{"):
        try:
            return json.loads(texts[0])
        except json.JSONDecodeError:
            return {"content": texts}
    return {"content": texts}


def _mcp_result_error(res):
    """Server-side tool errors arrive as valid responses with a text body:
    {'content': ['Error executing tool ...']} - treat them as failures so
    call_tool falls back to REST (verified: stats via REST works while the
    MCP tool path errors on this backend build)."""
    if not isinstance(res, dict):
        return False
    content = res.get("content")
    if isinstance(content, list) and any(
            isinstance(t, str) and t.strip().startswith("Error executing tool")
            for t in content):
        return True
    return "error" in res


_mcp_failures = 0   # consecutive MCP failures (latches to REST after 3)


def call_tool(tool, args=None):
    """One MCP tool call; falls back to REST when MCP is unusable/erroring."""
    global _mcp_failures
    mode = source_mode()
    if mode == "mcp" and _mcp_failures >= 3:
        mode = "rest"     # MCP costs a fresh transport per call - stop paying

    def _run():
        try:
            try:
                return asyncio.run(_mcp_call(tool, args))
            except RuntimeError as e:
                # a Playwright sync/asyncio loop may already be running in
                # this thread (run_round calls us mid-run) - use a worker
                if "cannot be called from a running event loop" in str(e):
                    import concurrent.futures
                    with concurrent.futures.ThreadPoolExecutor(1) as ex:
                        return ex.submit(asyncio.run,
                                         _mcp_call(tool, args)).result()
                raise
        except Exception as e:                    # degrade gracefully
            raise

    if mode == "mcp":
        try:
            res = _run()
            _mcp_failures = 0
            if _mcp_result_error(res):
                raise ValueError(f"server tool error: {str(res)[:120]}")
            return res
        except Exception as e:
            _mcp_failures = _mcp_failures + 1
            print(f"[mcp_source] MCP call failed ({str(e)[:150]}), "
                  "falling back to REST", file=sys.stderr)
    else:
        _mcp_failures = 0
    return _rest_fallback(tool, args)


# The REST fallback mirrors the hosted MCP tools 1:1.
def _rest_fallback(tool, args=None):
    a = args or {}
    if tool == "list_jobs":
        params = {k: v for k, v in {
            "is_applied": "false" if a.get("is_applied") is not False else None,
            "source": a.get("source"),
            "search": a.get("search"),
            "page": a.get("page", 1),
            "page_size": a.get("page_size", 20),
        }.items() if v is not None}
        return _rest("/jobs?" + urlencode(params))
    if tool == "get_job":
        return _rest(f"/jobs/{a['job_id']}")
    if tool == "mark_job_applied":
        return _rest(f"/jobs/{a['job_id']}/applied", method="PATCH",
                     payload=True if a.get("applied", True) else False)
    if tool == "mark_job_walkin":
        return _rest(f"/jobs/{a['job_id']}/walkin", method="PATCH",
                     payload=True if a.get("walkin", True) else False)
    if tool == "add_job":
        return _rest("/jobs", method="POST", payload=a.get("job", a))
    if tool == "get_job_statistics":
        return _rest("/jobs/stats")
    raise NotImplementedError(f"no REST fallback for tool {tool}")


# ------------------------------------------------------------ client helpers

def list_jobs(is_applied=False, source=None, search=None, page=1, page_size=20):
    return call_tool("list_jobs", {
        "is_applied": is_applied, "source": source, "search": search,
        "page": page, "page_size": page_size,
    })


def get_job(job_id):
    return call_tool("get_job", {"job_id": job_id})


def mark_applied(job_id, applied=True):
    res = call_tool("mark_job_applied", {"job_id": job_id, "applied": applied})
    return bool(res.get("success", res.get("job")))


def add_job(title, url, company=None, description=None, source="telegram",
            external_job_id=None):
    payload = {
        "title": title, "url": url, "company": company or "",
        "description": description or "", "source": source,
        "external_job_id": external_job_id,
    }
    return call_tool("add_job", payload)


def stats():
    return call_tool("get_job_statistics")


def pull_queue(limit=10, source=None, search=None):
    """Unapplied jobs in application priority order:
    user-submitted (telegram) links first, then all other sources.
    Paginates until the source runs out (the API caps a page at 100)."""
    seen, out = set(), []
    sources = [source] if source else ["telegram", None]
    pages = 0
    while pages < 20:
        pages += 1
        got_any = False
        for src in sources:
            res = list_jobs(source=src, page=pages, page_size=100)
            items = res.get("items") or []
            if items:
                got_any = True
            for job in items:
                key = (job.get("url") or "").strip()
                if not key or key in seen:
                    continue
                seen.add(key)
                out.append(job)
                if len(out) >= limit:
                    return out
        if not got_any:
            break
    return out


if __name__ == "__main__":
    print(f"mode = {source_mode()}")
    s = stats()
    print("stats:", json.dumps(s, ensure_ascii=False)[:300])
    jobs = list_jobs(page_size=3)
    print("latest:", [f'{j["id"]}:{(j["company"] or "?")}#{"applied" if j["is_applied"] else "open"}'
                      for j in (jobs.get("items") or [])])
