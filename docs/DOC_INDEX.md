# DOC_INDEX - what every project doc is, and whether it still governs

> **Extracted verbatim from CLAUDE.md, session 94 (2026-08-12).** It was 115
> lines of the root context file - a sprint-by-sprint history that is REFERENCE,
> consulted when relevant, not an instruction read every session. CLAUDE.md's own
> header asks it to stay "well under 200 lines"; it had reached 553, and this was
> the largest single block of that.
>
> Nothing here is edited. To find what a doc is, search it here. HISTORICAL docs
> are records, not instructions - never orient on them.

Reference (consult when relevant): `PROPOSAL.md` (approved spec - the WHAT),
`docs/CONFIG_BOUNDARY.md` (**GOVERNS, s98** - the written test for what
becomes versioned config and what must stay code, plus the inventory of
code-resident decisions and the ranked candidates; read it BEFORE proposing to
make anything configurable, and note its rule that a REFUSAL is never
config. PARKED pending the team's approval - nothing in it is built),
`docs/RULES.md` (incident-derived rules), `docs/DEVELOPMENT_NOTES.md`
(tooling quirks), `docs/LESSONS_FROM_SHIPS.md` (ship lessons + pre-ship
checklist), `docs/UX_PRINCIPLES.md` (the end-user finish bar - read before
ANY user-facing build task), `docs/MOCKUP_SPEC_PROTOCOL.md` (the mockup
workflow - I write the feature/structure/state SPEC, Claude Design applies the
locked look, the user signs off, I wire it back from production components;
specs live in `docs/mockup-specs/`; the paste-ready operating prompt for any
UI chat is `docs/LEGO_UI_PROMPT.md`, portable edition beside it), `docs/UI_STRUCTURE.md` (screens + per-screen
content spec - the WHAT of the UI), `docs/SPRINT_1_PLAN.md` (executor brief
for the calc-engine sprint), `docs/SPRINT_ENGINE_REBLESS_PLAN.md` (executor
brief - DONE session 20: the DESIGN-FIRST re-bless landed the candidate formula
[drop tier + config-derived /(1+gst%)] RED->GREEN behind golden fixtures ONLY +
retired tier_pct_used full-chain, NO freeze/load/enum-flip; HISTORICAL now),
`docs/RATE_GRID_MODEL_DESIGN.md` (the D2 spec - dimensional grid data-model +
one resolver + precedence + HOLD taxonomy + per-product dimensions; BUILT
session 22: models.py D2 section + `core/rate_resolver.py` + tests, NO grid
loaded/blessed/frozen and NO production caller - the load/bless sprint stays
finance-gated, seam (a); loader preconditions = WORKLOG GAP-S2i),
`docs/SPRINT_PREBLESS_GROUNDWORK_PLAN.md` (executor brief for the
parallel-track groundwork sprint - DONE session 25: S-1..S-6 landed
(Policy vehicle_type/ppt + ingestion capture, motor basis matrix config,
Excel->D2 loader + GAP-S2i lint + independent proof oracle + the
real-book DRY-RUN report docs/GRID_DRYRUN_LINT_2026-07-14.md,
transaction-type normaliser, TDS label decouple, effective-dated
PartnerSlabAssignment); NO grid loaded, engine byte-identical;
HISTORICAL now),
`docs/SPRINT_UNBLOCKED_OMNIBUS_PLAN.md` (executor brief for the unblocked
omnibus sprint - IN PROGRESS across chats (WORKLOG s26/s27/s28/s29): U-1..U-8 +
U-4-part-2a BUILT + committed (engine byte-identical); U-6 Calc Config
DONE s27 (GAP-S1e/S1f closed-at-entry); U-7 Users & Roles DONE s28 (the FIRST
Admin-only screen; permissions matrix derived from the gates); U-8 Notifications
DONE s29 (in-app feed + send log over a new Notification model; emit sites in
recon/ingestion/approvals - the M8 TODO closed; STAGED-only, NO dispatch, seam
(b) by construction). U-9 Reports & MIS DONE s31 (six BRD reports + openpyxl
exports + the /reports screen; reports.py/reports_export.py read payouts+dashboard,
NOT engine; totals summed in Python; Recovery renders BLOCKED per GAP-S5a; engine
byte-identical, exports = K-2 internal artifacts). U-10 Partner MIS+Invoices
DONE s33 - THE OMNIBUS IS COMPLETE (every spec'd screen U-1..U-10 is built).
The last U-4 slice (MIS column-mapping EDITOR UI) is DONE s36 as DR-1b:
/mis-mappings, the FIRST Mockup-Spec-Protocol screen (+ read-only
`/api/insurers/`). A 2026-07-14 stakeholder demo added a NEW
product-layer scope - partner-> company billing / partner PORTAL+KYC /
accounting LEDGER / cancellation CLAWBACK - captured for a follow-up brief
(WORKLOG s26 + demo-remarks memory). WHAT'S NEXT after the omnibus is planned
in docs/SPRINT_ROADMAP_POST_DOMAIN_REVIEW.md),
`docs/SPRINT_ROADMAP_POST_DOMAIN_REVIEW.md` (post domain-review sprint queue,
planned s34 off correspondence/2026-07-15-domain-review-ANSWER-LOG.md: the
no-seam DR-1..DR-5 buildable queue [recon hardening / audit broadening / vendor
sync / de-dup+customer / approval segregation] + gating decisions D-1..D-4 +
the vendor-API sample A-1; then the finance-gated BLESS sprint, then the
mockup-gated product layer E1-E7. Formula core CONFIRMED; OQ-15 a/c/d + OQ-11
answered; a rounding CONFLICT [D-1] opened. DR-1 DONE s35/s36 + DR-1c on-disk
formats s40 [misfile.py byte-sniff: TSV-as-.xls + CSV import; all six real
statements dry-parse]; DR-2 DONE s37
[override reason mandatory + full event-set surfaced; calc-run audit = a
bless-sprint requirement]; s37 also seeded the TATA AIG MIS mappings off the
new real statement - a FIFTH insurer format, docs/INSURER_MIS_FORMATS.md 2b.
RE-PLANNED s61 [2026-08-03, Pooja's answer mail closed EVERY finance gate]:
the LIVE queue is THE READY QUEUE at the top of that doc - 1 BLESS DONE s62
[docs/SPRINT_BLESS_PLAN.md, HISTORICAL: July books loaded md5-pinned under
the s62 seam-(a)+(c) sign-off, DISPLAYED = per-CELL-format rendering (the
"integer percent" gloss was evidence-corrected), D2 resolver + GAP-S1h wired,
686 cells proven to the paise, engine region FROZEN, sign-off package FILLED
untracked awaiting Tanish's send; LOCAL DB only - the hosted act + run site
are separate], 2 PARTNER LOAD DONE s63
[docs/SPRINT_PARTNER_LOAD_PLAN.md, HISTORICAL: segments->TRAVEL + gstin
full-chain + GSTIN-prefix state decode + the real 72 COMMITTED to the LOCAL
master under the s63 seam-(c) green-flag incl. the explicit SAAS line, slabs
56xTYPE_1/16xTYPE_2 audited; S-4 aliases + S-5 hosted-demo acts remain op
items], 3 ADVICE FOOT DONE s65
[docs/SPRINT_ADVICE_FOOT_PLAN.md, HISTORICAL: the outbound documents foot
via an explicit signed rounding_adjustment line (advice vertical identity +
MIS totals-row cross-foot; one-paisa-per-row bound -> LOUD 400; net is the
anchor, never adjusted; engine byte-identical)], 4 RUN-SITE
[docs/SPRINT_RUN_SITE_PLAN.md, BUILT s64: the calc-run site + the DR-2
calc-run audit + the name->grid-token mapping MECHANISM; the three GATED
acts (July re-load for the SME dim flip / real mapping pairs / the first
real run) are all UNTAKEN and the run also awaits a real closure book],
5 E7 HOLD SIDE DONE s66 [docs/SPRINT_E7_5050_PLAN.md section 8: the 50/50
HEALTH renewal hold derives at batch generation (CommissionHold +
payout_holds.py; half of GROSS, GST/TDS on the paid half; renewal-only
composition; missing pct = LOUD refusal); RELEASE unbuilt pending Rashi's
Q2 answers; gated acts untaken (real-DB pct append / first real
generate)], 6 HOSTED-REAL BUILD DONE s67
[docs/SPRINT_HOSTED_REAL_PLAN.md + docs/HOSTED_REAL_RUNBOOK.md: seed off
the hosted boot path + real-data refusal, bootstrap_users, the
retire_dev_fixtures archive/cleanup act, hosted hardening; acts 1-5
EXECUTED s68 (runbook EXECUTION STATUS block + WORKLOG s68 = the
record); act 6 = the named NEXT SPRINT, docs/SPRINT_JULY_CYCLE_PLAN.md
(gated on the closure book + DB durability)]),
`docs/SPRINT_S4_APPROVALS_PLAN.md` (executor
brief for the S4 approval-workflow + audit sprint - DONE session 12),
`docs/SPRINT_S6_UI_PLAN.md` (executor brief for the S6 React UI build -
design = LOOK only, spec = ALL content, no seam touched; slices done:
Rate Grids s13, Master Payout s14, Dashboard s15),
`docs/SPRINT_APPROVALS_UI_PLAN.md` (executor brief for the Approvals screen
(M5 UI) - the FIRST write-from-UI screen; DONE session 16: sign-off flow
(APPROVE/REJECT/SEND_BACK) wired to the built decide endpoint, EDIT money-
override deferred to slice 2), `docs/SPRINT_RECON_UI_PLAN.md` (executor brief
for the Reconciliation screen (M4 UI) - DONE session 17: import an
insurer MIS + the reconciliation table + the cross-cycle hold/carry-forward
queue with a release action; the FIRST file-upload-from-UI; no seam touched -
recon reads CommissionRecord, never computes a payout, the M8 notify stays a
hook), `docs/SPRINT_AUDIT_UI_PLAN.md` (executor brief for the Audit Log screen
(M10 UI) - DONE session 18: a read-only, filterable, paginated append-only
compliance timeline over models.AuditLog, Admin/Finance view-gated; NO seam +
NO write; the s18 scope-honesty note [approvals-only] was CLOSED by U-2
[writers broadened to ingestion/recon/grid/config, tests_audit_coverage] +
DR-2 s37 [every production action surfaced with authored labels; EDIT money
override now REQUIRES a reason, recorded on the audit row; calc-run audit =
a bless-sprint requirement, no run site exists]),
`frontend/README.md` (frontend orientation + the design-handoff
conformance tracker - read before any UI build task).

## The s105 trust-and-fix work (2026-08-28) - READ THIS ORDER

Registered here because both docs below were written the same day and they
OVERLAP; without this note a future session cannot tell which one governs.

1. **`docs/SPRINT_TRUST_AND_FIX_PLAN.md` - GOVERNS. This is the sprint
   brief; open this first.** Written after an independent seven-agent
   adversarial sweep graded my own claims (`wf_84a37f50-205`). Every item
   carries three gates: GATE 1 prove the defect by EXECUTING production code
   with a CONTROL - and if it cannot be reproduced, DROP the item rather than
   build it; GATE 2 fix; GATE 3 re-run gate 1's probe UNCHANGED and show it
   flip. Its section 2 is a DELETE list (U-06 as originally stated, the
   'file-format trap', and motor-is-client-blocked are all NOT REAL). Its
   section 3 is the build list, ordered. **Item 3g (ALIAS-DECLARE-1) is
   DONE as of s106**, and executing its premise refuted two of the plan's
   own claims - the correction is written into 3g itself. The other five
   items still have NO probe: their specs are intent, not evidence.
2. **`docs/probes/s106/` - the executable half of that plan.** THREE probes,
   both **GREEN (exit 0)** since the s106 fix; each was RED before it and
   each carries a built-in CONTROL that makes it exit 2 with
   `*** PROBE BROKEN ***` rather than report a finding it cannot
   discriminate. Re-run them instead of trusting any prose about that
   defect.
   - `alias_declare_probe.py` - READ-ONLY. Diffs the live
     `MEMBERSHIP_ALIAS_ADDED` audit trail against `grid_name_maps.PAIRS`.
     Was RED naming 18 undeclared entries across two months.
   - `gate_truth_probe.py` - GATE-TRUTH-1. Makes a docs-only change and
     demands the run SAY it re-proved nothing, with a CONTROL that runs a
     baseline carrying real behavioural change and demands it NOT claim
     vacuity. Refuses a dirty tree (it creates its own scratch file).
     Slow on purpose: it runs the real preship and the real red proof.
   - `book_load_loss_probe.py` - tests the PREMISE the first one cannot:
     it loads the same books at the next month on a **sandbox copy**, runs
     the documented recovery, and re-resolves real policies through the
     production resolver. It WRITES, so it refuses `backend/db.sqlite3`
     and re-asserts the connection path after Django starts; pass it a
     copy with `--db`. `sandbox_settings.py` beside it is how that
     redirection is done safely.
3. **`docs/SPRINT_UNBLOCKED_QUEUE.md` - PARTLY SUPERSEDED; reference only.**
   Still the best detail on RECON-1 (the per-insurer MIS column mapping),
   MOTOR's five gates, and the operability items (CI, the frontend gate, the
   cycle selector, the audit-register remediation field). But its ORDERING
   and several of its claims were overtaken the same day - it was corrected
   three times in place and its section 8 is the running list of what was
   wrong. **Do not take an ordering or a motor/recon figure from it without
   checking section 8 and the TRUST_AND_FIX plan first.** The two
   known-stale spots left in it as DOC-TRUTH-1's first test cases were
   WORKED 2026-08-29, and the result is worth more than the fixes:
   - the 'grid answer' parenthetical WAS a retired claim. Registered
     in `scripts/doc_consistency.py`, and registering it exposed a
     FALSE NEGATIVE in the checker - a correction marker two lines
     away, about a different claim, was shielding it. The correction
     window is now paragraph-scoped. Proximity is not aboutness.
   - the 116-vs-107 'mismatch' was NOT a mismatch. Both numbers are
     right for different populations (all motor records vs those with
     a July issue date). The checker cannot catch this class and was
     not stretched to; section 4A now says what each one counts.
   - a THIRD stale spot turned up while working them: 'the three
     gates, all ours', which D-03 corrected to FIVE. Registered, and
     it is the one the checker caught first.

Live state for all of it is the WORKLOG as always: the session-105 entries
(the planning entry plus follow-ons 2, 3, 4 and 5) record what was found,
what was wrong and what was corrected, in order.
