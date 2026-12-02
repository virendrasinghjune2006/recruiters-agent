#!/usr/bin/env python3
"""seq=2: fill the elevator-pitch textarea (f0-44) on the #757 form."""
import json
from pathlib import Path

PITCH = (
    "I'm Virendra, a final-year B.Tech CSE (AI) student (2027) who builds and ships "
    "complete products end-to-end. I have built a full-stack CRM (React frontend + "
    "backend, live at https://bytevon-crm-frontend.vercel.app/), an e-commerce "
    "backend, a Dubify project, and an AI video-generation agent. I work with "
    "HTML/CSS/JS and modern frontend frameworks, and Python + Node-style REST "
    "backends, and I have hands-on experience with agentic AI, Gen-AI APIs, and "
    "browser automation from automating a real multi-platform job-application "
    "pipeline. I don't just write features - I take projects from idea to deployed "
    "product, I learn new stacks fast, and I am immediately available; that is the "
    "unique value I bring to Peopleist as a fresher full-stack developer."
)

Path(
    r"Z:\Personal Projects\Recruiter Agent\Backend\apply_agent\runtime\bridge_runs\action.json"
).write_text(
    json.dumps({"seq": 2, "action": "fill", "args": {"id": "f0-44", "value": PITCH}}, ensure_ascii=False),
    encoding="utf-8",
)
print("action: fill f0-44 (elevator pitch) | chars:", len(PITCH))
