"""Phase E: append the phase's findings records to FINDINGS.jsonl.

APPEND-ONLY writer for the audit log. Idempotent: an id already present in
the log is skipped, never rewritten. Every record was authored from probe
output pasted in this session (phaseE_e1_silent / e3e4_endpoints / e5_guards /
e2_audit); scripts/audit_log.py --validate is the gate.

Usage:  .venv\\Scripts\\python docs/audit-2026-08/probes/phaseE_append_findings.py
        [--dry-run PATH]   # write the drafts to PATH instead of the real log
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
LOG = ROOT / "docs" / "audit-2026-08" / "FINDINGS.jsonl"
SESSION = "audit phase E, 2026-08-11"

R = []


def rec(**kw):
    base = dict(phase="E", supersedes=None, session=SESSION)
    base.update(kw)
    R.append(base)


# ---------------------------------------------------------------------------
# E1 - the silent-failure sweep
# ---------------------------------------------------------------------------

rec(
    id="AUD-E1-001", area="E1 silent-failure sweep",
    title=("the money path REFUSES, it does not guess: across engine / "
           "rate_resolver / payout_holds every missing, ambiguous or "
           "unrecognised input routes to HOLD or a LOUD error - the two "
           "leads that looked like silent full-pay are both closed by an "
           "upstream gate"),
    severity="INFO", verdict="REFUTED", confidence="OBSERVED",
    claim_under_test=("SPRINT_SYSTEM_AUDIT_PLAN.md E1: 'enumerate EVERY point "
                      "where a missing/ambiguous/unrecognised input could "
                      "produce a NUMBER instead of a HOLD ... prove it by "
                      "running it' - the suspicion that NO SILENT WRONG "
                      "PAYOUT is stated not enforced"),
    method=("A 10-agent enumeration read all six modules; the load-bearing "
            "non-HOLD points were then RUN on a byte-copy of db.sqlite3 "
            "(phaseE_e1_silent.py). Two candidate silent-full-pay leads were "
            "chased to their source: (a) payout_holds pays an unrecognised "
            "renewal SPELLING full - refuted by running the engine gate; "
            "(b) resolve_config picks silently on an effective_month tie - "
            "refuted by the DB constraint."),
    evidence=("(a) normalize_transaction_type('Renewals')=None, ('Top Up')="
              "None; engine.calculate_for_policy on a HEALTH policy with "
              "plan_type='Renewals' -> status=HOLD reason=\"Unrecognised "
              "transaction/plan type 'Renewals' ...(GAP-S1h)\" (engine.py:251)"
              " - so it is NEVER a payable 50/50 candidate; the payout-layer "
              "'paid full' path needs a RECOGNISED non-renewal token "
              "(FRESH/PORT/CODE_CHANGE), which IS correctly non-renewal. "
              "(b) CalcConfig._meta.constraints = "
              "['uniq_active_calcconfig_version_key', "
              "'calcconfig_value_non_negative'] (models.py:518-527): a "
              "partial-unique on (key,qualifier,effective_month) WHERE NOT "
              "archived makes two ACTIVE same-month rows unreachable via any "
              "ORM write. real db md5 1c0e8e2f0e1cb974ad19b030fed64735 "
              "unchanged before==after."),
    second_derivation=("the engine HOLD gates (engine.py:241 motor / 251 "
                       "tx-type / 266 no-date / 271 net<0 / 282 no-TDS / 289 "
                       "no-GST / 299 negative-pct) and the resolver's "
                       "categorized HOLDs (rate_resolver.py: 313 unrecognised "
                       "token, 214 no-band, 277 ambiguous membership, 630 "
                       "named-cell guard, 637 tie) were read line-by-line "
                       "against the run output - the only non-HOLD numeric "
                       "outputs on a missing/odd input are the DESIGNED zeros "
                       "(code-change NIL, 0-rate cell) covered by AUD-E1-002 "
                       "and AUD-B4-001."),
    finding=("the seam-(a) modules carry no silent-wrong-payout path for a "
             "real input: unrecognised/ambiguous/missing always HOLDs or "
             "raises. The two specific leads are refuted - an unrecognised "
             "renewal spelling is held at the engine before the payout layer "
             "sees it, and the config-tie ambiguity is forbidden by a DB "
             "constraint."),
    impact=("confirms the platform's core risk mitigation holds on the code "
            "paths audited; the residual silent-number surfaces are the "
            "designed zeros (AUD-E1-002) and the pre-engine ingestion "
            "coercions (AUD-E1-003), not the money engine."),
    money_at_risk="none",
    production_path=("yes - calculate_for_policy is the production compute "
                     "entry; the run used the real function on a real policy "
                     "row (only the in-memory plan_type was varied to probe "
                     "the gate, stated as such)."),
    repro=(".venv\\Scripts\\python docs/audit-2026-08/probes/"
           "phaseE_e1_silent.py"),
    owner="us",
    fix_sketch="none - the refutation stands; no change.",
)

rec(
    id="AUD-E1-002", area="E1 silent-failure sweep",
    title=("a resolved rate of 0 AND a net_premium of exactly 0 both compute "
           "an all-zero CALCULATED record - the zero-rupee-that-looks-"
           "finished class at its ENGINE source, feeding AUD-D1-008"),
    severity="MONEY", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=("AUD-B4-001 (a resolved 0-rate -> CALCULATED 0.00) + "
                      "AUD-D1-008 (documents render/generate a Rs 0.00 advice "
                      "on an all-zero scope) - E1 was tasked to find the "
                      "source in engine.py"),
    method=("Ran the blessed back-half on a zero base and inspected the net "
            "gate boolean at engine.py:271 (phaseE_e1_silent.py E1-B)."),
    evidence=("engine.compute_amounts(net=0, rate=20, tds=2, gst=18, "
              "reg=True) = {gross_referral:'0.00', gst_amount:'0.00', "
              "final_referral:'0.00', tds_amount:'0.00', net_payable:'0.00'}. "
              "The gate 'if policy.net_premium is None or policy.net_premium "
              "< 0' (engine.py:271) fires for None and -1 but NOT for "
              "Decimal('0'): net=None->True, net=-1->True, net=0->False. So a "
              "policy with net_premium 0 (and a recognised tx + resolvable "
              "rate) stores gross/gst/tds/final/net all 0.00 at status "
              "CALCULATED with an empty hold_reason - a finished-looking nil "
              "payout, exactly as a resolved 0-rate cell does."),
    second_derivation=("the same all-zero CALCULATED shape was RUN from a "
                       "different input by AUD-B4-001 (a resolved 0-rate cell "
                       "on the 2026-07 seed cycle - the END-TO-END stored "
                       "CALCULATED 0.00 record is OBSERVED there); here the "
                       "gate boolean and the pure back-half are OBSERVED "
                       "directly and the net=0 store is the composition of "
                       "the two (this probe found no policy that "
                       "calculate_for_policy CALCULATES on the copy, so the "
                       "end-to-end net=0 store is derived from those two "
                       "observed facts, observed end-to-end in the sibling). "
                       "zero_sweep.py is the only surfacing mechanism and it "
                       "is a report nobody must open (AUD-B4-001)."),
    finding=("net_premium == 0 is treated as a valid base, not a data "
             "error; combined with the resolved-0-rate path (AUD-B4-001) "
             "these are the two engine sources of the zero-rupee record. The "
             "document layer's empty-guards test zero PAYABLE POLICIES not "
             "zero RUPEES (AUD-D1-008), so such a record renders and can even "
             "generate a Rs 0.00 advice."),
    impact=("a silent underpayment/nil that looks finished. Latent today: 0 "
            "real-cycle CommissionRecords exist (nothing prices), so no "
            "stored zero-rupee record exists yet; it becomes reachable the "
            "day the July book prices a 0-base or 0-rate row."),
    money_at_risk=("Rs 0.00 per affected record by construction; the risk is "
                   "a real payout SILENTLY suppressed to nil, unbounded in "
                   "count once real records price"),
    production_path=("yes - compute_amounts is the frozen production back-"
                     "half; the gate line is the production orchestration. No "
                     "date/fixture forcing."),
    repro=(".venv\\Scripts\\python docs/audit-2026-08/probes/"
           "phaseE_e1_silent.py"),
    owner="undecided",
    fix_sketch=("decide whether net_premium==0 / resolved-rate==0 should HOLD "
                "(surface) rather than store a 0.00 CALCULATED - a seam-(a) "
                "question; and guard the document builders on zero RUPEES not "
                "zero policies (AUD-D1-008)."),
)

rec(
    id="AUD-E1-003", area="E1 silent-failure sweep",
    title=("ingestion.parse_decimal / parse_date coerce ambiguous source "
           "text into a wrong-magnitude or wrong-date VALID row with no "
           "ERROR: 'NaN' passes the required-field check as a quiet NaN, a "
           "European decimal comma reads 100x, dates are day-first only"),
    severity="CORRECTNESS", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=("workflow E1 claims (ingestion.py:180/183/85): "
                      "parse_decimal strips all commas then Decimal()s, and "
                      "parse_date tries day-first formats only"),
    method=("Ran the pure parsers on adversarial inputs "
            "(phaseE_e1_silent.py E1-A). Pure functions, no DB."),
    evidence=("parse_decimal('1,50')=Decimal('150')  [European 1.5 read as "
              "grouping -> 100x]; parse_decimal('NaN')=Decimal('NaN') and "
              "('nan')=Decimal('NaN')  [quiet NaN: it is NOT None, so it "
              "passes the required-field 'is not None' check at "
              "ingestion.py:436-437 and _sig_money's quantize propagates NaN "
              "without raising]; parse_decimal('1e3')=Decimal('1E+3'), "
              "('-500')=Decimal('-500'), ('inf')=Decimal('Infinity')  [sci "
              "notation / negatives / infinity all accepted, no sign or "
              "magnitude guard]; parse_date('04/03/2026')=2026-03-04  [a US "
              "April-3 export silently becomes 4 March; _DATE_FORMATS "
              "ingestion.py:85-86 has '%d/%m/%Y' before '%Y/%m/%d', no "
              "month-first format at all]."),
    second_derivation=("read ingestion.py:170-186 (parse_decimal: "
                       "s.replace(',','')...Decimal(s), except -> None) and "
                       ":188-205 (parse_date: for fmt in _DATE_FORMATS): the "
                       "only rejection is a total Decimal/strptime failure, "
                       "so any string Decimal/strptime ACCEPTS proceeds; a "
                       "recognised-but-wrong value is never surfaced. The "
                       "engine's net<0 gate (engine.py:271) would later HOLD "
                       "a negative, but a 100x-inflated or wrong-date VALID "
                       "row prices normally."),
    finding=("the parsers reject only what Decimal/strptime cannot read; a "
             "value they CAN read but that means something else (decimal "
             "comma, NaN, month-first date) stages VALID and consolidates "
             "into a Policy with no ERROR and no marker. NaN is the sharpest: "
             "it defeats the not-None required check and would propagate "
             "through money math."),
    impact=("a wrong Policy.net_premium magnitude or issue_date entering the "
            "money path silently. Reachability today: the real client "
            "closure files are Indian-format (day-first dates, Indian "
            "grouping) so no live instance is known - but NOTHING in the "
            "parser guards against a re-export in another locale, and a NaN "
            "cell would consolidate."),
    money_at_risk=("a mis-parsed net_premium scales the whole referral for "
                   "that row (100x on the decimal-comma case); unquantifiable "
                   "until such a cell appears - the CLASS is the finding, no "
                   "instance in the current books. SEVERITY: kept CORRECTNESS "
                   "(not MONEY) because there is NO live instance and the "
                   "path does not fire on normal real data - the real client "
                   "closure files are day-first Indian-format with Indian "
                   "grouping and no NaN cells, so a wrong figure needs a "
                   "malformed or foreign-locale re-export; this is a "
                   "robustness gap, unlike AUD-E1-002/B4-001 whose mechanism "
                   "fires on ordinary priced rows (those are MONEY)"),
    production_path=("yes - parse_decimal/parse_date are the production "
                     "ingestion coercions called on every uploaded cell; the "
                     "run used the real functions with adversarial inputs."),
    repro=(".venv\\Scripts\\python docs/audit-2026-08/probes/"
           "phaseE_e1_silent.py"),
    owner="us",
    fix_sketch=("reject a non-finite Decimal (NaN/Inf) at parse; treat a "
                "single comma with <=2 trailing digits as suspect; add an "
                "explicit source-locale/date-format contract per template "
                "rather than a silent day-first assumption."),
)

# ---------------------------------------------------------------------------
# E2 - audit-log coverage + enforcement
# ---------------------------------------------------------------------------

rec(
    id="AUD-E2-001", area="E2 audit-log coverage",
    title=("the Django admin back-door, OBSERVED and enumerated: 14 models "
           "incl. the CommissionRecord money row, PayoutBatch/Invoice "
           "totals, Partner tds_basis, ReconciliationItem hold_state, User "
           "role/password are add/change/delete-able via /admin/ with NO "
           "audit row and NO app-role gate - and hold_state release is one "
           "AUD-B7-001 did not name"),
    severity="CONTROL", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=("AUD-B7-001: 'the ONLY edit-in-place route for "
                      "Partner.tds_basis/gst_registered ... is the bare "
                      "Django admin - ungated by app roles and writing NO "
                      "audit row ... plus RateGrid/PayoutBatch/Invoice "
                      "registered bare on the adjacent lines' (a DERIVED "
                      "reading of admin.py); E2 was to confirm it by running "
                      "the real ModelAdmin permission methods and to check "
                      "for surfaces it missed"),
    method=("Enumerated add/change/delete via the REAL registered ModelAdmin "
            "instances (djadmin.site._registry.get(model).has_*_permission) "
            "with a superuser stand-in - the default has_*_permission "
            "consults Django model-perms (user.has_perm), NOT the app Role, "
            "so the stand-in makes the True/False visible; phaseE_e2_audit.py "
            "E2-B (the model list is a curated money/state set, so 14 is a "
            "FLOOR, not the whole registry)."),
    evidence=("writable (add/change/delete all True) with audited-on-write "
              "NO (14): CommissionRecord, Partner, ReconciliationItem, "
              "Policy, User, IngestionBatch, ReconciliationRun, Insurer, "
              "InsurerAlias, PartnerAlias, SourceTemplate, RateGrid "
              "(the LEGACY flat grid, distinct from the locked D2 "
              "RateGridVersion/RateGridCell), PayoutBatch, Invoice - the "
              "last three the money-carriers AUD-B7-001 already named. "
              "LOCKED (has_*_permission overridden False even for the "
              "superuser): AuditLog, Approval, CommissionHold, "
              "PaymentLedgerEntry, VendorSyncBatch (+ the D2 grid + "
              "Document). AUDITED admin write: CalcConfig only "
              "(admin.py:60-80). concord/urls.py:27 mounts "
              "path('admin/', admin.site.urls). On the real db (copy) "
              "is_staff=0 superuser=0 today - a LATENT surface."),
    second_derivation=("read admin.py: CommissionRecordAdmin (182-186), "
                       "admin.site.register(Partner/RateGrid/PayoutBatch/"
                       "Invoice) (209-212) and PolicyAdmin (173-179) define "
                       "NO has_*_permission override -> inherit Django's "
                       "default (user.has_perm) - contrast AuditLogAdmin "
                       "(28-35), ApprovalAdmin (199-206), ReadOnlyGridAdmin "
                       "(222-230) which return False for everyone. "
                       "ReconciliationItemAdmin (148-153) leaves hold_state "
                       "editable - a hold RELEASE via admin with no audit and "
                       "no RELEASE_ROLES gate, a payout-affecting write "
                       "AUD-B7-001 did not enumerate."),
    finding=("AUD-B7-001 read the same surface from the code and named five "
             "(Partner, CommissionRecord, RateGrid, PayoutBatch, Invoice); "
             "this OBSERVES it via the real ModelAdmin (14 curated models "
             "writable, a floor) and ADDS the payout-affecting one it missed "
             "- ReconciliationItem.hold_state, a hold release with no audit "
             "and no RELEASE_ROLES gate - plus the confirmation that "
             "CommissionHold/PaymentLedgerEntry/VendorSyncBatch/Document/"
             "AuditLog/Approval/D2-grid ARE correctly locked and CalcConfig "
             "is the only audited admin write."),
    impact=("any is_staff account granted the model perm (or a superuser) can "
            "hand-edit a money snapshot, a partner's TDS basis, a batch "
            "total, or RELEASE a reconciliation hold, leaving no compliance-"
            "timeline trace and bypassing every *_ROLES gate. Reachability "
            "gated by whether a staff account is ever created (0 today)."),
    money_at_risk=("none directly (a surface, not an occurrence; 0 staff "
                   "accounts today) - but the whole money snapshot, batch "
                   "totals and the recon hold state are hand-editable if one "
                   "is created"),
    production_path=("yes - the admin is mounted in production "
                     "(concord/urls.py:27); the permission enumeration is the "
                     "real ModelAdmin behaviour. is_staff=0/superuser=0 is "
                     "from the real db (read-only copy)."),
    repro=(".venv\\Scripts\\python docs/audit-2026-08/probes/"
           "phaseE_e2_audit.py"),
    owner="us",
    fix_sketch=("give the money/state models the ReadOnlyGridAdmin treatment "
                "(has_*_permission False) or an audited save_model like "
                "CalcConfig; never leave the CommissionRecord money row and "
                "ReconciliationItem.hold_state on the default admin. Sharpens "
                "AUD-B7-001 (adds hold_state + the OBSERVED enumeration); "
                "does not displace it."),
)

rec(
    id="AUD-E2-002", area="E2 audit-log coverage",
    title=("AuditLog append-only is REAL, not convention: update / delete / "
           "save-as-update / bulk_update all raise TypeError at the model "
           "layer and change nothing"),
    severity="INFO", verdict="REFUTED", confidence="OBSERVED",
    claim_under_test=("SPRINT_SYSTEM_AUDIT_PLAN.md E2: 'Confirm append-only "
                      "enforcement actually holds (try to update a row)'"),
    method=("Ran every app-level modifying write against a real AuditLog row "
            "on a byte-copy (phaseE_e2_audit.py E2-A)."),
    evidence=("target id=1 action='document_config_created'. "
              "QuerySet.update(action='HACKED') -> TypeError: AuditLog is "
              "append-only: update() is forbidden; QuerySet.delete() -> "
              "TypeError ...delete() is forbidden; instance.save() as update "
              "-> TypeError ...rows cannot be modified; instance.delete() -> "
              "TypeError ...rows cannot be deleted; bulk_update([row]) -> "
              "TypeError ...bulk_update() is forbidden. count 1924 -> 1924; "
              "row action still 'document_config_created'."),
    second_derivation=("read models.py: AuditLogQuerySet (1359-1379) raises "
                       "on update/delete/bulk_update/bulk_create("
                       "update_conflicts=True); save() (1409-1418) raises "
                       "unless _state.adding and force_insert; delete() "
                       "(1420-1421) raises; actor FK is PROTECT (1390-1393). "
                       "The docstring (1388-1389) acknowledges raw SQL is the "
                       "only bypass - out of scope for app code."),
    finding=("the append-only guarantee is enforced in code at the model "
             "layer, not by convention; every app-level mutation path is "
             "blocked and observed to change nothing. Raw SQL / direct DB "
             "access remains the acknowledged bypass (no DB trigger)."),
    impact="the compliance trail cannot be rewritten through the ORM.",
    money_at_risk="none",
    production_path=("yes - the guards are on the production model; the "
                     "attempts used the real manager/instance methods."),
    repro=(".venv\\Scripts\\python docs/audit-2026-08/probes/"
           "phaseE_e2_audit.py"),
    owner="us",
    fix_sketch=("optional defence-in-depth: a DB trigger to close the raw-SQL "
                "bypass on Postgres - not required this sprint."),
)

rec(
    id="AUD-E2-003", area="E2 audit-log coverage",
    title=("per-record money writes are NOT individually audited: "
           "engine.record_commission overwrites the full money set with no "
           "AuditLog row, calc_runs writes ONE per-run row - so a figure "
           "minted or changed by a run has no before/after on the timeline; "
           "several FAILED/escalation branches are also unaudited"),
    severity="CONTROL", verdict="CONFIRMED", confidence="DERIVED",
    claim_under_test=("DR-2 requirement 'calc-run audit'; the E2 census "
                      "claim that record_commission writes no audit row and "
                      "run_cycle writes one per-run row"),
    method=("Read engine.record_commission (engine.py:364-389), "
            "calc_runs.run_cycle (calc_runs.py:263-300) and the FAILED "
            "branches; cross-checked the AuditLog write-site census (47 "
            "sites). This is DERIVED and cannot be observed as a single "
            "output because it is the ABSENCE of a write - proven by reading "
            "the functions end-to-end and finding no AuditLog.objects.create "
            "in the per-record path."),
    evidence=("engine.record_commission update_or_creates the CommissionRecord "
              "with rate_used/gross/gst/final/tds/net/status/hold_reason "
              "(engine.py:373-388) and contains NO AuditLog write. "
              "calc_runs.run_cycle writes ONE row action='calc_run_executed' "
              "(calc_runs.py:292-299) carrying before/after STATUS_COUNTS + a "
              "summary - not per-record before/after money. Unaudited FAILED/ "
              "escalation branches: ingestion parse-fail sets batch FAILED "
              "with no audit (ingestion.py:920-922); recon reconcile_workbook "
              "FAILED path raises with no audit (recon.py:577-581); "
              "escalate_aged_holds stamps sla_escalated_at with no audit "
              "(recon.py:661-662); vendor stage_payload FAILED branch returns "
              "before its audit (vendor_sync.py:507-511); "
              "seed_reference_data writes insurer/alias/template masters "
              "unaudited (a parallel path to the audited insurers.py)."),
    second_derivation=("the AuditLog write-site grep lists 47 create sites; "
                       "none is inside engine.py (the seam-(a) module writes "
                       "no audit by design) - so the ONLY trace of a minted "
                       "figure is the run-level count row. An EDIT override "
                       "IS audited per-record (approvals.py:341-354), but the "
                       "run that first computes or recomputes the figure is "
                       "not."),
    finding=("the compliance timeline records THAT a run happened and the "
             "status-count delta, but not WHICH record's money changed from "
             "what to what - a recompute that moves a figure leaves no "
             "per-record before/after. Several failure and reference-seed "
             "paths write no audit row at all."),
    impact=("a wrong or surprising figure on a real run cannot be traced to "
            "its origin on the audit log alone; a FAILED upload/reconcile "
            "leaves no compliance trace. Latent while 0 real records exist."),
    money_at_risk=("none directly - a traceability gap, not a wrong figure"),
    production_path=("yes - describes the production run/ingest/recon paths "
                     "as written."),
    repro=("grep -n 'AuditLog.objects.create' backend/core/engine.py "
           "(expect: none) ; grep -n 'calc_run_executed' "
           "backend/core/calc_runs.py"),
    owner="us",
    fix_sketch=("emit a per-record audit (before/after money) on a run when a "
                "figure changes, and audit the FAILED/escalation branches - "
                "a bless-adjacent decision, not this sprint."),
)

# ---------------------------------------------------------------------------
# E3 - RBAC + the permissions matrix
# ---------------------------------------------------------------------------

rec(
    id="AUD-E3-001", area="E3 RBAC and the permissions matrix",
    title=("the 15-gate RBAC census is clean: every role-gated write "
           "denies-before-write (calc-run + invoice generate return 403 to "
           "VIEWER and anon, nothing written) and permission_matrix CALLS "
           "the imported gates, no redeclared role lists"),
    severity="INFO", verdict="REFUTED", confidence="OBSERVED",
    claim_under_test=("SPRINT_SYSTEM_AUDIT_PLAN.md E3: 'confirm the derived "
                      "matrix calls the real gates ... try each write "
                      "endpoint unauthenticated and as a VIEWER; confirm "
                      "nothing is written'"),
    method=("Exercised representative role-gated writes through the real view "
            "classes via APIRequestFactory+force_authenticate on a byte-copy "
            "(phaseE_e3e4_endpoints.py E3); read users.permission_matrix "
            "(users.py:73-230)."),
    evidence=("POST /api/payouts/run/ as VIEWER -> 403, as anon -> 403; POST "
              "/api/invoices/partner/<id>/generate/ as VIEWER -> 403; "
              "CommissionRecord count 11 -> 11 (nothing computed/written). "
              "15 *_ROLES gate constants exist (CLOSURE/GRID_UPLOAD/"
              "MIS_UPLOAD/RELEASE/MAPPING_EDIT/INSURER_EDIT/PARTNER_EDIT/"
              "SLAB_ASSIGN/CONFIG_EDIT/CALC_RUN/INVOICE_GENERATE/"
              "VENDOR_COMMIT/LEDGER_EDIT/VIEW/USER_ADMIN) + the 16th "
              "STEP_ROLE_POLICY/can_act; permission_matrix computes every "
              "cell by CALLING an imported gate (users.py:70/85 "
              "approvals.can_act; set-membership on the imported constants "
              "elsewhere) - no redeclared list."),
    second_derivation=("the census mapped all 32 write routes: 25 role-gated "
                       "deny-before-write in the view body, 2 (approvals "
                       "submit/decide) gated in the service, 1 AllowAny "
                       "(login, IP-throttled 10/min), the rest IsAuthenticated "
                       "self-service or the three flagged in AUD-E3-002. The "
                       "server is the enforcement point; the UI mirrors "
                       "server-sent can_* flags."),
    finding=("RBAC enforcement is server-side and deny-before-write on every "
             "role-gated write proven; the permission matrix derives from the "
             "real gates. The only role-gate gaps are the three in "
             "AUD-E3-002 and the admin back-door in AUD-E2-001."),
    impact="confirms the RBAC architecture holds where it is applied.",
    money_at_risk="none",
    production_path=("yes - the real view classes and gate functions; a real "
                     "VIEWER/anon request, no fixture bypass."),
    repro=(".venv\\Scripts\\python docs/audit-2026-08/probes/"
           "phaseE_e3e4_endpoints.py"),
    owner="us",
    fix_sketch="none - clean.",
)

rec(
    id="AUD-E3-002", area="E3 RBAC and the permissions matrix",
    title=("three write endpoints carry no role gate beyond IsAuthenticated - "
           "and notifications read-all is GLOBAL: one VIEWER click clears "
           "every user's unread feed (21 -> 0 observed); vendor import lets "
           "any role stage unbounded batches"),
    severity="CONTROL", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=("the E3 census flag: POST /api/notifications/read-all/, "
                      "/api/notifications/<pk>/read/ and "
                      "/api/vendors/sync/import/ have no can_* check"),
    method=("Ran the two flagged writes as a VIEWER through the real view "
            "classes on a byte-copy (phaseE_e3e4_endpoints.py E3)."),
    evidence=("POST /api/notifications/read-all/ as VIEWER -> HTTP 200; "
              "unread 21 -> 0 (notifications.mark_all_read, "
              "notifications.py:135-140, is platform-GLOBAL: "
              "Notification.objects.filter(read_at__isnull=True).update(...) "
              "- no user scoping). POST /api/vendors/sync/import/ as VIEWER "
              "-> HTTP 201; VendorSyncBatch 1 -> 2. Both views carry only the "
              "IsAuthenticated default (settings.py:116-118); no can_* call "
              "(views.py:1845-1852 read-all, 1873-1904 import, 1821-1842 "
              "read)."),
    second_derivation=("read the three view bodies: none calls a gate. "
                       "read/read-all are unaudited in-app acks by design "
                       "(notifications.py:124-125,137) - low stakes; vendor "
                       "import is staging-only (the Partner master is "
                       "untouched, commit is VENDOR_COMMIT_ROLES-gated at "
                       "views.py:1919) - but a VIEWER can create unbounded "
                       "staged batches. Contrast: 25 sibling writes deny "
                       "before write (AUD-E3-001)."),
    finding=("notifications read/read-all and vendor import are the only API "
             "writes open to every authenticated role. read-all's GLOBAL "
             "scope is the sharpest: a single VIEWER (or any role) silently "
             "clears every other user's unread badge. vendor import cannot "
             "touch money but can flood the staging table."),
    impact=("read-all: cross-user feed corruption (a VIEWER erases everyone's "
            "unread state), unaudited. vendor import: staging-table flooding "
            "by any role. Neither can mint or move a payout figure."),
    money_at_risk="none (feed state + staging rows; no money path)",
    production_path=("yes - the real view classes, a real VIEWER request; the "
                     "global clear is the production mark_all_read."),
    repro=(".venv\\Scripts\\python docs/audit-2026-08/probes/"
           "phaseE_e3e4_endpoints.py"),
    owner="us",
    fix_sketch=("scope mark_all_read/mark_read to the requesting user (or at "
                "least audit + gate them); consider a role gate or rate limit "
                "on vendor import."),
)

# ---------------------------------------------------------------------------
# E4 - the approvals chain
# ---------------------------------------------------------------------------

rec(
    id="AUD-E4-001", area="E4 the approvals chain",
    title=("outbound documents generate with ZERO completed signatures: "
           "REQUIRE_APPROVAL_TO_GENERATE=False, so generate_batch foots "
           "unapproved payable members into the batch and stage_batch checks "
           "no approval at all - a STATED 2026-08-08 decision, surfaced only "
           "by a marker + audit count"),
    severity="CONTROL", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=("SPRINT_SYSTEM_AUDIT_PLAN.md E4: 'Establish whether "
                      "documents can be generated with zero recorded "
                      "signatures, and whether that is intended'"),
    method=("Generated a real partner's batch whose payable member is "
            "CALCULATED-unsigned, as finance, through invoices.generate_batch "
            "on a byte-copy (phaseE_e3e4_endpoints.py E4)."),
    evidence=("generate_batch(2026-07-01, partner 1) -> batch_id=2 "
              "status=generated; unapproved members=1 of 2 (['TRV-99210'], "
              "mid-chain at Finance release); audit row "
              "after_values.unapproved_members=1 policy_nos=['TRV-99210']. "
              "REQUIRE_APPROVAL_TO_GENERATE=False (invoices.py:100) so "
              "_approval_block returns None (invoices.py:107-108) and the "
              "raise at invoices.py:1030-1036 is dead; unsigned members still "
              "foot the totals + link as batch members. stage_batch "
              "(invoices.py:1114-1132) checks only batch.status==GENERATED - "
              "no approval consult whatsoever."),
    second_derivation=("read the decision comment (invoices.py:84-99, Tanish "
                       "2026-08-08 'For item one, yes, we flag it' - warn+"
                       "record this cycle, flip to a refusal planned after "
                       "2026-08-15) and _unapproved (135-141, status != "
                       "APPROVED). The gap is surfaced three ways: the audit "
                       "count (1108-1109), the NOT-YET-APPROVED marker on "
                       "both documents (144-180), and the drawer note - none "
                       "of which BLOCKS generation."),
    finding=("a payout package can be generated and staged for send with "
             "unapproved (or entirely unsigned) members today; the sign-off "
             "chain is advisory at generate time, not enforced. This is a "
             "deliberate, documented choice (seam (b) keeps nothing "
             "dispatched), not an accident - recorded so the flip after "
             "2026-08-15 is not forgotten."),
    impact=("governance gap on an internal artifact: the approval chain does "
            "not gate document production. Bounded by seam (b) (nothing is "
            "dispatched) and by the marker/audit surfacing."),
    money_at_risk=("none while seam (b) holds and the figures are correct as "
                   "calculated; the exposure is control/governance, not a "
                   "wrong number"),
    production_path=("yes - the real generate_batch on a real (synthetic-"
                     "cycle) partner with an unapproved member; no forcing."),
    repro=(".venv\\Scripts\\python docs/audit-2026-08/probes/"
           "phaseE_e3e4_endpoints.py"),
    owner="us",
    fix_sketch=("the planned one-line flip of REQUIRE_APPROVAL_TO_GENERATE to "
                "True (invoices.py:100) after 2026-08-15, plus an approval "
                "check in stage_batch."),
)

rec(
    id="AUD-E4-002", area="E4 the approvals chain",
    title=("the EDIT money-override has no value-sanity guard: a NEGATIVE "
           "net_payable (-99999) and an absurd gross (99999999.99) both "
           "PERSIST - only the non-null money-shape check runs, and the "
           "overridden figure flows straight to the batch/documents"),
    severity="CONTROL", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=("SPRINT_SYSTEM_AUDIT_PLAN.md E4: 'the money-override "
                      "EDIT path (reason mandatory)' - what validation runs "
                      "on the new figures"),
    method=("Ran approvals.decide EDIT as admin on an in-chain CALCULATED "
            "record on a byte-copy (phaseE_e3e4_endpoints.py E4)."),
    evidence=("EDIT net_payable 23680.85 -> -99999.00 PERSISTS (status stays "
              "CALCULATED); a second EDIT gross_referral -> 99999999.99 also "
              "PERSISTS. The reason is mandatory (approvals.py:302-305) and "
              "audited (341-354), but validation is only "
              "_coerce_edit -> Decimal (175-187) + _validate_money_shape "
              "(160-172) which checks ONLY that MONEY_REQUIRED_STATUSES "
              "fields are non-null - no sign, range, or chain-consistency "
              "check. The DB CheckConstraint (models.py:778-791) likewise "
              "tests only isnull, not sign."),
    second_derivation=("read approvals._coerce_edit/_validate_money_shape and "
                       "the CommissionRecord constraint: none rejects a "
                       "negative or a self-inconsistent set. The only "
                       "downstream re-check is payout_holds._belt "
                       "(payout_holds.py:115-139), which runs ONLY for "
                       "health-renewal 50/50 candidates - a normal record's "
                       "overridden figure reaches invoices._totals unchecked "
                       "(the batch pays it verbatim)."),
    finding=("a maker-checker EDIT is trusted absolutely on the figure value: "
             "an approver can set any number (including negative or a typo "
             "magnitude) and it persists with a reason recorded, then flows "
             "into the payout batch and both documents with no sanity gate. "
             "The reason + audit make it TRACEABLE but not CORRECT."),
    impact=("a fat-finger or malicious override survives to the payout figure "
            "for any non-50/50 record; the belt that would catch it only "
            "covers health-renewal candidates. Latent while nothing real "
            "prices, but this is a direct money-figure surface."),
    money_at_risk=("the full overridden amount on any EDITed record - "
                   "unquantifiable until a real EDIT occurs; the class is the "
                   "finding, a negative/absurd value is accepted verbatim"),
    production_path=("yes - approvals.decide is the production override entry "
                     "(the /api/approvals/records/<pk>/decide/ path); ran the "
                     "real function, no forcing beyond the edit values."),
    repro=(".venv\\Scripts\\python docs/audit-2026-08/probes/"
           "phaseE_e3e4_endpoints.py"),
    owner="us",
    fix_sketch=("add a value-sanity gate to EDIT (net/gross >= 0; optionally "
                "re-run the engine chain-consistency belt for ALL records, "
                "not just 50/50 candidates) before persisting an override."),
)

rec(
    id="AUD-E4-003", area="E4 the approvals chain",
    title=("the same-actor segregation guard and step-order enforcement are "
           "correct: a 2nd APPROVE by the same admin is refused, the step is "
           "read from the record (no client param) and moves only +-1"),
    severity="INFO", verdict="REFUTED", confidence="OBSERVED",
    claim_under_test=("SPRINT_SYSTEM_AUDIT_PLAN.md E4: 'State machine, the "
                      "same-actor guard, send-back' - the DR-5/D-3 "
                      "segregation guard"),
    method=("Ran the guard on a byte-copy: one admin APPROVEs step 0, then "
            "attempts step 1 as the SAME admin (phaseE_e3e4_endpoints.py "
            "E4)."),
    evidence=("admin APPROVED step OPERATIONS -> now at step REVIEW; 2nd "
              "APPROVE by the SAME admin -> REFUSED: 'segregation of duties "
              "(DR-5/D-3): you signed the Operations check step for record "
              "... a DIFFERENT PERSON must sign'. The guard "
              "(approvals.py:287-296) fires on APPROVE only, comparing "
              "prior_step_approval(record).actor_id (124-148, latest "
              "prior-step APPROVE) to actor.pk; Admin is NOT exempt (no role "
              "branch). decide reads step = record.current_step "
              "(approvals.py:263) - the API accepts no step parameter; "
              "movement is +-1 only (advance 324, send-back 337)."),
    second_derivation=("read approvals.decide + prior_step_approval + "
                       "_step_index: REJECT/SEND_BACK/EDIT stay open to the "
                       "prior signer (guard is inside 'if decision == "
                       "APPROVE'); first step / no recorded prior APPROVE / "
                       "pk-less actor never fire it. enqueue requires "
                       "CALCULATED + blank step + role (approvals.py:209-221 "
                       "- CALCULATED/blank-step at 209-215, role gate at "
                       "216-221) - no double-enqueue, no step skip."),
    finding=("the maker-checker segregation and the step machine are enforced "
             "as designed; a distinct person per consecutive sign-off is "
             "required and the step cannot be chosen by the client. The "
             "concurrency caveat (no row lock in decide) is filed separately "
             "under AUD-E5-003."),
    impact="confirms the sign-off integrity guard holds.",
    money_at_risk="none",
    production_path=("yes - the real approvals.decide; a real two-step "
                     "sequence, no fixture bypass."),
    repro=(".venv\\Scripts\\python docs/audit-2026-08/probes/"
           "phaseE_e3e4_endpoints.py"),
    owner="us",
    fix_sketch="none - clean.",
)

# ---------------------------------------------------------------------------
# E5 - calc-run clobber guards
# ---------------------------------------------------------------------------

rec(
    id="AUD-E5-001", area="E5 calc-run clobber guards",
    title=("every calc_runs clobber guard is load-bearing: neutering each of "
           "the 5 classify branches turns tests_calc_runs RED with the exact "
           "failing test named"),
    severity="INFO", verdict="REFUTED", confidence="OBSERVED",
    claim_under_test=("SPRINT_SYSTEM_AUDIT_PLAN.md E5 + WORKLOG: 'calc_runs.py "
                      "claims 8 guards ... prove each is load-bearing by "
                      "neutering it in a scratch copy and showing a test "
                      "fails'"),
    method=("Copied backend/ to a throwaway dir, applied ONE 'if False and' "
            "mutation per guard branch in calc_runs.classify/_recon_posture, "
            "and ran core.tests_calc_runs from the copy "
            "(phaseE_e5_guards.py). Baseline green first."),
    evidence=("BASELINE: 27 tests GREEN. neuter approved -> RED "
              "(test_approved_record_is_never_touched, "
              "test_run_writes_one_audit_row_with_counts); neuter rejected -> "
              "RED (test_rejected_record_is_never_resurrected); neuter "
              "in_chain -> RED (test_in_chain_record_keeps_its_money_override, "
              "test_write_time_recheck_beats_a_scan_time_race); neuter batched "
              "-> RED (test_batched_record_is_never_touched); neuter "
              "recon_verified -> RED "
              "(test_matched_reconciliation_protects_the_record, "
              "test_released_hold_protects_the_record). Every mutation turned "
              "the suite red."),
    second_derivation=("the classify branches (calc_runs.py:169/171/173/175 + "
                       "_recon_posture 156-159) map 1:1 to the failing tests; "
                       "the complement tests (test_safe_states_are_recomputed, "
                       "test_unmatched_reconciliation_recomputes_and_counts_"
                       "stale) show an UNGUARDED record IS rewritten - so the "
                       "guards are non-vacuous in both directions."),
    finding=("the clobber guards are real: each protects a specific state "
             "(approved / rejected / in-chain / batched / recon-verified) and "
             "removing any one breaks a test that proves the protected "
             "snapshot survives a run. The count/description is imprecise "
             "(AUD-E5-002), but the protection is load-bearing."),
    impact=("confirms a calc run will not clobber a signed-off, rejected, "
            "batched or reconciled record - the sprint's central safety "
            "claim holds."),
    money_at_risk="none",
    production_path=("yes - the real tests over the real calc_runs module; "
                     "the mutation is on a throwaway copy, restored per "
                     "drill."),
    repro=(".venv\\Scripts\\python docs/audit-2026-08/probes/"
           "phaseE_e5_guards.py"),
    owner="us",
    fix_sketch="none - the guards stand.",
)

rec(
    id="AUD-E5-002", area="E5 calc-run clobber guards",
    title=("the ledger's 'calc_runs claims 8 guards proven load-bearing by "
           "neutering them' is imprecise: there are 5 neuterable classify "
           "branches + the locked-re-check MECHANISM, no distinct edit-"
           "override guard, and only ONE test actually neuters machinery"),
    severity="CORRECTNESS", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=("CLAUDE.md:500 (tests_calc_runs description: 'ALL 8 "
                      "guards proven load-bearing by neutering them'), WORKLOG "
                      "s64 line 1607 ('all 8 protected states ... every guard "
                      "PROVEN load-bearing by neutering classify() (8 "
                      "failures)') and SPRINT_SYSTEM_AUDIT_PLAN.md:406 "
                      "('calc_runs.py claims 8 guards') - NOT the calc_runs "
                      "docstring, which uses 'guard' only generically"),
    method=("Enumerated the executable guards and mapped each to its test "
            "(E5 census + phaseE_e5_guards.py); read tests_calc_runs.py for "
            "which tests patch machinery vs assert on complement fixtures."),
    evidence=("executable protections = 5 classify branches (approved 169, "
              "rejected 171, in_chain 173, batched 175, recon_verified "
              "177-179) whose _recon_posture predicate (156-158) carries BOTH "
              "matched-item AND released-hold evidence under the ONE counter "
              "'recon_verified'; PLUS the locked-re-check MECHANISM "
              "(_run_one:222-238). There is NO distinct edit-override guard - "
              "an EDIT override is protected TRANSITIVELY by in_chain/approved "
              "(neuter in_chain -> test_in_chain_record_keeps_its_money_"
              "override fails). Only ONE test monkeypatches classify "
              "(test_write_time_recheck_beats_a_scan_time_race, "
              "tests_calc_runs.py:204); a second, "
              "test_preview_never_calls_the_engine, patches "
              "engine.record_commission (227) for a different purpose; the "
              "rest prove the guards via complement fixtures, NOT by "
              "neutering. test_rejected_record_is_never_resurrected never "
              "asserts its skip counter."),
    second_derivation=("phaseE_e5_guards had exactly 5 neuterable branch "
                       "patterns (a 6th edit-override pattern does not exist "
                       "in classify); the neuter drills (AUD-E5-001) confirm "
                       "5 branches, the docstring says 8. The discrepancy is "
                       "the two recon evidence-kinds counted as one, the "
                       "transitive edit-override, and the mechanism counted as "
                       "guards."),
    finding=("the guards ARE load-bearing (AUD-E5-001), but the ledger's "
             "wording overstates HOW they are proven and miscounts them: "
             "'8 guards proven by neutering them' is really 5 branches + a "
             "mechanism, most proven by complement not by neutering, with the "
             "edit-override protected transitively and one skip-counter "
             "untested. A claims-accuracy correction, like the G-phase ones."),
    impact=("no code defect - a documentation/claim accuracy issue that, "
            "uncorrected, would let a reader believe a dedicated edit-"
            "override guard and a neutering test-suite exist when they do "
            "not."),
    money_at_risk="none",
    production_path=("yes - describes the real classify/_run_one and the real "
                     "test file."),
    repro=(".venv\\Scripts\\python docs/audit-2026-08/probes/"
           "phaseE_e5_guards.py  # 5 neuterable branches, not 8"),
    owner="us",
    fix_sketch=("correct the ledger/docstring wording to '5 classify branches "
                "+ the locked re-check; edit-override protected transitively; "
                "proven by complement + one race test' - no code change."),
)

rec(
    id="AUD-E5-003", area="E5 calc-run clobber guards",
    title=("the write-time row lock the clobber guarantee rests on is a "
           "SILENT NO-OP on local SQLite (has_select_for_update=False); it is "
           "real only on Postgres - and approvals.decide has NO row lock at "
           "all, so a concurrent double-decide could double-advance there"),
    severity="CONTROL", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=("calc_runs docstring: guards 're-checked INSIDE a per-"
                      "policy row lock' via select_for_update (calc_runs.py:"
                      "229); the assumption that local test evidence reflects "
                      "the July-run behaviour"),
    method=("Read the backend feature flag on the live sqlite connection "
            "(phaseE_e5_guards.py E5-C); read approvals.decide for a lock."),
    evidence=("connection.vendor='sqlite'; "
              "connection.features.has_select_for_update=False. Django emits "
              "the FOR UPDATE clause only when that flag is True, so "
              "calc_runs.py:229-230 select_for_update().get() is a no-op "
              "clause locally - serialization comes ONLY from SQLite's whole-"
              "DB write lock inside transaction.atomic (calc_runs.py:222). "
              "The row-level lock is real only on Postgres (the July-run "
              "target). approvals.decide (approvals.py:235-363) is "
              "@transaction.atomic but uses NO select_for_update and the view "
              "fetch (plain .filter().first()) does not either - two "
              "concurrent APPROVEs at consecutive steps could both read the "
              "same current_step and double-advance on Postgres."),
    second_derivation=("Django base features has_select_for_update=False and "
                       "the sqlite3 backend never overrides it (compiler.py "
                       "gates the clause on the flag) - so the local test "
                       "suite that 'proves' the write-time re-check "
                       "(test_write_time_recheck_beats_a_scan_time_race) "
                       "exercises the RE-CHECK logic but not an actual row "
                       "lock; the lock's protection is untested locally by "
                       "construction. Contrast calc_runs (has the re-check) "
                       "vs approvals (no lock, no re-check)."),
    finding=("the calc-run clobber guarantee's row-lock component is "
             "Postgres-only; locally SQLite's whole-DB write lock happens to "
             "serialize (stronger, not weaker) but the row lock itself is "
             "inert, so no local test proves it. Separately, approvals.decide "
             "has no lock and no write-time re-check - a genuine "
             "double-advance race on Postgres, the one place calc_runs guards "
             "against and approvals does not."),
    impact=("calc_runs: no local test can catch a row-lock regression - it "
            "only bites on Postgres. approvals: a concurrent double-decide on "
            "hosted Postgres could advance a record two steps or apply two "
            "decisions, defeating the segregation guard. Latent (single-user "
            "usage today)."),
    money_at_risk=("none directly - a concurrency-control gap that could let "
                   "an approval skip a signer or a run clobber under a race, "
                   "only under concurrent hosted use"),
    production_path=("MIXED - the sqlite no-op is the LOCAL behaviour "
                     "(observed); the Postgres row lock is the PRODUCTION "
                     "behaviour (not observed here, cannot be - no Postgres "
                     "in this environment). The approvals no-lock is true on "
                     "both."),
    repro=(".venv\\Scripts\\python docs/audit-2026-08/probes/"
           "phaseE_e5_guards.py  # E5-C prints has_select_for_update"),
    owner="us",
    fix_sketch=("add select_for_update to approvals.decide's record fetch (as "
                "calc_runs does); add a Postgres-backed concurrency test so "
                "the row lock is not untested; note in the docstring that the "
                "local lock is a no-op."),
)


def main():
    dry = None
    if "--dry-run" in sys.argv:
        dry = Path(sys.argv[sys.argv.index("--dry-run") + 1])
    target = dry or LOG
    existing = set()
    if target.exists() and dry is None:
        for line in target.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                existing.add(json.loads(line)["id"])
    lines = []
    for r in R:
        if r["id"] in existing:
            print("skip (present): %s" % r["id"])
            continue
        lines.append(json.dumps(r, ensure_ascii=True))
    mode = "w" if dry is not None else "a"
    with open(target, mode, encoding="ascii", newline="\n") as f:
        for ln in lines:
            f.write(ln + "\n")
    print("wrote %d record(s) to %s" % (len(lines), target))


if __name__ == "__main__":
    main()
