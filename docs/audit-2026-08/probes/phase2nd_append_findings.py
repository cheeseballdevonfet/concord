"""Second pass: append the pass's findings records to FINDINGS.jsonl.

APPEND-ONLY writer for the audit log. Idempotent: an id already present in
the log is skipped, never rewritten. Every record was authored from output
RE-RAN FIRST-HAND during the second pass (not from the refuters' claims -
each correction below was reproduced by the caller before it was written).
scripts/audit_log.py --validate is the gate.

The second pass ran ten independent adversarial refuters over all 96
current records (docs/SPRINT_SYSTEM_AUDIT_PLAN.md section 4). No finding was
OVERTURNED. Seven carried a wrong internal claim while their verdict stood;
each is superseded here with the corrected, final version. The pass also
closed a mechanical gap in the validator itself (extra-field non-ASCII) -
see scripts/audit_log.py and AUD-2ND-001.

Usage:  .venv\\Scripts\\python docs/audit-2026-08/probes/phase2nd_append_findings.py
        [--dry-run PATH]   # write the drafts to PATH instead of the real log
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
LOG = ROOT / "docs" / "audit-2026-08" / "FINDINGS.jsonl"
SESSION = "audit second pass, 2026-08-11"

R = []


def rec(**kw):
    base = dict(phase="2nd", supersedes=None, session=SESSION)
    base.update(kw)
    R.append(base)


# ---------------------------------------------------------------------------
# AUD-2ND-001 - supersedes AUD-0-001: the validator gap WAS mechanical, and
# it is now closed in this same pass.
# ---------------------------------------------------------------------------

rec(
    id="AUD-2ND-001", area="2nd pass over phase 0 (validator integrity)",
    title=("supersedes AUD-0-001: the validator's residual gap was NOT "
           "'judgment-shaped' - it was MECHANICAL. A non-ASCII value in an "
           "EXTRA (non-required) field validated clean because the "
           "printable-ASCII check looped only over REQUIRED_FIELDS. "
           "OBSERVED and CLOSED in this pass (RED->GREEN)"),
    severity="INFO", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=("AUD-0-001 finding: 'Residual gaps are "
                      "judgment-shaped, not mechanical'"),
    method=("Read scripts/audit_log.py's per-value ASCII check "
            "(parse_and_validate, the REQUIRED_FIELDS loop) and saw it "
            "never scans extra keys. Built a schema-complete record "
            "carrying an extra field whose JSON-escaped value decodes to "
            "U+2192/U+200B, kept the file pure-ASCII bytes, and validated "
            "it. Then fixed the check to cover every string in the record "
            "(keys and values), added two RED fixture classes (930/931) to "
            "phase0_make_bad_records.py, regenerated the fixture, and "
            "re-proved RED->GREEN."),
    evidence=("BEFORE the fix: a complete record + "
              "'sneaky_extra':'arrow \\u2192 zwsp \\u200b here' -> "
              "'audit log VALID: 1 record(s), 0 violations' exit 0 (file "
              "bytes pure-ASCII True; extra value non-ASCII after decode "
              "True). AFTER the fix, same file -> 'AUDIT LOG INVALID ... "
              "line 1 (AUD-0-001): 'sneaky_extra' contains U+2192 - every "
              "value must be printable ASCII' exit 1; a non-ASCII extra "
              "KEY -> \"field name 'extra?key' contains U+2192\" exit 1. "
              "GREEN preserved: real log 'VALID: 98 record(s)' exit 0; "
              "phase0_good_records 'VALID: 3' exit 0; regenerated "
              "phase0_bad_records now '34 violation(s) across 29 parsed "
              "record(s)' exit 1, naming AUD-0-930 (extra value) and "
              "AUD-0-931 (extra key)."),
    second_derivation=("Two routes: (1) the validator run above; (2) source "
                       "read - the pre-fix loop iterated REQUIRED_FIELDS "
                       "only (line ~167), so any key not in that tuple was "
                       "never passed to _first_bad_char; confirmed by the "
                       "fact that no current record carries an extra key "
                       "(so the added all-fields scan changes no existing "
                       "verdict)."),
    finding=("The forcing function had a mechanical hole, not merely the "
             "acknowledged judgment-shaped ones (evidence quality, negated "
             "DERIVED phrase, whole-file truncation). A finding could have "
             "smuggled a cp1252-mangling glyph into an unknown field and "
             "entered the log clean, defeating the pure-ASCII contract the "
             "docstring states at line 33. Closed this pass: the ASCII "
             "check now covers every string in the record; two RED fixture "
             "classes pin it so it cannot regress."),
    impact=("The audit log's own integrity guarantee. No current record "
            "exploited the gap (all 98 carry exactly the required fields), "
            "so nothing already logged is affected; the fix is preventive."),
    money_at_risk="none",
    production_path=("this is the audit harness, not the money system - "
                     "the 'production path' is the log's own validation "
                     "gate, which now enforces the documented contract"),
    repro=("python docs/audit-2026-08/probes/phase0_make_bad_records.py && "
           "python scripts/audit_log.py --validate --file "
           "docs/audit-2026-08/probes/phase0_bad_records.jsonl"),
    owner="us",
    fix_sketch=("DONE this pass in scripts/audit_log.py - scan all "
                "record.items() (keys + string values) for the ASCII "
                "check, skipping our own _line int."),
    supersedes="AUD-0-001",
)


# ---------------------------------------------------------------------------
# AUD-2ND-002 - supersedes AUD-G1-005: 'two identical pairs' is imprecise.
# ---------------------------------------------------------------------------

rec(
    id="AUD-2ND-002", area="2nd pass over phase G (claims record)",
    title=("supersedes AUD-G1-005: the book does NOT carry 'two identical "
           "pairs' - the B6894857 pair is identical only in the "
           "platform-staged fields and the dedup_key; its book "
           "customer-name cell DIFFERS (two customers under one policy "
           "number). The verdict stands; the identity claim is corrected"),
    severity="CORRECTNESS", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=("AUD-G1-005 title/finding: 'the book carries TWO "
                      "identical pairs'"),
    method=("DB route the first pass (workbook count) did not use: per-batch "
            "field-by-field diff of the two B6894857 staging rows in each "
            "ingest, including a key-by-key diff of their raw JSON blobs, "
            "over file:backend/db.sqlite3?mode=ro."),
    evidence=("Batch 6: ids 202/203, dedup_key_equal=True, raw diff key "
              "'insurer' -> SA***(11ch) vs Ba***(18ch). Batch 7: ids "
              "585/586, same shape. Both rows in each pair: HELD, reason "
              "\"Unresolved partner 'Tirupati'\", premium 762, insurer_raw "
              "'Care Insurance Limited'. The differing 'insurer' raw key is "
              "the book's column B, which source_templates.py records as "
              "LABELLED 'insurer' but HOLDING customer names - so the two "
              "rows are two different CUSTOMERS, not one policy twice."),
    second_derivation=("The other repeated policy_no, D273789280, IS a true "
                       "identical duplicate: row 221 CONSOLIDATED + row 251 "
                       "DUPLICATE ('Duplicate of row 221 ... identical.') - "
                       "so exactly one of the two repeated pairs is "
                       "adjudicated, confirming G1-005's core point while "
                       "correcting 'identical'."),
    finding=("s72's 'the one real duplicate in the book was caught by "
             "dedup_key' remains a wrong closure (the Tirupati pair sat "
             "un-adjudicated, both rows held at the name stage) - the "
             "CORRECTNESS verdict stands. But the pair is NOT identical: it "
             "differs in the customer-name cell, matching only in every "
             "platform-staged field and the dedup_key (customer_name is "
             "deliberately unmapped). This is exactly what AUD-C3-002 (the "
             "record G1-006 was superseded into) adjudicated: two "
             "customers, one policy number - a silent under-pay risk if the "
             "partner ever resolves, not the feared double-pay."),
    impact=("the claim, not a new money path - the exposure is tracked by "
            "AUD-C3-002. Correcting 'identical' matters because it flips "
            "the failure direction (under-pay, not double-pay)."),
    money_at_risk="none directly (the exposure rides AUD-C3-002)",
    production_path=("describes staged real rows as production consolidated "
                     "them; no simulation"),
    repro=(".venv\\Scripts\\python -c \"import sqlite3,json; "
           "c=sqlite3.connect('file:backend/db.sqlite3?mode=ro',uri=True); "
           "rows=c.execute(\\\"SELECT batch_id,id,dedup_key,raw FROM "
           "core_ingestionrow WHERE policy_no='B6894857' ORDER BY "
           "batch_id,source_row_number\\\").fetchall(); print(rows)\""),
    owner="us",
    fix_sketch=("none - this corrects a claim; the underlying dedup gap is "
                "AUD-C3-002's."),
    supersedes="AUD-G1-005",
)


# ---------------------------------------------------------------------------
# AUD-2ND-003 - supersedes AUD-G2-002: the quotes are not 'only in WORKLOG'.
# ---------------------------------------------------------------------------

rec(
    id="AUD-2ND-003", area="2nd pass over phase G (correspondence record)",
    title=("supersedes AUD-G2-002: the CONTROL verdict stands (the Tanish "
           "sign-offs are prose-only, no transcript) but the evidence "
           "claim 'the quotes appear only inside WORKLOG entries' is "
           "FALSE - docs/SPRINT_LAUNCH_BLOCKERS_PLAN.md carried three of "
           "the five verbatim, incl. the blanket authorisation, before the "
           "record's own session"),
    severity="CONTROL", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=("AUD-G2-002 evidence: 'the quotes appear only inside "
                      "WORKLOG entries'"),
    method=("Repo-wide grep for the quoted directives across *.md/*.py/*.txt/"
            "*.jsonl (the first pass searched correspondence/, docs/ and "
            "client_data listings and concluded WORKLOG-only), then dated "
            "the extra hit's file against the record's session commit."),
    evidence=("grep 'SIGNOFF OR ANYTHING' -> docs/WORKLOG.md, "
              "docs/audit-2026-08/FINDINGS.jsonl AND "
              "docs/SPRINT_LAUNCH_BLOCKERS_PLAN.md. That plan file, line "
              "33: '> SIGNOFF OR ANYTHING u have it from me already\" - the "
              "seam sign-off for'; plus two 'Tanish, verbatim:' quotes "
              "(grep -c = 2). git log: the file last changed 06f753a "
              "2026-08-09 01:07 +0530 - BEFORE the record's session (phase "
              "G, 2026-08-10)."),
    second_derivation=("Independent of grep: the plan file is a tracked "
                       "docs/ file present at the phase-G commit, so a "
                       "reader at that date could open it and find the "
                       "blanket sign-off restated - the 'only WORKLOG' "
                       "evidence is falsifiable from the same tree the "
                       "method searched."),
    finding=("The seam-(c) authority chain is still prose-only: no chat "
             "transcript or independent-channel record of any Tanish "
             "sign-off exists, and a sprint plan restating the words is the "
             "same self-authored class as the ledger - the CONTROL finding "
             "is untouched. But 'only inside WORKLOG entries' overstated "
             "the scope: the quotes also live in "
             "docs/SPRINT_LAUNCH_BLOCKERS_PLAN.md, which is where a reader "
             "would most plausibly look."),
    impact=("the authority record for real-data writes; the correction "
            "narrows only the evidence wording, not the control gap."),
    money_at_risk="none",
    production_path=("describes the repo's own files; no production path"),
    repro=("grep -rn 'SIGNOFF OR ANYTHING' docs/ correspondence/ | sort"),
    owner="us",
    fix_sketch=("none - the control gap (prose-only authority) is the "
                "standing item; this corrects the evidence scope."),
    supersedes="AUD-G2-002",
)


# ---------------------------------------------------------------------------
# AUD-2ND-004 - supersedes AUD-B2-002: nothing parses the category prefix.
# ---------------------------------------------------------------------------

rec(
    id="AUD-2ND-004", area="2nd pass over phase B (money path)",
    title=("supersedes AUD-B2-002: the three category-fidelity defects "
           "(a)(b)(c) all stand, but the second_derivation is wrong - "
           "NOTHING downstream parses the '[CATEGORY]' reason prefix; "
           "payouts.py passes hold_reason through VERBATIM. The category is "
           "even less consumed than stated (human eyes only)"),
    severity="CORRECTNESS", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=("AUD-B2-002 second_derivation: 'the only category "
                      "carrier downstream is the reason-text prefix that "
                      "payouts.py parses by string convention'"),
    method=("Re-read engine.py:325-327 (the '[%s] %s' flatten) and the "
            "resolver slab->VERSION path; confirmed CommissionRecord has no "
            "hold_category column (sqlite mode=ro PRAGMA); then grepped "
            "every backend and frontend consumer for a prefix parse "
            "(startswith('['), split, regex on the bracket)."),
    evidence=("engine.py:325-327: reason = '[%s] %s' % "
              "(resolution.hold_category, resolution.hold_reason); "
              "_hold(reason[:500],...). sqlite: 'hold_category column "
              "present: False'. payouts.py:180: 'hold_reason': "
              "item.hold_reason (verbatim pass-through); serializers pass "
              "it through unchanged. grep for \"startswith('[')\" / bracket "
              "prefix regex across backend/core/*.py and frontend/src -> "
              "ZERO hits."),
    second_derivation=("Two routes agree: static (no hold_category column; "
                       "no parser) and behavioural (payouts.display_status "
                       "buckets on the status ENUM, never on reason text) - "
                       "the category label reaches only a human reading the "
                       "reason string."),
    finding=("All three B2-002 defects reproduce: (a) the structured "
             "category is flattened to a text prefix and truncated at 500; "
             "(b) a STEP-0 slab miss is labelled VERSION; (c) a "
             "present-but-unrecognised transaction reads 'blank/absent' at "
             "the resolver. The verdict and severity are right. Only the "
             "second_derivation's code attribution is false: no code parses "
             "the prefix anywhere, so triage-by-category is human-only and "
             "the fidelity loss is even more complete than the record "
             "implied - which strengthens, not weakens, the finding."),
    impact=("triage/debuggability of holds; no money moves on the category. "
            "The correction removes a false code-behaviour claim from the "
            "log."),
    money_at_risk="none",
    production_path=("engine.py and payouts.py read at HEAD; the flatten "
                     "fires on every resolver hold in production"),
    repro=".venv\\Scripts\\python docs/audit-2026-08/probes/phaseB_money_orm.py",
    owner="us",
    fix_sketch=("none this sprint - if fixed, carry hold_category as a "
                "structured field rather than a reason prefix."),
    supersedes="AUD-B2-002",
)


# ---------------------------------------------------------------------------
# AUD-2ND-005 - supersedes AUD-B6-001: Zurich Kotak is spelling-blocked, not
# row-less.
# ---------------------------------------------------------------------------

rec(
    id="AUD-2ND-005", area="2nd pass over phase B (money path)",
    title=("supersedes AUD-B6-001: every headline number stands (50/5/11 "
           "at record time, Rs 9,073.30 / Rs 8,989.41 / Rs 25,689.87) but "
           "'Zurich Kotak fresh 14.5% (no row)' is WRONG - the book HAS a "
           "Kotak row and its cell equals the 14.5% the client paid; the "
           "policy is spelling-blocked, not row-less. National remains "
           "genuinely row-less"),
    severity="MONEY", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=("AUD-B6-001 finding: 'insurers the referral book has "
                      "no row for (National, Zurich Kotak)' / evidence "
                      "'Zurich Kotak fresh 14.5% (no row)'"),
    method=("Re-derived the Kotak membership + the unique 14.5 cell by raw "
            "SQL mode=ro, then re-ran the record's own probe "
            "(phaseB_second_chart.py --compare) and read the Zurich Kotak "
            "row's printed hold reason."),
    evidence=("MembershipEntry id 8: source_key 'Kotak' -> ROW_CLUSTER_9 "
              "(table 1), created 2026-08-03 14:28 - present at the "
              "record's session. v16 has exactly ONE cell at rate 14.5: key "
              "{'business_type':'FRESH','sa_band':'SA_GTE_10L',"
              "'rate_row':'ROW_CLUSTER_9'}. The probe's own comparison row: "
              "('`261674923800','Health','Regular','Fresh','zurich kotak',"
              "'12603','0.145',\"insurer 'zurich kotak' unmapped/ambiguous\") "
              "- held on the SPELLING, and 0.145 == the unique 14.5 cell. "
              "The insurer was renamed 'Zurich Kotak General Insurance ...' "
              "under Zurich's stake, so the policy spelling misses the "
              "'Kotak' membership key."),
    second_derivation=("Cross-check: this is the SAME spelling-blocked class "
                       "the record correctly assigned to Universal Sompo "
                       "(and the s81 aliases later flipped those 2 rows to "
                       "match, moving the live count to 52/5/9). National "
                       "Insurance, by contrast, has no membership entry at "
                       "any spelling - genuinely row-less. So the "
                       "'(National, Zurich Kotak)' pairing conflates two "
                       "different causes."),
    finding=("B6-001's money conclusions are all correct and independently "
             "reproduced. The one wrong claim: Zurich Kotak is not "
             "row-less. The book carries a Kotak row whose "
             "TYPE_1/FRESH/SA_GTE_10L rate is exactly the 14.5% the client "
             "paid; only the renamed insurer spelling blocks the match "
             "(fixable by an alias, like Universal Sompo). This matters "
             "because the fix_sketch feeds a 'no row exists' list into a "
             "client ask - asking the client about a row that already "
             "exists. Secondary nit: the probe's census counts 63 "
             "policy-bearing Health rows; a 64th Health row (SERNET "
             "Financial Services, SAAS Renewal, premium 38,825, chart rate "
             "13%) has NO policy number and sits outside the whole 66-row "
             "comparison - unclassified."),
    impact=("the client ask derived from B6-001: one 'missing row' is "
            "actually an alias gap, not a missing rate. The paise figures "
            "are unaffected (all correct)."),
    money_at_risk=("unchanged from AUD-B6-001: Rs 9,073.30 gross "
                   "client-paid-above-grid + Rs 25,689.87 their-net on "
                   "we-hold rows, on this book. The Kotak correction moves "
                   "no rupee - it reclassifies WHY one row holds (spelling, "
                   "not missing rate)."),
    production_path=("the probe runs the real book against the loaded grid; "
                     "the hold reason is the production resolver's own "
                     "output"),
    repro=(".venv\\Scripts\\python "
           "docs/audit-2026-08/probes/phaseB_second_chart.py --compare  "
           "(read the 'zurich kotak' row) + a mode=ro query for "
           "MembershipEntry source_key='Kotak' and the rate=14.5 cell"),
    owner="undecided",
    fix_sketch=("split the 'no grid row' client ask into (i) genuinely "
                "row-less insurers (National) and (ii) spelling/alias gaps "
                "(Zurich Kotak, Universal Sompo) - the latter need an alias, "
                "not a new rate."),
    supersedes="AUD-B6-001",
)


# ---------------------------------------------------------------------------
# AUD-2ND-006 - supersedes AUD-B9-001: the '312 rows' denominator is phantom.
# ---------------------------------------------------------------------------

rec(
    id="AUD-2ND-006", area="2nd pass over phase B (motor readiness)",
    title=("supersedes AUD-B9-001: the four-act activation finding stands "
           "(0 MotorBasisRule rows, 77/96 real motor policies, matrix == "
           "finance text) but '138 of the June payout's 312 rows' is wrong "
           "- the sheet has 241 policy-bearing rows, so motor is 138/241 "
           "(57%), not 138/312 (44%)"),
    severity="CONTROL", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=("AUD-B9-001 finding: '138 of the June payout's 312 "
                      "rows'"),
    method=("Counted the 'June Master Payout' sheet myself with openpyxl "
            "read_only over client_data/'June Master Payout _V2_after red "
            "delete.xlsx', scanning to row 400 and taking every non-empty "
            "row + a segment census."),
    evidence=("non-empty rows: 243 (last content row 243) = 1 header + 242 "
              "data rows; 241 carry a policy number, 1 does not (row 221, "
              "SERNET Financial Services, no policy). Segment census: "
              "Health 64, Health-Travel 3, Motor 138, SME 36, Life 1 = 242. "
              "There is no 312-row population anywhere in the sheet."),
    second_derivation=("Cross-check with the same phase's AUD-B6-001 census "
                       "(63 policy-bearing Health + 3 Travel + 138 Motor + "
                       "36 SME + 1 Life = 241) - the two independent counts "
                       "agree on 241 policy-bearing rows and 138 Motor. The "
                       "probe re-run's own census line prints the same "
                       "138 Motor."),
    finding=("B9-001's substance is right and re-derived: motor cannot mint "
             "a number today (engine gate + resolver STEP 0 + empty basis "
             "matrix), and activation day needs four acts (grid answer, "
             "matrix load, version activation, frozen-region edit). The "
             "'312 rows' denominator is a phantom - the sheet has 241 "
             "policy-bearing rows. Correctly stated, motor is the majority "
             "of the paid book (138/241 = 57%), which strengthens the "
             "point."),
    impact=("the scale statement for motor readiness; the correction makes "
            "motor a larger share of the book, not smaller."),
    money_at_risk="none (motor is platform-held; no figure minted)",
    production_path=("reads the client workbook directly; the 77/96 and "
                     "0-rows facts are mode=ro over the real DB"),
    repro=(".venv\\Scripts\\python -c \"import openpyxl; "
           "wb=openpyxl.load_workbook(r'client_data/June Master Payout "
           "_V2_after red delete.xlsx',read_only=True,data_only=True); "
           "ws=wb['June Master Payout']; "
           "rows=[r for r in ws.iter_rows(min_row=2,max_row=400,"
           "values_only=True) if any(c not in (None,'') for c in r)]; "
           "print(len(rows),'data rows')\""),
    owner="us",
    fix_sketch=("none - a count correction; the four-act activation package "
                "is the standing item."),
    supersedes="AUD-B9-001",
)


# ---------------------------------------------------------------------------
# AUD-2ND-007 - supersedes AUD-E2-002: the resurrection SUCCEEDED. AuditLog
# append-only is bypassable via _base_manager (pure ORM, no raw SQL).
# ---------------------------------------------------------------------------

rec(
    id="AUD-2ND-007", area="2nd pass over phase E (audit-trail control)",
    title=("supersedes AUD-E2-002: the resurrection SUCCEEDED - AuditLog "
           "append-only is enforced only on the public `objects` manager; "
           "`AuditLog._base_manager.update()/delete()` (pure Python ORM, NO "
           "raw SQL) mutates and DELETES append-only rows. The claim 'every "
           "app-level mutation path is blocked' is false"),
    severity="CONTROL", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=("AUD-E2-002 finding: 'every app-level mutation path "
                      "is blocked and observed to change nothing. Raw SQL / "
                      "direct DB access remains the acknowledged bypass (no "
                      "DB trigger).'"),
    method=("On a byte-COPY of backend/db.sqlite3 (real DB untouched, md5 "
            "printed before/after), imported core.models.AuditLog under "
            "Django, confirmed the public manager IS guarded, then drove "
            "update() and delete() through AuditLog._base_manager - "
            "Django's documented vanilla base manager, used internally for "
            "cascades/validation."),
    evidence=("type(AuditLog.objects) = ManagerFromAuditLogQuerySet; "
              "type(AuditLog._base_manager) = Manager (distinct). "
              "AuditLog.objects.filter(pk=1).update(...) -> TypeError "
              "'AuditLog is append-only: update() is forbidden.' (guard "
              "holds). BUT AuditLog._base_manager.filter(pk=1)."
              "update(action='HACKED_VIA_BASE') -> rowcount 1; re-read "
              "action='HACKED_VIA_BASE' (persisted). "
              "AuditLog._base_manager.filter(pk=1).delete() -> "
              "(1,{'core.AuditLog':1}); count 1924->1923. Real DB md5 "
              "1c0e8e2f0e1cb974ad19b030fed64735 identical before and after."),
    second_derivation=("Source read at HEAD: the raise-on-mutate overrides "
                       "live on AuditLogQuerySet, which backs `objects` "
                       "only; `_base_manager` is a plain Manager over the "
                       "default QuerySet with no overrides. Django resolves "
                       "_base_manager from Meta.base_manager_name (unset -> "
                       "a vanilla Manager), so the guard was never on the "
                       "path _base_manager uses."),
    finding=("E2-002's REFUTED verdict was right about the PUBLIC manager "
             "(objects.update/delete/bulk_update, instance save-as-update "
             "and delete all raise) but wrong that 'every app-level "
             "mutation path is blocked' - `_base_manager` is an app-level "
             "pure-ORM path, reachable in one line by any developer, that "
             "both edits and deletes append-only rows with no raw SQL and "
             "no DB trigger. The append-only guarantee is therefore NOT "
             "complete; it is a CONTROL gap, not a settled non-defect. This "
             "sits beside the Django-admin back-door (AUD-E2-001) as a "
             "second unguarded audit-trail write surface."),
    impact=("the audit trail's tamper-evidence - the property every other "
            "control leans on. No occurrence today (0 staff accounts, code "
            "does not call _base_manager mutations), but the guarantee the "
            "log relied on is narrower than recorded."),
    money_at_risk="none directly (a control surface, not an occurrence)",
    production_path=("OBSERVED on a byte-copy running the real models "
                     "unmodified; the bypass is in the shipped model layer, "
                     "not a test artifact"),
    repro=(".venv\\Scripts\\python docs/audit-2026-08/probes/"
           "phaseE_e2_audit.py  then, on a byte-copy: "
           "AuditLog._base_manager.filter(pk=<any>).update(action='X')"),
    owner="us",
    fix_sketch=("set AuditLog.Meta.base_manager_name to the guarded manager "
                "(or add a pre_save/pre_delete signal or a DB trigger) so "
                "_base_manager cannot mutate append-only rows."),
    supersedes="AUD-E2-002",
)


# ---------------------------------------------------------------------------
# AUD-2ND-008 - the pass itself: aggregate result + material notes.
# ---------------------------------------------------------------------------

rec(
    id="AUD-2ND-008", area="2nd pass (aggregate result)",
    title=("the second pass over all 96 current records: 0 OVERTURNED, "
           "every verdict held and every headline money figure re-derived "
           "exactly; 7 records superseded for a wrong internal claim; the "
           "real DB md5 identical before and after every probe"),
    severity="INFO", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=None,
    method=("Ten independent adversarial refuters (8 per-phase + 2 "
            "cross-log) attacked all 96 current records by routes the first "
            "pass did not use, each briefed read-only with the DB opened "
            "mode=ro or via byte-copies and the real md5 reported "
            "before/after. Every CORRECT/OVERTURN candidate they raised was "
            "then re-run FIRST-HAND by the caller before any record was "
            "written."),
    evidence=("Refuter roster returned: 89 SURVIVES, 7 CORRECT, 0 OVERTURN, "
              "0 md5 alerts across 10 groups (subagent_tokens 1.75M, "
              "duration ~27min). The 7 CORRECT -> AUD-2ND-001..007, each "
              "re-verified: validator gap (RED->GREEN), B6894857 pair "
              "customer-cell diff, sign-off quotes in "
              "SPRINT_LAUNCH_BLOCKERS_PLAN.md:33, no code parses the "
              "'[CATEGORY]' prefix, Zurich Kotak spelling-blocked (probe's "
              "own 'unmapped/ambiguous' + the 14.5 cell), 241 not 312 "
              "policy rows, _base_manager audit bypass on a byte-copy. Real "
              "DB md5 1c0e8e2f0e1cb974ad19b030fed64735 unchanged throughout."),
    second_derivation=("Cross-log refuter (XLOG, no DB): the log is "
                       "internally consistent to the paisa - the "
                       "C3-001/H2-002 premium bases reconcile, the "
                       "B6-001/B4-001 figures reconcile, the supersede "
                       "chains (B3-002, G1-006) are linear and each "
                       "superseder addresses its target. Record-vs-repo "
                       "refuter (XREPO): validator exit 0, append-only git "
                       "history is a clean byte-prefix chain across all 11 "
                       "commits, all referenced repro files exist."),
    finding=("The findings log survived the adversarial pass. No verdict "
             "was overturned; no money number was wrong. Seven records "
             "carried a wrong secondary claim (a count, an evidence scope, "
             "a code attribution, an identity, one incomplete refutation) "
             "and are now made final by superseding records. The single "
             "materially new fact is the _base_manager audit-trail bypass "
             "(AUD-2ND-007). Material notes, not defects: (1) the local DB "
             "moved after phases B/C/G via the s81 alias load, so several "
             "phase-B/C/G probe re-runs now show documented drift (e.g. "
             "50/5/11 -> 52/5/9) while every batch-frozen and money number "
             "is byte-identical - each record was correct at its session "
             "date; (2) AUD-H2-001's SME premium raw-float 25,91,512.32 vs "
             "per-row-2dp 25,91,512.35 is the same 3-paise sum-semantics "
             "instability as AUD-G1-002/C7-001, in a third place - no "
             "number wrong; (3) AUD-F2-003 is escalating on the calendar - "
             "the free hosted DB expires 2026-08-19 and the paid upgrade is "
             "still unrecorded at s84."),
    impact=("establishes the log as final per the plan's 'a finding that "
            "has not survived this pass is not final' - Tanish can now read "
            "a log that has been adversarially checked end to end."),
    money_at_risk="none (a meta-record about the log's integrity)",
    production_path=("describes the audit process; the underlying money "
                     "facts are each in their own record"),
    repro=("python scripts/audit_log.py --report   (81->NN CONFIRMED after "
           "the supersessions; run to see the current split)"),
    owner="us",
    fix_sketch=("none - the pass records state; the action queue is "
                "docs/SPRINT_DEMO_READY_PLAN.md + the phase-E/H leads."),
    supersedes=None,
)


# ---------------------------------------------------------------------------
# AUD-2ND-009 - the audit's own documentation defects, fixed this pass.
# ---------------------------------------------------------------------------

rec(
    id="AUD-2ND-009", area="2nd pass (audit documentation conformance)",
    title=("two documentation defects in the audit's OWN files, found by "
           "the record-vs-repo refuter and fixed this pass: the phase table "
           "under-reported the superseded population (G row), and "
           "probes/README documented only 12 of 42 probe files"),
    severity="HYGIENE", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=("README.md phase table: G row '15' (no supersede "
                      "annotation) and probes/README.md tables (12 probes "
                      "documented)"),
    method=("Counted current records per phase three ways (JSONL phase "
            "field, session field, per-commit line deltas) and diffed "
            "probes/README.md tables against the on-disk probe listing and "
            "git ls-files."),
    evidence=("Two records are superseded: AUD-B3-002 (by AUD-C3-001) and "
              "AUD-G1-006 (by AUD-C3-002). The phase table annotated only "
              "B's ('14 (1 superseded by C)') and left G as bare '15', so a "
              "reader tallying live records per phase from 'the only place "
              "the overall state is written down' got G wrong by one. "
              "probes/ holds 42 probe files (+ README); the README tables "
              "documented 12 (phases 0/A/E) and omitted all 30 of phases "
              "B/C/D/F/G/H. FIXED this pass: the G row now reads '15 (1 "
              "superseded by C)'; probes/README gained per-phase tables for "
              "B/C/D/F/G/H. Also removed a stray gitignored "
              "__pycache__/*.pyc a prior probe run left inside probes/ "
              "(against probes/README's 'must write nothing inside the "
              "repo')."),
    second_derivation=("Independent count: the audit_log --report groups by "
                       "severity, not phase, so the README phase table is "
                       "the ONLY per-phase tally - which makes its accuracy "
                       "load-bearing for anyone reading state per phase."),
    finding=("The audit's own index lagged its content: the superseded "
             "count was under-reported for phase G, and 30 of 42 probes "
             "(every probe of phases B/C/D/F/G/H) were undocumented despite "
             "probes/README's stated purpose ('so a finding can be re-run "
             "by anyone'). All 42 were git-tracked, so re-runnability itself "
             "was intact - only the index lagged. Both fixed this pass."),
    impact=("readers of the audit README - the state and re-run index. No "
            "finding's content was wrong; every number the tables DID state "
            "was correct."),
    money_at_risk="none",
    production_path=("the audit's own documentation; no production path"),
    repro=("ls docs/audit-2026-08/probes/*.py | wc -l  (42) vs the table "
           "rows in docs/audit-2026-08/probes/README.md; and grep "
           "'supersedes' docs/audit-2026-08/FINDINGS.jsonl | wc -l  (2) vs "
           "the README phase-table annotations"),
    owner="us",
    fix_sketch=("DONE this pass - README G-row annotation + probes/README "
                "per-phase tables + pycache removed."),
    supersedes=None,
)


# ---------------------------------------------------------------------------
# AUD-2ND-010 - supersedes AUD-2ND-006: its repro used a loose emptiness
# filter and returned 243, contradicting its own evidence (242). The numbers
# are right; the repro is corrected here (found by running 2ND-006's own
# repro in this pass).
# ---------------------------------------------------------------------------

rec(
    id="AUD-2ND-010", area="2nd pass over phase B (motor readiness)",
    title=("supersedes AUD-2ND-006: its numbers stand (242 data rows / 241 "
           "policy-bearing / 138 Motor) but its OWN repro used a loose "
           "emptiness test and returned 243, over-counting one row that "
           "holds a single whitespace cell - the corrected repro (strict "
           "emptiness) returns 242 / 241, matching the evidence"),
    severity="CONTROL", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=("AUD-2ND-006 repro returned '243 data rows' while its "
                      "evidence states '242 data rows'"),
    method=("Ran AUD-2ND-006's own repro (loose "
            "'any(c not in (None,\\'\\') for c in r)') and a strict variant "
            "('any(c is not None and str(c).strip() != \\'\\' for c in r)') "
            "over the same sheet, and identified the row the two disagree "
            "on."),
    evidence=("loose data rows (min_row=2) = 243; strict = 242; the single "
              "row loose counts and strict drops is row 250, whose only "
              "content is a lone ' ' (a whitespace cell). Authoritative "
              "policy-number-column count is unchanged: with policy_no = "
              "241; total non-empty incl header = 243. So 2ND-006's "
              "evidence (243 non-empty / 242 data / 241 policy-bearing / "
              "138 Motor) is exactly right; only its repro's filter and its "
              "'243 data rows' output were loose."),
    second_derivation=("The load-bearing conclusion is untouched by route: "
                       "241 policy-bearing rows (via the 'Policy No.' "
                       "column) refutes the phantom '312' by 71 rows either "
                       "way; the strict/loose split is a single whitespace "
                       "cell, not a data row."),
    finding=("AUD-2ND-006 correctly refuted B9-001's '312 rows' (the sheet "
             "has 242 data rows, 241 policy-bearing, 138 Motor), but its "
             "repro command used a loose emptiness test that counts a lone "
             "whitespace cell as a row and printed 243, contradicting its "
             "own '242 data rows' evidence. Corrected here with a strict "
             "repro that returns 242 / 241. No headline number changes."),
    impact=("self-consistency of the second-pass log - a repro must "
            "reproduce its record's own number. The motor-readiness "
            "conclusion is unaffected."),
    money_at_risk="none",
    production_path=("reads the client workbook directly; no production "
                     "path"),
    repro=(".venv\\Scripts\\python -c \"import openpyxl; "
           "wb=openpyxl.load_workbook(r'client_data/June Master Payout "
           "_V2_after red delete.xlsx',read_only=True,data_only=True); "
           "ws=wb['June Master Payout']; "
           "rows=[r for r in ws.iter_rows(min_row=2,max_row=400,"
           "values_only=True) if any(c is not None and str(c).strip()!='' "
           "for c in r)]; "
           "print(len(rows),'strict data rows;', "
           "sum(1 for r in rows if r[6] not in (None,'') and "
           "str(r[6]).strip()!=''),'with policy_no')\""),
    owner="us",
    fix_sketch=("none - a repro precision fix; the count and the "
                "motor-readiness finding are B9-001/2ND-006's."),
    supersedes="AUD-2ND-006",
)


def main():
    dry = None
    if len(sys.argv) >= 3 and sys.argv[1] == "--dry-run":
        dry = Path(sys.argv[2])
    existing = set()
    if LOG.exists():
        for line in LOG.read_text(encoding="ascii").splitlines():
            line = line.strip()
            if not line:
                continue
            existing.add(json.loads(line)["id"])
    to_write = [r for r in R if r["id"] not in existing]
    order = ("id", "phase", "area", "title", "severity", "verdict",
             "confidence", "claim_under_test", "method", "evidence",
             "second_derivation", "finding", "impact", "money_at_risk",
             "production_path", "repro", "owner", "fix_sketch",
             "supersedes", "session")
    lines = [json.dumps({k: r[k] for k in order}, ensure_ascii=True)
             for r in to_write]
    target = dry if dry is not None else LOG
    if not to_write:
        print("nothing to append (all %d ids already present)" % len(R))
        return
    with open(target, "a", encoding="ascii") as f:
        for line in lines:
            f.write(line + "\n")
    print("appended %d record(s) to %s: %s"
          % (len(to_write), target, ", ".join(r["id"] for r in to_write)))


if __name__ == "__main__":
    main()
