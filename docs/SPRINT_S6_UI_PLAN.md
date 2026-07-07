# Sprint plan - S6 UI BUILD (React + TS front-end)

> Executor brief for a FRESH chat. Build the Concord web UI. TWO authorities,
> no overlap, NOTHING to "reconcile":
>
>   - **DESIGN = how it LOOKS, and nothing else.** `frontend/design-reference/`
>     is a PIXEL-PERFECT target: theme, palette, fonts, spacing, components,
>     animations - every visual detail replicated EXACTLY, never restyle. Its
>     rows/numbers/menu items are FAKE throwaway props with ZERO authority.
>   - **SPEC = what it SHOWS, and it OVERRIDES.** `PROPOSAL.md` +
>     `docs/UI_STRUCTURE.md` + the built backend are the SOLE source of every
>     data field, menu item, option, screen, state, and feature. Where the
>     design's fake content differs, the spec overrides - swap the content, keep
>     the look pixel-identical.
>
> The job = skin the app to look exactly like the design + fill 100% of its
> content from the spec/API. Do NOT list "design-vs-backend data divergences"
> or weigh the design's fake data against the spec - the design has no content
> to weigh. One sprint per chat. Read WORKLOG section 0 + git log -3 FIRST.
>
> WHY NOW: unblocked (zero finance dependency). The engine re-bless is BLOCKED
> on Pooja's tier reply; S5 outputs are soft-gated on it. The design is already
> signed off (visual frozen), so the UX-charter "mockup before screens" gate is
> satisfied - the UI can be built.

## 0. Drift stamp + first step

- STATUS 2026-07-07 (session 14): SLICE 3 SHIPPED - **Master Payout wired
  end-to-end to `/api/payouts/`** (a new read-only M3 list + derivation-detail
  API over the engine's output; composite status single-sourced in
  core/payouts.py; seam (a) untouched, engine.py byte-identical). The dense
  worksheet + calc-chain / reconciliation / audit drawer; held/unresolved
  figures show a dash + reason. See the session-14 WORKLOG entry.
- STATUS 2026-07-07 (session 13): FIRST SLICE SHIPPED - React+TS scaffolded
  under `frontend/`, the pixel-perfect AppShell (rail + top bar + router +
  theme), the Login screen + session-auth substrate, and **Rate Grids wired
  end-to-end to `/api/grids/`**. Remaining screens render an honest
  placeholder. See the session-13 WORKLOG entry.
- Authored 2026-07-06 at HEAD after S4 (session 12).
- FIRST: `git log --oneline -5` + read the NEWEST WORKLOG entry. Read
  `backend/core/urls.py` for the LIVE API surface (this plan's gap list is a
  CLAIM until re-verified there).

## 1. Seam posture (RE-CONFIRM at session start)

- **Seam (a) blessed calc: NOT TOUCHED.** The UI RENDERS figures + provenance;
  it computes NOTHING (NO SILENT WRONG PAYOUT: never recompute money client-
  side; a held/unresolved figure shows a dash + reason, never a guess). Any new
  read endpoint serves ALREADY-computed fields; engine.py stays byte-identical.
- **Seam (b) external sends: NOT TOUCHED.** Send/MIS/invoice/notify actions are
  STAGED behind confirmation only; this sprint wires no real send.
- **Seam (c) real data: NOT TOUCHED.** Dev/test against synthetic fixtures.

## 2. The authority rule, concretely (do not re-derive)

For any screen: its LAYOUT + LOOK come from the design prototype (or the design
system for screens with no prototype); its CONTENT (columns, fields, filters,
menu items, actions, states) comes from that screen's spec in
`docs/UI_STRUCTURE.md`; its DATA comes from the real DRF API. Where the spec
names a field the design's fake mock omits (or vice-versa), the SPEC wins on
content and the DESIGN wins on look - always, no case-by-case debate.

## 3. Current state (verify at session start)

BACKEND API (backend/core/urls.py at session 12): health; M1 ingestion; M2
grids (`/api/grids/*`); M4 recon (`/api/recon/*`); M5 approvals
(`/api/approvals/*`). NO React app yet (no package.json/src). The design has 3
LOOK prototypes (Dashboard, Master Payout, Rate Grids); the other 11 spec
screens take their LOOK from the design system (`DESIGN_GUIDE.md`).

