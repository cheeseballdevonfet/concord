# Concord - Frontend

The end-user web UI for the Concord commission platform. It consumes the
Django + DRF API in `../backend` and renders every figure with its provenance
(NO SILENT WRONG PAYOUT: a held/unresolved record shows a dash + reason, never
a guessed number).

Stack (locked, CLAUDE.md + docs/UX_PRINCIPLES.md): **React + TypeScript**; the
dense worksheet grid is slated for **AG Grid**; SQLite/Postgres-backed API.

## Status (2026-07-06)

- The **React + TS application is NOT yet scaffolded.** No `package.json`,
  `src/`, or build yet.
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
  (later) the React + TS app: package.json, src/, ...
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
- **Motor -> HOLD** (Master Payout). Removed fabricated computed motor payouts
  (MOT-88132 "reconciled", MOT-88190 "mismatch"); motor is HOLD platform-wide
  until finance signs off the OD/TP basis matrix (OQ-8). All three motor rows
  now behave consistently.

### Queued

- **GST is conditional.** Prototype applies `gross x 18%` on every row; the
  engine gates GST on `partner.gst_registered` (non-registered -> 0.00). Add a
  `gst_registered` flag; never recompute money client-side.
- **Units: percent, not fractions.** Prototype uses 0.12 / 0.70 / 0.18; the
  engine + config store PERCENT units (12 / 70 / 18). Convert at the API
  boundary (100x offset otherwise).
- **Money precision: keep paise.** Engine quantizes to paise and re-sums
  exactly; the contract's "integer rupees" drops them.
- **Status is composite.** Single `reconciled|hold|mismatch` = CommissionStatus
  (CALCULATED/HOLD/APPROVED) x reconciliation MatchResult (MATCHED/MISMATCH/
  NOT_FOUND) x approval step. Add APPROVED and NOT_FOUND (pending/awaiting-MIS);
  `reconciled`/`mismatch` cannot populate until M4 reconciliation is built.
- **RateGrid is flat cells, not a document.** Backend has product/segment/
  insurer/partner_type/band/rate/effective_month cells; the grid "document"
  (id/version/status/effectiveTo/history) must be synthesized over them, and
  only the `active` lifecycle state exists today.
- **Banding + "Any insurer" are not functional yet.** The resolver ignores
  `sum_insured_band` (GAP-S2c) and matches insurer by exact string; banded and
  catch-all rows currently route to HOLD, not the clean rate shown.
- **Self-consistent sample.** Footers say "128 policies / 79-42-7" over a
  9-row seed; decide honest vs dressed mock.
- **Dashboard is all hardcoded.** Fold held motor into aggregates; fix the
  "product mix" label (it is a trend line); add the missing
  `prefers-reduced-motion` guard; migrate 4px -> 8px card radius.
- **Login + role-gated shell absent.** Handoff has no Login and one hardcoded
  Finance persona; our spec is role-gated (Admin/Operations/Finance/Viewer).

## What backs each screen today

Only `GET /api/health`, `/api/ingestion/*`, and `/api/grids/*` exist. There is
NO endpoint that runs the engine, lists commission records, or aggregates a
dashboard (M4-M7 not built). **Rate Grids is the only screen both designed and
backend-ready.** Master Payout needs a new thin read API over the engine;
Dashboard aggregates modules that do not exist yet.

Full review: see the session-9 entry in `../docs/WORKLOG.md`. Design system
details: `design-reference/DESIGN_GUIDE.md`. UX finish bar:
`../docs/UX_PRINCIPLES.md`. Screen IA: `../docs/UI_STRUCTURE.md`.
