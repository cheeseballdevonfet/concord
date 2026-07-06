# BeyondSure — Design Guide

The reusable design system behind the Commission Calculator. Any new screen (Closure, Reconcile, Approvals, Reports, Partners, Users, Audit…) should be built from these tokens and patterns so the whole product stays one coherent surface. Drop this file into your repo as the design north star.

**Character in one line:** a dense, calm, editorial back-office tool — mono for anything numeric, one near-neutral accent, color reserved strictly for status, generous hairlines, no gradients (except a whisper of background bloom), no emoji, no rounded-pill fluff.

---

## 1. Design tokens

Defined as CSS custom properties on `:root` (dark, default) and `:root[data-theme="light"]`. Port them to your theme system verbatim.

### Dark (default)
```
--bg:#0d0e10  --rail:#0a0b0c  --surface:#15161a  --surface-2:#101114  --hero:#1c1e22  --avatar:#2a2c30
--ink:#e9eaec  --ink-2:#f0f1f3  --sub:#9a9ca1  --faint:#6b6d72  --faint-2:#5a5c61
--accent:#e8e9eb  --on-accent:#15161a            /* accent is near-WHITE in dark */
--border:rgba(255,255,255,.08)  --border-strong:rgba(255,255,255,.10)  --hairline:rgba(255,255,255,.07)
--chip:rgba(255,255,255,.07)  --chip-strong:rgba(255,255,255,.13)  --track:rgba(255,255,255,.07)
--nav-active:rgba(255,255,255,.10)  --row-hover:rgba(255,255,255,.035)
--chart:#c9ccd1  --progress:#d8dade  --aging:#9a9ea6
/* status */
--hold:#8aa6cc  --hold-bg:rgba(138,166,204,.16)  --hold-row:rgba(138,166,204,.06)   /* blue = informational */
--bad:#d0857a   --bad-bg:rgba(208,133,122,.16)   --bad-row:rgba(208,133,122,.07)    /* terracotta = error */
--ok:#74ab8a    --ok-bg:rgba(116,171,138,.15)                                       /* green = good/reconciled */
--approve-bd:#4d5158
/* mono ramp for stacked bars (dashboard) */
--m1:#e0e2e6 --m2:#b4b8bf --m3:#84898f --m4:#585d64 --m5:#33383f
```

### Light
```
--bg:#e9ebee  --rail:#f4f5f7  --surface:#ffffff  --surface-2:#f6f7f9  --hero:#ffffff  --avatar:#e6e8ec
--ink:#14161a  --ink-2:#14161a  --sub:#62666e  --faint:#979ba3  --faint-2:#a8acb4
--accent:#1b1d21  --on-accent:#ffffff            /* accent is near-BLACK in light */
--border:rgba(18,20,24,.10)  --border-strong:rgba(18,20,24,.14)  --hairline:rgba(18,20,24,.09)
--chip:rgba(18,20,24,.06)  --chip-strong:rgba(18,20,24,.11)  --track:rgba(18,20,24,.07)
--nav-active:rgba(18,20,24,.06)  --row-hover:rgba(18,20,24,.035)
--chart:#3a3d43  --progress:#2a2d33  --aging:#9498a0
--hold:#3f5c86 --hold-bg:rgba(63,92,134,.12) --hold-row:rgba(63,92,134,.06)
--bad:#b0503f  --bad-bg:rgba(176,80,63,.12)  --bad-row:rgba(176,80,63,.06)
--ok:#3f7a5f   --ok-bg:rgba(63,122,95,.12)
--approve-bd:#c3c6cc
--m1:#3a3d43 --m2:#6b6f76 --m3:#9a9ea6 --m4:#c3c6cc --m5:#e2e4e7
```

**The accent inverts by theme** (near-white on dark, near-black on light) — it is *not* a brand hue. Brand color enters only through the three status families. Everything transitions `background/border/color .18–.22s ease`.

---

## 2. Glassmorphism (chrome & overlays only)

Added on top of the flat system for depth. **Rule: glass is for floating/chrome layers — the rail, the sticky top bar, drawers, modals, menus. Dense data tables and content cards stay opaque** (`--surface`) for legibility.

### Glass tokens
```
DARK:  --glass:rgba(18,19,23,.55)  --glass-rail:rgba(9,10,11,.55)  --glass-brd:rgba(255,255,255,.09)
       --bloom-a:rgba(122,150,196,.10)  --bloom-b:rgba(208,160,122,.06)
LIGHT: --glass:rgba(255,255,255,.6)  --glass-rail:rgba(244,245,247,.62)  --glass-brd:rgba(255,255,255,.75)
       --bloom-a:rgba(63,92,134,.06)   --bloom-b:rgba(176,120,80,.045)
```

### How to apply
1. **Give the page background something to blur.** The app root paints two faint radial blooms behind everything:
   ```css
   background:
     radial-gradient(820px 520px at 6% -10%,  var(--bloom-a), transparent 60%),
     radial-gradient(980px 640px at 106% 112%, var(--bloom-b), transparent 55%),
     var(--bg);
   ```
   Without this, `backdrop-filter` on a flat dark background reads as nothing.
2. **Frosted surface** = translucent bg + blur + hairline border:
   ```css
   background: var(--glass);           /* or --glass-rail on the rail */
   backdrop-filter: blur(20px) saturate(150%);
   -webkit-backdrop-filter: blur(20px) saturate(150%);
   border-color: var(--glass-brd);
   ```
   Blur radius by layer: **rail 22px**, **top bar 20px**, **drawer/modal 26px**, saturate 150–160%.
