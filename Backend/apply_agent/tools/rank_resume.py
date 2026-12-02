#!/usr/bin/env python3
"""rank_resume.py - score unapplied jobs for relevance to Virendra_Resume.docx."""
import pickle
import re

import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent.resolve()
sys.path.insert(0, str(ROOT))
from integrations import mcp_source

# resume profile: AI Engineer | Agentic Systems | AI Backend Developer,
# B.Tech CSE-AI 2027, LangChain/LangGraph, LiveKit voice AI, FastAPI/PostgreSQL,
# React, Python/Django; based in Jaipur (WFH friendly)
WEIGHTS = {
    "agentic": 5.0, "agent": 4.0, "llm": 5.0, "langchain": 5.5, "langgraph": 5.5,
    "generative": 5.0, "gen ai": 5.0, "genai": 5.0, "prompt": 3.0,
    "machine learning": 3.5, "ml intern": 4.0, "nlp": 3.5,
    "artificial intelligence": 4.0, " deep learning ": 2.5, "chatbot": 4.0,
    "voice": 2.5, "rag": 3.5, "computer vision": 2.0, "data science": 2.5,
    "python": 3.0, "django": 2.5, "fastapi": 3.0, "flask": 2.0,
    "backend": 3.0, "api developer": 2.5, "postgresql": 2.0, "mysql": 1.0,
    "sql": 1.0, "full stack": 2.0, "fullstack": 2.0, "web development": 1.5,
    "react": 1.5, "mern": 1.5, "node.js": 1.0, "javascript": 1.0,
    "software development": 1.0,
}
NEGATIVE = [
    "data entry", "typist", "telecaller", "tele sales", "telesales", " bpo ",
    "door to door", "only female", "only women", "ground seller",
    "door-to-door", "field sales only", "typewriter",
]

ITEM_TERMS = ("intern", "internship", "fresher", "trainee", "graduate")


def blob(j):
    return " " + " ".join(str(j.get(k) or "") for k in
                          ("title", "company", "description")).lower() + " "


def score(j):
    if j.get("is_walkin"):
        return -1.0
    b = blob(j)
    if any(n in b for n in NEGATIVE):
        return -1.0
    s = 0.0
    for k, w in WEIGHTS.items():
        if f" {k} " in b or f"{k}s " in b:
            s += w
    t = (j.get("title") or "").lower()
    # student resume: intern roles fit; full-time roles listed on portals fit less
    if not any(p in t for p in ITEM_TERMS):
        s *= 0.4
    if any(p in t for p in ("python", "machine learning", "ml", "gen", " ai",
                            "artificial")):
        s += 2.0
    return s


def main():
    items, page = [], 1
    while True:
        r = mcp_source.list_jobs(is_applied=False, page=page, page_size=100)
        batch = r.get("items") or []
        items.extend(batch)
        if len(batch) < 100 or page > 10:
            break
        page += 1
    ranked = sorted(items, key=score, reverse=True)
    kept = [j for j in ranked if score(j) > 0]
    pickle.dump(kept, open("_ranked.pkl", "wb"))
    print(f"scored {len(items)} unapplied; {len(kept)} relevant")
    for j in kept[:15]:
        print(f"{score(j):6.1f}  #{j['id']:4} {(j['source'] or '')[:10]:10} | "
              f"{(j['title'] or '?')[:58]:58} @ {(j['company'] or '?')[:24]}")


if __name__ == "__main__":
    main()
