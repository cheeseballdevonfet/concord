# BeyondSure — Design Guide

The reusable design system behind the Commission Calculator. Any new screen (Closure, Reconcile, Approvals, Reports, Partners, Users, Audit…) should be built from these tokens and patterns so the whole product stays one coherent surface. Drop this file into your repo as the design north star.

**Character in one line:** a dense, calm, editorial back-office tool in the **Meadow** skin — solid color blocks (no glass, no gradients), an editorial serif (Newsreader) for display, mono for anything numeric, a single vivid accent (Screamin' Green on dark, Lucky-Point indigo on light), generous hairlines, no emoji, no rounded-pill fluff.

---

## 1. Design tokens

Defined as CSS custom properties on `:root` (dark, default) and `:root[data-theme="light"]`. Port them to your theme system verbatim.

### Dark (default)
```
--bg:#21262A  --rail:#1B2023  --surface:#2A3034  --surface-2:#242A2D  --hero:#333A3F  --avatar:#3C444A
--ink:#DCE6DD  --ink-2:#EBF3EC  --sub:#9CA79F  --faint:#757F78  --faint-2:#616B63
--accent:#4FE06A  --on-accent:#10230F  --line:#DCE6DD          /* accent = Screamin' Green */
--font-display:'Newsreader'
--chart:#A9C7B0  --progress:#4FE06A  --aging:#8FA595
--hold:#8AA6CC   --bad:#D0857A   --ok:#77C98C                  /* blue hold · terracotta bad · green ok */
--m1:#9FE7AE --m2:#6FCB89 --m3:#4EA26B --m4:#3A7853 --m5:#2C513C   /* green ramp — dashboard donut */

/* structural + status tokens are DERIVED (set once on :root, shared by any future skin): */
--border:color-mix(in srgb,var(--line) 11%,transparent)   --border-strong:16%   --hairline:8%
--chip:8%   --chip-strong:14%   --track:10%   --nav-active:11%   --row-hover:4.5%   --approve-bd:28%
--chart-fill:color-mix(in srgb,var(--chart) 12%,transparent)
--hold-bg:16% / --hold-row:7% / --hold-tile:10%(over --surface)   (same pattern for --bad-*, --ok-bg)
```

### Light — override seeds only (structural & status tokens recompute)
```
--bg:#D2E0B4  --rail:#DBE7C2  --surface:#E8F0D8  --surface-2:#DCE8C4  --hero:#EFF5E4  --avatar:#C5D7A4
--ink:#1A2850  --ink-2:#111E42  --sub:#46527A  --faint:#78849E  --faint-2:#94A0B4
--accent:#24307E  --on-accent:#E8F0D8  --line:#1A2850          /* accent = Lucky-Point indigo */
--chart:#46527A  --progress:#24307E  --aging:#6C78A0
--hold:#3F5C86   --bad:#A9503F   --ok:#40794F
--m1:#2C513C --m2:#3A7853 --m3:#5FA277 --m4:#8EC6A0 --m5:#BFE0C8
/* border/chip/track/nav/row-hover + every -bg/-row recompute from these seeds automatically */
```

**The accent inverts by theme** — Screamin' Green (`#4FE06A`) on dark, Lucky-Point indigo (`#24307E`) on light. Structural tokens (`--border`, `--chip`, `--track`, `--nav-active`, status `-bg`/`-row`) are **derived with `color-mix()` from `--line` and the status hues**, so a reskin only touches the ~18 seed colors above. Everything transitions `background/border/color .2–.3s ease` — swapping `data-theme` cross-fades the whole surface.

---

## 2. Surfaces — solid, no glass

Meadow retires the glassmorphism layer. **Every surface is a flat, opaque fill** — no `backdrop-filter`, no translucency, no background bloom. Depth comes from tone steps (`--bg` → `--rail`/`--surface` → `--hero`) and hairline borders.

- **Page root:** `background: var(--bg)` (flat — the old radial blooms are gone).
- **Rail:** `background: var(--rail)`, `1px var(--border)` right edge, `position:sticky`, full height.
- **Sticky top bar:** `background: var(--bg)`, `1px var(--border)` bottom, `position:sticky; top:0; z-index:30`, full-bleed so content scrolls cleanly *under* it.
- **Drawer / modal:** `background: var(--surface)`, `1px var(--border-strong)` edge, over a `rgba(0,0,0,.42)` scrim.
- **Data tables & cards:** `--surface`, always opaque.

The `--glass*` / `--bloom*` tokens are removed — anything previously "frosted" now uses the matching solid token above.

---

## 3. Typography

Three families — an editorial serif for display, a humanist sans for UI, mono for numerics (the editorial italic is just Newsreader’s italic). Load from Google Fonts.

| Role | Family | Sizes / weights |
|---|---|---|
| **Display / headings** | **Newsreader** *(editorial serif)* | Page title 25/700; hero 22/700; card & section titles 13–15/700 |
| **UI / body** | **Hanken Grotesk** | Body & controls 11.5–12; table cells 11.5; weights 400/500/600/700 |
| **Numbers, IDs, meta-labels** | **IBM Plex Mono** | Money & rates; policy ids 11/500; ALL-CAPS section labels 9–9.5, `letter-spacing:.12em`, color `--faint`; rail labels 8.5/600 |
| **Editorial accents** | **Newsreader** *(italic)* | 12–20 italic — period labels ("July 2026"), table asides ("matched top-down · first hit wins"), one-line principles |

**Numeric discipline:** every rupee amount, rate, percentage, count, id, and date is IBM Plex Mono (use `font-variant-numeric: tabular-nums` for aligned columns). Prose and labels are Hanken. This mono/sans split is the product's signature — keep it strict.

Money format: `₹` + Indian grouping; large figures abbreviate to lakhs ("₹18.4L"). Rates render as `%` with up to 1 decimal (`12%`, `17.5%`).

---

## 4. App shell (build once, reuse everywhere)

```
┌────┬──────────────────────────────────────────────┐
│ 88 │  sticky solid top bar (breadcrumb+title │  …)│
│ px │──────────────────────────────────────────────│
│rail│  content pane (per route)                    │
└────┴──────────────────────────────────────────────┘
```
- **Rail (88px, solid `--rail`, sticky, full height):** brand mark (34px, `--accent` bg, Newsreader 700 "b") → grouped nav with tiny mono captions **WORKSPACE / OUT / CONFIG** separated by hairlines. Each item = 17px stroked icon (`stroke-width:1.5`, `currentColor`) + 8.5px label, stacked, centered, 74px wide. **Active item:** `--nav-active` bg + a 3px `--accent` bar pinned to its left edge + `--ink-2` text. Hover: `--nav-active` bg.
  Nav order: Dashboard · Closure · Payout · Reconcile · Approvals ‖ Reports · Invoices · Alerts ‖ Grids · Partners · Config · Users · Audit.
- **Top bar (sticky, solid `--bg`, hairline bottom):** left = breadcrumb (`Workspace · <Section>`, 11px `--sub`) then title row (Newsreader 25/700 + a Newsreader-italic period label). Right = search field, cycle selector (`July 2026 ▾`), **theme toggle** (half-filled circle, 33px), avatar chip (initials on `--avatar`) + name/role.
- **Routing:** swap only the content pane. Because the shell is persistent, the rail's active pill is a shared element and can animate between routes (the one thing the multi-file prototypes can't demonstrate — see README).