3. **Sticky top bar** must be `position:sticky; top:0; z-index:30` and full-bleed (negative horizontal margin re-padded) so content scrolls *under* the frosted glass — that's what sells the effect.

Do **not** put `backdrop-filter` transitions on hover (jank), and don't glass the table rows.

---

## 3. Typography

Four families, each with one job. Load from Google Fonts.

| Role | Family | Sizes / weights |
|---|---|---|
| **Display / headings** | **Bricolage Grotesque** | Page title 24/800 (−.02em); hero 21/800; card & section titles 13–14/700 |
| **UI / body** | **Hanken Grotesk** | Body & controls 11.5–12; table cells 11.5; weights 400/500/600/700 |
| **Numbers, IDs, meta-labels** | **IBM Plex Mono** | Money & rates; policy ids 11/500; ALL-CAPS section labels 9–9.5, `letter-spacing:.12em`, color `--faint`; rail labels 8.5/600 |
| **Editorial accents** | **Instrument Serif** *(italic)* | 12–20 italic — period labels ("July 2026"), table asides ("matched top-down · first hit wins"), one-line principles |

**Numeric discipline:** every rupee amount, rate, percentage, count, id, and date is IBM Plex Mono (use `font-variant-numeric: tabular-nums` for aligned columns). Prose and labels are Hanken. This mono/sans split is the product's signature — keep it strict.

Money format: `₹` + Indian grouping; large figures abbreviate to lakhs ("₹18.4L"). Rates render as `%` with up to 1 decimal (`12%`, `17.5%`).

---

## 4. App shell (build once, reuse everywhere)

```
┌────┬──────────────────────────────────────────────┐
│ 88 │  sticky frosted top bar (breadcrumb+title │ …)│
│ px │──────────────────────────────────────────────│
│rail│  content pane (per route)                    │
└────┴──────────────────────────────────────────────┘
```
- **Rail (88px, frosted `--glass-rail`, sticky, full height):** brand mark (34px, `--accent` bg, Bricolage 800 "b") → grouped nav with tiny mono captions **WORKSPACE / OUT / CONFIG** separated by hairlines. Each item = 17px stroked icon (`stroke-width:1.5`, `currentColor`) + 8.5px label, stacked, centered, 74px wide. **Active item:** `--nav-active` bg + a 3px `--accent` bar pinned to its left edge + `--ink-2` text. Hover: `--nav-active` bg.
  Nav order: Dashboard · Closure · Payout · Reconcile · Approvals ‖ Reports · Invoices · Alerts ‖ Grids · Partners · Config · Users · Audit.
- **Top bar (sticky, frosted `--glass`, hairline bottom):** left = breadcrumb (`Workspace · <Section>`, 11px `--sub`) then title row (Bricolage 24/800 + an Instrument-Serif italic period label). Right = search field, cycle selector (`July 2026 ▾`), **theme toggle** (half-filled circle, 33px), avatar chip (initials on `--avatar`) + name/role.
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

**Card / panel** — `--surface` bg, `1px --border`, header = Bricolage 13–14/700 with an optional mono count chip. **Radius: standardize on 8px** (the Dashboard's older cards use 4px — migrate them to 8px). `--hero` is the slightly-lighter elevated surface for headers/selected states.

**KPI / stat** — label (`--sub`, 11px) above a Bricolage 18–24/800 figure; optional delta and a thin `--track`/`--progress` meter.

**Bar chart (CSS)** — label (fixed width, ellipsis) · flex `--track` bar with a `--chart` (or `--aging`) fill · right-aligned mono value. No chart library needed for these.

**Tier meter** — small card: label + Bricolage `×0.85` figure, with a `--track`/`--progress` bar whose width = multiplier %.

**Drawer (right slide-over)** — `432px`, frosted `--glass` + blur 26px, `1px --glass-brd` left border, `z-index:41` over a `rgba(0,0,0,.42)` backdrop (`z-40`). Slides `translateX(100%→0)` `.3s`; content `fadeIn .2s`. Sticky action bar pinned to the bottom. Used for the calculation-chain detail.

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
- Hairlines everywhere for structure; avoid heavy borders and drop shadows (depth comes from glass + `--hero`, not shadows).

---

## 8. Voice & copy
Understated and precise. The product states its **principles** in one-line Instrument-Serif italic asides rather than tooltips or help text. Examples already in use:
- *"A policy that matches no row here is never rated — it drops to Hold for Operations."*
- *"Anything past 90 days is escalated — never quietly written off."*
- *"matched top-down · first hit wins"*

The throughline everywhere: **nothing is silently assumed.** Unresolved data is surfaced and *held*, never guessed or defaulted. Reflect this in empty/error/edge states of any new screen — a missing rate is a *Hold*, not a zero.

**Don'ts:** no emoji; no exclamation-y microcopy; no gradients beyond the faint background bloom; no purely decorative color (color = status); no invented stats or filler tiles.

---

## 9. Fonts — load
```html
<link href="https://fonts.googleapis.com/css2?family=Hanken+Grotesk:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500&family=Bricolage+Grotesque:opsz,wght@12..96,600;12..96,700;12..96,800&family=Instrument+Serif:ital@0;1&display=swap" rel="stylesheet">
```
Icons are inline SVG (stroked, 1.5 width, `currentColor`) — no icon font. Keep new icons in the same stroked 17px-on-a-17-grid style as the rail.
