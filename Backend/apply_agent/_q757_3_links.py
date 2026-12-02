#!/usr/bin/env python3
"""seq=3: fill the portfolio/work-samples textarea (f0-47) on the #757 form.

Links are taken verbatim from the candidate's own resume (runtime/_resume_links.json),
consistent with the honesty policy and the LinkedIn/GitHub-from-resume preference.
"""
import json
from pathlib import Path

ANSWER = (
    "My GitHub profile (with source code for all my work): "
    "https://github.com/veerindrasinghthakur\n"
    "Live deployed full-stack project (Bytevon CRM - React): "
    "https://bytevon-crm-frontend.vercel.app/\n"
    "Backend + frontend source for the CRM: "
    "https://github.com/veerindrasinghthakur/Bytevon_CRM\n"
    "Other project repositories:\n"
    "https://github.com/veerindrasinghthakur/Ecommerce_backend_project\n"
    "https://github.com/veerindrasinghthakur/Dubify_Project\n"
    "https://github.com/veerindrasinghthakur/VideoGeneration_AI-agents"
)

Path(
    r"Z:\Personal Projects\Recruiter Agent\Backend\apply_agent\runtime\bridge_runs\action.json"
).write_text(
    json.dumps({"seq": 3, "action": "fill", "args": {"id": "f0-47", "value": ANSWER}}, ensure_ascii=False),
    encoding="utf-8",
)
print("action: fill f0-47 (portfolio links) | chars:", len(ANSWER))