---

## 5. Components

**Segmented filter** — pill track (`--surface`, 1px border, radius 7, 3px pad). An absolutely-positioned `--accent` thumb slides under the active segment: `transform` `.32s cubic-bezier(.34,1.2,.5,1)`. Each segment shows a label + a small mono count. Active text = `--on-accent`; inactive = `--sub`. Fixed segment width (88–120px) so the thumb math is trivial.

**Status badge** — `10px/700`, `padding:2–3px 8px`, `radius:4px`, colored `fg` on matching `…-bg`. Optional 10px stroked glyph. Vocabulary:
- Reconciled / Active / good → `--ok` (green)
- On Hold / Scheduled / informational → `--hold` (blue) — *this is not an error color; hold means "safely parked, awaiting a human", never "broken"*
- Mismatch / error → `--bad` (terracotta)
- Draft / neutral → `--chip` bg, `--sub`/`--ink` text
- Expired / muted → `--chip` bg, `--faint` text

**Data table** — header row `--sub`, `font-weight:500`, then a 1px `--hairline` under the head; body rows `11.5px` with `1px --hairline` separators, hover `--row-hover`. Status-bearing rows get a tinted row bg (`--hold-row` / `--bad-row`) and a 3px left mark in the status color. Numeric columns right-aligned, mono, tabular-nums. Keep rows opaque (no glass).

