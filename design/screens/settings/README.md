# Screen: Settings

Stitch: **JobLens Settings** (`projects/5444440634220208006/screens/c4669fe85a86427596fbb9cd57699024`)

## Purpose
Deliberately minimal. Only settings meaningful today. No invented
configuration system.

## Sections
- **General** — Workspace name (token display, disabled input), Data source
  status (Local FastAPI backend URL + green "verified live" dot — read-only),
  Language dropdown.
- **Appearance** — Theme segmented "Light (current)" / "Dark (planned,
  disabled)" with caption "Dark mode is tokenized for later; ship light-first."
  Density Standard/Compact segmented. Motion toggle ON (respect
  `prefers-reduced-motion` automatic note).
- **Notifications** — prepare-only toggles, all OFF by default (Scraper run
  completed / Scraper run failed / Analysis completed / Analysis failed) +
  muted banner: "Notification delivery is not part of the current backend.
  Toggles are prepare-only design."

## Footer
"JobLens v0.1 · local workspace" + "Open command palette ⌘K" link.

## States
- Loading: section skeletons (consistent with global skeleton pattern).
- Empty: not applicable (settings always render).
- Persistence: not part of this phase (no backend settings API exists); any
  future persistence must be added by the backend, not the UI.
