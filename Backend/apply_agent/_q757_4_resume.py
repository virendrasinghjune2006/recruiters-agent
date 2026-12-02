#!/usr/bin/env python3
"""seq=4: attach the candidate resume to the #757 form (file input f0-48)."""
import json
from pathlib import Path

Path(
    r"Z:\Personal Projects\Recruiter Agent\Backend\apply_agent\runtime\bridge_runs\action.json"
).write_text(
    json.dumps(
        {
            "seq": 4,
            "action": "upload_resume",
            "args": {
                "id": "f0-48",
                "path": r"Z:\Personal Projects\Recruiter Agent\Backend\resumes\assets\Virendra_Resume.docx",
            },
        },
        ensure_ascii=False,
    ),
    encoding="utf-8",
)
print("action: upload_resume f0-48 (Virendra_Resume.docx)")
