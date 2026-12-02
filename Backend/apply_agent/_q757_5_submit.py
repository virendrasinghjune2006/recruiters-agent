#!/usr/bin/env python3
"""seq=5: submit the #757 application form (button f0-50)."""
import json
from pathlib import Path

Path(
    r"Z:\Personal Projects\Recruiter Agent\Backend\apply_agent\runtime\bridge_runs\action.json"
).write_text(
    json.dumps({"seq": 5, "action": "submit_application", "args": {"id": "f0-50"}}, ensure_ascii=False),
    encoding="utf-8",
)
print("action: submit_application f0-50")
