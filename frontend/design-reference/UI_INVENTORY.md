# Concord — UI Element Inventory & Backend Wiring Map

> **Purpose of this document.** Every interactive control and every dynamic data field in the three screens, listed one-by-one with a stable ID, what it does today in the prototype, what it must do once wired, and the exact backend binding it needs. Use the [Wiring checklist](#9-wiring-checklist-tick-every-box) at the end so **no button, menu item, filter, or field ships disconnected**.
>
> Everything displayed in the prototypes is **seed / mock data** and every number is illustrative — the values are *deliberately* placeholder. This document tells you what each one should be sourced from or wired to.

---

## 1. How to read this

Each element has an **ID** (e.g. `PAY-DRAWER-APPROVE`). IDs are a naming suggestion — reuse them for your components, handlers, `data-testid`s, and analytics events so the doc, the code, and the checklist all line up.

**Status legend**

| Tag | Meaning | What you must do |
|---|---|---|
| 🟢 **LIVE** | Works in the prototype from local UI state only | Keep as client state. If it should persist (e.g. theme), add a user-prefs write. |
| 🔵 **READ** | Displays data | Bind to a `GET`. Replace the mock value/shape. |
| 🟠 **WRITE** | Triggers a change | Bind to a `POST/PUT/DELETE`. Needs confirm + optimistic/refetch. |
| 🔗 **NAV** | Moves to another screen | Wire to your router. |
| ⚪ **STUB** | Rendered but inert — **highest orphan risk** | Decide the behavior, then wire. Do not ship inert. |

**Money & numbers.** Money is integer paise-free rupees (`166_08_050`) formatted with Indian grouping client-side; abbreviations (`₹1.66 Cr`, `₹18.4L`) are display-only. Rates/multipliers are decimals (`0.12` = 12%). **All commission math is server-authoritative** — the prototype computes it client-side for illustration only; delete that and trust the API.

---

## 2. App shell — shared by all three screens

The 88px left **rail** and the sticky **top bar** render on every screen. Build them once as a persistent `AppShell`; only the content pane swaps.

### 2.1 Rail — brand + navigation

| ID | Label | Type | Prototype | Wire to |
|---|---|---|---|---|
| `NAV-LOGO` | Concord open-book mark (top) | 🔗 NAV | Static image chip (`assets/concord-mark.png`) | Optional: click → Dashboard / home |
| `NAV-DASHBOARD` | Dashboard | 🔗 NAV | Link → `BeyondSure Commission.dc.html`; active state on Dashboard | Route `/dashboard` |
| `NAV-CLOSURE` | Closure | ⚪ **STUB** | Inert | Route `/closure` — **screen not yet designed** |
| `NAV-PAYOUT` | Payout | 🔗 NAV | Link → `Master Payout.dc.html` | Route `/payout` |
| `NAV-RECONCILE` | Reconcile | ⚪ **STUB** | Inert | Route `/reconcile` — **not yet designed** |
| `NAV-APPROVALS` | Approvals | ⚪ **STUB** | Inert | Route `/approvals` — **not yet designed** |
| `NAV-REPORTS` | Reports | ⚪ **STUB** | Inert | Route `/reports` — **not yet designed** |
| `NAV-INVOICES` | Invoices | ⚪ **STUB** | Inert | Route `/invoices` — **not yet designed** |
| `NAV-ALERTS` | Alerts | ⚪ **STUB** | Inert | Route `/alerts` — **not yet designed** |
| `NAV-GRIDS` | Grids | 🔗 NAV | Link → `Rate Grids.dc.html` | Route `/rate-grids` |
| `NAV-PARTNERS` | Partners | ⚪ **STUB** | Inert | Route `/partners` — **not yet designed** |
| `NAV-CONFIG` | Config | ⚪ **STUB** | Inert | Route `/config` — **not yet designed** |
| `NAV-USERS` | Users | ⚪ **STUB** | Inert | Route `/users` — **not yet designed** |
| `NAV-AUDIT` | Audit | ⚪ **STUB** | Inert | Route `/audit` — **not yet designed** |

> **10 of 13 nav items are stubs.** Only Dashboard, Payout, and Grids have destinations. Decide for each stub: hide it until built, show it disabled with a "coming soon" affordance, or build the screen. The group captions **WORKSPACE / OUT / CONFIG** and the active-pill indicator are presentation only.

### 2.2 Top bar — controls (present on every screen; labels vary)

| ID | Label / location | Type | Prototype | Wire to |
|---|---|---|---|---|
| `TOP-BREADCRUMB` | "Workspace · &lt;Section&gt;" | 🔵 READ | Static text | Reflect current route; segments may be links |
| `TOP-TITLE` | Page title (e.g. "Commission cycle") | 🔵 READ | Static per screen | Static per route |
| `TOP-PERIOD` | Italic "July 2026" beside title | 🔵 READ | Static | Echo the **selected cycle** (`TOP-CYCLE`) |
| `TOP-SEARCH` | Search box (placeholder differs per screen) | ⚪ **STUB** | Non-functional div, no input | `GET /search?q=` typeahead over policies / partners / grids; Enter → results. **No input element exists yet — add one.** |
| `TOP-CYCLE` | "July 2026 ▾" cycle picker | ⚪ **STUB** | Static; no menu | `GET /cycles` → list; selecting a cycle **re-scopes every data call on the screen** (`?cycle=YYYY-MM`). This is the master period filter — highest-impact stub. |
| `TOP-BELL` | Notification bell + unread dot (Dashboard only) | ⚪ **STUB** | Static; red dot hardcoded | `GET /alerts?unread=true` for count; click → alerts panel |
| `TOP-THEME` | Light/dark toggle | 🟢 LIVE | Toggles `data-theme`, persists `localStorage['concord-theme']` | Keep local; optionally mirror to user prefs |
| `TOP-AVATAR` | "PN · Priya Nair · Finance" chip | ⚪ **STUB** | Static | `GET /me` (name, role, initials); click → menu (profile, sign out) |

---

## 3. Screen — Dashboard (`BeyondSure Commission.dc.html`)

**One data call feeds the whole screen:** `GET /dashboard?cycle=YYYY-MM`. Every tile below is a field on that response. **In the prototype these are literal text in the HTML — there is no data array; replace the literals.**

### 3.1 KPI tiles

| ID | Tile | Fields (mock → replace) | Type |
|---|---|---|---|
| `DASH-KPI-NETPAYABLE` | Net payable · this cycle (hero) | headline `₹1.66 Cr`, exact `₹1,66,08,050`, delta `↑8.2% vs June`, derivation chips `Gross ₹1.43Cr +GST ₹25.7L −TDS ₹2.1L = Net ₹1.66Cr` | 🔵 READ |
| `DASH-KPI-GROSS` | Gross referral | `₹1.43 Cr`, `↑6.4%` | 🔵 READ |
| `DASH-KPI-GST` | GST collected · 18% | `₹25.67 L`, `↑6.4%` | 🔵 READ |
| `DASH-KPI-TDS` | TDS deducted | `₹2.19 L`, `1% / 2% split` | 🔵 READ |
| `DASH-KPI-HOLD` | On hold | `₹8.42 L`, `42 policies · ↓12%` | 🔵 READ (+ 🔗 optional: click → Payout filtered `status=hold`) |
| `DASH-KPI-PARTNERSPAID` | Partners paid | `128/156` + progress meter (82%) | 🔵 READ |
| `DASH-KPI-RECOVERY` | Recovery · cancellations | `₹3.84 L`, `14 recovered` | 🔵 READ |

### 3.2 Charts

| ID | Chart | Data | Type |
|---|---|---|---|
| `DASH-CHART-TREND` | Net payable — last 6 cycles (line) | series of 6 `{cycle, value}` (Feb–Jul) | 🔵 READ |
| `DASH-CHART-INSURER-MIX` | Commission by insurer (donut) | slices `HDFC 28 / ICICI 22 / Bajaj 18 / Star 16 / Others 16`, center total `₹1.9Cr` | 🔵 READ |
| `DASH-CHART-PARTNERS` | Payout by partner — top 5 (bars) | 5× `{partner, amount, pctOfMax}` | 🔵 READ |
| `DASH-CHART-AGING` | Hold & pending aging (buckets) | `0–30 / 31–60 / 61–90 / 90+` each `{count, amount, pctOfMax}`; 90+ styled as `--bad` | 🔵 READ |

### 3.3 Needs attention

| ID | Element | Data / action | Type |
|---|---|---|---|
| `DASH-NEEDS-COUNT` | Badge "4" | count of open exceptions | 🔵 READ |
| `DASH-NEEDS-VIEWALL` | "View all →" | → Approvals / Payout exception queue | ⚪ **STUB** → 🔗 NAV |
| `DASH-NEEDS-ROW` | Each exception row (×4 mock) | `{status, id, partner, reason, trailingAction}`; row → open that policy (Payout drawer) | 🔵 READ + 🔗 NAV |
| `DASH-NEEDS-REVIEW` | "Review" button on the batch/approval row | → Approvals batch `JUL-07` | ⚪ **STUB** → 🟠 WRITE/NAV |

Rows in the mock: `On Hold MOT-88213 · Sundar Associates · Motor OD/TP basis unresolved`; `On Hold HLT-51902 · Meridian Risk Advisors · No rate-grid row resolves`; `Mismatch LIF-22087 · Patel & Co · Insurer MIS variance ₹1,240`; `Approval JUL-07 · Master Payout batch · 24 records awaiting Finance Release [Review]`.

---

## 4. Screen — Master Payout (`Master Payout.dc.html`)

**Row list:** `GET /payouts?cycle=&status=&product=&partner=&insurer=&q=` → `PayoutRow[]` + status counts.
**Drawer detail:** `GET /payouts/:id` → row + server-computed chain + reconciliation + audit trail.

### 4.1 Toolbar

| ID | Control | Type | Prototype | Wire to |
|---|---|---|---|---|
| `PAY-FILTER-SEGMENT` | Segmented `All / Reconciled / On Hold / Mismatch` w/ live counts | 🟢 LIVE + 🔵 READ | Filters the loaded set; animated pill | Drive `?status=`; counts from the list response (mock: All 9 · Reconciled 5 · On Hold 2 · Mismatch 2) |
| `PAY-FILTER-PRODUCT` | "Product ▾" | ⚪ **STUB** | Inert | `?product=` (Motor/Health/Life/SME/Travel) |
| `PAY-FILTER-PARTNER` | "Partner ▾" | ⚪ **STUB** | Inert | `?partner=` (from `GET /partners`) |
| `PAY-FILTER-INSURER` | "Insurer ▾" | ⚪ **STUB** | Inert | `?insurer=` (from `GET /insurers`) |
| `PAY-BTN-EXPORT` | "Export" | ⚪ **STUB** | Inert | `GET /payouts/export?…` → CSV/XLSX of current view |

### 4.2 Bulk-action bar (appears only when ≥1 row is checked)

| ID | Button | Type | Wire to |
|---|---|---|---|
| `PAY-BULK-COUNT` | "N selected" | 🟢 LIVE | Count of `PAY-ROW-CHECKBOX` selections |
| `PAY-BULK-APPROVE` | Approve | ⚪ **STUB** → 🟠 WRITE | `POST /payouts/actions {action:'approve', ids:[]}` |
| `PAY-BULK-SENDBACK` | Send back | ⚪ **STUB** → 🟠 WRITE | `POST /payouts/actions {action:'send-back', ids:[]}` |
| `PAY-BULK-HOLD` | Put on hold | ⚪ **STUB** → 🟠 WRITE | `POST /payouts/actions {action:'hold', ids:[]}` |
| `PAY-BULK-ASSIGN` | Assign | ⚪ **STUB** → 🟠 WRITE | `POST /payouts/actions {action:'assign', ids:[], assignee}` (needs assignee picker) |

### 4.3 Table

| ID | Element | Type | Notes |
|---|---|---|---|
| `PAY-ROW-CHECKBOX` | Per-row select | 🟢 LIVE | Toggles `picked`; feeds the bulk bar. `stopPropagation` so it doesn't open the drawer. |
| `PAY-ROW` | Row body (click) | 🟢 LIVE + 🔵 READ | Opens `PAY-DRAWER`; also `GET /payouts/:id` for full detail |
| `PAY-COL-*` | Columns: Policy · Partner · Product · Insurer · Net premium · Rate · Gross ref. · GST · TDS · Net payable · Status(+step) | 🔵 READ | Reconciled rows show computed figures; **hold/mismatch show `—` for gross/gst/tds/pay** (never guess). Status badge + a "step" sublabel (e.g. *Finance release*, *Operations*, *Review*). |
| `PAY-SELECTALL` | Select-all in header | ⚪ **MISSING** | Header cell is empty — no select-all exists. Add one if bulk-over-page is expected. |
| `PAY-FOOTER-COUNT` | "Showing N of 128 policies" | 🔵 READ | Total from response |
| `PAY-FOOTER-TOTALS` | "Reconciled 79 · Hold 42 · Mismatch 7" | 🔵 READ | Full-set counts (not just loaded page) |

### 4.4 Calculation-chain drawer (per selected policy)

| ID | Element | Type | Wire to |
|---|---|---|---|
| `PAY-DRAWER-CLOSE` | ✕ / backdrop click | 🟢 LIVE | Close |
| `PAY-DRAWER-HEADER` | id · status badge · partner · product · insurer | 🔵 READ | `GET /payouts/:id` |
| `PAY-DRAWER-REASON` | Reason block (hold/mismatch only) | 🔵 READ | `reasonTitle` + `reason` |
| `PAY-DRAWER-CHAIN` | Derivation: Net premium → ×Rate·gridV → ×Tier → =Gross → +GST 18% → =Final → −TDS → =Net payable (halts at "×Referral rate: unresolved" when unrated) | 🔵 READ | **Server-computed** chain steps |
| `PAY-DRAWER-RECON` | Master payout / Insurer MIS / Variance / Result | 🔵 READ | Reconciliation object |
| `PAY-DRAWER-RECORD` | Partner tier · TDS basis · Calc basis · Rate grid | 🔵 READ | Record meta |
| `PAY-DRAWER-GRIDLINK` | "MOT-2026-07 v3 ↗" | ⚪ **STUB** → 🔗 NAV | Deep-link to Rate Grids at that grid + version |
| `PAY-DRAWER-AUDIT` | Audit-trail timeline | 🔵 READ | `GET /payouts/:id` audit array |
| `PAY-DRAWER-APPROVE` | Approve (shown when not reconciled) | ⚪ **STUB** → 🟠 WRITE | `POST /payouts/:id/approve` |
| `PAY-DRAWER-SENDBACK` | Send back | ⚪ **STUB** → 🟠 WRITE | `POST /payouts/:id/send-back {note}` |

> The drawer currently exposes **Approve** and **Send back**. If Finance also needs a per-policy **Hold/Release** here, add `PAY-DRAWER-HOLD` → `POST /payouts/:id/hold`.

---

## 5. Screen — Rate Grids (`Rate Grids.dc.html`)

**List:** `GET /rate-grids?status=&insurer=&product=` → `RateGrid[]`.
**Detail:** `GET /rate-grids/:id` → grid + rates + history.

### 5.1 Toolbar

| ID | Control | Type | Wire to |
|---|---|---|---|
| `GRID-FILTER-SEGMENT` | `All / Active / Scheduled / Draft / Expired` w/ counts | 🟢 LIVE + 🔵 READ | `?status=`; counts from response (mock: All 8 · Active 5 · Scheduled 1 · Draft 1 · Expired 1) |
| `GRID-FILTER-INSURER` | "Insurer ▾" | ⚪ **STUB** | `?insurer=` |
| `GRID-BTN-IMPORTCSV` | "Import CSV" | ⚪ **STUB** → 🟠 WRITE | `POST /rate-grids/import` (multipart file) → preview → commit |
| `GRID-BTN-NEWGRID` | "New grid" | ⚪ **STUB** → 🟠 WRITE | `POST /rate-grids` (draft) → open editor |

### 5.2 Grid list (left)

| ID | Element | Type | Notes |
|---|---|---|---|
| `GRID-LIST-COUNT` | "All grids · N" | 🔵 READ | Count of visible grids |
| `GRID-LIST-GROUP` | Product group headers | 🔵 READ | Grouped by product (shipped default). *(Grouping by product/status was a design-tool preview prop — see README §"Tweaks".)* |
| `GRID-LIST-ITEM` | Grid row (click → select) | 🟢 LIVE + 🔵 READ | Shows id, `v#`, status badge, effective label; selecting loads detail |

### 5.3 Grid detail (right)

| ID | Element | Type | Wire to |
|---|---|---|---|
| `GRID-DETAIL-HEADER` | id · `v#` · status · title · effective/applied labels | 🔵 READ | `GET /rate-grids/:id` |
| `GRID-ACTIONS` | **Status-aware** action buttons (see below) | ⚪ **STUB** → 🟠 WRITE | one endpoint each |
| `GRID-FORMULA` | "How this grid is applied" formula strip | 🔵 READ (mostly static) | GST% / TDS pulled from config |
| `GRID-RATEROWS` | Rate-rows table: Sub-product · Insurer · Basis · Band · Base rate | 🔵 READ | `grid.rates[]`; "matched top-down · first hit wins" is a fixed principle |
| `GRID-RATEROWS-COUNT` | "N rows" chip | 🔵 READ | `grid.rates.length` |
| `GRID-TIERS` | Partner tier multipliers: Type 1 ×0.70 · Type 2 ×0.85 · Type 3 ×1.00 | 🔵 READ | **Config** (`GET /config/tiers`) — not per-grid |
| `GRID-HISTORY` | Version-history timeline | 🔵 READ | `grid.history[]` |

**`GRID-ACTIONS` by status** (each ⚪ STUB → 🟠 WRITE):

| Grid status | Buttons | Endpoints |
|---|---|---|
| active | **Publish new version** · Clone · Edit rows | `POST /rate-grids/:id/versions` · `POST /rate-grids/:id/clone` · edit (opens editor) |
| scheduled | Edit · Cancel schedule | edit · `POST /rate-grids/:id/cancel-schedule` |
| draft | **Publish** · Edit rows · Discard | `POST /rate-grids/:id/publish` · edit · `DELETE /rate-grids/:id` |
| expired | Clone to new | `POST /rate-grids/:id/clone` |

---

## 6. Global config & the commission engine (server-owned)

These aren't buttons but the frontend reads them and the engine enforces them. Expose via `GET /config`.

- **GST rate** `0.18` · **TDS rates** individual `0.01`, org `0.02` · **Partner tiers** Type 1 `0.70` / Type 2 `0.85` / Type 3 `1.00`.
- **Engine (must be server-side; frontend only displays):**
  `gross = net_premium × base_rate × tier` → `GST = gross×0.18` → `final = gross+GST` → `TDS = gross×tds_rate` → `net_payable = final − TDS`.
- **Core invariant:** if no rate-grid row matches → `base_rate = null` → policy is **not** rated → status `hold`. **Never** default a rate. A non-zero master-vs-MIS variance → status `mismatch`.

---

## 7. Consolidated endpoint list (name to your convention)

| Method & path | Feeds | Returns |
|---|---|---|
| `GET /me` | `TOP-AVATAR` | current user |
| `GET /cycles` | `TOP-CYCLE` | selectable periods |
| `GET /search?q=` | `TOP-SEARCH` | mixed results |
| `GET /alerts?unread=` | `TOP-BELL` | count + items |
| `GET /dashboard?cycle=` | all of Screen 3 | KPIs, charts, needs-attention |
| `GET /payouts?cycle=&status=&product=&partner=&insurer=&q=` | Payout table + counts | `PayoutRow[]` + counts |
| `GET /payouts/:id` | Payout drawer | row + chain + reconciliation + audit |
| `POST /payouts/:id/approve` · `/send-back` · `/hold` | drawer actions | updated row |
| `POST /payouts/actions` | bulk bar | `{action, ids[], …}` → results |
| `GET /payouts/export?…` | `PAY-BTN-EXPORT` | file |
| `GET /rate-grids?status=&insurer=&product=` | Grids list | `RateGrid[]` |
| `GET /rate-grids/:id` | Grid detail | grid + rates + history |
| `POST /rate-grids` · `/:id/publish` · `/:id/versions` · `/:id/clone` · `/:id/cancel-schedule` · `DELETE /:id` | `GRID-ACTIONS` | grid |
| `POST /rate-grids/import` | `GRID-BTN-IMPORTCSV` | preview/commit |
| `GET /partners` · `GET /insurers` · `GET /config` | filter dropdowns + engine constants | lists / config |

Full TypeScript shapes for `PayoutRow`, `RateGrid`, `RateRow`, `GridVersion` are in **`README.md → Data & API contract`**.

---

## 8. Where the mock data lives (if you wire the HTML directly)

Each prototype keeps its seed data in the `<script type="text/x-dc" data-dc-script>` block at the bottom of the file. To wire the HTML as-is, swap these:

- **Dashboard** — *no data function*; every KPI/chart value is **literal text in the markup**. Replace literals with fields from `GET /dashboard`.
- **Master Payout** — `data()` returns the `PayoutRow[]` seed → replace with `GET /payouts`. `compute()` does the commission math → **delete and read server figures** via `GET /payouts/:id`. `meta()` is presentation (keep).
- **Rate Grids** — `grids()` returns the `RateGrid[]` seed → replace with `GET /rate-grids` + `/:id`.

> Recommended instead: rebuild in your real stack behind one API client (e.g. `concord-api.ts`) with one function per endpoint in §7, so every ID in this doc maps 1:1 to a function. Keep the response *shapes* identical and the UI drops on unchanged.

---

## 9. Wiring checklist — tick every box

Nothing below should ship inert. `[ ]` = still a stub / still on mock data.

**App shell**
- [ ] `NAV-CLOSURE` `NAV-RECONCILE` `NAV-APPROVALS` `NAV-REPORTS` `NAV-INVOICES` `NAV-ALERTS` `NAV-PARTNERS` `NAV-CONFIG` `NAV-USERS` `NAV-AUDIT` — route or hide (10 stubs)
- [ ] `TOP-SEARCH` — add input + search endpoint
- [ ] `TOP-CYCLE` — cycle list + re-scope all screen data
- [ ] `TOP-BELL` — alerts count + panel
- [ ] `TOP-AVATAR` — `GET /me` + menu

**Dashboard**
- [ ] `DASH-KPI-*` (7 tiles) + `DASH-CHART-*` (4) — bind to `GET /dashboard`
- [ ] `DASH-NEEDS-*` list, `DASH-NEEDS-VIEWALL`, `DASH-NEEDS-REVIEW` — data + navigation

**Master Payout**
- [ ] `PAY-FILTER-SEGMENT` counts, `PAY-FILTER-PRODUCT/PARTNER/INSURER`, `PAY-BTN-EXPORT`
- [ ] `PAY-BULK-APPROVE/SENDBACK/HOLD/ASSIGN`
- [ ] `PAY-ROW` detail load, `PAY-COL-*` data, `PAY-FOOTER-*` totals, (decide `PAY-SELECTALL`)
- [ ] `PAY-DRAWER-*` data + `PAY-DRAWER-APPROVE/SENDBACK` + `PAY-DRAWER-GRIDLINK`

**Rate Grids**
- [ ] `GRID-FILTER-SEGMENT` counts, `GRID-FILTER-INSURER`, `GRID-BTN-IMPORTCSV`, `GRID-BTN-NEWGRID`
- [ ] `GRID-LIST-ITEM` load, `GRID-DETAIL-*` data, `GRID-HISTORY`, `GRID-TIERS` (config)
- [ ] `GRID-ACTIONS` — all status-aware buttons (publish / clone / edit / discard / cancel-schedule)

**Engine / config**
- [ ] Move commission math server-side; expose `GET /config`; enforce the *no-match → Hold* invariant.

---

*Generated for the Concord frontend package. Pair with `README.md` (contracts) and `DESIGN_GUIDE.md` (tokens & components).*