READ-API GAPS the spec screens need but that do NOT exist yet (build read-only,
to the spec, mirroring the M4 recon read views - seam (a) untouched):
- ~~**Master Payout (spec screen 5): NO list/detail API.**~~ DONE (session 14):
  `/api/payouts/` list + `/api/payouts/<id>/` detail (core/payouts.py +
  serializers/views), read-only over the engine's output, seam (a) untouched.
- **Dashboard (screen 2): NO aggregate API** for the KPI tiles / charts /
  "needs attention".
- **Audit Log (13): NO read API** over AuditLog. Partners (10), Calc Config (14),
  Users&Roles (12): models exist, admin only, no API. M6-M10 outputs (8/9/11)
  not built.
- ALREADY backed: Rate Grids (M2), Reconciliation (M4), Approvals (M5),
  Business Closure/Ingestion (M1).

## 4. Slicing (one sprint per chat - the UI is many screens)

Do NOT attempt all 14 screens in one chat. Recommended FIRST S6 slice:
1. Scaffold React + TS (Vite) under `frontend/`; the persistent `AppShell` =
   the global shell from UI_STRUCTURE section "Global shell" (collapsible left
   sidebar groups + top bar: cycle selector, search, theme toggle, user menu),
   skinned to the design. Client router swaps only the content pane. Do NOT
   port the `.dc.html` runtime (support.js / <x-dc>) - reimplement natively.
2. Prove the stack end-to-end with the ONE screen that is both spec'd AND fully
   backed today: **Rate Grids** (M2) - list versions, detail table, states -
   wired to `/api/grids/`. Content from UI_STRUCTURE screen 4; look from the
   Rate Grids prototype.
3. Then, per later sprints: build each remaining spec screen + the read-only
   API it needs (Master Payout list API + screen first - it is the primary
   workspace and the #1 gap).
KICKOFF DECISION D1: confirm this first slice (shell + Rate Grids) vs a
different first screen. Do not silently pick a huge scope.

## 5. Non-negotiable UI rules (docs/UX_PRINCIPLES.md + UI_STRUCTURE guardrails)

- High-fidelity, aesthetic, ONE design-token system, ONE icon set, every state
  designed (empty/loading-skeleton/error - errors say what + how to fix).
- Status UNMISSABLE via redundant cues (icon + label + shape), never colour
  alone. The row "state" is COMPOSITE: CommissionStatus (CALCULATED/HOLD/
  APPROVED/REJECTED) x MatchResult (MATCHED/MISMATCH/NOT_FOUND) x approval
  current_step - all single-source enums the UI IMPORTS, never redeclares.
- Never render a fabricated number; held -> dash + reason. Money = INR, paise
  kept, lakh/crore grouping, right-aligned tabular figures. Render the rupee
  glyph via `Intl.NumberFormat('en-IN', ...)` - NEVER literal non-ASCII bytes
  in `.ts`/`.tsx` (preship ASCII gate applies to the real React source; only
  `design-reference/` is exempt).
- Role-gated (Admin/Operations/Finance/Viewer); irreversible/external actions
  staged behind confirmation. Accessible (WCAG AA, keyboard tables, visible
  focus, reduced-motion), light + dark.

## 6. Gates + DoD

- If a read API is built: `python scripts/preship.py` FULL = 0; engine md5
  unchanged (paste before/after); makemigrations --check clean; tests mirror
  the M4 recon read views.
- The React app has its own toolchain - stand up its lint/typecheck/build and
  RUN it (paste output); wire it into the turn-end gate when it exists. A UI
  claim needs the screen RENDERED + visually verified (see the verify-in-browser
  standing rule), not just "it compiles".
- DEFINITION_OF_DONE 5 steps; WORKLOG session entry; update this plan's status.

## 7. Out of scope / deferred

- The engine re-bless (blocked on finance), S5 outputs (M6/M7), M8 notifications
  - separate sprints. This sprint builds UI + only the read-only endpoints its
  screens need, never the full M6-M10 API surface in one go.
