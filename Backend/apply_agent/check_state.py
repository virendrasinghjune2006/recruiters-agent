#!/usr/bin/env python3
"""Check DB state of remaining round ids and list open Chrome tabs."""
import json
import urllib.request
from pathlib import Path

secrets = json.loads(
    Path(__file__).parent.joinpath("runtime", "_secrets.json").read_text(encoding="utf-8")
)
body = json.dumps(
    {"email": secrets["email"], "password": secrets["password"]}
).encode()
req = urllib.request.Request(
    "http://127.0.0.1:8000/api/auth/login",
    method="POST",
    headers={"Content-Type": "application/json"},
    data=body,
)
tok = json.loads(urllib.request.urlopen(req, timeout=15).read().decode())["access_token"]
Path(__file__).parent.joinpath("runtime", "_jwt.txt").write_text(tok, encoding="utf-8")


def get(path):
    r = urllib.request.Request(
        "http://127.0.0.1:8000" + path, headers={"Authorization": "Bearer " + tok}
    )
    return json.loads(urllib.request.urlopen(r, timeout=20).read().decode())


for i in (354, 315, 346, 294, 650, 757, 741):
    j = get(f"/jobs/{i}")
    print(
        f"#{i}: applied={j['is_applied']} not_int={j['is_not_interested']} "
        f"src={j['source']} | {(j['title'] or '')[:44]}"
    )
print("STATS:", json.dumps(get("/jobs/stats")))

print()
tabs = json.loads(
    urllib.request.urlopen("http://127.0.0.1:9222/json", timeout=5).read().decode()
)
pages = [t for t in tabs if t.get("type") == "page"]
print("open Chrome tabs:", len(pages))
for t in pages:
    print("  -", (t.get("title") or "?")[:58], "|", (t.get("url") or "")[:78])
