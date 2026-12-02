# JobLens Brand Specification

## Product identity

| Token | Value |
|---|---|
| Product name | **JobLens** |
| Short description | Modern job intelligence platform — autonomous ingestion, structured JD analysis, and application tracking. |
| Product-name token | `product.name` — screens must reference the token, never hard-code the string. |

> Renaming the product means changing this token (and the wordmark component), not editing every screen spec.

## Positioning

A serious professional intelligence/operations product. Modern SaaS — in the
register of Linear, Attio, Stripe Dashboard, Vercel dashboards:

- clean, minimal, premium
- information-dense but uncluttered (medium/high density target)
- operational, highly usable
- subtle product-intelligence character

Not: futuristic, cyberpunk, neon, AI-themed decoration, flashy, game-like,
gradient-heavy, decorative.

## Brand colors (the only identity colors)

| Token | Value | Use |
|---|---|---|
| `brand.primary` | `#5C7057` | Primary buttons, active navigation, links/affordances, first chart series |
| `brand.primaryHover` | `#4B5E48` | Primary button hover |
| `brand.secondary` | `#89A482` | Secondary accent, supporting chart series |
| `brand.accent` | `#ACC5A6` | Tertiary chart series, subtle emphasis, freshness dots |
| `brand.accentSoft` | `#D1EDD3` | Soft tint fills, selected filter chips, highlight state |

**Rule:** the brand palette is identity only. Status semantics never reuse it
(see `tokens.md` — pending/processing/completed/failed use semantic colors).

## Typography

Single family: **Inter** (400 / 500 / 600 only). Scale lives in `tokens.md`.
Numeric data (KPI values, counts, durations) uses `tabular-nums`.

## Logo / wordmark direction

- Mark: small geometric "lens / aperture" glyph in `brand.primary` (~20px).
- Wordmark: "JobLens" in Inter 600, ink `#20261F`.
- Placement: sidebar brand slot (desktop/tablet/collapsed rail), mobile top bar
  and drawer header. Rendered from one `Wordmark` component.

## Icon direction

- Lucide-style 1.5px-stroke outline icons, 16px (inline) and 20px (nav/buttons).
- Muted `#667064` default, ink on active contexts.
- **Never emoji.** Icon-only controls require an accessible label + tooltip.
- Icons support but never replace text for important actions.

## Naming rules

- Product name appears as: wordmark (brand slot), breadcrumbs ("Workspace / …"),
  empty-state copy, footer ("JobLens v0.1 · local workspace").
- Do not deploy the name in decorative contexts (slogans on cards, chart titles,
  badges). Screens describe *function*, the brand owns *identity*.

## Voice

Concise, operational, non-hype. Explains *why something is missing* and *what
action exists* (see empty states). No marketing superlatives in UI copy.
