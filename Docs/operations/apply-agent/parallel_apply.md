# Parallel apply — running multiple platform workers

How to sweep all available DB jobs across platforms (Internshala first,
Indeed next) with the playbook brain, sharing one backend, one Chrome
profile, and one honest results ledger.

## Model

```
Backend (uvicorn, under operations/run_backend_watchdog.py)   <-- REST (default) / MCP
        job queue, POST /jobs/{id}/applied, suggestions push
      ▲
apply agent workers   run_round.py --worker-id <platform> --brain playbook
      worker = source filter + its own bridge dir (bridge_runs/<id>/)
```

- **Source mode**: default REST (`/jobs*`, agent-JWT from
  `mcp_source.py:_secrets.json`). MCP is reachable but currently broken
  server-side (`MCPPincipalError` — the principal contextvar does not cross
  into the tool-handler thread; see the comment in `mcp_source.py`).
  `SCRAPER_FORCE_MCP=1` re-enables it if the backend's MCP layer is fixed.
- **Shared Chrome** (debug port 9222, `Backend/apply_agent/runtime/chrome_profile`): workers
  reuse tabs (`find_reusable_page`), so workers run sequentially in practice
  on one profile; a Chrome restart mid-round is survivable.

## Running a sweep

```powershell
# backend (survives WinError 64 accept-crashes)
python -m operations.run_backend_watchdog

# reachability pre-check
Invoke-WebRequest https://internshala.com -UseBasicParsing -TimeoutSec 20

# Internshala batch
cd Backend\apply_agent
python -X utf8 run_round.py --brain playbook --worker-id internshala `
         --submit --daily-cap 65            # or --ids 398,396,... to retry
```

- `--submit` for real applies (never without it); no `--submit` = dry run,
  outcome `dry_run_ready`.
- **Single-tab policy (Phase 0.5)**: one Chrome stays up over CDP; each job
  reuses the surviving worker tab via `goto` (never `new_page` per job),
  and the tab set is consolidated to ONE immediately after each job -
  including `needs_human`/`failed` (screenshot + suggestion harvest come
  first). Round start sweeps strays via `consolidate_tabs()`.
- `--force` bypasses the `results.jsonl` dedup for explicit `--ids` retries.
- `needs_human` rows never re-apply blindly on their own — retries are
  explicit and deliberate.

## Daily caps and attempt accounting

`--daily-cap` counts **attempts** (every `results.jsonl` row logged today,
including closed-job checks and escalations), so budget headroom
(65 starved mid-batch; use well above the job count).

## Cross-worker rules

1. One platform per worker id; the source filter (`internshala`/`indeed`)
   keeps queues disjoint.
2. Suggestions harvested during one worker's rounds land in the shared DB
   (`[suggestions] pushed to DB`), so the other platform's queue grows in
   parallel.
3. Both workers honor the same honesty contract: confirmation text or
   nothing. Verify-manually outcomes are the wall between "clicked" and
   "applied".

## Indeed — state and expected new patterns

The Indeed worker is wired (`--worker-id indeed`) but had not run yet at the
time of writing; Internshala was still being verified. Expected first-hour
patterns to record in `brains/patterns.jsonl`:

| candidate pattern | expected handling |
|---|---|
| SmartApply multi-page forms | fill_required + flow_button across steps |
| "Review your application" screen | submit only after required-clear |
| review/wall reload ladder | noop→reload×2→needs_human (existing) |
| Cloudflare interstitial | reload-based recovery, else honest wall escalation |
| reCAPTCHA / human verification | **always needs_human** — never automate |
| email verification (Indeed uses it) | leave the verification email flow to the user; record as a pattern |
| duplicate application prompt | treat as `already_applied` |

## Sharing findings

Every honest escalation appends to `brains/patterns.jsonl` with
`event/url/detail`. Sweep summaries print per-job `[x] / [!] / [*]` verdicts.
After a batch: eyeball `screenshots/*_needs_human.png` and the ledger before
marking anything applied in the DB — the agent never bulk-marks submitted
jobs it could not confirm.
