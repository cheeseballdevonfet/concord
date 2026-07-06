# Sprint plan - UI FEATURE/DATA RECONCILIATION SPIKE

> Executor brief for a FRESH chat. NOT a screen-building sprint and NOT a
> visual restyle. The design handoff's VISUAL composition + palette are LOCKED
> (production-UI target, Tanish's session-11 directive - replicate exactly,
> never restyle). This spike reconciles the handoff's FEATURE + DATA layer
> against the proposal-built backend: for every screen, pin down WHAT it must
> show and HOW it wires to the REAL DRF API (which now includes M4 recon + M5
> approvals). Output is an updated, current conformance spec + a ranked
> backend read-API gap list that S6 builds against - so screens are built to a
> locked contract, not a stale picture. One sprint per chat. Read WORKLOG
> section 0 + git log -3 FIRST.
>
> WHY THIS SPRINT NOW: the engine re-bless (higher leverage) is BLOCKED on
> Pooja's tier reply; S5 outputs are soft-gated on it (they consume blessed
> figures). This spike has ZERO finance dependency and is the necessary prep
> before ANY S6 screen is built (UX charter: lock the design + data contract
> before building screens). It also refreshes a conformance tracker that has
> gone STALE (it predates M4 + M5).

## 0. Drift stamp + first step

- Authored 2026-07-06 at HEAD **036778a** (session 12; S4 approvals shipped).
- FIRST executor step, before anything else:
  `git log --oneline -5` and re-read the NEWEST WORKLOG session entry. If a
  sprint landed after 036778a, the API surface / screens moved - re-audit
  before trusting section 3 below.
- Confirm the live API surface yourself (do not trust this prose):
  `python -c "from django.urls import get_resolver"` is overkill - just read
  `backend/core/urls.py`. This plan's gap list is a CLAIM until re-verified
  against that file.

## 1. Seam posture (RE-CONFIRM at session start)

- **Seam (a) blessed calc logic: NOT TOUCHED.** This spike reads specs + code
  and writes DOCS; it computes nothing. If the optional read-API stretch (D3)
  is taken, it exposes ALREADY-computed CommissionRecord fields read-only and
  recomputes nothing - engine.py stays byte-identical (record md5 before/after
  if any code is written: 772A22713BEE94DDBA8A30CCAD90B305).
- **Seam (b) external sends: NOT TOUCHED.** No email/MIS/invoice. Nothing sent.
- **Seam (c) real commission data: NOT TOUCHED.** Analysis + docs; any code is
  exercised on synthetic fixtures only.
- No seam sign-off is required. If any step would touch one, STOP.

## 2. What the spike delivers (the WHAT)

The authority rule (frontend/README.md): PROPOSAL is the WHAT; the backend is
built to it; the UI's VISUAL language is adopted from the handoff, its
DOMAIN/DATA assumptions are corrected to the proposal-built system. This spike
produces the corrected data layer as three artifacts:

1. **Per-screen data contract** (the core deliverable) - for each of the 14
   screens in `docs/UI_STRUCTURE.md`, a table mapping every displayed
   field/tile/action to: the DRF endpoint + field that feeds it TODAY, or
   "GAP: needs <endpoint/field>" if nothing backs it yet. Money/units/status
   corrections from the conformance tracker fold in here.
2. **Refreshed conformance tracker** - update `frontend/README.md` (the
   "Queued" divergences + "What backs each screen today" are STALE: they say
   only health/ingestion/grids exist, but M4 recon (`/api/recon/*`) and M5
   approvals (`/api/approvals/*`) now exist). Move resolved items to
   "Corrected"; re-state what is now backed vs still a gap.
3. **Ranked backend read-API gap list** - the read endpoints S6 needs that do
   NOT exist yet (see section 3), ranked by which screens they unblock, each
   noted as a follow-on BUILD sprint (this spike specs them; it does not have
   to build them - see D3).

## 3. Current state - what EXISTS vs the 14 screens (verify at session start)

BACKEND API SURFACE (backend/core/urls.py at 036778a):
- `GET /api/health/`
- M1 ingestion: `/api/ingestion/upload/`, `/batches/<pk>/`, `/batches/<pk>/consolidate/`
- M2 grids: `/api/grids/`, `/grids/upload/`, `/grids/resolve/`
- M4 recon: `/api/recon/upload/`, `/runs/`, `/runs/<pk>/`, `/holds/`, `/items/<pk>/release/`
- M5 approvals: `/api/approvals/queue/?step=`, `/records/<pk>/submit|history|decide/`

HANDOFF PROTOTYPES (frontend/design-reference/prototypes/, LOCKED visual):
- Dashboard, Master Payout, Rate Grids (3 of the 14 screens). Consult
  `frontend/design-reference/UI_INVENTORY.md` + `README.md` (screen specs +
  data contract) + `DESIGN_GUIDE.md` (tokens) - the visual source of truth.

THE HEADLINE GAPS (verify + expand; each is a screen the spec requires):
- **Master Payout (screen 5, the PRIMARY workspace) has NO backing list API.**
  There is no endpoint that lists CommissionRecords with their derivation.
  This is the #1 read-API gap. (M3 records exist in the DB; nothing serves them.)
