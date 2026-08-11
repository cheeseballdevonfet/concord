"""Phase H: append the phase's findings records to FINDINGS.jsonl.

APPEND-ONLY writer for the audit log. Idempotent: an id already present in
the log is skipped, never rewritten. Every record was authored from probe
output pasted in this session (phaseH_h1_run / phaseH_h2_coverage /
phaseH_h3_evidence); scripts/audit_log.py --validate is the gate.

Usage:  .venv\\Scripts\\python docs/audit-2026-08/probes/phaseH_append_findings.py
        [--dry-run PATH]   # write the drafts to PATH instead of the real log
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
LOG = ROOT / "docs" / "audit-2026-08" / "FINDINGS.jsonl"
SESSION = "audit phase H, 2026-08-11"

R = []


def rec(**kw):
    base = dict(phase="H", supersedes=None, session=SESSION)
    base.update(kw)
    R.append(base)


# ---------------------------------------------------------------------------
# H1 - the production-path dry run
# ---------------------------------------------------------------------------

rec(
    id="AUD-H1-001", area="H1 production-path dry run",
    title=("THE READINESS NUMBER: the production run over the real June "
           "book computes 210 records - 0 CALCULATED, 210 HOLD, every hold "
           "carrying an authored reason; nothing prices, nothing is "
           "payable, and the refusal discipline held at every gate the run "
           "reached (no record reached a resolved rate cell - AUD-B4-001's "
           "silent-zero class stays live, unexercised)"),
    severity="INFO", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=("SPRINT_SYSTEM_AUDIT_PLAN.md H1: 'Report exactly how "
                      "many policies price ... Whatever the number is, that "
                      "is the number. If it is 0, log 0' - against the "
                      "2026-08-10 incident the plan's 1.2 records ('9 of 19 "
                      "policies price' was a forced-date simulation; the "
                      "production number was 0)"),
    method=("phaseH_h1_run.py: run_calc_cycle --cycle 2026-06-01 dry-run, "
            "then --apply --actor finance, BOTH through the command's own "
            "handle() via call_command - NO as_of forcing, NO fixture, no "
            "monkeypatch. The apply ran on a throwaway BYTE-COPY of "
            "db.sqlite3 (the real-DB apply is a gated untaken act); the "
            "real db md5 was printed before and after. The pre-append "
            "refute pass scoped the draft's over-broad 'zero silent "
            "numbers / end to end' wording: the run reached no resolved "
            "rate cell, so it cannot speak for the AUD-B4-001/E1-002 "
            "silent-zero classes."),
    evidence=("DRY-RUN: cycle 2026-06, 210 policies in scope / 210 would "
              "be computed, 0 protected. APPLY (on the copy): 'computed "
              "210 (0 calculated, 210 on hold); new 210, newly held 0, "
              "newly calculated 0, unchanged 0; Run recorded (audited as "
              "calc_run_executed)'. Raw-SQL totals over the copy: "
              "{'HOLD': 210}, no CALCULATED rows, one calc_run_executed "
              "row entity 'CommissionCycle'/'2026-06'. real db md5 "
              "1c0e8e2f0e1cb974ad19b030fed64735 unchanged before==after."),
    second_derivation=("raw sqlite over the copy, independent of the "
                       "RunSummary: per-product x status = HEALTH 51 / "
                       "LIFE 1 / MOTOR 119 / SME 30 / TRAVEL 9, all HOLD, "
                       "sum 210; the exact-prefix gate partition "
                       "(phaseH_h2_coverage.py, asserted one-gate-per-"
                       "reason) foots 119+75+7+6+2+1 = 210 and its "
                       "premium column foots to the consolidated total "
                       "2534646.48"),
    finding=("production prices NOTHING of the real June book today: 210 "
             "records, all HOLD, each with an authored reason (distribution "
             "in AUD-H1-002), zero crashes, one audit row for the run. "
             "SCOPE OF THE REFUSAL CLAIM: all 210 held at pre-rate gates "
             "(motor/slab/vocabulary/TDS-config/dimension/no-date) - no "
             "record reached a RESOLVED rate cell, so this run neither "
             "exercises nor refutes the AUD-B4-001 / AUD-E1-002 "
             "silent-zero classes, which B4-001 proved WOULD fire on this "
             "same book at July dating. The 2026-08-10 lesson stands "
             "codified: the honest production number is 0."),
    impact=("readiness is now a stated fact: no rupee of the real book is "
            "computable until the dating/vocabulary/motor decisions in "
            "AUD-H1-002 land; every downstream artifact (approval, batch, "
            "advice) is unreachable for the real book"),
    money_at_risk=("none today - Rs 0.00 computed; nothing payable exists "
                   "for the real book"),
    production_path=("the command surface IS production's (run_calc_cycle "
                     "handle() -> calc_runs.preview/run_cycle); the only "
                     "non-production element is the sqlite file being a "
                     "byte-copy - stated per plan 1.2"),
    repro=("PYTHONIOENCODING=utf-8 .venv\\Scripts\\python "
           "docs/audit-2026-08/probes/phaseH_h1_run.py"),
    owner="us",
    fix_sketch=("not a defect - the number; the unlock chain is enumerated "
                "in AUD-H1-002 / AUD-H2-001"),
)

rec(
    id="AUD-H1-002", area="H1 why zero",
    title=("why zero, exactly: all 18 non-DRAFT grid versions and 75 of 76 "
           "slab assignments are effective 2026-07-01, so the platform as "
           "loaded prices nothing dated before July 2026 - and the June "
           "cycle's policies carry issue dates 2025-11-14 .. 2026-07-01"),
    severity="INFO", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=None,
    method=("phaseH_h2_coverage.py: exact-prefix classification of the 210 "
            "hold reasons (asserted to partition - a reason matching zero "
            "or two prefixes crashes the probe), premium summed per gate "
            "by SQL and Python Decimal; the dating chain checked from the "
            "real DB read-only (slab effective months per holding partner, "
            "non-DRAFT grid version months, the issue dates of the only "
            "rows that cleared both dating gates)"),
    evidence=("gate x product matrix (count / premium-at-gate): motor "
              "platform gate 119 / 824190.36 (all MOTOR); slab dating "
              "[VERSION] 75 / 1505656.40 (HEALTH 42, LIFE 1, SME 23, "
              "TRAVEL 9); transaction vocabulary 7 / 147575 ('Rollover' "
              "x4, 'Top Up' x2, 'Fresh Multi Year' x1); TDS config dating "
              "6 / 21862 (issue dates 2025-12-11..30 vs TDS_PCT effective "
              "2026-01-01); grid membership [DIMENSION] 2 / 4934.75; "
              "missing policy date 1 / 30427.97. Earliest slab for all 18 "
              "slab-held partners = 2026-07-01; non-DRAFT versions: "
              "2026-07-01 ACTIVE x8 + ARCHIVED x10 (nothing earlier); the "
              "ONLY two records that cleared both dating gates are SME "
              "policy ids 196/197, issue_date 2026-07-01, partner 10, and "
              "they hold at [DIMENSION] (insurer not derivable for "
              "candidate cell insurer=IFFCO_TOKIO|sub_line="
              "JEWELLERS_BLOCK)."),
    second_derivation=("the H1 probe's independent fuzzy-substring rollup "
                       "over the same 210 reasons agrees on every family "
                       "within its known imprecision (it mis-binned the 2 "
                       "[DIMENSION] + 1 no-date rows into neighbouring "
                       "families; the exact-prefix partition is the "
                       "authoritative count) and its verbatim distinct-"
                       "reason list is pasted in the session for "
                       "cross-reading"),
    finding=("the zero is DESIGNED dating, not breakage: the s62 grid load "
             "and s63 slab load are July-effective (observed on the rows; "
             "the recorded authority for that dating is ledger prose - the "
             "AUD-G2-002 caveat applies), so a June-dated policy fails "
             "STEP 0 (slab) or the version gate by construction. A slab "
             "backdate ALONE moves 75 rows to the version gate (no grid "
             "version predates 2026-07-01): pricing June requires explicit "
             "finance decisions on BOTH slab and grid effective dates, "
             "plus a vocabulary ruling for 3 spellings, a config decision "
             "for pre-2026 issue dates, an SME insurer-dimension mapping - "
             "and 119 rows stay motor-held regardless (AUD-B9-001). The "
             "slab hold surfacing as [VERSION] is AUD-B2-002's category-"
             "fidelity defect re-observed at scale (75 rows)."),
    impact=("the June book is unpayable AS LOADED by design; any 'process "
            "June' instruction from the client becomes a finance dating "
            "decision, not a build task"),
    money_at_risk="none directly - nothing computes a figure on this path",
    production_path=("yes - these are the real gates production evaluates, "
                     "observed via the production run on the byte-copy"),
    repro=("PYTHONIOENCODING=utf-8 .venv\\Scripts\\python "
           "docs/audit-2026-08/probes/phaseH_h2_coverage.py"),
    owner="undecided",
    fix_sketch=("a finance decision package: June-effective slab+grid "
                "dating (or a stated 'July-forward only' scope), the 3 "
                "transaction spellings, pre-2026 config dating, the SME "
                "insurer mapping"),
)

rec(
    id="AUD-H1-003", area="H1 cycle hygiene",
    title=("the local July cycle is a synthetic-only scope TODAY (11 "
           "fixture policies; 8 protected, 3 would recompute) - "
           "consolidating the real July book locally would sweep fixtures "
           "and real policies into ONE run scope; retire_dev_fixtures has "
           "never been run on this DB"),
    severity="CONTROL", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=None,
    method=("phaseH_h1_run.py section H1-D: dry-run of cycle 2026-07-01 on "
            "the copy; batch/payout/approval inventory from the real DB "
            "read-only (phaseH_h3_evidence.py)"),
    evidence=("DRY-RUN: cycle 2026-07, 11 policies in scope; PROTECTED "
              "approved 1, in_chain 7; 3 would be computed. Batches 1-5 "
              "are synthetic ('seed_dev_data (synthetic).xlsx' "
              "CONSOLIDATED, corrupt_closure FAILED, may_closure_synthetic "
              "/ zero_yield / july_closure_unresolved_demo VALIDATED), all "
              "cycle 2026-07-01; 4 GENERATED payout batches ride synthetic "
              "partners (Anand Insure / Sundar Associates / Patel and Co / "
              "GreenLeaf Advisors); all 16 Approval rows ride batch 1."),
    second_derivation=("calc_runs.scope_for_cycle rides "
                       "policy.ingestion_batch.cycle_month (calc_runs.py:"
                       "129-133), so a future real July consolidation "
                       "lands in the SAME scope as batch 1's 11 synthetic "
                       "policies - the mechanism, read from code, matches "
                       "the observed 11-policy scope"),
    finding=("the local twin of AUD-F1-002's class: hosted has 5 test "
             "policies inside the real July cycle, and LOCAL has 11 "
             "synthetic policies that would join any real July-cycle run "
             "scope. Today's protection census (1 approved + 7 in_chain "
             "records, all fixture-born) also means a local July apply "
             "would write 3 records and skip 8 - all synthetic noise "
             "interleaved with any real work."),
    impact=("a future local July run (or any report/export over cycle "
            "2026-07) mixes synthetic and real rows in one scope unless "
            "the fixtures are retired first"),
    money_at_risk=("none today - the synthetic records carry synthetic "
                   "figures and the real July book is not loaded"),
    production_path=("yes - scope_for_cycle is the production scope rule; "
                     "the dry-run is the production command"),
    repro=("PYTHONIOENCODING=utf-8 .venv\\Scripts\\python "
           "docs/audit-2026-08/probes/phaseH_h1_run.py"),
    owner="us",
    fix_sketch=("run retire_dev_fixtures locally (dry-run first) before "
                "any real July-cycle work on this DB - NOT this sprint"),
)

# ---------------------------------------------------------------------------
# H2 - the honest coverage table
# ---------------------------------------------------------------------------

rec(
    id="AUD-H2-001", area="H2 coverage table",
    title=("the honest coverage table: 383 book rows (Rs 7851046.01 "
           "premium) -> 210 consolidated (Rs 2534646.48; 203 distinct "
           "policies after the 7 pairs) -> 0 price (Rs 0.00); the never-"
           "consolidated remainder is 172 rows / Rs 5312046.56, and 140 "
           "of the 163 HELD rows are one unresolved partner (Tirupati)"),
    severity="INFO", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=None,
    method=("phaseH_h2_coverage.py over the real DB read-only (staging + "
            "consolidation) and the byte-copy run (pricing): per-product "
            "counts and premium sums, every sum derived twice (SQL SUM vs "
            "Python-Decimal loop; zero disagreements). The pre-append "
            "refute pass caught the book per-product lines summing 382 "
            "against the stated 383 - the omitted row is the blank-"
            "product ERROR row now named in the evidence."),
    evidence=("BOOK (batch 7, the newest full ingest of the one real "
              "file): HEALTH 145 / 3592522.33, MOTOR 151 / 1302463.36, "
              "SME 54 / 2591512.32, TRAVEL 30 / 133534.00, LIFE 2 / "
              "231014.00, plus 1 blank-product ERROR row (ingestionrow id "
              "763, the file's stray second header row 'Policy No.', "
              "premium NULL - already inside the remainder's ERROR 9); "
              "TOTAL 383 / 7851046.01. CONSOLIDATED (union of "
              "batches 6+7, cycle 2026-06-01): HEALTH 51 / 950387.55, "
              "MOTOR 119 / 824190.36, SME 30 / 621105.57, TRAVEL 9 / "
              "107949.00, LIFE 1 / 31014.00; TOTAL 210 / 2534646.48 "
              "(32.3 pct of book premium), 7 normalised-policy_no pairs "
              "double-consolidated -> 203 distinct. PRICES: 0. REMAINDER "
              "(batch 7 view): HELD 163 / 5125990.97 (top reason "
              "'Unresolved partner Tirupati' x140), ERROR 9 / 186055.59, "
              "DUPLICATE 97 / 860204.96 (those 97 are covered via batch "
              "6's consolidation, not missing). 114+97+163+9 = 383."),
    second_derivation=("every rupee line printed twice (SQL vs Decimal "
                       "loop, flagged inline if unequal - none were); the "
                       "gate-premium column of AUD-H1-002 foots to the "
                       "same consolidated total 2534646.48; the batch-6 "
                       "vs batch-7 staging matrices reconcile the two "
                       "ingests (96+1+9+277 = 114+97+9+163 = 383)"),
    finding=("per BLOCKER, resolving would expose (premium ceilings, not "
             "commission - no rate resolves for June): motor decision -> "
             "119 rows / Rs 824190.36; slab+grid June dating -> 75 rows / "
             "Rs 1505656.40; 3 transaction spellings -> 7 rows / Rs "
             "147575; pre-2026 config dating -> 6 rows / Rs 21862; SME "
             "insurer mapping -> 2 rows / Rs 4934.75; 1 source-data date "
             "fix -> Rs 30427.97. OUTSIDE the platform entirely: Rs "
             "5312046.56 of book premium never consolidated - dominated "
             "by the Tirupati question (AUD-C4/C5 territory), which is a "
             "client masters decision, not code."),
    impact=("the first honest per-product coverage statement for the real "
            "book; 67.7 pct of the book's premium is not even in scope "
            "for pricing until the masters/holds are resolved"),
    money_at_risk="none directly - a coverage fact, no figure moves",
    production_path=("yes - staging/consolidation state read from the "
                     "real DB; pricing observed via the production "
                     "command on the byte-copy"),
    repro=("PYTHONIOENCODING=utf-8 .venv\\Scripts\\python "
           "docs/audit-2026-08/probes/phaseH_h2_coverage.py"),
    owner="undecided",
    fix_sketch=("the unlock list IS the sketch; sequencing is Tanish's + "
                "finance's call after the audit"),
)

rec(
    id="AUD-H2-002", area="H2 pair fidelity",
    title=("sharpens AUD-C3-001 (no supersede): 4 of the 7 double-"
           "consolidated pairs carry DIFFERENT premiums between their two "
           "copies (largest gap Rs 313.56: 12760 vs 12446.44), 5 of 7 "
           "pairs sit entirely inside a SINGLE ingest (4 in batch 6, 1 in "
           "batch 7), and a production run mints TWO HOLD records per "
           "pair"),
    severity="MONEY", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=("AUD-C3-001 (FINDINGS.jsonl): '7 policy pairs are "
                      "BOTH consolidated under DIFFERENT partners (Rs "
                      "131,417.73 premium double-counted)'"),
    method=("phaseH_h2_coverage.py: normalised policy_no (uppercase "
            "alphanumerics) grouped over the cycle's 210 policies; the "
            "probe prints every copy's policy id, batch, premium and "
            "partner plus a SINGLE-INGEST/CROSS-BATCH tag per pair; the "
            "run's records for each pair read from the byte-copy. The "
            "initial draft undercounted single-ingest pairs at 3 (it "
            "batch-checked only the differing-premium pairs) - caught by "
            "the pre-append refute pass, all three refuters "
            "independently, and corrected against the extended probe "
            "output."),
    evidence=("pairs [copies as id/batch/premium/partner]: "
              "13202110627MTP2410222354 [168 b7 12138 p69; 212 b7 12138 "
              "p9] SINGLE-INGEST b7; B4002618 [12 b6 28941 p69; 83 b6 "
              "28941 p9] SINGLE-INGEST b6; B4609824 [88 b6 47036 p9; 115 "
              "b7 47036 p40] CROSS-BATCH; D272159039 [40 b6 12760 p18; "
              "92 b6 12446.44 p9] SINGLE-INGEST b6; D272168424 [41 b6 "
              "9074 p69; 93 b6 9074.16 p9] SINGLE-INGEST b6; D272484275 "
              "[87 b6 20531.32 p9; 161 b7 20531 p10] CROSS-BATCH; "
              "D275057614 [49 b6 1251 p69; 95 b6 1250.81 p9] "
              "SINGLE-INGEST b6. pairs=7 (5 single-ingest, 2 "
              "cross-batch). After the run every pair shows record "
              "statuses ['HOLD','HOLD']. Min-basis one-copy sum "
              "131417.25; phase C's 131417.73 = the same 7 pairs with "
              "the other copy chosen on D272168424 (+0.16) and "
              "D272484275 (+0.32)."),
    second_derivation=("131417.73 - 131417.25 = 0.48 = 0.16 + 0.32 "
                       "reconciles the two figures exactly; the pair "
                       "membership (7) and partner-disagreement fact "
                       "match AUD-C3-001 independently; the numbers "
                       "refuter reproduced the per-copy batch "
                       "attribution by its own SQL before the probe was "
                       "extended to print it"),
    finding=("the two copies of a double-consolidated policy are not the "
             "same row twice: 4 of 7 pairs disagree on premium (one by Rs "
             "313.56 - a gross-vs-net-looking gap), so 'the double-counted "
             "premium' is only definable per copy-choice, and both "
             "AUD-C3-001's 131417.73 and this probe's 131417.25 are "
             "correct on their stated basis. FIVE of the seven pairs "
             "double-consolidated within a SINGLE ingest (4 in batch 6, "
             "1 in batch 7), so the cross-batch re-ingest is the MINORITY "
             "mechanism - the book's own second block double-consolidates "
             "in one pass. A production run materialises each pair as two "
             "HOLD records - held money double-counted on the Master "
             "Payout HOLD rollup the day these rows become priceable. "
             "Severity MONEY per the sharpening precedent (AUD-E1-002 -> "
             "B4-001): beyond C3-001's double-pay ceiling, a single-"
             "partner adjudication must also choose WHICH copy's premium "
             "is the commission base - a wrong copy-choice is a wrong "
             "rupee base."),
    impact=("sharpens the AUD-C3-001 class: the dedup fix must reconcile "
            "premium disagreement between copies, not just collapse "
            "identical rows - and must handle the single-ingest majority, "
            "not only re-ingest twins"),
    money_at_risk=("none today - both copies of every pair are HOLD. Once "
                   "priceable: the double-pay ceiling stays AUD-C3-001's; "
                   "additionally a wrong copy-choice shifts the premium "
                   "base by up to Rs 313.56 on D272159039 (and by paise "
                   "on 3 more pairs)"),
    production_path=("yes - consolidation state is the real DB's; the "
                     "two-records observation is the production run on "
                     "the byte-copy"),
    repro=("PYTHONIOENCODING=utf-8 .venv\\Scripts\\python "
           "docs/audit-2026-08/probes/phaseH_h2_coverage.py"),
    owner="us",
    fix_sketch=("the AUD-C3-001 fix must state a premium-reconciliation "
                "rule for pair copies (or hold both pending the client's "
                "answer) - NOT this sprint"),
)

# ---------------------------------------------------------------------------
# H3 - the critical path to a payout file
# ---------------------------------------------------------------------------

rec(
    id="AUD-H3-001", area="H3 critical path",
    title=("the critical path to a payout file, stated honestly: the 6 "
           "upstream steps HAVE run on real data (audited where a writer "
           "exists - the seeded base master excepted, AUD-E2-003); the 6 "
           "downstream money-bearing steps - calc run, approvals, "
           "real-MIS reconcile, generate+documents, ledger, send - have "
           "run on NOTHING real, anywhere"),
    severity="INFO", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=None,
    method=("phaseH_h3_evidence.py: pure read-only sqlite over the real "
            "DB - the full AuditLog action census, then per-step "
            "evidence; hosted cells are cited from the phase-F records, "
            "not re-observed (connecting needs Tanish's go per plan F1). "
            "The pre-append refute pass corrected the draft twice: the "
            "title's step arithmetic (7+5 vs the enumeration's 6+6) and "
            "an unqualified '(audited, dated)' that overstated against "
            "AUD-E2-003 (9 of 23 insurers seed-written unaudited; 4 of "
            "76 slab rows synthetic-era)."),
    evidence=("KEYSTONE: June-cycle CommissionRecords = 0; "
              "calc_run_executed audit rows = 0 (of 1924 total). EVER-ON-"
              "REAL (local): upload+consolidate batches 6/7 audited "
              "2026-08-07/2026-08-10; masters: vendor_partner_created "
              "x72 (08-03), insurer_created x14 + insurer_alias_added "
              "x17, partner_created x2 + partner_alias_added x20, "
              "MEMBERSHIP_ALIAS_ADDED x14 - the 23-row insurer master's "
              "other 9 rows are seed_reference_data-written with NO "
              "audit trail (23 insurers vs 14 insurer_created; the "
              "AUD-E2-003 unaudited parallel path); grid bless: "
              "RATE_GRID_CELL_LOADED x1492, ACTIVATED x16 (08-03); "
              "slabs: 76 assignment rows of which 72 are the s63 real "
              "act (audited 2026-08-03) and 4 are synthetic-era "
              "(2026-07-22, partners Anand Insure / Sundar Associates / "
              "Patel and Co / GreenLeaf Advisors - the last effective "
              "2026-04-01); calc config GST_PCT 18 / TDS_PCT 1|2 all "
              "effective 2026-01-01 (RENEWAL_HOLD_PCT rows: 0 - "
              "AUD-B8-001 still true); source template id 6 on both "
              "real batches. NEVER-"
              "ON-REAL: all 16 Approval rows ride batch 1 "
              "('seed_dev_data (synthetic).xlsx'), dated 2026-07-22; the "
              "ONE ReconciliationRun is 'seed_dev_data insurer MIS "
              "(synthetic).xlsx' (7 MIS rows); the 4 GENERATED payout "
              "batches ride Anand Insure / Sundar Associates / Patel "
              "and Co / GreenLeaf Advisors (synthetic); Document rows 0; "
              "PaymentLedgerEntry rows 4 (those batches); Notification "
              "21 STAGED, 0 SENT. Local accounts: the six dev users."),
    second_derivation=("the keystone alone implies the rest (no June "
                       "record -> nothing downstream can reference the "
                       "real book), and each downstream table was ALSO "
                       "checked directly - two independent routes to "
                       "every 'never'"),
    finding=("step -> owner -> ever on real data: [1] closure upload - "
             "Ops/client - YES local (hosted: only a TEST file, "
             "AUD-F1-002); [2] master resolve/onboarding - Ops - YES "
             "(s63/s78 local; s81 hosted by the client + Tanish per the "
             "ledger; the 9 seed-era insurer rows carry no audit trail, "
             "AUD-E2-003); [3] consolidate - Ops - YES local; [4] grid "
             "load+bless - Finance+Tanish - YES (s62); [5] slabs - "
             "Finance - YES (72 real + 4 synthetic-era); [6] calc config "
             "- Finance - YES (GST/TDS; "
             "RENEWAL_HOLD_PCT still unset locally); [7] CALC RUN - "
             "Finance/Admin - NEVER (0 audit rows, 0 real records; "
             "hosted trail likewise shows none, AUD-F1/s80); [8] "
             "approvals chain - Pooja/Rashi/Deepak/Finance - NEVER real "
             "(16 rows, all synthetic, one day 2026-07-22); [9] "
             "reconcile a real insurer MIS - Ops - NEVER (the six real "
             "statements were dry-PARSED only, DR-1c); [10] generate "
             "advice+MIS - Finance/Admin - NEVER real (4 synthetic "
             "batches; 0 stored Documents, AUD-D1-006); [11] ledger - "
             "Finance - NEVER real (4 synthetic entries); [12] send - "
             "seam (b) - NEVER anywhere (no dispatch path by "
             "construction, U-8; 0 SENT; the outbound file record has "
             "no send-state, AUD-G4-001). The real approval-chain "
             "humans exist as accounts only on hosted (s67/s68)."),
    impact=("every step that decides or moves money is untested on real "
            "data end to end; the first real run will be the first time "
            "the chain executes outside fixtures - plan accordingly "
            "(dry-run + read-back at each gate)"),
    money_at_risk="none directly - a state-of-the-world record",
    production_path=("yes - read-only census of the real DB; hosted "
                     "cells cited from phase-F records, marked as such"),
    repro=("PYTHONIOENCODING=utf-8 .venv\\Scripts\\python "
           "docs/audit-2026-08/probes/phaseH_h3_evidence.py"),
    owner="us",
    fix_sketch=("the July-cycle plan should schedule the FIRST real "
                "execution of steps 7-12 as separately signed, "
                "read-back-verified acts - already the standing rule"),
)


# ---------------------------------------------------------------------------

def main():
    dry = None
    if "--dry-run" in sys.argv:
        dry = Path(sys.argv[sys.argv.index("--dry-run") + 1])
    existing = set()
    if LOG.exists():
        for line in LOG.read_text(encoding="utf-8").splitlines():
            if line.strip():
                existing.add(json.loads(line)["id"])
    out = []
    for r in R:
        if r["id"] in existing:
            print("SKIP (already in log): %s" % r["id"])
            continue
        out.append(json.dumps(r, ensure_ascii=True))
    if dry is not None:
        dry.write_text("\n".join(out) + ("\n" if out else ""),
                       encoding="utf-8")
        print("dry-run: %d record(s) written to %s" % (len(out), dry))
        return
    with open(LOG, "a", encoding="utf-8", newline="\n") as f:
        for line in out:
            f.write(line + "\n")
    print("appended %d record(s) to %s" % (len(out), LOG))


if __name__ == "__main__":
    main()
