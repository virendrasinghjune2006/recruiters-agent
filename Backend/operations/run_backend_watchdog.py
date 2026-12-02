"""
Watchdog for the JobLens backend (Windows-only pain).

Two failure modes, both fixed here:
  1. Uvicorn on the asyncio proactor loop dies with "OSError: [WinError 64]
     The specified network name is no longer available" when a client drops
     a connection during accept. The accept loop stops - but the PROCESS
     STAYS ALIVE (a bare subprocess.run-watcher would never notice).
  2. Ordinary crashes/exits.

Strategy: keep uvicorn as a child. Poll `GET /health` every few seconds.
If the child exits OR is alive but health has been failing for
HEALTH_GRACE seconds, kill it, wait, and start a fresh one.

Run this instead of uvicorn directly:
    python -m operations.run_backend_watchdog
"""
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND_ROOT = os.path.dirname(HERE)
RESTART_DELAY = 6
HEALTH_URL = "http://127.0.0.1:8000/health"
HEALTH_GRACE = 25          # seconds of failed health before kill-restart
POLL = 3


def main():
    n = 0
    while True:
        n += 1
        print(f"[watchdog] starting uvicorn (start #{n})", flush=True)
        proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app:app",
             "--host", "127.0.0.1", "--port", "8000"],
            cwd=BACKEND_ROOT)
        last_ok = time.time()
        ever_ok = False
        while True:
            code = proc.poll()
            if code is not None:
                print(f"[watchdog] uvicorn exited code={code}; "
                      f"restarting in {RESTART_DELAY}s", flush=True)
                time.sleep(RESTART_DELAY)
                break
            # hung-but-alive guard (WinError 64 leaves no listener)
            ok = False
            try:
                with urllib.request.urlopen(HEALTH_URL, timeout=5) as r:
                    if r.status == 200:
                        ok = True
            except urllib.error.HTTPError:
                ok = True                    # auth-gated is still serving
            except Exception:
                ok = False
            if ok:
                if not ever_ok:
                    print("[watchdog] health OK", flush=True)
                ever_ok = True
                last_ok = time.time()
            elif ever_ok and time.time() - last_ok > HEALTH_GRACE:
                print(f"[watchdog] process alive but /health failing for "
                      f">{HEALTH_GRACE}s (hung accept loop); killing",
                      flush=True)
                try:
                    proc.kill()
                except Exception:
                    pass
                time.sleep(RESTART_DELAY)
                break
            time.sleep(POLL)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("[watchdog] stopped by user", flush=True)
        sys.exit(0)
