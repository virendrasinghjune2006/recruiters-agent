#!/usr/bin/env python3
"""w.py - instructor helper for parallel workers.

  python w.py internshala            # dump that worker's state
  python w.py --both                 # dump both workers compactly
"""
import json
import sys
from pathlib import Path

BASE = Path(__file__).parent.parent.resolve()
BR = BASE / "runtime" / "bridge_runs"


def load(worker):
    p = BR / worker / "state.json"
    if not p.exists():
        return None
    try:
        return json.loads(p.read_bytes().decode("utf-8-sig"))
    except Exception:
        return {"error": "unreadable / mid-write"}


def dump(worker, v=1):
    s = load(worker)
    if s is None:
        print(f"[{worker}] no state yet")
        return
    if s.get("error"):
        print(f"[{worker}] {s['error']}")
        return
    mode = s.get("mode")
    seq = s.get("expect_seq")
    u = (s.get("current_page") or {}).get("url", "") if v == 0 else \
        s.get("job_url", "")[:80]
    cp = s.get("current_page") or {}
    print(f"[{worker}] mode={mode} seq={seq}")
    print(f"  page: {cp.get('url', '')[:110]}")
    print(f"  job:  {s.get('job_url', '')[:100]}")
    h = s.get("history") or []
    for it in h[-3:]:
        args = json.dumps(it.get("args", {}), ensure_ascii=False)[:70]
        note = (it.get("note") or "").replace("\n", " ")[:110]
        print(f"  {it.get('step')}: {it.get('action')} {args} {note}")
    mt = (cp.get("main_text") or "")
    lo = mt.lower()
    flags = []
    for k in ("applications are closed", "you have already applied",
              "expired on indeed", "additional verification",
              "has been submitted", "preparing review",
              "review your application", "confirm your availability",
              "additional question"):
        if k in lo:
            flags.append(k)
    print(f"  flags: {flags}")
    print(f"  text[0:330]: {mt[:330]!r}")
    if v:
        els = cp.get("elements") or []
        print(f"  ({len(els)} elements; tail:)")
        for e in els[-22:]:
            print(f"  {e['id']} {e['tag']} [{e.get('type','')}] "
                  f"{(e['text'] or '').replace(chr(10),' ')[:60]}")


def main():
    a = sys.argv[1:] if len(sys.argv) > 1 else ["--both"]
    if a and a[0] == "--both":
        for w in ("internshala", "indeed"):
            dump(w, v=1)
            print()
    else:
        dump(a[0], v=1)


if __name__ == "__main__":
    main()
