# JobLens Design Tokens

Light-first. All tokens are semantic so dark mode can be introduced later by
re-mapping the neutral/surface/semantic layers — no screen hard-codes visuals.

Functions implemented in Tailwind must consume these as CSS variables /
`theme.extend` keys, not arbitrary values.

## Color — brand

| Token | Value |
|---|---|
| `brand.primary` | `#5C7057` |
| `brand.primaryHover` | `#4B5E48` |
| `brand.secondary` | `#89A482` |
| `brand.accent` | `#ACC5A6` |
| `brand.accentSoft` | `#D1EDD3` |

## Color — neutrals (light theme values)

| Token | Value | Notes |
|---|---|---|
| `neutral.background` | `#F8FAF7` | App canvas (subtle green-cast white) |
| `neutral.surface` | `#FFFFFF` | Cards, sidebar, top bar, panels |
| `neutral.surfaceAlt` | `#F3F6F1` | Hover fills, skeletons, skill chips, active nav pills |
| `neutral.border` | `#E2E8E0` | 1px hairlines, input borders |
| `neutral.borderHover` | `#C8D2C6` | Card/input hover borders, focus-adjacent borders |
| `neutral.text` | `#20261F` | Ink — headings, primary text |
| `neutral.textSecondary` | `#667064` | Body copy, secondary info; also "Pending" status base |
| `neutral.textMuted` | `#8A9388` | Metadata, placeholders, timestamps, labels |
| `neutral.scrim` | `rgba(32,38,31,0.4)` | Drawer/modal backdrop |

## Color — semantic status (never brand green by default)

| Status | Base | Tint bg | Notes |
|---|---|---|---|
| `status.pending` | `#667064` | `#EEF1EC` | Neutral |
| `status.processing` | `#B45309` | `#FEF3E2` | Amber; pulsing dot while_processing |
| `status.completed` | `#15803D` | `#ECFDF3` | Green |
| `status.failed` | `#B91C1C` | `#FEF2F2` | Red; also error text/banners |
| `status.applied` | `#15803D` | `#ECFDF3` | Positive state (same as completed) |
| `status.walkin` | `#1D4ED8` | `#EFF6FF` | Distinct informational |

Statuses appear as pill badges: tint bg + base-colored text (12px/600) +
optional 6px dot (pulsing for processing). Status pills always carry text —
color/dot alone is never the only signal.

## Typography (Inter; weights 400/500/600)

| Token | Size/Line | Weight | Tracking | Use |
|---|---|---|---|---|
| `type.display-lg` | 32/40 | 600 | -0.02em | Page heroes, large KPI values |
| `type.headline-lg` | 24/32 | 600 | -0.01em | Page titles |
| `type.headline-md` | 18/26 | 600 | — | Section/card headings |
| `type.headline-sm` | 15/22 | 600 | — | Card/list titles |
| `type.body-md` | 14/22 | 400 | — | Default body |
| `type.body-sm` | 13/20 | 400 | — | Secondary text, descriptions |
| `type.label-md` | 14/20 | 500 | — | Buttons, form labels |
| `type.micro` | 12/16 | 500 | — | Metadata, labels, timestamps |
| `type.microCaps` | 12/16 | 500 | +0.06em, UPPERCASE | Sidebar section labels, table headers |
| `type.kpi-lg` | 28/34 | 600 | -0.01em | KPI card numbers (tabular-nums) |

## Spacing (4px base; 8px rhythm)

| Token | Value |
|---|---|
| `space-1` | 4px |
| `space-2` | 8px |
| `space-3` | 12px |
| `space-4` | 16px |
| `space-5` | 24px (gutter) |
| `space-6` | 32px |
| `space-7` | 40px |

## Radius / borders

| Token | Value | Use |
|---|---|---|
| `radius.md` | 8px | Cards, inputs, buttons, chips containers |
| `radius.lg` | 12px | Modals, drawers (top corners), command palette |
| `radius.pill` | 9999px | Badges/chips/status pills |
| `border.hairline` | 1px | All borders — this product is flat-planar |

## Elevation

| Token | Value | Use |
|---|---|---|
| `shadow.card` | none at rest | hover: `0 1px 2px rgba(32,38,31,0.06), 0 4px 12px rgba(32,38,31,0.06)` |
| `shadow.popover` | `0 4px 6px -2px rgba(32,38,31,0.05), 0 12px 24px -6px rgba(32,38,31,0.12)` | dropdowns, notification center |
| `shadow.overlay` | `0 24px 64px rgba(32,38,31,0.24)` | command palette, modals |

No colored glows, no multi-layer heavy shadows, no glassmorphism.

## Focus (accessibility)

- Focus ring: `2px solid brand.primary`, offset 2px, on every interactive
  element; visible in keyboard use (`:focus-visible`).
- Inputs additionally get a soft ring: `rgba(92,112,87,0.25)`.

## Motion

| Token | Value |
|---|---|
| `motion.duration.fast` | 150ms |
| `motion.duration.base` | 200ms |
| `motion.duration.slow` | 240–300ms |
| `motion.easing.standard` | cubic-bezier(0.2, 0, 0, 1) |

Language (see Motion in `design-decisions.md`): page = fade + 8–12px
translate; sidebar width 200ms; drawers slide 240ms; cards 150ms
hover-elevation; KPI count-up; charts subtle draw-in; processing = gentle
pulse; failure = single restrained attention tint (no shaking neon).
**`prefers-reduced-motion`: replace all movement with opacity fades.**

## Breakpoints

| Token | Width | Behavior family |
|---|---|---|
| `bp.mobile` | 320–767px | top nav + drawer; list→detail; bottom sheets |
| `bp.tablet` | 768–1023px | icon rail (64px) + compressed master-detail |
| `bp.desktop` | ≥1024px | expanded sidebar (256px) + full split views |

## Z-index / layering

| Token | Value | Use |
|---|---|---|
| `z.base` | 0 | page content |
| `z.header` | 100 | top bar |
| `z.drawer` | 200 | filter panel, mobile drawer, bottom sheet |
| `z.scrim` | 190 | backdrops |
| `z.popover` | 300 | command palette, notifications, tooltips |
| `z.toast` | 400 | toasts |
