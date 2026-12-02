# Form Playbook — the deterministic apply agent brain

`Backend/apply_agent/brains/playbook.py` is Tier 1 of the apply agent's brain
(`--brain playbook`, the default). It replaces LLM guessing for Internshala-style
freshers forms with a deterministic, honest rule engine. Every failure is a
**state upgrade**: the miss is recorded to `brains/patterns.jsonl` and a rule is
added here, so the same page never needs a human twice.

## Contract

```
decide_fn(profile, url, history, state) -> (action_name, args)
```

Identical to the instructor/LLM brains, so `run_round.py --brain playbook`
plugs straight in. The engine supports `noop` (plain wait) and `reload`, and
`ask_human`/`human_pause` returning `None` becomes an honest `needs_human`.

## Rule tiers (first match wins)

1. **Post-submit guard** (armed by the submit rule itself) — see below.
2. **TEXT_RULES** — gate on page text blob (element text + labels + main text):
   | rule | matches | outcome |
   |---|---|---|
   | `closed_expired` | "applications are closed", "no longer accepting", "job has expired", … | `done(closed)` |
   | `already_applied` | "you have already applied", … | `done(already_applied)` |
   | `confirm_submitted` | "application has been submitted", "thanks for applying", "Recommended jobs/internships (for you)", … | `done(submitted)` |
   | `wall` | login/OTP walls | escalate honestly |
3. **ELEMENT_RULES**, in fixed order:
   `fill_required → upload → submit_btn → flow_button → loading → stuck_out`
4. Nothing matched → one `noop` "observing" (page may still be moving).
   The repeating-action / stuck ladders then escalate honestly.

## The submit pipeline (the hard-won part)

Internshala freshers forms load their additional questions **after** the modal
opens. Three cooperating mechanisms handle that:

1. **Settle gate** (`_r_submit`): a submit is only fired when the page
   fingerprint equals the previous snapshot's fingerprint. A changing
   fingerprint means the form is still revealing fields — hold one `noop`.
2. **Post-submit guard** (`SUBMIT_SENTINEL`): armed by the submit rule
   (`SUBMIT_SENTINEL[url] = 0` — note `0` is falsy, membership is checked with
   `url in SUBMIT_SENTINEL`). After our click: one settle `noop` (raw 2.5 s),
   then either a confirmation is seen → `done(submitted)`, or →
   `done(needs_human, "verify manually...")`. **Never** assume success, never
   re-apply blindly.
3. **Validation-block recovery** (`_VALIDATION_RX`): Internshala renders
   "This field is required" **only after** a bounced submit. When the guard
   sees that text it disarms itself and falls through to the fill rules, which
   can now see (and answer) the flagged fields. Records
   `validation_block_recovered`.

## Honest answering (`_answer`)

Answers come from exactly three sources, in order:

1. `ANSWER_TABLE` — user-confirmed defaults (availability "immediate",
   willing to relocate, WFH/equipment yes, English proficiency "4", months of
   experience "0" for a fresher, comfort-with-calls / 6-day-week → "yes",
   cloud/PowerBI honest no-experience answers).
2. `ASK_TABLE` — questions that must NEVER be auto-answered (expected salary,
   gender, DOB, passwords/OTP, purchases, ID cards, referral contacts) →
   escalate instead of inventing.
3. `PROFILE_ALIASES` — profile facts (name/email/phone/linkedin/github/
   portfolio/summary/location/work authorization).

Anything unmatched → `needs_human: "playbook cannot answer honestly: <label>"`.
Nothing is ever invented. Radio options whose label carries no question text
(bare "No") are skipped with `no_question_label` recorded — answering a bare
option blind would be guessing.

## Loop & stuck protection

| mechanism | what it sees | outcome |
|---|---|---|
| upload-loop (`_UPLOADED`) | same file input uploaded >2× | escalate `upload-loop` |
| repeating-action (`_RULE_MEM`) | same rule + same fingerprint 3 decides running | escalate `repeating-action` |
| stuck/alternating (`_FP`, `_FP_HIST`) | identical fingerprint repeated, or A-B-A toggle | reload ladder → escalate |
| loading rule | actionable elements exist but page is transitioning | toast-aware non-blocking `noop`, bounded by `LOAD_WAIT` |
| engine step cap | everything | bounds any residual loop |

## Fallback ladder (a failure never stalls the round)

```
wait (noop) ×2 → reload ×2 → done(needs_human with an honest summary)
```

needs_human jobs keep the round data intact (`results.jsonl`, screenshots in
`screenshots/`) so a later `--force` retry resumes from a clean, unapplied state.

## Ops notes learned in live sweeps

- Run the backend under `Backend/operations/run_backend_watchdog.py` — uvicorn on the
  Windows proactor loop dies with `WinError 64` on dropped connections;
  worse, the accept loop can stop while the PROCESS stays alive. The
  watchdog therefore polls `/health` (3 s interval) and kill-restarts after
  25 s of failures, in addition to catching clean exits.
- The "Recommended (jobs/internships) for you" slate on Internshala IS the
  post-submit confirmation screen — it is part of the confirm regex.
- `--daily-cap` counts **round attempts for the day** (all `results.jsonl`
  rows today, including closed-job checks and escalations, not just real
  applies), so budget headroom generously.
- Check `https://internshala.com` reachability before starting a round
  (DNS outages produced `ERR_NAME_NOT_RESOLVED` mid-sweep, which the engine
  handles but wastes attempts).