- **Dashboard (screen 2) has no aggregate endpoint** - KPI tiles + charts +
  "needs attention" have nothing to read; all hardcoded in the prototype.
- **Reconciliation (screen 6) is NOW backed** (`/api/recon/*`) but has NO
  designed screen (not in the 3 prototypes) - design + data contract both needed.
- **Approvals (screen 7) is NOW backed** (`/api/approvals/*`) but has NO
  designed screen - the chain stepper / queue / decide+edit UI is unspecified
  visually; the data contract exists in the S4 endpoints.
- **Audit Log (13), Partners (10), Calc Config (14), Users&Roles (12),
  Reports&MIS (9), Partner MIS&Invoices (8), Notifications (11), Business
  Closure (3), Login (1)** - map each: backed / partially / not-built. (Audit
  data exists via AuditLog but has no read endpoint; Partners/CalcConfig exist
  as models with admin only, no API; M6-M10 outputs not built.)

## 4. Method (per-screen, repeatable)

For each screen 1-14 in UI_STRUCTURE.md, in that order:
1. Read its UI_STRUCTURE DATA + COMPONENTS + STATES spec.
2. If it has a handoff prototype, open the `.dc.html` + the design-reference
   README data contract for it; list what the prototype SHOWS.
3. Cross-check every field/tile/action against backend/core/{urls,views,
   serializers,models}.py: what endpoint+field feeds it, or GAP.
4. Fold in the proposal authority rule: where the prototype's DATA diverges
   from the proposal-built system (units, GST conditionality, status
   composite, paise, motor HOLD, banding), record the CORRECTION (not a
   restyle - the visual stays).
5. Emit the per-screen contract rows + any new gap.

NO SILENT WRONG PAYOUT applies to the UI spec too: every held/unresolved
figure must be specced to render a dash + reason, never a zero/guess; status
must be the COMPOSITE (CommissionStatus x MatchResult x approval step), not a
single flattened field.

## 5. BLOCKING design decisions - settle at KICKOFF, do not guess

- **D1 - sample data: honest vs dressed.** The prototype footers claim "128
  policies / 79-42-7" over a 9-row seed. Decide the spike's stance: spec an
  HONEST self-consistent sample (counts match rows) as the S6 rule, or allow a
  dressed marketing mock on the Dashboard only. RECOMMEND: honest everywhere;
  a review tool that lies about its own counts erodes the NO-SILENT-WRONG-
  PAYOUT trust the whole product sells.
- **D2 - status model surface.** Confirm the composite status the UI shows =
  CommissionStatus (CALCULATED/HOLD/APPROVED/REJECTED - note REJECTED is NEW
  this-shipped S4) x reconciliation MatchResult (MATCHED/MISMATCH/NOT_FOUND) x
  approval current_step. RECOMMEND: one derived "state" chip per row with
  redundant cue (icon+label+shape), specced from those three fields; the S4
  REJECTED + current_step MUST appear in the contract (they did not exist when
  the tracker was last written).
- **D3 - does this spike BUILD the Master Payout read API, or only spec it?**
  The #1 gap is a read-only CommissionRecord list/detail endpoint (serves
  already-computed fields; seam (a) untouched; fixtures-tested). RECOMMEND:
  SPEC it here (contract + serializer shape) and BUILD it in the immediately
  following sprint, to keep this spike analysis-only and low-risk. If the
  executor has budget and Tanish agrees, building the read-only list+detail
  endpoint (mirroring the M4 recon read views) is a legitimate in-scope
  stretch - it is unblocked and every downstream screen needs it. Decide at
  kickoff; do not silently expand scope mid-sprint.

## 6. FULL-CHAIN propagation (per CLAUDE.md)

- Any status/label the spec introduces must cover ALL of CommissionStatus
  (incl. REJECTED), MatchResult, HoldState, ApprovalStep - the single-source
  choice sets. The contract must state which enum backs each UI label so the
  React build imports, never redeclares.
- If D3's read API is built: new serializer/view/url + tests mirroring the M4
  recon read surfaces; engine.py byte-identical; add to the codebase map.

## 7. Deliverables + gates + DoD

- `docs/UI_DATA_CONTRACT.md` (NEW) - the per-screen contract (section 2.1).
- `frontend/README.md` - refreshed conformance tracker (section 2.2).
- If D3 built: the read API + tests; `python scripts/preship.py` FULL = 0
  failed; engine md5 unchanged; makemigrations --check clean.
- If docs-only: `python scripts/preship.py` FULL = 0 (ascii/syntax gates over
  the new docs; the behavior suite is unchanged). Paste the summary.
- DEFINITION_OF_DONE 5 steps; WORKLOG session entry; update this plan's status.

## 8. Out of scope / deferred (do NOT build here)

- Scaffolding the React app (no package.json/src) - that is the first S6 build
  step, AFTER this contract + a signed-off high-fidelity mockup.
- Any visual restyle of the locked handoff (composition + palette are FROZEN).
- M6/M7 outputs, M8 notifications, the engine re-bless - separate sprints.
- Building every gap endpoint - this spike SPECS the gaps; at most it builds
  the ONE Master Payout read API (D3), never the full M6-M10 API surface.
