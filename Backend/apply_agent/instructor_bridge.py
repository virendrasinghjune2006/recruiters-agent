#!/usr/bin/env python3
"""
instructor_bridge.py - drive apply_agent.run_application with an external
"instructor" (the OpenCode agent) instead of the Anthropic LLM.

Protocol (file exchange in ./bridge_runs):
  state.json   written by the runner every turn: current page state +
               history + `expect_seq` the instructor must use next.
  action.json  written by the instructor: {"seq": N, "action": "fill",
               "args": {...}} for a turn, or {"seq": N, "answer": "..."}
               when the runner asked a human question.
  cursor.json  last consumed seq (lets the runner ignore stale files).

Usage:
    python instructor_bridge.py "<job url>"          # attach to real Chrome over CDP
    python instructor_bridge.py "<job url>" --bundled  # Playwright chromium (headed)
"""
import json
import sys
import time
from pathlib import Path

BASE = Path(__file__).parent.resolve()
RUNTIME = BASE / "runtime"
sys.path.insert(0, str(BASE))
import apply_agent as ag  # noqa: E402

RUN_DIR = RUNTIME / "bridge_runs"
RUN_DIR.mkdir(exist_ok=True)

# Per-worker handshake dirs (parallel workers, see docs/parallel_apply.md):
# `configure("internshala")` moves the three protocol files into
# bridge_runs/internshala/ so two workers never race on one state.json.
WORKER_ID = None
STATE = RUN_DIR / "state.json"
ACTION = RUN_DIR / "action.json"
CURSOR = RUN_DIR / "cursor.json"


def configure(worker_id=None, reset=False):
    """Point the handshake at bridge_runs/<worker_id>/ (default stays legacy
    top-level files for backwards compatibility)."""
    global WORKER_ID, STATE, ACTION, CURSOR
    WORKER_ID = worker_id or None
    d = RUN_DIR / WORKER_ID if WORKER_ID else RUN_DIR
    d.mkdir(exist_ok=True)
    STATE = d / "state.json"
    ACTION = d / "action.json"
    CURSOR = d / "cursor.json"
    if reset:
        for f in (ACTION, CURSOR):
            try:
                f.unlink()
            except OSError:
                pass


def reset_job(worker_id=None):
    """Reset the handshake for the START of a new job.

    Without this a job that timed out mid-handshake (e.g. waiting on seq=11)
    leaves cursor.json pointing at 11, so the NEXT job's instructor (which
    reads only state.json fresh) responds with seq 1 that _wait() ignores
    until the full timeout -> bogus needs_human. Called per job by run_round.
    """
    use_worker_dir(worker_id, reset=True)
    try:
        STATE.unlink()
    except OSError:
        pass

WAIT_TIMEOUT = int(__import__("os").environ.get("BRIDGE_WAIT_TIMEOUT", str(20 * 60)))


def _next_seq() -> int:
    return int(CURSOR.read_text().strip()) + 1 if CURSOR.exists() else 1


def _wait(expected: int):
    """Wait for the instructor's action file with the matching seq."""
    deadline = time.time() + WAIT_TIMEOUT
    while time.time() < deadline:
        try:
            # read raw BYTES: the writer may be PowerShell (BOM) or another tool,
            # and the runner may run in cp1252 where read_text() mangles the BOM
            data = json.loads(ACTION.read_bytes().decode("utf-8-sig"))
            if data.get("seq") == expected:
                try:
                    ACTION.unlink()
                except OSError:
                    pass
                CURSOR.write_text(str(expected))
                return data
        except (OSError, json.JSONDecodeError, UnicodeDecodeError):
            pass
        time.sleep(0.7)
    return {"action": "done", "args": {"status": "needs_human",
                                       "summary": f"instructor did not respond within {WAIT_TIMEOUT}s (waiting for seq={expected})"}}


def decide_fn(profile, url, history, state):
    """apply_agent loop calls this instead of the Anthropic client."""
    _write_state({
        "mode": "decide",
        "expect_seq": _next_seq(),
        "worker": WORKER_ID,
        "job_url": url,
        "history": history[-30:],
        "current_page": state,
    })
    res = _wait(_next_seq())
    if "action" not in res:
        # instructor wrote an answer-only file while a decision was expected
        # (mode race). Do not crash the whole attempt - return a no-op that
        # lets the engine see the next real state snapshot.
        return "ask_human", {"question": "protocol: answer consumed as decision - keep going"}
    return res["action"], res.get("args", {})


def install():
    """Patches apply_agent so it is driven externally (used by run_round too):
    human questions route through the bridge instead of the terminal, and
    profile writes are forced to UTF-8 on Windows."""
    ag.human_pause = bridge_human_pause
    ag.PROFILE_PATH = _Utf8Path(ag.PROFILE_PATH)


def bridge_human_pause(msg):
    """Replaces apply_agent.human_pause (works without an interactive terminal)."""
    _write_state({
        "mode": "answer_human",
        "expect_seq": _next_seq(),
        "worker": WORKER_ID,
        "question": msg,
    })
    res = _wait(_next_seq())
    return res.get("answer", "")


def _write_state(payload):
    STATE.write_text(json.dumps(payload, indent=1, ensure_ascii=False),
                     encoding="utf-8")


class _Utf8Path(type(ag.PROFILE_PATH)):
    """Path whose write_text always uses UTF-8 (Windows defaults to cp1252)."""

    def write_text(self, data, encoding=None, errors=None, newline=None):
        return super().write_text(data, encoding="utf-8", errors=errors)


def main():
    url = sys.argv[1]
    submit = "--submit" in sys.argv
    bundled = "--bundled" in sys.argv

    try:
        ACTION.unlink()
    except OSError:
        pass
    CURSOR.unlink() if CURSOR.exists() else None

    ag.human_pause = bridge_human_pause  # patch terminal prompt for headless runs
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ag.PROFILE_PATH = _Utf8Path(ag.PROFILE_PATH)  # make profile writes UTF-8 safe
    profile = ag.load_profile()

    with ag.sync_playwright() as p:
        # real Chrome over CDP is always visible/headed; bundled chromium also headed
        ctx, owns = ag.launch(p, headless=False, bundled=bundled)
        try:
            status, summary = ag.run_application(
                ctx, None, profile, url, submit, decide_fn=decide_fn)
            ag.log_result(url, status, summary)
        finally:
            if owns:
                ctx.close()


if __name__ == "__main__":
    main()