**Card / panel** — `--surface` bg, `1px --border`, header = Newsreader 13–15/700 with an optional mono count chip. **Radius: standardize on 8px** (the Dashboard's older cards use 4px — migrate them to 8px). `--hero` is the slightly-lighter elevated surface for headers/selected states.

**KPI / stat** — label (`--sub`, 11px) above a Newsreader 18–24/700 figure; optional delta and a thin `--track`/`--progress` meter.

**Bar chart (CSS)** — label (fixed width, ellipsis) · flex `--track` bar with a `--chart` (or `--aging`) fill · right-aligned mono value. No chart library needed for these.

**Tier meter** — small card: label + Newsreader `×0.85` figure, with a `--track`/`--progress` bar whose width = multiplier %.

**Drawer (right slide-over)** — `432px`, solid `--surface`, `1px --border-strong` left border, `z-index:41` over a `rgba(0,0,0,.42)` backdrop (`z-40`). Slides `translateX(100%→0)` `.3s`; content `fadeIn .2s`. Sticky action bar pinned to the bottom. Used for the calculation-chain detail.

**Timeline** (audit trail / version history) — left gutter of 8px dots joined by a 1px `--hairline` rail; each entry = a bold line + a `--sub` "who · when" line. Newest entry's dot takes the status color.

**Buttons** — primary = `--accent` bg / `--on-accent` text / 700; secondary = transparent with `1px --border`, `--ink` text, hover `--row-hover`. Radius 6. Icon+label with a small gap.

**Chips / meta** — `--chip` bg, small radius (4–6), `--sub` text; `--chip-strong` for emphasis. Formula tokens (Net premium × Base rate × …) are chips separated by plain `×`/`=` glyphs.

---

## 6. Motion
- Global bg/border/color transitions: `.18–.22s ease`.
- Segmented thumb: `.32s cubic-bezier(.34,1.2,.5,1)` (slight overshoot).
- Drawer: `transform .3s`, backdrop `opacity .3s`, content `fadeIn .2s`.
- Rail active pill (in the real SPA shell): animate `transform`/position `.25–.3s`.
- **Always** gate animation behind `@media (prefers-reduced-motion: reduce)` → `transition:none; animation:none`.

---

## 7. Layout & spacing
- Rail 88px fixed. Content pane padding `22px 30px 30px`.
- Card padding ~`16px 18px`. Grid/flex gaps `12–16px`.
- Common content grids: master-detail `300px 1fr`; dashboard chart rows `7fr 5fr` / `repeat(3,1fr)`.
- Radii: cards 8px · buttons/controls 6–7px · chips/badges 4px · segmented thumb 5px.
- Hairlines everywhere for structure; avoid heavy borders and drop shadows (depth comes from solid tone steps (`--surface`/`--surface-2`/`--hero`) + hairlines, not shadows).

---

## 8. Voice & copy
Understated and precise. The product states its **principles** in one-line Newsreader-italic asides rather than tooltips or help text. Examples already in use:
- *"A policy that matches no row here is never rated — it drops to Hold for Operations."*
- *"Anything past 90 days is escalated — never quietly written off."*
- *"matched top-down · first hit wins"*

The throughline everywhere: **nothing is silently assumed.** Unresolved data is surfaced and *held*, never guessed or defaulted. Reflect this in empty/error/edge states of any new screen — a missing rate is a *Hold*, not a zero.

**Don'ts:** no emoji; no exclamation-y microcopy; no gradients, no glass — solid blocks only; no purely decorative color (color = status); no invented stats or filler tiles.

---

## 9. Fonts — load
```html
<link href="https://fonts.googleapis.com/css2?family=Hanken+Grotesk:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500&family=Newsreader:ital,opsz,wght@0,6..72,400;0,6..72,500;0,6..72,600;0,6..72,700;1,6..72,400;1,6..72,500;1,6..72,600&display=swap" rel="stylesheet">
```
Icons are inline SVG (stroked, 1.5 width, `currentColor`) — no icon font. Keep new icons in the same stroked 17px-on-a-17-grid style as the rail.
