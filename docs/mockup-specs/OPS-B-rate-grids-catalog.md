# OPS-B - Rate Grids: the screen shows the grid the engine actually prices from

> SPEC status: SIGNED OFF 2026-09-03 (Tanish: "designs are in.. do your
> thing") and BUILT the same day (s107 follow-on 21) - the received mockup is
> `OPS-B-rate-grids-catalog.mockup.html` beside this file; the screen is
> `frontend/src/screens/rate-grids/RateGrids.tsx`; the divergences from the
> mockup are conformance-tracked in `frontend/README.md`. Sprint:
> OPERABILITY-1 slice B. Backend: `GET /api/grids/catalog/?cycle=` and
> `GET /api/grids/catalog/versions/<id>/` (s107 follow-on 20; `products`
> added to the catalog at build time so a product with nothing loaded still
> shows as a HOLD).

You are a design tool rendering a mockup. You cannot see the codebase;
everything you need is in this spec. Invent no domain data, controls or
behavior beyond what is described.

## 1. Context / Goal

Concord prices commission from a versioned, multi-dimensional referral
grid: per product (Health, Life, Motor, SME, Travel) and per partner
slab (Type 1 "Regular 70%", Type 2 "SaaS 85%") there is a grid VERSION
with an effective month and a status (Draft / Active / Archived); a
version holds CELLS (a key of dimension tokens -> a rate), and the
month also carries BAND SCHEMES (numeric thresholds -> band labels),
MEMBERSHIP TABLES (name -> row token) and the motor OD/TP basis matrix.

Today's Rate Grids screen shows an OLDER, flat table the engine no
longer reads, and its "Import" / "New grid" buttons are disabled stubs.
Goal: a READ-ONLY screen that shows the truth - which version resolves
for the selected cycle, every version's status, the cells with their
rates, and the month's schemes/tables/matrix - so Finance and Ops can
see exactly what a policy will price against without a developer.
No write controls in this slice (loading a month stays a separate,
staged act - a later spec).

## 2. Users + roles

Every signed-in role views this screen read-only (Viewer included).
There are no write controls. A role note is unnecessary.

## 3. Placement

Existing route `/rate-grids`, rail label "Grids" under the CONFIG
group. The screen is REPLACED wholesale (its content, not its position).

## 4. Layout regions & hierarchy

1. Header: title "Rate Grids", subtitle "What the engine prices against
   for {cycle}" with the app's cycle picker in the top bar deciding the
   cycle (as it does today).
2. Left column (list, ~40%): versions grouped by PRODUCT (order Health,
   Life, Motor, SME, Travel), within a product one row per slab x
   version, newest month first. Row: slab label, effective month,
   status chip, cell count, and an "In force" marker on the ONE version
   per product+slab in force at the first of the selected cycle (each
   policy actually resolves at its OWN issue date, so a policy issued
   the month before may price on the previous version - the marker's
   tooltip/help text says exactly this). A retired slab shows a loud
   "Retired slab - never resolves" line beside its marker. A
   segmented filter above the list: All / Resolving / Draft / Archived.
3. Right column (detail, ~60%): the selected version - header (product,
   slab, month, status, provenance `source_ref`, note, cell counts);
   then a dense cells table: one row per cell - its key rendered as
   dimension chips (e.g. business_type=FRESH, sa_band=SA_10L_PLUS),
   rate (percent, right-aligned, tabular), basis (Net / OD), specificity
   (small number); archived cells after live ones, muted.
4. Below the detail, three collapsible panels for the selected
   product's month:
   - Band schemes: per scheme (dimension name, source field), the
     intervals as a compact ruler/list "PPT_0 [0,0] | PPT_5 [1,5] |
     PPT_6 [6,6] ...", with the resolving scheme marked.
   - Membership tables: name, source field, entry count, resolving
     marker (entries themselves are NOT listed - a table can hold
     thousands).
   - Motor basis matrix (Motor only): the existing read-only matrix
     (vehicle type x policy type -> Net/OD, each cell with a
     "loaded" tick).
5. Footer note: "Loading and activating a month are audited acts run
   outside this screen. Nothing here can change a rate."

## 5. Element-by-element inventory

- [filter] segmented control: All / Resolving / Draft / Archived.
- [version-row-{id}] selectable row; keyboard focusable; selected state.
  Content: [slab], [month], [status-chip] (Draft / Active / Archived
  as the app's status chips), [resolving-marker] text "Resolving" with
  an icon (only on the resolving version), [cell-count] "28 cells".
- [detail-head] fields listed in section 4.3.
- [cells-table] columns: Key (chips), Rate, Basis, Specificity; a
  search box [cell-search] filters rows by token text.
- [panel-bands], [panel-tables], [panel-matrix] collapsible, default
  open for the selected product.
- No buttons that write. The old "Import CSV" / "New grid" buttons are
  REMOVED, not disabled.

## 6. Every screen state

1. LOADING - list + detail skeletons.
2. POPULATED - the synthetic catalog below; Health Type 1 Jul 2026
   selected and resolving.
3. FILTERED-EMPTY - filter "Draft" with no drafts: "No draft versions
   for this cycle."
4. EMPTY - no versions at all: "No grid has been loaded yet. Loading a
   month is an audited act run outside this screen."
5. ERROR - the load failed: the app's error state with a retry.
6. CYCLE WITHOUT A RESOLVING VERSION - the selected cycle predates
   every active version for a product: that product group shows a loud
   line "No version resolves for {cycle} - policies of this product
   HOLD" (hold treatment) - per product AND slab, since versions are
   per slab.
7. ARCHIVED VERSION SELECTED - detail header carries an "Archived -
   history only" banner; cells still listed.
8. DRAFT SELECTED - banner "Draft - never resolved against until
   activated".
9. MOTOR SELECTED - the matrix panel present; for other products the
   matrix panel is absent.

## 7. Data shapes + realistic synthetic sample content

Versions (synthetic):
| product | slab | month | status | cells | resolving (Jul 2026) |
|---|---|---|---|---|---|
| Health | Type 1 - Regular 70% | Jul 2026 | Active | 90 | yes |
| Health | Type 1 - Regular 70% | May 2026 | Active | 90 | no |
| Health | Type 2 - SaaS 85% | Jul 2026 | Active | 90 | yes |
| Life | Type 1 | Jul 2026 | Active | 64 | yes |
| Motor | Type 2 - SaaS 85% | Jul 2026 | Active | 32 | yes |
| Motor | Type 2 - SaaS 85% | Aug 2026 | Draft | 32 | no |
| SME | Type 1 | Apr 2026 | Archived | 24 | no |

Cells for Health Type 1 Jul 2026 (first rows):
| key | rate | basis | specificity |
|---|---|---|---|
| business_type=FRESH, sa_band=SA_LT_10L, health_rate_row=ROW_CARE | 12.00% | Net | 7 |
| business_type=FRESH, sa_band=SA_10L_PLUS, health_rate_row=ROW_CARE | 15.00% | Net | 7 |
| business_type=RENEWAL, health_rate_row=ROW_CARE | 2.80% | Net | 5 |

Band schemes (Life, Jul 2026): ppt_band on field ppt: PPT_0 [0,0],
PPT_5 [1,5], PPT_6 [6,6], PPT_7 [7,7], PPT_8 [8,8], PPT_9 [9,9],
PPT_10_14 [10,14], PPT_15_PLUS [15, open).
Membership tables (Health, Jul 2026): health_rate_row (source: insurer)
- 39 entries, resolving.
Motor matrix: 16 cells, e.g. Private car x Bundle -> OD (loaded),
Two-wheeler x TP -> Net (loaded).

## 8. Interactions / behavior

- Selecting a row loads its detail (GET .../versions/{id}/); the URL
  may carry the selected id so a link opens on it.
- Filter narrows the list only.
- Cell search filters the cells table client-side.
- Panels collapse/expand; state remembered per session is optional.
- No action writes anything.

## 9. Validation & error rules

None (read-only). Errors are load errors only (state 5).

## 10. Accessibility notes

WCAG AA both themes; list rows and table rows keyboard navigable with
visible focus; status and "Resolving" carried as text + icon, never
color alone; the hold-treatment line in state 6 uses icon + word;
tabular numerals for rates; reduced motion respected. Both themes as
two stacked galleries (light, then dark).

## 11. Explicit non-goals / do-NOTs

- Do NOT add upload / new / edit / activate controls of any kind.
- Do NOT list membership entries (counts only).
- Do NOT recompute or preview a payout here (the payout screens do).
- Do NOT invent products, slabs or dimension names beyond the ones
  above.

## Build notes (not part of the mockup)

- GET /api/grids/catalog/?cycle=YYYY-MM -> {cycle, versions:[{id,
  product, product_label, slab_code, slab_label, effective_month,
  status, status_label, cell_count, archived_cell_count, source_ref,
  note, resolving, slab_is_active, created_at}], resolving_at, dimensions:[...], band_schemes:[{id,
  product, dimension_name, source_field, effective_month, is_archived,
  resolving, note, intervals:[{label, lower, lower_inclusive, upper,
  upper_inclusive}]}], membership_tables:[{id, product, name,
  source_field, effective_month, is_archived, resolving, entry_count,
  note}], motor_basis:{source_ref, cells:[...]}}.
- GET /api/grids/catalog/versions/{id}/?cycle= -> the version row +
  cells:[{id, key, key_signature, rate, basis, basis_label,
  specificity, is_archived, note}]. 404 when absent.
- The legacy /api/grids/ read, `api.getGrids`, and rate-grids/
  `synthesize.ts` (+ its test), `GridList.tsx`, `GridDetail.tsx`,
  `statusMeta.ts` are retired by this rebuild. `SegmentedFilter.tsx`
  STAYS - eleven other screens import it (move it to components/ if
  the folder is emptied). The legacy upload route stays server-side.
- Payload fields added after the refuter round: `resolving_at` (the
  date the marker is computed for) on the catalog and the version
  detail; `slab_is_active` on every version row.

## Output format requested

A SINGLE self-contained static HTML artifact; inline CSS only, no
external dependencies, no network calls, no real logic. The locked
Concord ("Meadow") design system applied - one icon set, one token
scheme, status-only color. ALL states from section 6 rendered as
stacked, clearly labeled sections; BOTH themes as two stacked galleries
(light, then dark). Synthetic data from section 7 only. Responsive. A
visual + structural reference for sign-off, not shippable code.
