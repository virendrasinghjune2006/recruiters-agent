# Internshala apply flow — what the site does today (observed Nov 2026)

First-hand observations from ~110 live attempts by the apply agent
(`results.jsonl`, `patterns.jsonl`, `screenshots/`). Written so the next
flow change can be recognized quickly.

## Freshers-job apply structure (the dominant pattern)

Detail page → **Apply now** (blue button on the detail page itself) → the
form expands in-page (not a separate dialog URL) containing:

1. **Your resume** — already attached to the agent account (file id
   `f0-44..50` band); "Update 2 month(s) ago … your current resume will be
   submitted along with this application." No upload is needed when the
   account holds one; the upload rule only engages when a file input is
   actually tagged.
2. **Confirm your availability** — radios: "Yes, I am available to join
   immediately" / "No, I am currently on notice period" / "No, I will have
   to serve notice period" / Other. Required; pre-checking "Yes" is our
   confirmed default.
3. **Additional question(s)** — per-job block, loads late, each item has a
   red `*`. Real examples captured:
   - "Q1. Are you comfortable with cold calling?" (Yes/No radios)
   - "Q2. Comfortable working 6 days a week?"
   - "Q3. Are you comfortable with the Jaipur location?"
   - "How many months of experience do you have in Business Development
     (Sales)?" (numeric text → honest "0" for a fresher)
   - "How would you rate your proficiency in English …, on a scale of
     1 - 5?" (select range → honest "4")
   - "Why should you be hired for this role?" (cover letter ← profile
     summary)
   - "Kindly share your portfolio/work link … paste the public link"
   - "Kindly share your LinkedIn and Instagram profile" ← **we have neither
     in the profile; these honestly escalate.**
4. A second **Apply now / Submit** control closes the form.

### The three traps

- **Late-loading required fields.** The extra questions are absent from the
  first post-open snapshot. Submitting straight away bounces with
  validation; but the red **"This field is required" spans render only
  after** the bounced submit. Fixed by the settle gate + validation-block
  recovery in the playbook (see `Docs/form_playbook.md`).
- **No separate confirmation URL.** Success = a "**Recommended
  (jobs/internships) for you**" slate replacing the page (plus a toast). It
  must be in the confirmation regex or the guard mis-flags it.
- **Silent reopens.** A stale "already applied" label is not authoritative —
  `#226` showed needs_human on one run, dry-run showed a clean openable
  modal, and the real re-submit returned a confirmation. Re-run (dry first if
  cautious) before trusting a stale state.

## Account facts for the agent

- Login: `agent@joblens.dev` (in `_secrets.json`, gitignored); session kept
  in the shared chrome profile (`Backend/apply_agent/runtime/chrome_profile`, debug port
  9222). The engine reuses tabs via `find_reusable_page`, so a Chrome
  restart mid-round is survivable.
- Resume `Virendra_Resume.docx` is on the account; availability is the only
  global required radio.

## Radio groups (the tagger contract since Nov 3)

Internshala renders questions NEXT to the controls, not inside `<label>`s,
and availability radios belong to one `name` group where the visible option
text ("Yes, I am available to join immediately") lives in a sibling block.
TAG_JS therefore exports, per control:

| field | meaning |
|---|---|
| `q` | nearest heading-like text above the control (the question) |
| `group_options` | visible option text of every control sharing its `name` |
| `group_index` | this control's position in that group |
| `gname` | the html `name` attr (one checked member answers the group) |

The playbook matches the wanted value against the control's OWN slot
(`group_options[group_index]`) and treats the whole group as answered when
one member is checked.

## Server-side truth (don't trust client states)

`/student/applications` (recent view = latest 10 rows, old view is an
8-page rollover) is the authoritative list of what actually registered —
title + company + job href + "Applied on" date. During the Nov 3 sweep, 8
of 13 `needs_human` jobs had in fact registered server-side even though the
page stayed on the detail view and no slate/thanks text rendered for the
guard to see. Before retrying anything, dump the Applications rows
(`_diag_apps.py`) and match by URL slug; also watch for duplicate DB rows
of the same slug (three generations existed for the Peroptyx speakers).

### Tab residue trap (addendum)

A job that ends `needs_human` leaves its tab on the post-submit slate. If a
later round resumes that tab, the slate's "View details/Apply" buttons get
tagged and the agent can submit an **unrelated recommended job** (recorded:
the Skipto AI leak). The engine therefore probes the tab's full `innerText`
for slate/confirmation markers on resume and forces a fresh `goto(job_url)`
when they are present. Never trust a resumed tab's content without that
probe.

## Site-side dedupe

Applying again to something already applied yields "you have already
applied …" — the `already_applied` TEXT rule turns that into an honest
`done(already_applied)`. The site protects us against duplicates; we never
mark `applied` ourselves without a confirmation.

## Suggestions side-effect

Both during and after a submission, the page carries a recommended-jobs
slate. The round runner scrapes those URLs and pushes missing ones into the
DB live (`[suggestions] pushed to DB: …` in the round log) — the sweep feeds
itself the next batch continuously.
