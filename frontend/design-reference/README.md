# Handoff: Concord — Commission & Payout Workspace

**Concord** is the back-office workspace for an insurance referral business (BeyondSure / insurance4life). It ingests closed policies, applies a **rate grid × partner tier** commission engine, reconciles against insurer MIS, and releases partner payouts — with a hard rule that **nothing is ever silently assumed**: anything unresolved routes to *Hold* rather than being guessed.

This bundle is the **frontend design**. Plug your backend into the data contracts below — and use **`UI_INVENTORY.md`**, which maps every button, menu item, filter, and field to its backend binding, so nothing wires up orphaned.

---

## ⚠️ About these files — read first

The files in `prototypes/` are **design references built in HTML**, not production code to ship. They are high-fidelity prototypes that show the intended look, layout, copy, and interactions exactly.

**Your job:** recreate these designs in your real codebase using its own stack and conventions (React, Vue, Svelte, Next, etc.). If no frontend exists yet, pick the framework you'll actually build the product in and implement the designs there. Treat the HTML as the source of truth for *appearance and behavior*, and this README + `DESIGN_GUIDE.md` as the spec for *tokens, structure, and data*.

- **Fidelity: High (hifi).** Colors, type, spacing, and interactions are final. Recreate pixel-close.
- **Do not** copy the `.dc.html` runtime (`support.js`, `<x-dc>`, `renderVals()`) into your app — it's a prototyping harness. Reimplement the logic natively.
- The sample data inside each file is **seed/mock data**. Replace it with API calls; keep the *shapes* (see [Data & API contract](#data--api-contract)).

### How to open the prototypes
Open any `prototypes/*.dc.html` in a modern browser (Chrome/Edge/Safari). `support.js` must sit alongside them (it does). They are self-contained and need no build step or server. Light/dark theme persists in `localStorage` under the key `concord-theme`.

---

## What's in the bundle

```
design_handoff_beyondsure/
├── README.md            ← this file (overview, screen specs, data/API contract)
├── UI_INVENTORY.md      ← every button / menu item / field → its backend binding + wiring checklist
├── DESIGN_GUIDE.md      ← the reusable design system (tokens, type, components, motion, voice)
└── prototypes/
    ├── BeyondSure Commission.dc.html   ← Dashboard
    ├── Master Payout.dc.html           ← Payout worksheet + calc-chain drawer
    ├── Rate Grids.dc.html              ← Rate grid manager (commission source of truth)
    ├── assets/concord-mark.png         ← Concord logo — open-book mark, transparent PNG
    └── support.js                      ← prototype runtime (do not port)
```

---

## Visual system — the "Meadow" skin

The shipped look is a single locked skin, **Meadow** (full tokens in `DESIGN_GUIDE.md`):

- **Solid, flat surfaces — no glass.** Every panel, rail, top bar, and drawer is an opaque fill; depth comes from tone steps (`--bg` → `--surface` → `--hero`) plus hairline borders. No gradients, no `backdrop-filter`.
- **Palette (two modes, one skin).** Dark = slate ground `#21262A` + Screamin'-Green accent `#4FE06A`. Light = sage ground `#D2E0B4` + Lucky-Point indigo accent `#24307E`. Color is reserved for status (blue *hold* · terracotta *mismatch* · green *ok*); structural tokens all derive from one `--line` seed via `color-mix()`, so a reskin touches ~18 values.
- **Type.** Editorial serif **Newsreader** for display/headings + italic asides; **Hanken Grotesk** for UI; **IBM Plex Mono** for every number, id, and code-like value.
- **Brand.** The **Concord** open-book mark sits at the top of the rail (`assets/concord-mark.png`, transparent). Keep it background-removed on the rail's own fill — do not box it in a chip.
- **Motion.** Masthead accent underline draws in; table rows stagger-rise; theme swaps cross-fade — all disabled under `prefers-reduced-motion`.

---

## The three screens

All three share one **app shell**: an 88px icon rail on the left (Concord mark at top; Workspace / Out / Config groups) and a sticky **solid** top bar. Only the content pane differs. See `DESIGN_GUIDE.md` → *App shell* for exact structure, and `UI_INVENTORY.md` §2 for every rail/top-bar control and its wiring.

### 1. Dashboard — `BeyondSure Commission.dc.html`
**Purpose:** month-at-a-glance health of the commission cycle.
**Layout:** top bar → KPI stat row → charts row 1 (product mix / insurer split) → charts row 2 (7fr/5fr grid: *Payout by partner* top-5 bars + *Hold & pending aging* buckets) → *Needs attention* list.
**Key components:** stat cards; horizontal bar charts (CSS bars, mono value labels, right-aligned); aging buckets `0–30 / 31–60 / 61–90 / 90+` (90+ uses the `--bad` track); a *Needs attention* feed where each row is a status badge + policy id + partner + reason + action. Editorial serif aside: *"Anything past 90 days is escalated — never quietly written off."*

### 2. Master Payout — `Master Payout.dc.html`
**Purpose:** the per-policy commission worksheet Finance works through before releasing a batch.
**Layout:** top bar → animated segmented filter (`All / Reconciled / On Hold / Mismatch` with live counts) + right-side actions → optional bulk-action bar (appears when rows are checked) → the payout table → footer ("Showing N of 128 policies").
**Table columns:** checkbox · Policy · Partner · Product · Insurer · Net premium · Rate · Gross ref. · GST · TDS · Net payable · Status. Rows are colored by status (hold/mismatch get a tinted row + left mark). Click any row → **calculation-chain drawer** (see below).
**Calc-chain drawer (right slide-over, 432px, solid surface over a scrim):** shows the full derivation as a vertical chain (Net premium → × Referral rate · grid version → × Partner tier → = Gross referral → + GST 18% → = Final referral → − TDS → = Net payable), a reconciliation block (master vs insurer MIS + variance), partner tier / TDS basis / calc basis / **Rate grid ↗** meta grid, an **audit trail** timeline, and sticky action buttons (Approve / Send back / Hold). Unresolved policies show the chain halting at "× Referral rate: unresolved".

### 3. Rate Grids — `Rate Grids.dc.html`
**Purpose:** the commission engine's **source of truth** — base rates per product/insurer/band, versioned. The Payout drawer's "Rate grid ↗" points here.
**Layout:** top bar → toolbar (segmented status filter `All / Active / Scheduled / Draft / Expired` + Insurer filter + Import CSV + New grid) → **master-detail** grid (300px list ｜ detail).
- **List (left):** grids grouped by product (or status), each showing id, version, status badge, effective label.
- **Detail (right):** header with status + effective window + status-aware actions (Publish / Clone / Edit rows / Discard…); an "how this grid is applied" formula strip; the **rate rows** table (Sub-product · Insurer · Basis · Band · Base rate, *matched top-down, first hit wins*); **partner tier multipliers** (Type 1 ×0.70 / Type 2 ×0.85 / Type 3 ×1.00 meters); and **version history** timeline. Editorial aside: *"A policy that matches no row here is never rated — it drops to Hold for Operations."*

---

## The commission engine (business logic)

This is the heart of the product. It must live in the backend; the frontend only displays it.

**Per policy, when a rate resolves:**
```
gross referral = net_premium × base_rate × tier_multiplier
GST            = gross × 0.18
final referral = gross + GST
TDS            = gross × tds_rate            (0.01 individual, 0.02 org — configurable)
net payable    = final − TDS
```
- `base_rate` comes from the **matching rate-grid row** (top-down, first hit wins) for the policy's product / insurer / band, for the grid **version effective on the policy date**.
- `tier_multiplier` comes from the partner's tier (Type 1/2/3).
- **If no grid row matches → `base_rate` is null → the policy is NOT rated → status becomes `hold`.** Never fall back to a default rate. This is the core invariant across the whole product.
- Reconciliation compares computed `net payable` (master) against the insurer MIS figure; a non-zero variance → status `mismatch`.

---

## Data & API contract

Keep these shapes so the frontend drops onto your API unchanged. Money is integer rupees; rates/multipliers are decimals (0.12 = 12%).

```ts
// ---- Master Payout: a policy/commission row ----
interface PayoutRow {
  id: string;               // "MOT-88132" — product-prefixed policy id
  partner: string;          // "GreenCabs Mobility"
  product: string;          // "Motor · Bundle"  (Category · Sub-product)
  insurer: string;          // "ICICI Lombard"
  net: number;              // net premium, ₹ integer
  rate: number | null;      // base rate 0.12; NULL = unresolved → forces status "hold"
  tier: number;             // tier multiplier: 0.70 | 0.85 | 1.00
  tierLabel: string;        // "Type 2 · 85%"
  tdsRate: number;          // 0.01 | 0.02
  tdsLabel: string;         // "Org · 2%" | "Individual · 1%"
  status: 'reconciled' | 'hold' | 'mismatch';
  gridV?: string;           // "MOT-2026-07 v3" — which grid version rated it
  variance?: number;        // insurer-MIS variance in ₹ (mismatch rows)
}
// Computed server-side (do not trust client math): gross, gst, final, tds, pay.

// ---- Rate Grids ----
interface RateGrid {
  id: string;               // "MOT-2026-07"
  product: 'Motor'|'Health'|'Life'|'SME'|'Travel';
  version: number;          // 3
  status: 'active'|'scheduled'|'draft'|'expired';
  title: string;            // "Motor rate grid"
  effectiveFrom: string;    // ISO date
  effectiveTo: string|null; // null = open-ended
  rates: RateRow[];
  history: GridVersion[];
}
interface RateRow {
  sub: string;              // "Comprehensive"
  insurer: string;          // "ICICI Lombard" | "Any insurer"
  basis: string;            // "OD amount" | "Net premium" | "Year-1 premium" | ...
  band: string;             // "All" | "SI ≤ ₹5L" | "OD ≥ ₹50k" | ...  (match condition)
  rate: number;             // 0.12
}
interface GridVersion { v: number; tag?: string; note: string; who: string; when: string; }

// ---- Partner tiers (config; drives tier_multiplier) ----
// Type 1 · Individual        → 0.70
// Type 2 · Registered firm   → 0.85
// Type 3 · National broker   → 1.00

// ---- Global config ----
// GST rate: 0.18   TDS rates: individual 0.01, org 0.02
```

### Endpoints the screens imply (name to your convention)
- `GET /payouts?cycle=2026-07&status=all|reconciled|hold|mismatch` → `PayoutRow[]` + counts
- `GET /payouts/:id` → row + computed chain + reconciliation + audit trail
- `POST /payouts/:id/{approve|send-back|hold}` and bulk `POST /payouts/actions`
- `GET /rate-grids?status=&insurer=&product=` → `RateGrid[]`
- `GET /rate-grids/:id` → grid + rates + history
- `POST /rate-grids` (new), `POST /rate-grids/:id/versions` (publish), `POST /rate-grids/import` (CSV)
- `GET /dashboard?cycle=` → KPIs, product mix, payout-by-partner, aging buckets, needs-attention

---

## Interactions & motion
- **Theme** persists in `localStorage['concord-theme']` = `'dark' | 'light'`. Default dark. Set `data-theme` on `<html>`.
- **Segmented filter pill** slides under the active option — `transform` transition `.32s cubic-bezier(.34,1.2,.5,1)`.
- **Drawer** slides in from the right — `transform: translateX(100%→0)` over `.3s`; backdrop fades `.3s`; content `fadeIn .2s`.
- **Hover** on rows/nav uses `--row-hover` / `--nav-active`; global color/bg transitions are `.18–.22s`.
- **Reduced motion:** all transitions/animations are disabled under `prefers-reduced-motion` — preserve this.

Full token + component detail (do this before coding UI): see **`DESIGN_GUIDE.md`**.

---

## Two things you asked about

**1. "Tweaks" panel — is that in the app?**
No. The Tweaks panel (showFormula / showVersionHistory / groupBy) is a feature of the *design tool*, not the shipped product. It reads build-time props declared on the prototype and lets a designer preview variants. It does **not** ship. Decide per control whether it becomes (a) a real in-app control, (b) a fixed default, or (c) a user/org setting:
- `groupBy: product | status` (Rate Grids list) → good candidate for a **real in-app toggle**.
- `showFormula` (Rate Grids) → keep **on** as a default; not worth a control.
- `showVersionHistory` (Rate Grids) → default **on**; could be a collapse section.

The prototypes in this bundle have had these build-time props **removed and hardcoded to the shipped defaults** (formula + version history shown, list grouped by product) — the pack contains no design-tool controls, only production UI.

**2. Single-page shell / rail active-state that slides.**
The prototypes are three separate files, so the rail can't animate its active indicator when you move between screens (a full page load resets it). In the real app, build a **persistent `AppShell`** (rail + top bar rendered once) with a client router (React Router / Next app-router / equivalent) that swaps **only the content pane**. Then the rail's active pill is a shared element and can transition between items. This is the recommended architecture and resolves the one interaction the prototypes can't show. See `DESIGN_GUIDE.md` → *App shell*.

---

## Recommended build order
1. Stand up the `AppShell` (rail + sticky top bar + theme toggle + router).
2. Rate Grids (source of truth) → 3. the commission engine (server) → 4. Master Payout (consumes the engine) → 5. Dashboard (aggregates). Closure / Reconcile / Approvals / Reports rails are stubbed in the nav and not yet designed.
