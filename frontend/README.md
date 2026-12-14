# Concord - Frontend

The end-user web UI for the Concord commission platform. It consumes the
Django + DRF API in `../backend` and renders every figure with its provenance
(NO SILENT WRONG PAYOUT: a held/unresolved record shows a dash + reason, never
a guessed number).

Stack (locked, CLAUDE.md + docs/UX_PRINCIPLES.md): **React + TypeScript**; the
dense worksheet grid is slated for **AG Grid**; SQLite/Postgres-backed API.

## Status (2026-07-08, session 18)

- The **React + TS app IS scaffolded** (Vite + TS strict + ESLint + Vitest).
  Built so far: the pixel-perfect `AppShell` (88px rail + sticky top bar +
  theme toggle + React-Router content pane), the **Login** screen + a minimal
  session-auth substrate, **Rate Grids wired end-to-end to `/api/grids/`**
  (flat cells -> synthesized grid documents), the **Master Payout sheet wired
  end-to-end to `/api/payouts/`** (session 14) - the dense per-policy worksheet
  + a calculation-chain / reconciliation / audit drawer; s64 (RUN-SITE) added
  the **Run calculation** trigger in place (no new screen - the DR-1a LEGO
  precedent): a toolbar action + `ur`-recipe confirm modal shown only on the
  server-sent `can_run_calc` (Finance/Admin), the same action offered from the
  empty state, and an outcome flash whose sentence is built by the pure
  `runLogic.ts` from the server's run summary (amber whenever holds / skips /
  superseded reconciliation need a human; the flash is deliberately exempt
  from the reload effect's reset so it survives the refetch it triggers);
  s71 (LAUNCH-BLOCKERS) added **Send for approval** beside it - the built
  approval chain had a route and a service and NO CALLER, so every approver's
  queue would have been empty after the July run. A bulk action shown only on
  the server-sent `can_submit` (`approvals.can_act` at the FIRST chain step -
  Operations/Admin, NOT Finance), a confirm modal that ALWAYS lists what will
  NOT be sent and why, a header SELECT-ALL over the VISIBLE (filtered) rows
  whose label says so, and an "n of N" progress counter on every sequential
  bulk loop (both retrofitted into the Approvals queue too). The pure logic is
  `submitLogic.ts` + vitest. The s71 browser pass also fixed a pre-existing
  defect here: the bulk OUTCOME line was cleared by the reload its own action
  triggered, so the per-record refusals - the entire point of that line - were
  never readable; it now clears on a CYCLE change only, and turns amber
  whenever anything was refused. And
  (session 15) the
  **Dashboard wired end-to-end to `/api/dashboard/`** - the cycle
  month-at-a-glance (KPIs + charts + needs-attention), a read-only aggregate
  over the engine's already-computed records where a held/motor figure is never
  folded into a payable total (it rolls up as an on-hold count). Composite
  status is derived server-side and every held/unresolved figure shows as a dash
  + reason. Dashboard is the landing screen. (session 16) the **Approvals screen
  wired end-to-end to `/api/approvals/*`** - the FIRST write-from-UI screen: a
  per-step chain stepper + work queue + a review pane that renders the shared
  derivation and posts APPROVE/REJECT/SEND_BACK to the built decide endpoint
  (actions gated off the server's my_steps, RBAC re-enforced server-side; the
  EDIT money-override is deferred to slice 2). DR-5 (s43): the queue/decide
  payloads carry the server-sent segregation verdict (prior_signer /
  same_actor_blocked) - the prior-stage signer gets an amber
  segregation-of-duties note, a disabled Approve and a queue-row marker; the
  client renders the verdict, it never rederives the rule. GAP-DR5a (s44):
  the overview payload adds the per-step identity-aware `blocked_for_me`;
  the queue header + ChainStepper meta word it via the pure
  `gating.queueCountLine`/`stepMetaLabel` helpers ("M need(s) a different
  approver"; a HOLD-toned all-blocked header + a count-chip seg-dot) -
  server numbers only, wording client-side. The Master Payout drawer + the
  Approvals review pane share the extracted `components/DetailDrawer` +
  `ChainView`/`AuditTimeline` so the derivation renders identically. (session 17)
  the **Reconciliation screen wired end-to-end to `/api/recon/*`** - the FIRST
  file-upload-from-UI screen: an insurer-MIS import dropzone (a new multipart
  client path) that RUNS a reconciliation, the per-run reconciliation table
  (Master-payout vs insurer-MIS + variance + result), and the cross-cycle
  payout-hold / carry-forward queue with an accountable Release action gated to
  Finance/Admin (server-enforced via `recon.can_release`, UI-mirrored). A
  mismatch/not-found is LOUD + routes to a hold; a released hold reads calm
  (keyed on `hold_state`). The row drawer reuses the shared `PayoutDrawer`.
  s71: the IMPORT itself is now gated too (`recon.MIS_UPLOAD_ROLES` -
  Operations/Finance/Admin). Staging an MIS cannot mint a figure but it CAN
  put records on hold and stop a payout, so it is a write. The panel mirrors
  the SERVER-SENT `can_upload` (the run-list endpoint became an envelope to
  carry it) with the ledger's "View only" note in place of the controls -
  never a client-side role list.
  (session 18) the **Audit Log screen wired end-to-end to `/api/audit/`** - the
  CLEANEST slice: a read-only, filterable, paginated, newest-first append-only
  compliance timeline over `models.AuditLog` (an action segmented filter +
  entity/actor/date filters + an expandable before -> after diff; a
  CommissionRecord row deep-links to the shared `PayoutDrawer`). NO seam, NO
  write. VIEW-GATED to **Admin / Finance** - server-enforced (`audit.can_view` /
  `VIEW_ROLES`), the nav item + route guard mirror it (a denied role is a LOUD
  403). (Audit write coverage was broadened in the omnibus sprint U-2:
  ingestion / recon / grid-upload / calc-config events land in the trail
  alongside approvals; the screen's scope note matches.) (omnibus U-3) the
  **Business Closure screen wired end-to-end to `/api/ingestion/*`** - the
  data front door: template-driven upload (picker from
  `/api/ingestion/templates/`) -> staging/validation panel (grouped issues,
  each stating its fix - incl. the GAP-S2d >15-digit corrupted-number guard)
  -> staged-rows table (raw -> resolved name provenance) -> an explicit
  Consolidate action; connected sources (portal feed / lead sheet) render
  scope-honest as NOT YET CONNECTED (OQ-3). (session 60) the
  **resolve-and-recheck loop's UI**: the unresolved-names rollup carries
  per-name resolve actions - Map to existing... (picker modals over the
  insurer master / partner directory; alias routes) and Add as new
  insurer... / Create partner... (create modals; the partner form's three
  money fields start UNCHOSEN - no default, nothing inferred from the
  name) - plus an EXPLICIT "Re-check batch" act (never automatic) whose
  outcome-toned flash words the server's revalidate summary (freed rows
  ok-toned; "nothing changed" while rows stay held is WARN, never success
  green). Server refusals render VERBATIM inside the modals. Actions
  hide/disable on the batch detail's server-derived capability flags
  (`can_revalidate` / `can_edit_insurers` / `can_edit_partners`); a
  Viewer sees the rollup read-only, and the server re-enforces every
  write. The resolve modals are TOP-anchored: the browser verify caught a
  centered modal re-centering when validation errors grew it on the very
  mousedown that blurred a field, stealing the click - errors now surface
  on a submit attempt only. (omnibus U-5/U-6/U-7) the
  **Partners** (`/api/partners/*`), **Calculation Config** (`/api/config/*`)
  and **Users & Roles** (`/api/users/*`) Configure screens. Users & Roles
  (session 28, spec screen 12) is the FIRST Admin-only screen: the user
  directory + audited activate/deactivate + role reassignment (each
  confirm-gated, guarded against self-lockout + last-active-admin removal) and a
  READ-ONLY permissions matrix DERIVED server-side from the real role gates
  (never a hand-copied policy). ADMIN-gated end to end - server-enforced
  (`users.can_admin_users`), the nav item + route guard mirror it (a denied role
  has no nav item + no `/users` route + a LOUD 403). (omnibus U-8) the
  **Notifications** screen (`/api/notifications/*`, session 29, spec screen 11):
  an in-app feed + send log over staged platform events (reconciliation
  mismatch, payout-hold release, business-closure success/failure, approval
  routing), fired from the REAL service emit sites. SEAM (b) BY CONSTRUCTION -
  every row is STAGED, no dispatch path exists (a loud banner says so); feed
  cards deep-link to the shared payout drawer, read/unread is an in-app
  acknowledgement. (omnibus U-9) the **Reports & MIS** screen
  (`/api/reports/*`, session 31, spec screen 9 / M7): the six BRD reports
  (Partner Payout MIS, Insurance Company Commission, Pending Payout, Error
  Report, GST & TDS, Recovery Amount) behind a SegmentedFilter picker, with
  Partner / Insurer / Product filters and an Excel export per report PLUS the
  Master Payout A1b 36-column workbook. Each report is a SELF-DESCRIBING payload
  (backend owns the columns/rows/Python-summed totals) rendered by one generic
  table; a held / unreceived figure is a dash (NO SILENT WRONG PAYOUT) and the
  Recovery report is a scope-honest BLOCKED state (GAP-S5a), never a fabricated
  table. Exports are user-initiated `.xlsx` downloads of synthetic/dev data -
  internal artifacts, not seam-(b) sends (K-2); the report service computes no
  money and never imports `engine.py` (seam (a) untouched). (omnibus U-10) the
  **Invoices** screen (`/api/invoices/*`, session 33, spec screen 8 / M6): the
  per-partner payout BATCHES (a KPI row + a segmented All/Ready/On-hold filter +
  Batches / Send-log tabs) with a shared DetailDrawer, and the two OUTBOUND
  DOCUMENTS (a Partner Payout MIS + a self-billing Tax Invoice) rendered as
  branded pages behind Preview - the one piece with no in-app equivalent (the
  BeyondSure company wordmark is a TEXT placeholder; the real brand mark + font
  are a build-time drop-in). Generate + stage-for-send are Finance/Admin (the
  server re-enforces; the UI mirrors `can_generate`/`can_stage`); an on-hold
  partner CANNOT generate - the drawer explains why, never a fabricated zero
  (NO SILENT WRONG PAYOUT); a held policy is an em-dash row excluded from the
  total. Stage is STAGED only - NO dispatch path exists (a loud banner + confirm
  modal say so, seam (b)); the tax-invoice net reconciles exactly to the MIS
  net. Exports are `.xlsx` K-2 internal artifacts; the invoices service computes
  no money and never imports `engine.py` (seam (a) untouched). Every spec'd
  screen is now built.
  Toolchain: `npm run dev | build | typecheck | lint | test`. The dev server
  proxies `/api` to Django (`vite.config.ts`), so the app is same-origin with
  the API (session cookies, no backend CORS). Local demo data:
  `python backend/manage.py seed_dev_data` (synthetic; log in as
  `finance / Finance123!`).
- `design-reference/` holds the **received design handoff** - a design system
  (`DESIGN_GUIDE.md`), a screen + data-contract spec (`README.md`), and three
  high-fidelity **runnable `.dc.html` prototypes**. This is the source of
  visual truth we build FROM; it is NOT production code and is NOT shipped.

## The authority rule (read before touching the UI)

`PROPOSAL.md` is the WHAT. The backend + blessed engine are built TO the
proposal. **The UI fits ON TOP of that and conforms to it.** The handoff's
*visual/interaction* language is what we adopt; its *domain/data* assumptions
are corrected to the proposal-built system wherever they diverge - never the
reverse. We do not bend the models/engine to match a picture; where the design
depicts something not yet built (motor OD/TP, banding, reconciliation), we
build it to the proposal on the sprint plan, then skin it.

## Layout

```
frontend/
  README.md                  <- this file (orientation + conformance tracker)
  design-reference/          <- the received handoff (visual source of truth)
    DESIGN_GUIDE.md          <- design system: tokens, type, components, voice
    README.md                <- handoff: screen specs + data/API contract
    prototypes/
      BeyondSure Commission.dc.html   <- Dashboard
      Master Payout.dc.html           <- per-policy commission worksheet + drawer
      Rate Grids.dc.html              <- versioned rate-grid manager
      support.js                      <- prototype runtime (DO NOT port)
  index.html  vite.config.ts  tsconfig*.json  eslint.config.js  package.json
  public/concord-mark.png      <- favicon / brand asset (served at root)
  src/
    main.tsx  App.tsx          <- entry + route tree (auth guard)
    api/         types.ts (backend shapes) - client.ts (fetch + CSRF) - auth.tsx
    lib/         format.ts - glyphs.ts (\u escapes) - theme.ts - cycles.ts
    shell/       AppShell.tsx - Rail.tsx - TopBar.tsx - nav.ts - icons.tsx - shell.css
    screens/     Login.tsx - Placeholder.tsx - rate-grids/ (RateGrids + rateGridsLogic + SegmentedFilter)
                 grid-loads/ (GridLoads + StagePanel + LoadDetail + LoadDialogs + gridLoadsLogic; OPS-C)
                 closure/ (+ UploadLayouts + LayoutForm + ProposalReview + layoutsLogic + useModal; OPS-D)
                 master-payout/ (MasterPayout + PayoutTable + PayoutDrawer + statusMeta)
                 adjustments/ (Adjustments + AdjustmentsTable + AdjustmentDrawer + AdjustmentDialog
                               + AdjustmentConfirms + adjustmentsLogic; ADJ-1)
                 renewal-holds/ (RenewalHolds + RenewalHoldDrawer + ReleaseDialog
                               + renewalHoldsLogic; REL-1)
    styles/      tokens.css (design tokens VERBATIM) - components.css
    components/   StatusBadge.tsx - MotorMatrix.tsx (shared by Calc Config + Rate Grids)
```

`design-reference/` is exempt from the preship ASCII/source gates (it keeps
its intentional rupee / x / -> typography); it is matched by basename in
`scripts/preship.py` EXCLUDE_DIRS. The real React source, when scaffolded, is
NOT exempt and stays ASCII (render the rupee glyph via
`Intl.NumberFormat('en-IN', {style:'currency', currency:'INR'})`, arrows/icons
via inline SVG - never literal non-ASCII bytes in `.ts`/`.tsx`).

## Running the prototypes

Open any `design-reference/prototypes/*.dc.html` in a modern browser
(Chrome/Edge/Safari). `support.js` must sit alongside them (it does). No build
step, no server. Theme persists in `localStorage['concord-theme']` (default
dark); the toggle sets `data-theme` on `<html>`.

**Do NOT port** the `.dc.html` runtime (`support.js`, `<x-dc>`, `renderVals()`)
into the React app - it is a prototyping harness. Reimplement logic natively;
build a single persistent `AppShell` (rail + top bar) with a client router
that swaps only the content pane.

## Conformance tracker - design vs the proposal-built system

Divergences between the handoff and what the proposal/engine actually define.
"UI must conform" = correct the prototype and/or reflect it in the React build.

### Corrected

- **Partner tiers 3 -> 2** (Rate Grids). Dropped the invented "Type 3 x1.00"
  and the "Individual / Registered firm / National broker" mislabels (which
  fused tier with the separate org/individual TDS basis). Now Type 1 (Current)
  70% / Type 2 (SaaS) 85%, per PROPOSAL sec.5.
- **Motor -> HOLD** (Master Payout). DONE (session 14). Removed the design's
  fabricated computed motor payouts; motor is HOLD platform-wide until finance
  signs off the OD/TP basis matrix (OQ-8). The built screen enforces it: every
  motor row is On Hold, its money cells are dashes, and its drawer chain HALTS
  at "referral rate: unresolved" -> "net payable: - held".

- **MIS Mappings mockup-vs-build (DR-1b, session 36).** The signed-off Claude
  Design mockup was rebuilt from production components; deliberate divergences
  FROM the received mockup (the spec is the content authority): the mockup's
  header search box is NOT built (absent from the spec's element inventory);
  rail caption is "MIS Maps" (rail-width convention - the title/breadcrumb
  stays "MIS Mappings" per spec); the mockup's ad-hoc inline-SVG chip glyphs
  and font drift are replaced by StatusBadge + `lib/glyphs` + the one token
  font system; its under-table footnote line was dropped (not in spec); the
  "drawer loading" state (spec 6.15) exists via DetailDrawer but is
  unreachable - the list payload is complete, no per-row fetch. Fixed vs the
  mockup: the drawer animates in AND out (production DetailDrawer) and busy
  gets real `aria-busy` + a polite live region.

- **Recoveries mockup-vs-build (REC-1 / GAP-S5a, s107 follow-on 40).** The
  signed-off Claude Design export (`frontend/design-reference/prototypes/
  Recoveries (standalone).html`, untracked; Tanish's chat sign-off
  2026-09-07 "sign off.. build it") rebuilt from production LEGO: the
  shared DetailDrawer action bar + ChainView banner, ReportTable, the
  dashboard KpiTile part, StatusBadge, and the closure `useModal` hooks.
  Deliberate divergences FROM the export: (1) its drawer action bar shows
  `Approve / Send back / Put on hold` beside `Record cancellation` - NOT
  built; the drawer is read-only on the record's money and Approvals owns
  the decide flow (the spec says "beside the existing record actions", and
  the existing one is the Review-in-Approvals link). (2) The export predates
  the R2 addendum, so its four missing states were built from the spec
  text under the sign-off: the `Carried (cycles)` column, the red
  `DUE FOR DIRECT RECOVERY` chip (the one loud state; the row also gets the
  Master Payout exception left-mark), the tile's `Due for direct recovery`
  sub-figure, and the invoices drawer's `Less: recoveries / Amount payable`
  block; its `NETTING IS NOT LIVE YET` caption is dropped (R2 landed). (3)
  The `Recovery tracking` tile SPANS the KPI row (four sub-figures do not
  fit a third of it) instead of sitting as a seventh third-width tile.
  (4) At 1265px the Recovery report's twelve columns scroll sideways inside
  the existing table scroller, so `Actions` sits at the end of the scroll -
  the export's own 760px state. NEW PRIMITIVE, noted: `components/
  ModalShell.tsx` + `modal-shell.css` - the ledger/closure record-dialog
  recipe promoted to a shared shell (its tokens copied verbatim; the two
  existing dialog families are left as they are). ADDED beyond the spec:
  Reports takes `?report=<key>` so the drawer's `Recoveries` chip can
  deep-link. Fixed vs the export: after recording, the drawer stays open
  and is re-read in place (the sheet is re-fetched without the reload that
  resets the drawer); the report's outcome line survives the re-read it
  triggers. Verified on a sandbox copy of the real July book (never the
  live database) as Admin: both dialog states, the client-side refusal
  state, a 201 and a 200 through the real endpoints, the after-state chip
  and banner, the report's two chips and Finance actions, the tile with
  data and with dashes, the invoices drawer block; both themes at 1265px
  and the dialog at 760px. The R2 ledger coupling (record-payment dialog
  and drawer settling against `amount_payable`) checked the same way on a
  batch with a recovery netted: LESS RECOVERIES / AMOUNT PAYABLE figures
  and the dialog prefill + subtitle - the note in the spec addendum is
  closed.

- **Partner Payout MIS base columns mockup-vs-build (MOTOR-MIS-1, s107
  follow-on 19).** The signed-off mockup
  (`docs/mockup-specs/MOTOR-MIS-1-partner-mis-base-column.mockup.html`)
  rebuilt inside the existing DocumentModal from production classes;
  deliberate divergences FROM the mockup: its `white-space:nowrap` on
  every cell is REVERSED for text columns (policy no. / customer /
  insurer-product wrap inside a 26ch-capped cell with the full value on
  the cell title) - Tanish's data-variety requirement at sign-off
  ("longer strings shouldn't bleed outta boxes"); figures and the tag
  stay nowrap; the table keeps a 760px floor inside the existing
  horizontal scroller; header/meta/footer blocks gain overflow-wrap. The
  mockup's per-row HELD badge inside the policy cell is NOT built - the
  production held-row treatment (row tint + dashes + the held block below)
  already carries it. The Net/OD chip uses existing tokens only
  (`--surface-2` / `--line` / `--ink`, mono face) - no new token; it is
  never status-coloured. Kept from the mockup: column order, the empty
  Calc base / Base cells in the totals row, the footnote directly under
  the table. Browser-verified 2026-09-02 on the real July book (XLNC, 31
  paid incl. 11 OD rows): 0 overflowing cells before AND after injecting
  90-char unbroken strings into a policy number, customer, insurer and
  the partner name; page never scrolls horizontally; both themes.

- **Calculation Config thresholds + document sections mockup-vs-build
  (OPS-A, s107 follow-on 21, 2026-09-03).** The signed-off mockup
  (`docs/mockup-specs/OPS-A-config-thresholds-and-documents.mockup.html`)
  rebuilt as `screens/calc-config/ConfigSections.tsx` from the screen's OWN
  recipe - `.cc-section` head, `.cc-card`, `.cc-versions` timeline, `.cc-add`,
  `.cc-form` + `.cc-input` - so the two new sections read as siblings of the
  money-rule cards, not as a second design (Tanish's blend directive at
  sign-off: Claude Design output "may not look proper when put into the
  app"). Deliberate divergences FROM the mockup: its numbered serif section
  heads + "NEW" tags become the screen's uppercase label + note; its mono
  22px in-force figure becomes the neighbouring cards' Newsreader top-right
  value with the "in force" label (text values sit full-width under the
  title so a long legal name wraps); its dot timeline + "archived" chip
  becomes the money rules' row + flag vocabulary (current / scheduled /
  superseded); its hold badges ride StatusBadge + the `lib/glyphs` double
  bar; its "NEW VERSION / Esc closes" pair is the existing form title with
  a right-aligned hint; "Save version" replaces "Review change" and there is
  NO confirm dialog (spec 4: these values do not move money - the footer
  says so); Cancel locks while saving so input cannot be lost mid-flight;
  the role-locked line is appended to the section note (one muted line, no
  buttons rendered - never disabled ones); the value control is a text
  input with inputMode (not type=number) so a "-3" or "1e5" gets the spec's
  exact message rather than a browser default; one open form per SECTION
  (the mockup's "one form at a time" was per screen). Kept: card labels,
  unit hints, provenance lines ("Default - not configured" / "Configured
  from Jul 2026, note" / "Not on record"), the literal entity marker, the
  field-level errors with the spec's messages, the verbatim server refusal
  with its status code + "Nothing was saved. Your input is kept.", the
  polite "Version added" live region (present before insertion), per-
  section skeletons and a per-section error state with Retry while the rest
  of the screen stays usable (the money-rules read no longer blanks the
  whole screen). Cards are ordered entity-first (the server lists the enum
  in declaration order); a provenance line quotes at most 90 chars of the
  note (the timeline row keeps it whole - real notes are audit sentences).
  Browser-verified 2026-09-03 on the local July fixture in both themes,
  with the save path exercised against the server (a too-wide tolerance
  came back as the verbatim 400 under the form, input intact, nothing
  written) and with injected hostile strings: a 200-char unbroken legal
  name, a 120-char provenance and a 500-char unbroken note all wrap inside
  their cards - 0 overflowing elements at 1280px, page never scrolls
  horizontally. The probe found the SAME 250-char note pushing the page to
  4107px through the pre-existing `.cc-ver-note` rule, so that fix
  (overflow-wrap) also hardens the money-rule cards. A 23-agent refuter
  round (five lenses, one skeptic per finding) then changed: the role-locked
  line shows only once the section's read has answered (never during a
  load or a failed read); focus returns to the card's "+ Add" button when a
  form closes and lands on the first invalid field on a rejected save; a
  save that resolves after a cycle switch is dropped like a stale read; an
  unknown key follows its group's own truth instead of a blanket hold; the
  money-rule cards adopt the same current / scheduled / superseded chip
  vocabulary (one screen, one vocabulary).

- **Rate Grids catalog mockup-vs-build (OPS-B, s107 follow-on 21,
  2026-09-03).** The signed-off mockup
  (`docs/mockup-specs/OPS-B-rate-grids-catalog.mockup.html`) rebuilt as
  `screens/rate-grids/RateGrids.tsx` + `rateGridsLogic.ts` from the
  screen's original master-detail recipe (`.grid-list*`, the `--hero` detail
  header, the `.grid-rates` table) plus the shared SegmentedFilter,
  StatusBadge and the NEW shared `components/MotorMatrix.tsx` (extracted
  verbatim from Calc Config so both screens render the one matrix). The
  legacy client-side synthesis (`synthesize.ts`, `GridList`, `GridDetail`,
  `statusMeta.ts`, `api.getGrids`, the `RateGridCell` type) is RETIRED; the
  screen reads `/api/grids/catalog/`. Deliberate divergences FROM the
  mockup: its tablist filter is the app's radiogroup SegmentedFilter (96px
  segments, counts); its inline-SVG resolving tick / hold bars / caret are
  `lib/glyphs` (check, double bar, caret); its mono KPI figures are
  Newsreader (design guide 5, KPI); status chips use the guide's vocabulary
  (Active ok / Draft chip-strong / Archived chip-faint); the selected row
  takes `--hero` (guide: hero for selected states - the old screen used
  `--chip`); the matrix panel's foot is the shared component's "Source: ..."
  line with loaded/not-loaded as text per cell (not the mockup's tick
  sentence); the mockup's "3 of 90 cells shown" note was mockup-only - the
  built screen lists every cell, archived after live, muted; cell rows are
  NOT tab stops (no action on a row - the mockup's tabindex rows would add
  hundreds of stops); all three panels default open (mockup state 9
  collapsed two); the versions list is STICKY beside a long detail (not in
  the mockup - a version holds up to 216 cells here); the head is the Calc
  Config head recipe (title + mono subtitle). Kept: the 40/60 split, product
  groups in code order (the server's `products` universe, so a product with
  nothing loaded still shows its HOLD line), the per-slab hold line with the
  word HOLD, the retired-slab badge, the resolving marker's issue-date
  caveat as its title, the "most specific key wins" aside, the token
  search, the interval strip with bracket inclusivity and "open" ends, the
  membership rows as counts only, every spec state (loading / populated /
  filtered-empty / empty / error / no-resolving-version / archived / draft
  / motor) and the `?version=` deep-link. Data variety, browser-verified
  2026-09-03 on the local July fixture (28 versions, 90-216 cells): a
  60-char slab label, a 90-char title, a 150-char source ref and a 70-char
  scheme name wrap inside their boxes (0 overflowing elements, the page
  never scrolls horizontally); a key token chip is capped at 48ch (the
  book's longest real token fits; the full value rides the chip's title) so
  one absurd token cannot widen the table. The refuter round then changed:
  the cells table prints the DISPLAYED rate EXACTLY (`exactPercent`, the
  server string + '%') - the first build had reused `formatPercent`, which
  rounds to one decimal and would have shown 9.75% as 9.8% on the one
  screen whose job is to show what the engine prices from (a HIGH finding my
  own dedupe had silently bucketed away - see the ledger); the Net/OD word
  comes from a keyed map that prints an unknown code AS its code, through
  the shared `.basis-chip` (promoted from the MIS document's chip, one
  primitive for one value); the mono spans are screen-prefixed
  (`.grid-mono` - a bare `.mono` had leaked into Notifications, ChainView
  and the Ledger modals); the cell search takes the app's field recipe
  (surface fill, accent border on focus) instead of the mockup's; the
  status banners live in the same exhaustive `statusMeta` switch as the
  chips.

- **Grid API (GRID-API-1, 2026-12-14).** `src/screens/grid-api/`: try a
  quote, Beyond leads, API keys (Admin), how to call it. Built WITHOUT a
  signed-off mockup, on Tanish's go, for a same-day demo: look from the
  frozen tokens and the Users & Roles recipe, shared `ModalShell` and
  `SegmentedFilter`. A mockup spec is owed if the screen is restyled.
  It computes nothing: every figure is the server's.
- **Vendor Sync mockup-vs-build (DR-3b, session 41).** The signed-off mockup
  (`docs/mockup-specs/DR-3b-vendor-sync-review.mockup.html`, verified against
  the spec before building) rebuilt from production components; deliberate
  divergences FROM the mockup: its simplified rail (subset + reordered) is
  LOOK-only - production nav keeps the real CONFIG order with Vendor Sync
  inserted beside Partners; its floating import dialog is built as the
  app's INLINE import-panel recipe (Reconcile precedent) opened from the
  header button, with the production dropzone replacing the mockup's
  file-row + "Change" button; its ad-hoc status glyph SVGs ride
  StatusBadge + `lib/glyphs`; its in-modal top progress bar became the
  app's spinner + progress line (the global reduced-motion kill-switch
  covers it); its committed-row tint required one NEW derived token
  (`--ok-row`, the exact `--bad-row`/`--hold-row` 7% color-mix formula -
  both themes derive automatically). Kept from the mockup: the drawer's
  "Resolve on Partners" deep-link, the apply/skip lists, the derived
  row-note copy, the "Review only" role note. The commit-failure path
  follows spec state 11 (modal closes, LOUD flash with the server reason
  verbatim).

- **Payment Ledger mockup-vs-build (E5, session 52).** The signed-off mockup
  (`docs/mockup-specs/E5-payment-ledger.mockup.html`, all 20 states, verified
  against the spec before building) rebuilt from production components
  (`screens/ledger/`); the backend landed s50. Deliberate divergences FROM the
  mockup (the spec is the content authority; the LOCKED design system overrides
  the mockup where they conflict): the mockup invented an amber `--warn` token
  family (`--warn`/`--warn-bg`/`--warn-row`) that does NOT exist in `tokens.css`
  and is nowhere in the locked design guide - Partial / Awaiting therefore ride
  `--hold` exactly as the spec's own Build note 3 prescribed (no new token
  invented, LEGO rule intact). Its ad-hoc inline-SVG chip glyphs ride
  StatusBadge + `lib/glyphs`; its KPI cards are inline (`lg-kpi`, the Invoices
  precedent - no shared KPI primitive). A recorded track becomes read-only
  EVIDENCE (the record button DISAPPEARS, not a disabled "already done"); a
  not-applicable track shows the action DISABLED with its reason inline (spec
  4.5). Kept from the mockup: the three-track drawer, the composite status
  sentence, the "View payout derivation" deep-link, the FUTURE "correct this
  record" affordance (greyed, non-working), the "View only" role note. Two
  server-side truths overrode the mockup's guesses: (1) the compliance-history
  timeline is built SERVER-side (`ledger.compliance_history`, embedded on the
  row) not fetched from `/api/audit/` - that endpoint is Admin/Finance-gated
  while the ledger is all-roles-view, so a client fetch would blank the section
  for Operations/Viewer; (2) the record modals surface the server's `{detail}`
  VERBATIM on a domain 400 (the mockup's prettified "Rs 44,070.00 ... Partial."
  strings are unreachable - the server says "44070.00 ... PARTIAL."). The
  drawer + record modals are the FIRST typed-input modals in the app: the
  focus trap is capture-phase so Escape closes the modal, not the DetailDrawer
  beneath it (browser-verified). The amount input groups Indian-style for
  display and `normalizeAmount` strips the grouping before send (the server's
  Decimal parser rejects commas); `toPaise` parses by string so a PAID
  full-settlement equality never rides binary floating point.

- **Ledger + Invoices finance-readiness (LEDGER-UX-1, s109 follow-on 9,
  2026-09-15).** Five defects a finance user would meet on the first real
  use, fixed; each diverges from a signed mockup or an older build note on
  purpose. (1) A downloaded document keeps the SERVER's file name
  (`lib/download.ts` reads Content-Disposition; `api.exportInvoiceDocument`
  returns `{blob, filename}`) - the screen used to name the payout advice
  `concord-tax-invoice-...`, against D-07. (2) A download that does not start
  says why in a bar under the document bar (`iv-doc-export-err`, the
  server's sentence - the 409 for a missing frozen copy included); it used to
  fail silently. (3) 'Paid on' is REQUIRED in the record-payment modal
  (`validatePaidOn`): the E5 mockup spec made it optional, and PAY-11 later
  made the server refuse a payment without it. (4) On a PART-PAID row the
  same modal records ANOTHER transfer: it states the part payment already
  recorded (amount, date, reference) above the fields, prefills and
  validates against the server's `balance_payable`, names that figure
  'balance still to pay' in every hint and error, and the flash names the
  transfer and the server's total - the E5 spec never defined a second
  recording, and the server now adds to the total instead of overwriting it
  (D-69). With more than one transfer the drawer's Payment track reads
  'Latest transfer on' / 'Latest reference (UTR / NEFT)' with a line saying
  how many transfers make up the amount (the server's `payment_transfers`),
  and the modal note names the latest transfer; a part payment replaced
  before 2026-09-15 shows Record payment DISABLED with the server's
  `payment_blocked_reason` (the spec 4.5 'disabled with its reason' shape).
  The FUTURE correction note stays: the way back is an audited reset by
  script, not an in-app action. The audit screen labels the two new actions
  ('Payment added', 'Payment record reset'). The compliance trail renders
  each event's evidence line (`AuditEvent.detail`, `cv-audit-detail` in the
  shared AuditTimeline; absent on other kinds). A future 'Paid on' is refused
  in the form as on the server. (5)
  The Invoices row carries 'not reconciled' (the `iv-hold5050-note` caption,
  the server's `reconcile_blocked_reason` on the title) and the drawer no
  longer offers Generate for a partner the reconciliation gate refuses - the
  refusal sentence shows at the top of the drawer instead, in generate's own
  order (a non-payable partner's refusal first; no reconcile note on a batch
  that has left).

- **Reconciliation: standing results + insurers with no statement (s109 follow-on 12, 2026-09-15; no mockup - built in-system from the import panel's own recipe on the same screen).** The table reads `/api/recon/standing/` - every record's latest result across all runs - instead of the latest run, which since per-insurer runs was one insurer's slice (July showed Magma's empty run); the header says records checked, runs, last run. A "Not checked against a statement" panel (`NoStatementPanel`, hidden when nothing is waiting) lists the server's insurers with unchecked records; "Record no statement" opens an inline note (required, 300 characters) and "Record and hold" posts it; an insurer that did send a statement shows "re-run reconciliation" instead of the button. The panel computes no money and keeps no copy of a server refusal; the gate is the server-sent `can_record`.

- **Per-partner hold release (HOLD-PARTNER-1, s112, 2026-10-05).** HoldQueue carries a search box, a partner dropdown and "Select all N shown" (tool-search / tool-select; lib/rowSearch). A row VIEW over the open queue; picks are pruned to the rows on screen, so the bulk Release acts only on what is visible.

- **Partner portal (PARTNER-PORTAL-1, s110, 2026-09-22).** A PARTNER login routes to /portal (PortalShell - its own chrome, no rail, no cycle picker) with Overview (own book per cycle + prepared-statement figures + frozen-document downloads) and Adjustments & requests (released lines; raise a request; read the answers). The Adjustments screen gains the ops-side PartnerRequests queue (answer verbatim, confirm-free but note-mandatory server-side); Users & Roles gains the partner-link picker (confirm-gated). The server is the enforcement point: InternalSurface/PortalSurface split, swept per route in tests_portal.

- **Signed partner invoice intake (SIGNED-INVOICE-1, s110, 2026-09-21).** The Invoices drawer's SIGNED INVOICE section: Ops/Finance/Admin upload the partner-signed PDF against the generated batch (server sniffs %PDF, 10 MB cap, re-upload supersedes), anyone downloads it, and the block only appears once a batch exists. State lives in Invoices.tsx (signedBusy/signedError); the server-sent can_upload_signed gates the control.

- **Per-screen search + filters (SEARCH-1, s110, 2026-09-21).** Master Payout, Reconciliation, Invoices and Ledger each carry their own search box (lib/rowSearch.matchesQuery - ONE matcher; components.css tool-search/tool-select - ONE look), and Master Payout's dead Product/Partner/Insurer pills are real dropdowns fed from the loaded rows. All of it is a row VIEW: KPIs/counts stay whole-cycle, a cycle switch clears the controls, empty states offer one clear-all, and Master Payout's selection pruning rides the same visible set.

- **Partner MIS in the client's own format (MIS-FORMAT-1, s110, 2026-09-21).** The MIS document modal and .xlsx print the client's own 24 columns (Pooja's Abchlor template, labels verbatim). Columns flagged policy_fact (premiums, OD/TP, sum assured, plan, dates) print on held rows too; computed referral cells keep the em-dash/HOLD rule (documentLogic.misCellText/misCellClass). The table scrolls horizontally inside the modal. The payout advice also carries an 'Advice date' line (INVOICE-DATE-1): the frozen copy's store moment once generated, today on an ungenerated preview.

- **Reconciliation import: several files, one run (RECON-MULTI-1, s109 follow-on 14, 2026-09-16; in-system, same panel).** The file input takes several files and .zip/.gz (HDFC sends gzip named .zip; the server sniffs). Two or more files show "N files, one run: ..." and Reconcile stays disabled until an insurer layout is picked, the reason on the button title; the server refuses the same case and a sheet/header override with several files. The panel copy says to select all of the month's files together.

- **Renewal holds mockup-vs-build (REL-1, s112 follow-on 39, 2026-10-08).**
  The received design (`design-reference/prototypes/Renewal Holds
  (standalone).html`, 14 states in both themes, read against the spec
  before building) rebuilt from production components
  (`screens/renewal-holds/`: DetailDrawer, ModalShell + Field, the closure
  useModal hooks, SegmentedFilter, the Adjustments screen's page / strip /
  table classes, lib/format + lib/glyphs). Deliberate divergences, the spec
  being the content authority and the money rules overriding both: (1) NO
  in-page month picker - every screen reads the top bar's cycle; (2) a
  release is paid as ONE line on the partner's next payout (an adjustment
  of kind "Renewal hold release"), not as a separate supplementary payout -
  the pipeline holds one batch per partner and month - so the success
  notice, the drawer note and the released state say "a line on the
  partner's next payout" and the notice's button is "Open Invoices"; (3)
  the released block shows who, when, the note and whether the line has
  been printed on a payout yet, in place of an "Open the supplementary
  payout" link; (4) the table has no chevron column - the partner name is
  the row's button, the Adjustments precedent; (5) a filter that lists
  nobody names the filter and offers "Show all partners"; (6) when nothing
  is held but partners have health business, the table still lists every
  partner with its test under a one-line banner, rather than an empty
  page.
- **Partner Adjustments mockup-vs-build (ADJ-1, s109 follow-on 6, 2026-09-14).**
  The received mockup (`docs/mockup-specs/ADJ-1-partner-adjustments.mockup.html`,
  the Claude Design export Tanish dropped the same day, 23 states in both
  themes, read against the spec before building) rebuilt from production
  components (`screens/adjustments/`: DetailDrawer, ModalShell + Field, the
  closure useModal hooks, SegmentedFilter, StatusBadge, lib/format +
  lib/glyphs; the backend landed in s109 follow-on 4). Deliberate divergences
  FROM the mockup, the spec being the content authority and the LOCKED
  design system + the money rules overriding the mockup where they
  conflict: (1) NO in-page cycle picker - the mockup drew one; every screen
  reads the top bar's cycle (the Ledger precedent), so the header shows the
  cycle as text; (2) NO live GST / TDS / net beneath the amount in the
  dialog - the UI computes no money; the dialog states the partner's GST
  status and TDS basis and that the figures are derived by the server on
  save, and the drawer shows them (the mockup's computed block would have
  been a client-side second formula); (3) the NEXT SIGNER column names the
  step and the ROLE(s) that may sign it, never a person - the platform
  assigns steps to roles, not people, and the server sends
  `next.step_label` / `role_labels`; (4) no summed "net payable across all
  states" table footer - a client-side sum is a computed figure; the strip's
  four per-status totals are the server's; (5) "Raise again" on a rejected
  entry is a PREFILLED create dialog, not a server copy (there is no copy
  endpoint; the new draft is its own audited act); (6) the entry reference
  `ADJ-<cycle>-<id>` is display-only over the server's integer id; (7) the
  filtered-empty and error states keep the strip's real counts (the mockup
  zeroed the strip on error - the strip is simply not rendered until the
  index loads, "withheld, not zeroed"); (8) the dialog's policy field is a
  free-text policy number (the server links it to the book's row by number
  when it exists), not the mockup's typeahead over `api.search` - a lookup
  that failed would have offered a wrong-row link; (9) the partner select
  is the native `<select>` every other screen uses, not the mockup's custom
  menu; (10) the same-person guard withholds APPROVE only - REJECT stays
  (`actions.reject` true with the `blocked_reason` line), the spec's "any
  signing role may stop an entry" and the approvals.py precedent, where the
  mockup greyed both buttons; (11) [build note 4, s109 follow-on 7,
  2026-09-15] the drawer's released-state sentence renders the SERVER's
  advice line (`advice_line_label`) and the payout batch the entry printed
  on (`payout_batch`: month, run, status label) in three states - gate
  shut / printed on a batch / awaiting the partner's next generated payout
  on or after its cycle - where the mockup composed "Adjustment - <kind>"
  in the browser and had one released sentence (and the label is the line
  the advice PRINTED - a carried entry reads "(for June 2026)" here too);
  the Invoices drawer shows the lines as 'Of which adjustments' INSIDE the
  net card's figures (the lines are footed with the policy rows), the MIS
  preview renders each line as a row through the generic row loop, the
  advice preview prints the taxable value's composition (`REFERRAL_FEES_
  LABEL`, mirrored from `invoices_export.py` word for word, then each line's
  gross), and the Ledger drawer / record-payment modal say 'of which' -
  the ledger's TDS figure is the whole document's. Refuter corrections (18
  verdicts, same day):
  the percentages ride the wire EXACTLY as stored (`gst_pct` '18.125', never
  through the money quantizer) and render as sent (`pctLabel`, not the
  one-decimal `formatPercent`); the signer's role word, the kind vocabulary
  (`index.kinds`), the first chain step and the step a submission goes to
  (`first_step` / `after_submit`) and "Raise again" (`actions.raise_again`)
  all come from the server - the screen keeps no role map, kind list or
  step constant; cycles print as month labels everywhere; filters persist
  across a cycle change (spec section 8); the drawer traps Tab while it is
  the topmost surface (`useModalKeys` gained an `enabled` switch, the trap
  sleeps under a stacked dialog) and the discard confirm is a `ModalShell`
  (which gained `cancelLabel` / `className`). Write refusals (400 / 403)
  render INSIDE the open dialog or confirm and keep it open; a refusal with
  no modal open goes to the screen-level error line. While the index loads
  the New control is ABSENT, not inert - a control that exists but ignores
  a click is a designed-state violation. Kept from the mockup: the read-only
  banner for a Viewer (controls absent, never disabled), the four-cell strip
  with "none" for zero, the segmented status filter + partner select +
  search + Mine switch + "Clear filters", the ten-column table with the
  row button and the in-chain tint, the drawer's figures-with-provenance /
  why / chain / actions order, the rejection block first on a rejected
  entry, the blocked line with the double bar, the submit / approve / reject
  / archive confirms with the note rules (reject wakes at ten characters),
  the discard confirm on a dirty dialog, the flash after every act. Two
  server-side truths overrode the mockup's guesses: every write control
  mirrors the server's `actions` (`adjustments.actions_for` - the
  same-person guard, the raiser-signs-nothing guard and the release gate
  are decided there; the drawer renders `blocked_reason` verbatim and never
  a disabled button), and every label (kind, status, chain step) is the
  server's `*_label`, so nothing in `types.ts` redeclares a choice set.
  Browser-verified on the sandbox copy (backend-sandbox + a minted session,
  no password typed): populated / empty / filtered-empty / error / loading
  / read-only, the drawer in draft / review / approve / release-gated /
  rejected / archived, the dialog's four field errors and the non-payable
  quote, a real create + submit + approve + reject round trip, both themes,
  760 px. Unit tests: `adjustmentsLogic.test.ts` (status meta, entry ref,
  the row view, the string-only gross check incl. the ceiling, the draft
  validation, the reject countdown).


- **GST is conditional.** Prototype applies `gross x 18%` on every row; the
  engine gates GST on `partner.gst_registered` (non-registered -> 0.00). Add a
  `gst_registered` flag; never recompute money client-side.
- **Units: percent, not fractions.** DONE (session 13). The API serves PERCENT
  units (`rate:"12.0000"`, tier `70`); the React app formats them as-is
  (`lib/format.ts` `formatPercent`/`tierMultiplierLabel`) - no 0.12-style
  fractions anywhere.
- **Money precision: keep paise.** Engine quantizes to paise and re-sums
  exactly; the contract's "integer rupees" drops them.
- **Status is composite.** DONE (session 14). Derived server-side in
  `backend/core/payouts.py` (single source): CommissionStatus (calc HOLD) x the
  latest ReconciliationItem's MatchResult + payout-hold lifecycle ->
  `reconciled | hold | mismatch | calculated`. NOT_FOUND (awaiting MIS) folds
  into `hold`; a reviewer-released item reads as cleared. The list serves live
  per-status counts; the row status carries a redundant glyph + label + row
  tint (never colour alone).
- **RateGrid is flat cells, not a document.** DONE (session 13), then
  SUPERSEDED 2026-09-03 (OPERABILITY-1 slice B): the client-side synthesis
  (`synthesize.ts`) is RETIRED - the screen now reads the engine's real
  versioned grid from `/api/grids/catalog/` (versions with a real
  Draft/Active/Archived lifecycle, the resolving one flagged server-side),
  so nothing is derived client-side any more.
- **DECIDED 2026-07-14 (omnibus kickoff K-1) - faint-token contrast (a11y).**
  The Meadow `--faint` / `--faint-2` tokens (ported VERBATIM) fall below WCAG
  AA 4.5:1 for the small captions they style (rail group labels, grid-group
  headers, meta lines): `--faint-2` ~1.9-3.0:1, `--faint` ~2.7-4.0:1 across
  both themes. USER-SIGNED-OFF EXCEPTION: the palette seed colors stay
  untouched; `--faint`/`--faint-2` are restricted to LARGE text (>=18.66px
  bold / 24px regular) only, and small captions use `--sub` (which passes AA).
  Applies to every screen built from the omnibus sprint on; pre-existing
  small-caption uses migrate to `--sub` as their screens are next touched.
  Flagged by the S6 verification pass (session 13).
- **Banding + "Any insurer" are not functional yet.** The resolver ignores
  `sum_insured_band` (GAP-S2c) and matches insurer by exact string; banded and
  catch-all rows currently route to HOLD, not the clean rate shown.
- **Self-consistent sample.** Footers say "128 policies / 79-42-7" over a
  9-row seed; decide honest vs dressed mock.
- **Dashboard is all hardcoded.** DONE (session 15). Wired to `/api/dashboard/`
  (a read-only aggregate over the cycle's records + recon + approvals;
  `backend/core/dashboard.py`, engine.py untouched). All four flagged
  corrections applied: held motor folded into aggregates HONESTLY (count + dash,
  never a fake sum); the row-1 left chart is correctly the net-payable TREND LINE
  (the handoff's "product mix" was a misnomer); `prefers-reduced-motion` honored
  (global `.concord-app` guard); card radius migrated 4px -> 8px. Plus: the
  prototype's fabricated "Recovery/cancellations" tile is OMITTED (recovery has
  no backend home - GAP-S5a) and replaced with a real "Reconciled" tile;
  "Partners paid" is relabeled "Partners cleared" (nothing is sent/paid - seam
  (b)). Trend chips + the multi-point sparkline stay dormant until a second cycle
  exists (single-cycle install renders honest empty states).
- **Login + role-gated shell absent.** DONE (session 13). Built a Login screen
  (spec screen 1, from the design system) + a session-auth substrate
  (`/api/auth/{login,logout,me}`); the top-bar avatar renders the real
  `/me` name + role, and the shell is role-aware (Admin/Operations/Finance/
  Viewer). Per-screen role GATING (hiding/disabling by role) lands with the
  screens that need it.

- **Grid Loads mockup-vs-build (OPS-C, s107 follow-on 23, 2026-09-03).** The
  signed-off mockup (`docs/mockup-specs/OPS-C-grid-loads.mockup.html`)
  rebuilt as `screens/grid-loads/` (GridLoads + StagePanel + LoadDetail +
  LoadDialogs + gridLoadsLogic) as LEGO: the Rate Grids master-detail recipe
  (list card, `--hero` head, sticky list, the 40/60 split), the Closure
  dropzone (hidden file input over a dashed zone, drag / has-file states),
  the Calc Config field recipe, the ledger / closure modal shell
  (capture-phase focus trap, Escape, focus restored to the opener,
  lock-in-flight, the server's refusal verbatim inside the dialog),
  StatusBadge for every chip and the Rate Grids `statusMeta` for the version
  chips (one vocabulary). Deliberate divergences FROM the mockup: (1) the
  effective month has NO default (the mockup defaulted "the coming month") -
  it is the one input a plausible guess can put a whole book under ("wrong
  month picked" is the spec's own abandon reason), so Lint stays disabled
  until it is picked; (2) findings are folded by code - a REAL book raises
  `rate_exceeds_4dp` once per cell (54 in the health block, 148-156 per
  book), which buried the one `membership_not_carried` beside them; a group
  shows its first three with "Show N more", nothing dropped; (3) the
  mockup's inline SVGs are `lib/glyphs` (double bar for BLOCKING / hold,
  check for a done act, triangle for a field error, caret for collapse);
  (4) tile figures are Newsreader (design guide KPI), not mono; (5) the
  mockup's user pill in the screen head is dropped - the shell's top bar
  owns identity; (6) finding rows are not tab stops (no action - the OPS-B
  decision); (7) the carry-sample kind (alias / refinement / alternatives)
  is a visible word on the chip, not only a title; (8) the dropzone keeps
  the app's "browse" label and gains a Replace button once picked; (9) a
  panel skeleton while the index loads (a Viewer must not see a stage panel
  flash); (10) byte counts group in threes (a technical quantity; rupee
  figures keep their lakhs); (11) a 403 on an act closes the dialog, says
  the server's words where the bar was, and re-reads - the control is
  gone; (12) the rate span drops trailing zeros (value-preserving, never a
  rounding - the loader's raw `29.14285714285713700` reads
  `29.142857142857137`). Kept: every state of spec section 6, the sticky
  action bar with the role note, the timeline of acts with its REFUSED AT
  LINT / CLOSED endings, the three tiles with the hold treatment on
  BLOCKING > 0, the already-loaded line, the carry check with up to 8
  samples, the MONTH TABLES line, the enumerated card with reasons, the
  versions table with draft / active / archived counts, the `?batch=` deep
  link, and the confirm copy (what is written / created / skipped; product
  x slab; the MOTOR second key only when a motor DRAFT is in the batch; the
  required reason). Browser-verified 2026-09-03 on a THROWAWAY sandbox (a
  fresh sqlite in the scratchpad, users + slabs copied, the real July books
  staged through the service - 9 batches across all five statuses; the
  local database untouched): every act through the real UI path (a junk
  file through the file input -> REFUSED on top and selected, shape and
  month kept; Load as DRAFT -> DRAFTED, five versions, focus to the batch
  head because the button is gone; Activate with MOTOR unticked -> the 400
  verbatim inside the open dialog, ticked -> ACTIVATED, versions Active, bar
  gone, terminal line; Abandon -> the required-reason field error with
  aria-invalid + describedby, then with a reason -> ABANDONED, versions
  Archived, reason on the head; the skipped-key draft -> "5 blocks already
  hold a version" then the server's "nothing to load" verbatim), the three
  roles (Finance; Operations - Activate absent, one note; Viewer - no
  panel, no bar, one note), Escape closing with focus back on the opener,
  and 0 overflowing elements at 1265px (the page never scrolls sideways;
  3,963px tall with five block cards open); at 700px the screen is one
  column with 0 overflowing elements of its own - the 17px sideways scroll
  there is the SHELL's top bar (user chip), pre-existing on every screen,
  not this one.

  A 13th deliberate divergence: the shape helper names the PARSED block ids
  and COUNTS the enumerated ones (the spec sentence asked for both lists;
  the signed-off mockup itself shows a count, and the real 85% shape lists
  eleven).

  **The refuter round (5 lenses, 40 findings) then changed nine things**,
  each verified first-hand against the code before it was fixed (the
  skeptic phase died on a model limit, so every claim was re-checked by
  hand rather than trusted):
  (1) EVERY act time was five and a half hours early - `grid_month_load._when`
  isoformatted the UTC value while approvals / ledger / payouts all
  `localtime()` first, so a load staged at 12:10 IST read 06:40 here and
  12:10 in the Audit Log (backend fix + test);
  (2) a block the loader REFUSED (a moved title or anchor: BLOCKING,
  `parsed=False`) fell into the compact "enumerated" list, which prints
  only ids and reasons - the finding that refuses the whole book was on
  screen NOWHERE while the tile said "1 BLOCKING". Such a block now gets a
  full card, a NOT PARSED chip in the hold treatment, its findings and the
  title actually found;
  (3) the report named the month tables a block would create even when its
  key was already taken and the DRAFT step would skip it whole (backend fix
  + test);
  (4) the abandon confirm said "nothing is archived" for a DRAFTED batch
  with no DRAFT version left, while the server archives the month tables
  and band schemes that load created;
  (5) "nothing prices yet" was keyed on the batch status, so it contradicted
  the ACTIVE chips beside it in the reconcile case;
  (6) the abandon reason is a textarea and the service refuses ANY control
  character, so a typed newline came back as a refusal - the reason is now
  whitespace-collapsed before it is sent;
  (7) mid-flight every dialog control is disabled, so the focus trap had
  nothing to hold and Tab walked out behind the modal;
  (8) a 403 was narrated as a role change in all cases (it is equally an
  expired session or a rejected CSRF token), and a stage 403 took the panel
  - and the server's words with it - so the refusal now lives on the screen,
  not in the panel;
  (9) smaller: the rate span was ellipsed on the one screen that exists to
  show exact figures (it takes its own full-width row now), the live region
  was `display:none` until it had text, `min="2020-01"` refused months the
  server accepts, a disabled Lint button never said what it was waiting for,
  timestamps carried no year, the md5 was reachable only by hover, a drag
  released on the backdrop discarded a typed reason, and the sticky bar
  could hide a keyboard-focused control.
  The build also found one backend defect before the round: actor rows
  returned the login, not the person (`_user` read a `name` attribute the
  User never had) - fixed and pinned by test.


- **Grid Loads next-step line (GRID-LOADS-NEXT-1, s116, 2026-12-14).** Added
  after sign-off, on Tanish's word ("Yes, do it"): an open batch says its
  next act in plain words (`nextStep` in `gridLoadsLogic`, the `.gl-next`
  line under the timeline of acts), read off the server's action flags and
  version counts only; and the layout picker says a book with a new layout
  cannot be staged (`NEW_LAYOUT_NOTE`). Why: a book staged and drafted on
  production sat one click short of ACTIVE and was read as a failed upload.
  No existing copy, state or control changed.
- **Grid Loads several-file layouts + NAMES line (VOLUME-LOAD-1, s116,
  2026-12-15).** Added after sign-off, on Tanish's word ("take up whatever
  is next"): the stage panel draws ONE dropzone per file the server says
  the chosen layout takes (`shapeFiles`; the single-book layouts look
  exactly as before), and the Lint button names the file still missing; a
  load made of several files lists each under its title (`loadFiles`,
  `.gl-hero-files`); after the DRAFT step a NAMES line says how many
  declared insurer names went on, in the hold treatment when any was
  refused (`namesLine`, `.gl-names`). Same tokens, glyphs and line recipe
  as the rest of the screen; no existing copy, state or control changed.
- **Upload layouts mockup-vs-build (OPS-D, s107 follow-on 25, 2026-09-03).**
  The signed-off mockup (`docs/mockup-specs/OPS-D-template-editor.mockup.html`)
  rebuilt as a SECTION on Business Closure - `screens/closure/UploadLayouts.tsx`
  + `LayoutForm.tsx` + `ProposalReview.tsx` + `layoutsLogic.ts` - as LEGO from
  that screen's own recipes: the Closure dropzone (`.cl-dropzone`), field
  (`.cl-field` / `.cl-rm-input` / `.cl-select`) and modal (`.cl-rm`) shells,
  the shared StatusBadge, and the grid-loads `severityMeta` so a BLOCKING
  finding looks the same wherever it is raised. The modal focus hooks were
  EXTRACTED from `ResolveModals.tsx` into `closure/useModal.ts` and both
  dialogs now share one implementation. Deliberate divergences FROM the
  mockup: (1) it uses `--warn` / `--warn-row` / `--warn-bg`, which are NOT
  app tokens - attention here is the app's own hold treatment (tint + a 3px
  mark + the double-bar glyph + the word), per the brief's "no invented
  tokens"; (2) its Source select hard-codes PORTAL / LEAD_SHEET / BULK - the
  real vocabulary is `models.PolicySource` (PORTAL / LEAD / UPLOAD) and the
  screen renders the SERVER's `sources`; (3) its dropzone says "max 8,388,608
  bytes" - the cap is read from the index (`max_sample_bytes`, 12 MB), never
  hard-coded; (4) the review's diff and findings are one column, not the
  mockup's paired cards, because a repointed column now carries its sample
  VALUES underneath and needed the width; (5) the mockup's per-state user
  pill is dropped - the shell's top bar owns identity; (6) proposal rows are
  buttons (the mockup drew static rows) because opening the review is the
  only thing to do with one; (7) the map's label control is a `<select>` over
  the file's headers exactly as specced, and falls back to a text input with
  an amber "nothing can be checked" note when no sample is attached - the
  mockup drew both, this states which is which; (8) a proposal that changes
  NOTHING cannot be submitted (the disabled button says so) - the mockup had
  no such state.
  **The build needed one backend addition the mockup implied but the API did
  not have**: the picker is built from the file's OWN header row, so
  `POST /api/ingestion/templates/sample/` reads a sample and returns its
  sheets, header labels and up to three values under each column - writing
  nothing, storing nothing, auditing nothing.
  **The real July book then found a real over-refusal.** Staged against its
  own tracked layout, `Tanish_July_test Files.xlsx` raised SIX BLOCKING
  findings: the layout maps six MOTOR-PARAMS-1 columns ('GVW', 'Vehicle CC',
  'Vehicle Age', 'Vehicle Zone', 'Total Passengers') and 'Remark' that the
  July file does not carry. Those fields simply read nothing - refusing them
  would have made that layout unchangeable for ever. A missing label now
  refuses ONLY when the field is REQUIRED (no row can become a policy
  without it) and WARNs otherwise; both sides are pinned by test.
  Browser-verified 2026-09-03 on a THROWAWAY sandbox (a fresh sqlite in the
  scratchpad, users copied, the three TRACKED layouts and the REAL July book;
  the local database untouched) through the real UI path: the picker
  populating with the file's 29 header strings and its 4 sheets; a repointed
  column showing what it HOLDS ('Ashika Stock Services Limited' vs the raw
  'ASHIKA' - the s101 fork, visible); propose -> review -> Apply (dialog,
  Escape returning focus to the opener, then APPLIED, the timeline complete,
  the Columns tab re-reading the new column) and the two SIBLING proposals
  going STALE the moment it landed, each saying why Apply is gone; a BLOCKING
  proposal saying its own reason; Discard refusing an empty reason
  (aria-invalid + the message) then recording it; Operations seeing propose
  but not apply, Viewer seeing neither and one read-only note; 0 overflowing
  elements in both themes at 1265px.
  **The review round (4 lenses, 12 findings) then changed thirteen things**,
  each re-verified by hand first. THREE were patterns already solved on the
  Grid Loads screen two days earlier and not carried across: (a) a refused
  act never re-read the proposal, so the control the server had just refused
  stayed on screen inviting a repeat - it now re-reads on any refusal and on
  closing a refused dialog, as GridLoads does; (b) the modal focus trap gave
  up while every control was disabled, so Tab walked out of the dialog
  mid-request and could reach "Back to the layout", which unmounts the review
  under an outstanding act (the trap now holds the dialog, and Back is
  disabled in flight); (c) the diff's REPOINTED group took the hold tint with
  no glyph - colour alone, for a finding the server never raises above WARN,
  so the hold treatment is now UNMAPPED's only. Also: the propose form had no
  `key`, so switching New-layout <-> Propose-a-change reused the instance and
  its stale `templateId` (it could have created an orphan layout from an
  abandoned draft, or edited a layout the header did not name); the layout
  rows and both head buttons lock while a form is open, so a misclick can no
  longer discard a 31-row draft (MIS Mappings guards the same situation with
  a discard-confirm instead; locking was chosen here because the form is a
  31-row pass and there is nothing to decide - finish it or cancel it); `readSample` gained a request token and its
  two inputs lock while a read is in flight (a slow first response could
  otherwise fill the pickers from another sheet); the client no longer
  refuses a sample by FILENAME (the server reads the archive's bytes, and a
  real export can arrive misnamed); the list row carries the "(N
  consolidated)" the spec asks for; `aria-controls` names a panel only while
  it is mounted, and the tablist got the roving-tabindex + arrow-key model
  its role advertises; the Stale badge keeps its glyph in the list; a changed
  source reads as its label, not the raw enum code; and the columns grid uses
  `minmax(0, ...)` so one 200-character label cannot desynchronise a row from
  its header.

## What backs each screen today

**Volume Slabs** (VOLUME-GRIDS-1, 2026-12-14) -> `GET /api/volume-slabs/?month=YYYY-MM[&all=1]` and `POST /api/volume-slabs/settings/`
(Finance, Admin). One screen (`screens/volume-slabs/`): settings, then each volume partner's
conditions and insurer lines. Labels, reasons and `can_edit` come from the server.
Spec: `docs/mockup-specs/VOLUME-GRIDS-1-volume-slabs.md`.

**Team Split** (HIER-1, 2026-12-14) -> `/api/hierarchy/*` (staff),
`/api/portal/team/*` (the partner's "My team" tab), `/api/member/*` (a
member's `/me` and `/me/team`). One workspace (`screens/team-split/`)
serves staff and partner through `teamClient(scope)`; every button reads
the server's `can`. Spec: `docs/mockup-specs/HIER-1-team-split.md`.

Live API: `GET /api/health`; M1 `/api/ingestion/*`; M2 `/api/grids/*`; M3
`/api/payouts/*` (session 14 - read-only Master Payout list + derivation
detail); `/api/dashboard/` (session 15 - read-only cycle aggregate); M4
`/api/recon/*`; M5 `/api/approvals/*`; M10 `/api/audit/` (session 18 - read-only
paginated audit trail, Admin/Finance-gated); session auth
`/api/auth/{me,login,logout}` + read-only calc config `/api/config/`. **Rate
Grids** -> `/api/grids/catalog/` + `/api/grids/catalog/versions/<id>/`
(read-only; the legacy `/api/grids/` flat read is no longer consumed by any
screen); **Calculation Config** -> `/api/config/history/` +
`/api/config/append/` + `/api/recon/config/[append/]` +
`/api/documents/config/[append/]`; **Master Payout** -> `/api/payouts/`
+ `/api/config/`; **Dashboard** -> `/api/dashboard/` + `/api/config/`;
**the shell's month selector** -> `/api/cycles/` (OPEN-ON-MONTH-1: opens on
the newest month with a book; with none, last month);
**Approvals** -> `/api/approvals/{overview,queue,records/<id>/{history,decide}}`
+ `/api/payouts/<id>/` (the review pane's derivation) + `/api/config/`;
**Reconciliation** -> `/api/recon/{runs,runs/<id>,holds,upload,items/<id>/release}`
+ `/api/payouts/<id>/` (the row drawer) + `/api/config/`; **Audit Log** ->
`/api/audit/` + `/api/payouts/<id>/` (the row deep-link drawer) + `/api/config/`;
**Notifications** -> `/api/notifications/{,<id>/read,read-all}`
+ `/api/payouts/<id>/` (the feed/send-log deep-link drawer) + `/api/config/`;
**Reports & MIS** ->
`/api/reports/{,<key>/,<key>/export/,master-payout/export/}`
+ `/api/payouts/<id>/` (the row deep-link drawer) + `/api/config/`;
**Business Closure** ->
`/api/ingestion/{templates,batches,batches/<id>,batches/<id>/consolidate,upload}`;
**Partner Adjustments** (ADJ-1) ->
`/api/adjustments/{,<id>/,<id>/submit/,<id>/decide/,<id>/archive/}` +
`/api/partners/` (the partner select);
**Renewal holds** (REL-1) ->
`/api/payouts/renewal-holds/{,<partner id>/,release/}`.
The wired screens are Dashboard, Business Closure, Master Payout, Rate Grids,
Approvals, Reconciliation, Audit Log, Partners, Calculation Config, Users &
Roles, and Notifications. The top bar's global
search (omnibus U-1) -> `/api/search/` with policy hits deep-linking to
`/payout?record=<id>`.

Full review: see the session-9 entry in `../docs/WORKLOG.md`. Design system
details: `design-reference/DESIGN_GUIDE.md`. UX finish bar:
`../docs/UX_PRINCIPLES.md`. Screen IA: `../docs/UI_STRUCTURE.md`.
