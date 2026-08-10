"""Phase D: append the phase's findings records to FINDINGS.jsonl.

APPEND-ONLY writer for the audit log (the one file this phase adds records
to). Idempotent: an id already present in the log is skipped, never
rewritten. Every record was authored from probe output pasted in this
session; scripts/audit_log.py --validate is the gate.

Usage:  .venv\\Scripts\\python docs/audit-2026-08/probes/phaseD_append_findings.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
LOG = ROOT / "docs" / "audit-2026-08" / "FINDINGS.jsonl"
SESSION = "audit phase D, 2026-08-11"

R = []


def rec(**kw):
    base = dict(phase="D", supersedes=None, session=SESSION)
    base.update(kw)
    R.append(base)


rec(
    id="AUD-D1-001", area="D1 everything that leaves the building",
    title=("the seven report surfaces foot to the paise by THREE routes on "
           "the populated cycle and render honestly empty on the real one - "
           "payload rows, xlsx load-back and an independent raw-SQL "
           "classification all agree on every total"),
    severity="INFO", verdict="REFUTED", confidence="OBSERVED",
    claim_under_test=("docs/SPRINT_SYSTEM_AUDIT_PLAN.md D1: 'generate it and "
                      "check that every total ties' - the suspicion that a "
                      "report total does not tie"),
    method=("For each of the 7 report keys x cycles 2026-07 (the only cycle "
            "with CommissionRecords - 11) and 2026-06 (the real June book): "
            "build_report payload; (i) every money/int column of rows "
            "re-summed in Decimal vs the totals row; (ii) the .xlsx export "
            "reloaded with openpyxl and its data cells re-summed vs its "
            "totals cell; (iii) raw SQL over file:backend/db.sqlite3?mode=ro "
            "with the display-status classification re-implemented from "
            "scratch (HOLD / latest-recon-item OPEN split / RECONCILED / "
            "CALCULATED), payable = reconciled+calculated with non-null net."),
    evidence=("2026-07: partner-payout foot gross=244949.15 gst=40734.92 "
              "tds=4762.55 net=280921.52 policies=6 - all three routes OK; "
              "gst-tds taxable/gst/tds identical by all three routes OK; "
              "insurer-commission out=314443.56 in=326243.56 margin=11800.00 "
              "reconciled=7 awaiting=1 foot OK; pending-payout withheld "
              "53242.04 == aging bucket sums, 5 rows OK; zero-payout rows=0 "
              "both cycles (the production CLI was ALSO run separately - "
              ".venv\\Scripts\\python backend\\manage.py zero_sweep 2026-07 "
              "and 2026-06 each printed 'No zero-payout policies. Every "
              "policy with a premium computed a payout, or is on HOLD and "
              "surfaced elsewhere.'); recovery renders "
              "blocked=yes with columns=[] both cycles; 2026-06 money "
              "reports all rows=0 totals=none (0 CommissionRecords - the "
              "honest empty state); error-report 2026-06 rows=98 = exactly "
              "the DUPLICATE ingestion rows (97 batch-7 + 1 batch-6, the "
              "re-ingested twin file surfacing as designed). 0 lines "
              "containing BREAK in the whole probe run."),
    second_derivation=("The raw-SQL route (iii): an independent "
                       "classification + Decimal sums over mode=ro sqlite "
                       "agreeing with the ORM payload on every figure "
                       "(gross 244949.15 / gst 40734.92 / tds 4762.55 / "
                       "net 280921.52 / 6 payable of 11)."),
    finding=("Every total on the six BRD reports + the zero sweep ties by "
             "three independent routes; the real cycle renders honestly "
             "empty rather than fabricated; the BLOCKED Recovery report "
             "stays blocked; duplicate surfacing on the real cycle accounts "
             "row-for-row for the twin June staging."),
    impact=("The internal report layer adds no arithmetic of its own that "
            "could distort a figure between the engine and a reader."),
    money_at_risk="none",
    production_path=("Yes - reports.build_report / reports_export are the "
                     "exact modules the /reports screen and its export "
                     "endpoints call; probe runs them unmodified on a "
                     "byte-copy of the local DB."),
    repro=".venv\\Scripts\\python docs/audit-2026-08/probes/phaseD_d1_reports.py",
    owner="us", fix_sketch="none needed",
)

rec(
    id="AUD-D1-002", area="D1 everything that leaves the building",
    title=("the Master Payout A1b export traces record-for-record: 36-column "
           "contract intact, every held record's five computed-money columns "
           "carry the HOLD marker and no number, every payable net and "
           "policy_no equals its CommissionRecord"),
    severity="INFO", verdict="REFUTED", confidence="OBSERVED",
    claim_under_test=("docs/SPRINT_SYSTEM_AUDIT_PLAN.md D1: 'every figure "
                      "can be traced to a source row' for the Master Payout "
                      "export"),
    method=("build_master_payout_xlsx for 2026-07 and 2026-06; file reloaded "
            "with openpyxl; row count vs payouts.scope_for_cycle; for every "
            "record x the 5 money_calc columns: held (net_payable None) -> "
            "cell must be the HOLD marker, payable -> must not be; per-row "
            "trace of policy_no (col E) and net payable (col AF) against the "
            "ORM record; internal-token scan over every string cell."),
    evidence=("2026-07: rows in file=11 scope=11 OK; 'HOLD-marker + "
              "per-record trace: 0 break(s) over 11 records x 5 calc cols'; "
              "TOKENS in master-payout.xlsx: none (Status col AI carries "
              "humanized DISPLAY_LABELS, product col G carries ProductLine "
              "labels). 2026-06: rows=0 scope=0 (an empty sheet for the "
              "real cycle - no fabricated rows)."),
    second_derivation=("The trace IS the second route: each exported cell "
                       "compared against the stored CommissionRecord/Policy "
                       "fields the export claims to render, not against the "
                       "export code's own output."),
    finding=("The A1b workbook is a faithful projection: held money exports "
             "as the stated HOLD marker (never a number, never 0), payable "
             "money round-trips to the paise, and no internal enum token "
             "reaches a cell."),
    impact="The output contract the client will receive is trace-clean.",
    money_at_risk="none",
    production_path=("Yes - the same builder the "
                     "/api/reports/master-payout/export/ endpoint calls, "
                     "run unmodified."),
    repro=".venv\\Scripts\\python docs/audit-2026-08/probes/phaseD_d1_reports.py",
    owner="us", fix_sketch="none needed",
)

rec(
    id="AUD-D1-003", area="D1 everything that leaves the building",
    title=("the two outbound documents cross-foot on every partner on the "
           "sheet: MIS rows==totals==xlsx, gross+GST-TDS+adj==net, "
           "CGST+SGST sums exact, advice net==MIS net, on-hold partners get "
           "a LOUD 400, unset finance fields print 'Not on record', and the "
           "s71 NOT-YET-APPROVED marker prints on both workbooks"),
    severity="INFO", verdict="REFUTED", confidence="OBSERVED",
    claim_under_test=("docs/SPRINT_SYSTEM_AUDIT_PLAN.md D1: 'every total "
                      "ties' for the Partner MIS and the payout advice"),
    method=("For all 6 partners on the 2026-07 sheet: partner_mis_document + "
            "partner_payout_advice payloads cross-footed (rows vs totals; "
            "gross+gst-tds+adjustment vs net; cgst+sgst vs gst total; advice "
            "net vs MIS net); both .xlsx exports reloaded (held rows = HOLD "
            "marker in every money column, totals row == payload Decimals); "
            "the view classes called via APIRequestFactory+force_authenticate "
            "(no session/last_login write) for the on-hold partner; the "
            "NOT-YET-APPROVED block searched on both workbooks."),
    evidence=("All 4 partners with payable rows foot OK (e.g. Patel and Co: "
              "taxable=159322.03 gst=28677.97 tds=3186.45 net=184813.55, "
              "cgst 14338.98 + sgst 14338.99 == 28677.97; Sundar Associates "
              "non-GST: gst=0.00, 'GST = Not applicable (partner not "
              "GST-registered)'). rounding_adjustment None on every "
              "partner (clean arithmetic - the line is correctly absent). "
              "GreenLeaf (GST-reg, no state): 'GST split = WITHHELD - place "
              "of supply not on record'. Every advice prints HSN / SAC = "
              "'Not on record' and Payment terms = 'Not on record' (both "
              "keys unset locally). On-hold GreenCabs: both previews HTTP "
              "400 'This partner has no payable policy this cycle...'. "
              "NOT-YET-APPROVED markers found on both workbooks of every "
              "partner with unsigned members ('NOT YET APPROVED - 2 of 2 "
              "paid policies' on Patel's MIS at A12; '- 2 of 2 advised "
              "policies' on the advice at A26 - coordinates read from the "
              "probe-saved workbooks, not probe stdout). 0 BREAK lines."),
    second_derivation=("The xlsx load-back route: file cells re-summed and "
                       "compared to the payload totals independently of the "
                       "builder; plus the advice-vs-MIS reconciliation is "
                       "itself a two-document cross-check of one money set."),
    finding=("The outbound document layer foots, reconciles across its two "
             "documents, refuses a document for any partner with ZERO "
             "PAYABLE POLICIES at the view (the zero-RUPEE class is a "
             "separate, narrower gap - AUD-D1-008), prints honest markers "
             "for unset statutory fields, and carries the "
             "unapproved-members governance marker on the artifact "
             "itself."),
    impact=("The partner-facing money presentation adds no arithmetic "
            "distortion and cannot be produced for a partner with nothing "
            "payable."),
    money_at_risk="none",
    production_path=("Yes - the exact service builders + view classes the "
                     "/invoices screen and export endpoints use; "
                     "force_authenticate bypasses only session middleware, "
                     "not the view logic or its guards."),
    repro=".venv\\Scripts\\python docs/audit-2026-08/probes/phaseD_d1b_documents.py",
    owner="us", fix_sketch="none needed",
)

rec(
    id="AUD-D1-004", area="D1 everything that leaves the building",
    title=("stored hold reasons print internal enum tokens verbatim onto "
           "report and document surfaces: partner_type=TYPE_1 / "
           "product=HEALTH render into the Pending Payout report cell and "
           "the Partner-MIS held-row payload; every D2-RESOLVER hold "
           "stores a bracketed ResolveHoldCategory prefix, and three "
           "non-resolver engine holds embed tokens unbracketed"),
    severity="HYGIENE", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=("docs/SPRINT_SYSTEM_AUDIT_PLAN.md D1: 'check that ... "
                      "no internal token appears'"),
    method=("UPPER_SNAKE/lower_snake token scan over every report payload, "
            "every export cell and both document payloads; the offending "
            "reason traced to its source (dashboard._attention_reason "
            "returns CommissionRecord.hold_reason verbatim); the CURRENT "
            "engine's reason template read at backend/core/engine.py:325."),
    evidence=("Pending Payout xlsx cell Report!E5 = 'No active referral-grid "
              "rate for product=HEALTH segment=Individual insurer=Care "
              "Health Insurance Ltd partner_type=TYPE_1 on-or-before "
              "2026-07-01.' (also in the payload at .rows[0].cells.reason). "
              "Partner MIS payload for Sundar Associates: held_excluded[0]."
              "reason carries the same string. engine.py:325: reason = "
              "'[%s] %s' % (resolution.hold_category, resolution."
              "hold_reason) - so every D2-resolver hold stores a reason "
              "prefixed with a bracketed enum token ([VERSION] / "
              "[DIMENSION] / [PLATFORM] etc., models.ResolveHoldCategory; "
              "AUD-C6-001 observed the categories firing on the real "
              "book, AUD-B2-002 logged the same line as the "
              "category-flattening defect - this record is its "
              "human-rendering half). THREE non-resolver engine holds "
              "also embed internal tokens with NO bracket: the "
              "transaction gate prints list(normalize.TRANSACTION_TYPES) "
              "= ['FRESH','PORTABILITY','RENEWAL','CODE_CHANGE'] "
              "(engine.py:252-256), the TDS-config hold prints "
              "tds_basis=<enum member> (engine.py:283-284), and the "
              "basis gate prints the basis token %r (engine.py:333-336); "
              "the other engine holds (motor platform, renewal-hold, "
              "no-date, no-premium, GST-config, negative-value) store "
              "token-free prose. The exported client-facing MIS .xlsx "
              "does NOT render held reasons (held rows carry only the "
              "HOLD marker; token scan of every MIS/advice .xlsx = none) "
              "- the exposure is the on-screen document/drawer payloads "
              "and the internal report exports."),
    second_derivation=("Two independent surfaces show the same class: the "
                       "report .xlsx cell (rendered artifact) and the MIS "
                       "JSON payload (a different code path through "
                       "invoices._held_rows) both carry the stored string "
                       "verbatim."),
    finding=("Reason strings are stored with internal vocabulary "
             "(field=TOKEN pairs on the legacy shape AND on three current "
             "non-resolver engine holds; a bracketed ResolveHoldCategory "
             "prefix on every resolver hold) and every rendering surface "
             "prints them verbatim - so a real cycle's held rows put "
             "tokens like [VERSION] in front of operators and, on screen, "
             "next to partner-facing document previews. The client-facing "
             "exported artifacts themselves are clean today."),
    impact=("Readability/professionalism of operator-facing reports and "
            "on-screen documents; no figure is wrong. The Pending Payout "
            "export is the artifact most likely to be quoted at a planning "
            "meeting."),
    money_at_risk="none",
    production_path=("Yes - the stored hold_reason is what production "
                     "renders on these surfaces; the seed-era record shows "
                     "the legacy wording, engine.py:325 shows what the "
                     "current engine stores for every resolver hold."),
    repro=(".venv\\Scripts\\python docs/audit-2026-08/probes/"
           "phaseD_d1_reports.py"),
    owner="us",
    fix_sketch=("humanize at the artifact layer: map hold_category tokens "
                "to labels and strip field=TOKEN pairs when rendering "
                "reasons on reports/documents (the stored string stays "
                "verbatim for audit)"),
)

rec(
    id="AUD-D1-005", area="D1 everything that leaves the building",
    title=("_split_gst contradicts its own docstring: 'CGST rounds half-up' "
           "but quantize uses the default ROUND_HALF_EVEN, so an exact-half "
           "paisa lands on SGST instead of CGST (0.01 -> cgst 0.00; "
           "28677.97 -> cgst 14338.98/sgst 14338.99)"),
    severity="CORRECTNESS", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=("backend/core/invoices.py:717-723 - the docstring "
                      "(:718-720) 'CGST rounds half-up; SGST takes the "
                      "remainder' vs the quantize at :721"),
    method=("invoices._split_gst run on odd-paisa totals (0.01 / 0.03 / "
            "99.99 / 18.27 / 28677.97 - the last is Patel and Co's real "
            "document GST); the code read at invoices.py:721 "
            "(.quantize(Decimal('0.01')) with no rounding argument = "
            "ROUND_HALF_EVEN)."),
    evidence=("total=0.01 -> cgst=0.00 sgst=0.01 (half-up would put the "
              "paisa on CGST); total=28677.97 -> cgst=14338.98 "
              "sgst=14338.99 (14338.985 rounded half-EVEN to .98; half-up "
              "gives .99) - observed on the rendered Patel payout advice. "
              "sum-exact=True on every case (the remainder construction "
              "guarantees CGST+SGST==total)."),
    second_derivation=("Hand arithmetic: 28677.97/2 = 14338.985; "
                       "ROUND_HALF_EVEN at 2dp -> 14338.98 (8 is even), "
                       "ROUND_HALF_UP -> 14338.99. The observed cell "
                       "matches HALF_EVEN, refuting the docstring."),
    finding=("The CGST/SGST attribution follows banker's rounding, not the "
             "documented half-up and not the platform's blessed "
             "ROUND_HALF_UP convention (D-1). The two components always sum "
             "exactly to the GST total, so only WHICH column carries the "
             "odd paisa differs from the documented rule - on a "
             "partner-facing statutory line. Because no rounding argument "
             "is passed, the behaviour also rides the thread's decimal "
             "context rather than being pinned either way."),
    impact=("One paisa of CGST-vs-SGST attribution on any advice whose GST "
            "total is an exact half-paisa multiple; totals and net are "
            "unaffected."),
    money_at_risk="none (attribution inside one GST total; the sum is exact)",
    production_path=("Yes - _split_gst is the only CGST/SGST source for the "
                     "payout advice payload and its export."),
    repro=(".venv\\Scripts\\python docs/audit-2026-08/probes/"
           "phaseD_d1b_documents.py"),
    owner="us",
    fix_sketch=("one line either way under a stated decision: pass "
                "rounding=ROUND_HALF_UP to the quantize, or correct the "
                "docstring to say half-even"),
)

rec(
    id="AUD-D1-006", area="D1 everything that leaves the building",
    title=("a GENERATED batch with no stored Document silently serves a "
           "LIVE re-derivation: the E2 frozen-copy promise has no "
           "missing-copy branch, and all four local GENERATED batches are "
           "in exactly that state (pre-E2 seed rows, Document count 0)"),
    severity="CONTROL", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=("backend/core/views.py:1348-1351 docstring: 'once a "
                      "batch is generated/staged, the FROZEN stored copy is "
                      "served ... no snapshot-vs-live drift'"),
    method=("invoices.stored_document(2026-07, partner 4, 'mis') called on "
            "the live state (batch 1 GENERATED, Document.objects.count()==0)"
            " -> None; the export view then called through "
            "InvoiceDocumentExportView (APIRequestFactory + "
            "force_authenticate) and observed serving freshly rendered "
            "bytes; the fallback branch read at views.py:1365-1396."),
    evidence=("'batch 1 status=GENERATED stored_document=None "
              "Document.count=0'; 'export for GENERATED batch w/o stored "
              "doc -> HTTP 200, 5965 bytes, disposition=attachment; "
              "filename=concord-partner-mis-4-2026-07.xlsx (LIVE "
              "re-derivation served, no marker)'. The response is "
              "indistinguishable from a frozen-copy download - same route, "
              "same filename shape, no header or cell marking it live."),
    second_derivation=("Code route: views.py:1357-1364 serves the stored "
                       "copy ONLY when stored is not None; the else-branch "
                       "(1365+) is the ungated live re-derivation - there "
                       "is no generated-but-missing-copy refusal or marker "
                       "anywhere between them."),
    finding=("The frozen-copy guarantee degrades silently: any "
             "generated/staged batch whose Document row is missing (pre-E2 "
             "batches today; a lost/deleted row, a storage backend change "
             "tomorrow) serves a live re-derivation that can drift from the "
             "figures the batch persisted, with nothing telling the "
             "downloader which one they got."),
    impact=("Snapshot-vs-live drift becomes invisible exactly where E2 "
            "promised it could not happen. Today's instances are the four "
            "synthetic seed batches; the class applies to any real batch "
            "after any document loss."),
    money_at_risk="none today (all four instances are synthetic seed data)",
    production_path=("Yes - the deployed export endpoint's actual branch "
                     "order, exercised through the real view class."),
    repro=(".venv\\Scripts\\python docs/audit-2026-08/probes/"
           "phaseD_d1b_documents.py"),
    owner="us",
    fix_sketch=("for a batch in _DOCS_BUILT_STATUSES with no stored row: "
                "refuse with a LOUD 409/400 naming the missing frozen copy "
                "(or stamp the download as a live re-derivation), and "
                "backfill/regenerate the four seed batches"),
)

rec(
    id="AUD-D1-007", area="D1 everything that leaves the building",
    title=("the unresolved-name workbook is clean end-to-end on BOTH real "
           "June batches: 11/11 headline numbers match an independent "
           "re-derivation, every sheet cross-foots to the Summary, the s72 "
           "break classes stay fixed, and both batches agree exactly (15 "
           "partner spellings / 163 rows / Rs 51,25,990.97)"),
    severity="INFO", verdict="REFUTED", confidence="OBSERVED",
    claim_under_test=("docs/SPRINT_SYSTEM_AUDIT_PLAN.md D1 'Suspect "
                      "because: the unresolved-name workbook shipped a "
                      "312-vs-277 cross-foot break that nobody caught until "
                      "an adversarial pass'"),
    method=("unresolved_names.analyse(batch) for batches 6 and 7 vs this "
            "probe's OWN loop over the staged rows through "
            "ingestion.resolve_insurer/resolve_partner (11 headline numbers "
            "compared); the two un-duplication identities checked; "
            "build_workbook saved to scratch, reloaded, every Summary "
            "count, sheet data-row count, column sum and the printed "
            "Indian-grouped 'Total on this sheet' sentences parsed back "
            "and compared; token + breadcrumb scan over every cell; the "
            "command's repo-write refusal exercised."),
    evidence=("Both batches: HEADLINE '15 distinct name(s) blocking 163 "
              "row(s) carrying Rs 51,25,990.97 of net premium (0 company "
              "name(s), 15 partner name(s)). A further 9 row(s) are file "
              "defects, not names.'; all 11 2nd-route comparisons OK; "
              "identity rows OK / identity premium OK; Partner names "
              "printed total 'n=163 amt=51,25,990.97' == fmt_inr OK; Row "
              "defects 9/9 incl. sheet row 311 flagged repeated_header=True "
              "('This looks like a repeated header row from the file...'); "
              "TOKENS none; breadcrumbs none (no batch id, no path). "
              "Command refusal exercised separately: .venv\\Scripts\\python "
              "backend\\manage.py unresolved_export 6 --out backend\\"
              "should_refuse.xlsx -> 'CommandError: REFUSED: ...backend\\"
              "should_refuse.xlsx is inside the repository...' and ls "
              "confirmed no file was created. Batch 6's stored HELD=277 vs "
              "live 163 is the "
              "DOCUMENTED stale-by-design gap (reasons freeze at upload; "
              "analyse re-resolves live) - the s78 aliases account for it."),
    second_derivation=("The independent row loop IS the second route for "
                       "the blocked-premium figure: Rs 51,25,990.97 "
                       "re-derived without unresolved_names' own "
                       "accumulators, and the sheet-vs-headline identity "
                       "re-proven with a both-columns premium this probe "
                       "computed itself (0 on this book)."),
    finding=("The artifact that goes to the client's finance lead survives "
             "being checked: every number on it reconciles internally and "
             "against an independent derivation, the masked-layer and "
             "two-sheets-sum-higher classes that broke the 2026-08 draft "
             "are fixed, no company name is outstanding any more (this "
             "probe shows distinct_insurers=0; the 26-spelling coverage "
             "record is AUD-C5-003), and 15 partner spellings blocking Rs "
             "51.26 lakh of premium is the CURRENT real number."),
    impact=("The run-week fallback plan can quote this workbook's headline "
            "with confidence; the client's fill-in surface is trustworthy."),
    money_at_risk="none",
    production_path=("Yes - the same analyse/build_workbook path the "
                     "unresolved_export command runs; live resolution "
                     "against today's master, stated as such."),
    repro=(".venv\\Scripts\\python docs/audit-2026-08/probes/"
           "phaseD_d1c_unresolved.py"),
    owner="us", fix_sketch="none needed",
)

rec(
    id="AUD-D1-008", area="D1 everything that leaves the building",
    title=("the document views' empty-guard tests zero PAYABLE POLICIES, "
           "not zero rupees: an all-zero-compute partner scope (the "
           "AUD-B4-001 silent-zero class) would render and export a Rs "
           "0.00 payout advice and MIS through both endpoints with no "
           "marker"),
    severity="CONTROL", verdict="CONFIRMED", confidence="DERIVED",
    claim_under_test=("backend/core/views.py:1303-1341 + 1344-1396: the "
                      "empty-guards' implicit promise that no fabricated "
                      "zero-payout document reaches a reader"),
    method=("Code chain read end-to-end (found by the adversarial refute "
            "pass over this phase's own draft, then re-verified "
            "first-hand): invoices._split (invoices.py:241-254) counts a "
            "record payable when its display status is payable AND "
            "net_payable is not None - a stored 0.00 qualifies; "
            "engine.py:306-316 (FORCE_NIL code-change) writes exactly that "
            "shape (CALCULATED, rate 0.00, full zero money set, empty "
            "hold_reason), and AUD-B4-001 proved by running it that a "
            "0-rate grid cell writes the same; the view guards test only "
            "totals-is-None (views.py:1323, MIS) / policies==0 "
            "(views.py:1326, advice) - both non-empty for a zero-rupee "
            "scope. This cannot be observed end-to-end because no partner "
            "in the local or hosted data consists solely of zero-compute "
            "records today, and constructing one would need a DB write "
            "this read-only phase refuses."),
    evidence=("invoices.py:248: 'if ds in dashboard.PAYABLE_STATUSES and "
              "r.net_payable is not None: payable.append(r)' - 0.00 passes;"
              " invoices.py:702: 'totals': totals if payable else None; "
              "views.py:1323: empty = payload.get('totals') is None; "
              "views.py:1326: empty = payload.get('policies', 0) == 0. On "
              "the seed data only the zero-POLICY branch is exercised "
              "(GreenCabs 400 in AUD-D1-003); nothing in any DB exercises "
              "the zero-rupee branch - which is the gap, not the proof."),
    second_derivation=("Two independent view branches agree: the MIS "
                       "empty-check (totals non-None whenever any payable "
                       "member exists) and the advice empty-check "
                       "(policies=len(payable)>=1) both pass for the same "
                       "zero-rupee scope; generate_batch's own guard "
                       "(invoices.py:1020 'if not payable') passes it "
                       "identically, so the class extends to the persisted "
                       "batch, not just the preview."),
    finding=("A partner whose records all computed to zero (a code-change "
             "NIL book, or the 98 ACTIVE zero-rate cells the day July "
             "prices) would receive a complete-looking Rs 0.00 payout "
             "advice + MIS through the preview AND export endpoints, and "
             "generate_batch would accept the scope - the only "
             "counter-surface is the zero-payout sweep, which AUD-B4-001 "
             "already established is a report nobody must open."),
    impact=("Extends AUD-B4-001's silent-zero class from the record layer "
            "to the outbound-document layer: the document a partner would "
            "quote asserts Rs 0.00 owed with no hold, no reason and no "
            "marker."),
    money_at_risk=("none directly (a Rs 0.00 document mirrors the stored "
                   "zeros; the underlying exposure is AUD-B4-001's)"),
    production_path=("Yes - the deployed view branches and generate guard; "
                     "the class is latent until a real all-zero partner "
                     "scope exists."),
    repro=("grep -n \"empty = payload\" backend/core/views.py && grep -n "
           "\"net_payable is not None\" backend/core/invoices.py"),
    owner="us",
    fix_sketch=("extend the empty-guard (and generate_batch) to refuse or "
                "LOUDLY mark an all-zero-net scope, mirroring the "
                "zero-sweep classification"),
)

rec(
    id="AUD-D2-001", area="D2 the two outbound documents on real data",
    title=("the outbound documents have NEVER existed on real data "
           "anywhere: 0 Document rows local AND hosted, 0 hosted "
           "PayoutBatch/CommissionRecord rows, 0 records on the real June "
           "cycle locally - no partner even appears on the 2026-06 invoice "
           "index and the preview endpoints refuse"),
    severity="INFO", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=("docs/SPRINT_SYSTEM_AUDIT_PLAN.md D2: 'Neither the "
                      "payout advice nor the partner MIS has ever been "
                      "produced from real figures (Document.objects.count() "
                      "is believed to be 0)'"),
    method=("Local: Document/PayoutBatch counts + payouts.scope_for_cycle"
            "(2026-06) + invoices.build_index(2026-06) over the DB copy. "
            "Hosted: the same three models counted inside BOTH proven "
            "2026-08-10 dump files (pre/post slice-4). Nothing was "
            "generated anywhere - all calls are read projections."),
    evidence=("local Document.objects.count() = 0; local PayoutBatch months "
              "= ['2026-07-01'] (4 batches, all synthetic seed partners); "
              "scope_for_cycle(2026-06) records = 0; build_index(2026-06): "
              "partners on sheet = 0, kpis all 0. Hosted dumps (2707 and "
              "2795 objects): core.document 0 | core.payoutbatch 0 | "
              "core.commissionrecord 0 in BOTH."),
    second_derivation=("Two independent stores: the local sqlite AND the "
                       "hosted Postgres dumps agree the count is 0. The "
                       "dump's currency to 2026-08-10 23:30 rides WORKLOG "
                       "s81's field-verified delta - cited as CORROBORATION "
                       "of the as-of date only; the zero counts themselves "
                       "are first-hand from the dump files."),
    finding=("Confirmed and extended to hosted: no payout document, no "
             "payout batch and no commission record exists on real data on "
             "either instance. Everything phase D proved about document "
             "behaviour was proven on the synthetic cycle; the first real "
             "generate remains an unexecuted, seam-gated act."),
    impact=("The July run will be the FIRST time this layer touches real "
            "figures; H3's critical path must carry 'never executed on "
            "real data' for every step here."),
    money_at_risk="none",
    production_path=("Yes - counts of what production has actually done; "
                     "the hosted side is as-of the proven 2026-08-10 dumps "
                     "(the drift window since is one demo day)."),
    repro=(".venv\\Scripts\\python docs/audit-2026-08/probes/"
           "phaseD_d2d3_real_and_config.py"),
    owner="us", fix_sketch="none needed",
)

rec(
    id="AUD-D2-002", area="D2 the two outbound documents on real data",
    title=("the advice prints the WITHHELD split for the GST-registered-"
           "no-state class, and exactly 6 real partners are in it today "
           "(same set local and hosted); 21 of 72 real-master rows lack "
           "both GSTIN and state ('Not on record' twice); 5 of those carry "
           "consolidated June business - the plan's 'six real partners "
           "with no GSTIN and no state code' conflates the two sets"),
    severity="INFO", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=("docs/SPRINT_SYSTEM_AUDIT_PLAN.md D2: 'especially the "
                      "place-of-supply block for the six real partners with "
                      "no GSTIN and no state code, and the GST split'"),
    method=("Real-72 split = 80 partners minus the 8 dev-provenance rows, "
            "verified PER NAME against this DB snapshot (the seed SOURCE "
            "defines SEVEN partners - seed_dev_data.py:183-194 incl. "
            "'Nirvaan Health Services', which has no row here because the "
            "seed has not run since s66 - so the 8-name split is a "
            "property of this snapshot, not of the code; the two s60 demo "
            "creates carry audited partner_created rows). Sets computed "
            "over the DB copy: no-gstin-and-no-state, its June-business "
            "subset (consolidated policies on cycle 2026-06), and "
            "gst_registered-with-no-state; the hosted dump's partner rows "
            "counted the same way. The WITHHELD print behaviour itself "
            "observed on the synthetic twin (AUD-D1-003's GreenLeaf line) "
            "- it cannot be observed on a real partner because no "
            "real-data CommissionRecord exists anywhere (AUD-D2-001)."),
    evidence=("real partners with NO gstin AND NO state_code: 21 (named in "
              "probe output; incl. Marfatia Investments, Money Mantra, "
              "Purple Finch, Sampat Investment, Sandeep Indrakant Gandhi "
              "Huf - the 5 with consolidated June policies). GST-registered "
              "real partners with no state: 6 -> Arya Chanakya Securities "
              "And Commodities, Cap2H Technology Ltd, Clement Rosario, "
              "Dhan Ensure IMF Private Limited, GNC Online Services "
              "Private Limited, Insurance Mantri. Hosted dump: 72 partners "
              "| 21 with no state_code, each of those 21 ALSO lacking a "
              "GSTIN (same names as local) | 6 of them GST-registered "
              "(identical set). Advice behaviour for the class (observed): "
              "GST amount printed, 'GST split = WITHHELD - place of supply "
              "not on record', partner state/GSTIN lines print 'Not on "
              "record'. BOUNDARY CASE carried explicitly: 'MMPL - Naman "
              "Pansari' sits in the 8 dev-provenance rows (the ROW is an "
              "s60 demo create - AUD-C5-002), but the IDENTITY is a real "
              "client partner with 2 real consolidated June motor policies "
              "and blank gstin/state - counting the identity instead makes "
              "the local no-both set 22; hosted holds NO MMPL row at all "
              "(excluded s81 with recorded reasons), so the hosted 21/6 "
              "are the clean real-only counts. OVERLAP: the 6 are exactly "
              "AUD-C5-001's six gst_flip partners (master says GST-"
              "registered, the client's own wire says Non-GST) - if the "
              "wire is right, these six advices print NO GST lines at all "
              "rather than a withheld split; the WITHHELD expectation "
              "presumes the master's disputed flag."),
    second_derivation=("The hosted dump is the second, independent store: "
                       "both derivations return 21 and the same 6 names, "
                       "so the sets are a property of the real master, not "
                       "of one database."),
    finding=("The plan's 'six' is the GST-registered-no-state set (the one "
             "whose DOCUMENT actually changes shape - split withheld); the "
             "no-GSTIN-no-state population is 21 of 72 (22 counting the "
             "MMPL identity riding its dev row). Until the client supplies "
             "states - or answers the C5-001 gst_flip question, which "
             "covers the same six names - those 6 advices withhold the "
             "CGST/SGST-vs-IGST attribution LOUDLY (amount unaffected), "
             "and 21 print 'Not on record' identity lines."),
    impact=("Sets expectations for the first real document run; the state "
            "backfill (AUD-C5-001's 21 wire-carried states) is the "
            "unblocking act and is client-confirmable."),
    money_at_risk="none (presentation; the GST amount and net are identical)",
    production_path=("Yes - place_of_supply/_gst_block are the production "
                     "resolvers; the counts are over the real master rows "
                     "on both instances."),
    repro=(".venv\\Scripts\\python docs/audit-2026-08/probes/"
           "phaseD_d2d3_real_and_config.py"),
    owner="undecided", fix_sketch=("backfill Partner.state_code from the "
                                   "client's own partner API states (the "
                                   "additive vendor-sync fill) once the "
                                   "client confirms currency"),
)

rec(
    id="AUD-D3-001", area="D3 document config",
    title=("document config is split-brained by design and half-owed: "
           "hosted holds the finance-confirmed HOME_STATE_CODE=19 (GST "
           "certificate provenance in the row note), local holds the "
           "marked dev-fixture 27 under which 35 of 51 known-state real "
           "partners would print the WRONG split, and HSN_SAC_CODE + "
           "PAYMENT_TERMS are unset on BOTH instances 20 days after being "
           "owed"),
    severity="INFO", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=("AUD-G1-010: 'local 27 (Maharashtra) contradicts the "
                      "certificate-verified finance answer 19 (West "
                      "Bengal) - the local value is not merely different, "
                      "it is wrong'"),
    method=("Local DocumentConfig rows read over the DB copy; hosted rows "
            "read from BOTH proven 2026-08-10 dump files. The 27-side "
            "disposition counts RAN the production resolver "
            "(invoices.place_of_supply per real partner); the home=19 half "
            "is hand arithmetic over the same OBSERVED state codes and "
            "cannot be observed because observing it would require "
            "appending HOME_STATE_CODE=19 to the local DB that holds the "
            "real June book - a config write this read-only phase refuses. "
            "The unset-key print behaviour observed on every advice in "
            "AUD-D1-003 ('Not on record')."),
    evidence=("Local: HOME_STATE_CODE='27' effective 2026-07-01, note 'DEV "
              "FIXTURE - synthetic demo value, NOT the confirmed BeyondSure "
              "registration state.' - and it is the ONLY DocumentConfig "
              "row. Hosted (both dumps): HOME_STATE_CODE='19' effective "
              "2026-07-01, note 'Finance-confirmed: Pooja WhatsApp "
              "2026-08-05 21:25 kolkatta GST + GST certificate "
              "19ABHCS7367M1ZF (SHRIGODA INSURANCE BROKERS LIMITED, "
              "Kolkata, West Bengal) in client_data' - also the only row: "
              "HSN_SAC_CODE and PAYMENT_TERMS have NO row on either "
              "instance. Flip matrix under local 27: intra 30 / inter 21 / "
              "unknown 21; under 19: 35 of the 51 known-state partners "
              "flip (30 state-27 partners intra->inter, 5 state-19 "
              "partners inter->intra, incl. 'BeyondSure Private Limited')."),
    second_derivation=("The two dump files (pre and post slice-4) agree "
                       "byte-for-byte on the hosted config rows; the flip "
                       "arithmetic is checkable by hand from the printed "
                       "state list."),
    finding=("Sharpens AUD-G1-010: hosted - the instance real documents "
             "would print from - already carries the CORRECT certificate-"
             "backed 19 with provenance in the row note; the wrong 27 is "
             "local-only and self-declared as a fixture. The live gaps are "
             "(a) HSN/SAC - a mandatory field per the 2026-07-22 template "
             "reading - and payment terms, still unset everywhere, so "
             "every advice prints 'Not on record' on a statutory line "
             "until finance supplies the two values; (b) the local DB "
             "holds the real June book, so any document ever generated "
             "locally would mis-attribute the split for 35 partners - a "
             "misuse path, not the planned one. Severity stays INFO "
             "deliberately: the local-27 defect itself is already graded "
             "CORRECTNESS as AUD-G1-010, and the owed keys are client "
             "inputs surfaced loudly by design - grading this record "
             "higher would double-count one defect."),
    impact=("The first hosted real advice will be state-correct but "
            "HSN-incomplete; finance owes two config values (ask 7/8, "
            "2026-07-22)."),
    money_at_risk="none (presentation; amounts identical under every split)",
    production_path=("Yes for hosted (dump-verified rows the deployed "
                     "resolver reads); the 35-flip consequence is the "
                     "LOCAL instance only and is stated as such."),
    repro=(".venv\\Scripts\\python docs/audit-2026-08/probes/"
           "phaseD_d2d3_real_and_config.py"),
    owner="client", fix_sketch=("chase the two owed values (HSN/SAC + "
                                "payment terms) via set_document_config "
                                "once finance answers; leave the local "
                                "fixture marked as it is"),
)


def main():
    existing = set()
    if LOG.exists():
        for line in LOG.read_text(encoding="ascii").splitlines():
            if line.strip():
                existing.add(json.loads(line)["id"])
    added = 0
    with open(LOG, "a", encoding="ascii", newline="\n") as f:
        for r in R:
            if r["id"] in existing:
                print("skip (already present): %s" % r["id"])
                continue
            f.write(json.dumps(r, ensure_ascii=True) + "\n")
            added += 1
            print("appended: %s" % r["id"])
    print("added %d record(s); run scripts/audit_log.py --validate" % added)


if __name__ == "__main__":
    main()
