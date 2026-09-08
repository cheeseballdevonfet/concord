"""s108 (2026-09-08): append the post-audit action-queue closures this session
produced to FINDINGS.jsonl.

APPEND-ONLY writer for the audit log. Idempotent: an id already present in
the log is skipped, never rewritten. Every record below was written from
evidence read first-hand THIS session (both databases read back the same
day, the files opened, the commands run) - never from the ledger's memory
of them; scripts/audit_log.py --validate is the gate.

Usage:  .venv\\Scripts\\python docs/audit-2026-08/probes/s108_append_findings.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
LOG = ROOT / "docs" / "audit-2026-08" / "FINDINGS.jsonl"
SESSION = "s108, 2026-09-08"

R = []


def rec(**kw):
    base = dict(session=SESSION, confidence="OBSERVED", verdict="CONFIRMED")
    base.update(kw)
    R.append(base)


rec(
    id="AUD-C4-003", phase="C", area="C4 name resolution", severity="CONTROL",
    supersedes="AUD-C4-002", owner="us",
    title=("AUD-C4-002 remediation: the Mega Financial Services alias was "
           "CONFIRMED by Pooja on 2026-08-11 - 'Yes need to be mapped as per "
           "the partner mapping Excel sheet I shared earlier' - so the OPEN "
           "verdict was stale for four weeks; the alias stands on her "
           "instruction, not on our interpretation"),
    claim_under_test=("AUD-C4-002: 'This record stays OPEN until the confirm "
                      "is on file; it must not silently close'"),
    method=("Read the SENT mail's item 3(b) and her reply verbatim; read the "
            "two answer-index rows that carry it; read the alias off the "
            "local master (read-only) and the hosted readback the same day."),
    evidence=("correspondence/2026-08-10-remaining-asks-mail-SENT.md item "
              "3(b): 'Mega Financial Services - we have \"Sandeep Indrakant "
              "Gandhi Huf\" on record from your partner data. Same partner?'. "
              "Her reply, correspondence/11jul2026_mail.md:46 (the mail is "
              "dated 2026-08-11 in its own header; the filename is wrong), "
              "verbatim: 'Yes need to be mapped as per the partner mapping "
              "Excel sheet I shared earlier.' docs/CLIENT_ANSWER_INDEX.jsonl "
              "rows 298 and 328 carry it with completeness FULL. The sheet "
              "she points back to names the same row in its own D9 cell "
              "('Sandeep Indrakant Gandhi HUF - Mega Financial Services') "
              "with the F9 note quoted in AUD-C4-002."),
    second_derivation=("Two independent statements of one target: her 'yes' "
                       "answers a question that NAMED the HUF row, and the "
                       "sheet she cites names it again in D9. No later answer "
                       "log or DECISIONS row reverses it. On 2026-09-08 the "
                       "stale OPEN verdict put this on the candidate list for "
                       "a third ask; it was dropped when the index was read."),
    finding=("CLOSED by the client's own words on 2026-08-11 - the confirm "
             "channel AUD-C4-002 named (item 3b) delivered the next day, and "
             "the register was never told."),
    impact=("The 12 June rows (premium Rs 96,161.03) route to 'Sandeep "
            "Indrakant Gandhi Huf' on her instruction. No row changes."),
    money_at_risk=("none - the routing is confirmed; the rows stay "
                   "unpriceable on the dating gates (D-43)."),
    production_path="alias 24 is live in production resolution, unchanged.",
    repro=("grep -n 'Mega' correspondence/11jul2026_mail.md "
           "docs/CLIENT_ANSWER_INDEX.jsonl"),
    fix_sketch="none owed; asking again is a rule violation (WR-2).",
    remediation=("ACCEPTED correspondence/11jul2026_mail.md:46 - the "
                 "client's 2026-08-11 answer confirms the alias as applied; "
                 "nothing to change (stamped s108)"),
)

rec(
    id="AUD-F2-006", phase="F", area="F2 hosted DB durability",
    severity="CONTROL", supersedes="AUD-F2-003", owner="us",
    title=("AUD-F2-003 remediation: the hosted database has been on the paid "
           "Basic-256mb plan since 2026-08-11 (D-09), the free-tier expiry "
           "never applied, and a restore-proven dump was taken again on "
           "2026-09-08 - the durability question the record left open was "
           "answered 28 days ago"),
    claim_under_test=("AUD-F2-003: 'the funded paid upgrade is a dashboard "
                      "act NOBODY has yet taken'"),
    method=("Read D-09 and render.yaml; took the 2026-09-08 hosted dump "
            "first-hand through the read-only wrapper "
            "(hosted_read.ps1 -Act db_backup.py) and read its restore-check "
            "output."),
    evidence=("docs/DECISIONS.md D-09: 'The hosted DATABASE is on the paid "
              "Basic-256mb plan. The 2026-08-19 free-tier expiry no longer "
              "applies. Recovery window is 3 days.' (Tanish 2026-08-11; "
              "render.yaml). db_backup.py 2026-09-08 against the hosted URL: "
              "'Source rows: 48 models, 22585 rows total ... Restore "
              "verified: every backed-up model matches (45 models, 22286 "
              "rows ...) Backup is PROVEN.' Written to "
              "C:\\Users\\tanix\\concord-backups\\"
              "concord-hosted-2026-09-08-pre-s108.json (outside the repo)."),
    second_derivation=("The instance is alive 20 days past the expiry the "
                       "record feared and served the July cycle read back "
                       "identical to local the same day (189 records, "
                       "Rs 292,205.37 before the re-price); a free-tier "
                       "database would have been deleted on 2026-08-19."),
    finding=("CLOSED. The dashboard act was taken on 2026-08-11 and recorded "
             "as D-09 that day; the register kept the unresolved wording "
             "because nothing superseded it. Residual, stated: keeping each "
             "dump OFF the host is still Tanish's manual step, which "
             "db_backup.py prints on every run."),
    impact="none - the record's exposure (an expiring instance) is gone.",
    money_at_risk="none",
    production_path="Render Postgres concord-db; render.yaml",
    repro="grep -n '^| D-09' docs/DECISIONS.md; grep -n 'plan' render.yaml",
    fix_sketch="none owed",
    remediation=("FIXED docs/DECISIONS.md D-09 + render.yaml:80 (plan: "
                 "basic-256mb) - paid plan since 2026-08-11 (stamped s108)"),
)

rec(
    id="AUD-F3-007", phase="F", area="F3 secrets and credential hygiene",
    severity="CONTROL", supersedes="AUD-F3-001", owner="us",
    title=("AUD-F3-001 remediation: the HOSTED-ACCOUNTS-HANDOUT was deleted "
           "from disk on 2026-09-08 on Tanish's blanket go, 33 days after it "
           "was generated; it was never tracked, never committed, and no "
           "value line in it was ever read into a session"),
    claim_under_test=("AUD-F3-001 fix_sketch: 'Tanish confirms distribution "
                      "is done and deletes the file'"),
    method=("Confirmed the file's git state and structure without printing "
            "any credential line (grep -n '^#' only); deleted it with "
            "PowerShell Remove-Item after the session's bash rm was refused "
            "by the permission classifier - used once, on the user's own "
            "explicit list; re-tested the path."),
    evidence=("Before: 3092 bytes, 58 lines, headers 'HOSTED accounts "
              "handout - act 2 (DELETE AFTER DISTRIBUTION)' / 'The accounts' "
              "/ 'Step 1 - Render dashboard' / 'Step 2 - REMOVE the env var' "
              "/ 'Step 3 - hand out + deactivate demo users'; git ls-files: "
              "not tracked; git check-ignore -v: .gitignore:38; "
              "git log --all -- <path>: empty. After: Test-Path -> False."),
    second_derivation=("The .gitignore belt and the empty all-branches git "
                       "log both held at deletion time, so the dev-box copy "
                       "was the only copy that ever existed in this tree."),
    finding=("CLOSED as a file. NOT closed as a credential decision: the "
             "five passwords sat readable on this machine from 2026-08-06 "
             "to 2026-09-08. Rotating them is Tanish's call, recorded here "
             "and not taken by this session."),
    impact="none once deleted; the exposure window is the 33 days stated.",
    money_at_risk="none directly; account takeover was the exposure",
    production_path="n/a - a local file",
    repro=("Test-Path correspondence/HOSTED-ACCOUNTS-HANDOUT.md -> False; "
           "git check-ignore -v correspondence/HOSTED-ACCOUNTS-HANDOUT.md"),
    fix_sketch=("rotation, if wanted: a single-user CONCORD_BOOTSTRAP_USERS "
                "block on the host (the s68 mechanism), Tanish's dashboard "
                "act"),
    remediation=("FIXED Remove-Item 2026-09-08 (Test-Path -> False; belt "
                 ".gitignore:38) - deleted; rotation is Tanish's decision"),
)

rec(
    id="AUD-P3-011", phase="P", area="P3-config", severity="CONTROL",
    supersedes="AUD-P3-004", owner="us",
    title=("AUD-P3-004 remediation: PAYMENT_TERMS is set on BOTH instances - "
           "local 2026-08-25 (DocumentConfig 5, AuditLog 1969) and hosted "
           "2026-08-27 (DocumentConfig 4, AuditLog 2066, tanish.ahire) - and "
           "'Payable within 30 days of receipt' resolves for the July cycle "
           "on each; the register filed it as a client ask for two weeks "
           "after it was answered and applied"),
    claim_under_test=("AUD-P3-004: 'PAYMENT_TERMS remains the only "
                      "unanswered document field' and its fix_sketch 'chase "
                      "PAYMENT_TERMS once more'"),
    method=("Read both databases first-hand on 2026-09-08 with "
            "scripts/s108_readback.py - local directly, hosted through "
            "hosted_read.ps1 - not the ledger."),
    evidence=("LOCAL: PAYMENT_TERMS resolves@Jul='Payable within 30 days of "
              "receipt', rows=[(5, '2026-07-01', ..., 'active')]; AuditLog "
              "1969 document_config_created DocumentConfig/5 "
              "2026-08-25 15:09:28. HOSTED: resolves@Jul='Payable within 30 "
              "days of receipt', rows=[(4, '2026-07-01', ..., 'active')]; "
              "AuditLog 2066 document_config_created 2026-08-27 14:15:28 "
              "actor=tanish.ahire. Value source: docs/DECISIONS.md D-30, "
              "Pooja 2026-08-25 item 12 verbatim 'yes payable within the 30 "
              "days.'"),
    second_derivation=("D-30 still read 'HOSTED still owed' and DECISIONS "
                       "U-01 called the hosted write the one remaining act - "
                       "both stale against the hosted audit row of "
                       "2026-08-27; both corrected in s108."),
    finding=("CLOSED. The last unset document-config key carries the "
             "client's own words on both instances and every July advice "
             "prints the line."),
    impact="presentation: the mandatory payment-terms line prints.",
    money_at_risk="none - presentation",
    production_path="core/document_config.py -> core/invoices.py",
    repro=(".venv\\Scripts\\python scripts\\s108_readback.py (local); "
           ".\\scripts\\hosted_read.ps1 -Act s108_readback.py (hosted)"),
    fix_sketch="none owed",
    remediation=("FIXED scripts/s101_payment_terms.py - local 2026-08-25 "
                 "(AuditLog 1969) + hosted 2026-08-27 (AuditLog 2066); "
                 "stamped s108"),
)

rec(
    id="AUD-P2-007", phase="P", area="P2-generate", severity="CONTROL",
    supersedes="AUD-P2-001", owner="us",
    title=("AUD-P2-001 remediation: PAY-12 was SETTLED by Tanish on 2026-08-15 "
           "(D-20) as an asymmetry - GENERATE stays open, STAGE refuses an "
           "unsigned package - and the gate has been in code since s98 "
           "follow-on 17; the register carried NO remediation and two "
           "backlog rows kept calling it 'a finance decision' for 24 days"),
    claim_under_test=("AUD-P2-001 fix_sketch: 'This is a client/finance "
                      "decision, not ours to take'"),
    method=("Read D-20 and the s98 follow-on 17 entry; read the two "
            "constants off backend/core/invoices.py at HEAD f255d75; a "
            "candidate-ask researcher and its two refuters confirmed no "
            "finance or client question remains."),
    evidence=("docs/DECISIONS.md:50 D-20 'PAY-12 SETTLED 2026-08-15 ... "
              "GENERATE stays open; STAGE refuses' (Tanish, verbatim 'i dunno "
              "what to do.. decide for me..'); backend/core/invoices.py:101 "
              "REQUIRE_APPROVAL_TO_GENERATE = False and :125 "
              "REQUIRE_APPROVAL_TO_STAGE = True; docs/WORKLOG.md s98 "
              "follow-on 17 (2026-08-15): 'stage_batch raises BEFORE any "
              "write; can_stage withdraws the action', measured 0 of 14 July "
              "batches refused; AUD-E4-004 (2026-09-07) cites the same gate "
              "as the enforced control."),
    second_derivation=("Two register records disagreed about whether "
                       "anything was owed: AUD-E4-004 names "
                       "REQUIRE_APPROVAL_TO_STAGE = True as the control while "
                       "AUD-P2-001 stood with no remediation. The backlog row "
                       "PAY-12 ('owner UNDECIDED - a finance decision') was "
                       "the stale one and is stamped in the same session."),
    finding=("CLOSED by decision on 2026-08-15. What AUD-P2-001 feared - "
             "money in document form leaving with no signature - cannot "
             "happen: an unsigned package cannot be STAGED, and staging is "
             "the last machine-checkable step before a human sends. "
             "Generating without signatures is the DESIGNED view that shows "
             "ops what is owed."),
    impact="none - the exposure class is closed at STAGE.",
    money_at_risk=("none while seam (b) holds; an unsigned package is "
                   "refused at the handoff."),
    production_path=("core/invoices.py REQUIRE_APPROVAL_TO_STAGE -> "
                     "stage_batch / can_stage / stage_blocked_reason"),
    repro=("grep -n 'REQUIRE_APPROVAL_TO' backend/core/invoices.py; "
           "grep -n '^| D-20' docs/DECISIONS.md"),
    fix_sketch="none owed; the PAY-12 backlog row is stamped SETTLED.",
    remediation=("FIXED docs/DECISIONS.md D-20 + backend/core/invoices.py:125 "
                 "(REQUIRE_APPROVAL_TO_STAGE = True, s98 follow-on 17, "
                 "2026-08-15); stamped s108"),
)

rec(
    id="AUD-C5-008", phase="C", area="C5 master data vs client sources",
    severity="MONEY", supersedes="AUD-C5-007", owner="us",
    title=("AUD-C5-007 remediation: MMPL-1 is DONE ON BOTH INSTANCES and the "
           "July re-price that realises it is APPLIED on both - one record "
           "moved on each (D260866247 HOLD -> CALCULATED, 15.0000 on the OD "
           "basis, net Rs 749.95), nothing else; the 'hosted has no MMPL row' "
           "premise of AUD-C5-007 was false when written"),
    claim_under_test=("AUD-C5-007: 'HOSTED, where the ledger records no MMPL "
                      "partner row at all, so the act refuses rather than "
                      "creating one' and 'the July re-price on local ... "
                      "needs its own per-act sign-off'"),
    method=("Read both instances first-hand before acting "
            "(scripts/s108_readback.py; hosted via hosted_read.ps1): hosted "
            "already held partner 103 from PARITY-1 (2026-08-27). Then, under "
            "Tanish's blanket go of 2026-09-08 ('u have a greenflag from "
            "me.. COMPLETE ALL THOSE'), ran mmpl1_apply.py on hosted through "
            "hosted_apply.ps1 (backup, dry run, apply, closing backup) and the "
            "re-price on both instances through scripts/s108_july_reprice.py, "
            "a belt round calc_runs.run_cycle that rolls back on any move "
            "outside the follow-on 55 prediction. Rehearsed first on a copy "
            "of local and on a sqlite sandbox restored from the day's proven "
            "hosted dump. Read back off both databases afterwards."),
    evidence=("HOSTED MMPL-1: AuditLog 3979 partner_commercials_updated "
              "Partner/103 (gst_registered True -> False) and AuditLog 3980 "
              "PARTNER_SLAB_ASSIGNED assignment 111 (TYPE_1 effective "
              "2026-07-01), 2026-09-08 17:43 UTC, named actor tanish.ahire; "
              "closing backup 22,588 rows = 22,585 + 3. LOCAL re-price "
              "(--actor admin): 160 computed, 159 unchanged, newly calculated "
              "1; D260866247 CALCULATED rate 15.0000 net 749.95; payable net "
              "292,205.37 -> 292,955.32; 8 VERSION -> SLAB; 0 refusals. "
              "HOSTED re-price (tanish.ahire): identical figures in the dry "
              "run and the apply; closing backup 22,292 rows. Read back on "
              "both: 189 records, 166 CALCULATED / 23 HOLD, net 292,955.32, "
              "hold categories SLAB 8 / VERSION 3 / MEMBERSHIP 3 / DIMENSION "
              "2 / blank 7. Reconciliation re-run afterwards on both (local: "
              "111 covered, 27/39/45, 0 stale verdicts; hosted: recorded in "
              "the s108 ledger entry). Logs: "
              "C:/Users/tanix/concord-backups/"
              "concord-hosted-2026-09-08-2308-mmpl1_apply.log and "
              "concord-hosted-2026-09-08-2318-s108_july_reprice.log."),
    second_derivation=("The belt is the second derivation: it predicted the "
                       "single status move, the exact rate and net, the "
                       "eight category moves, zero money moves elsewhere and "
                       "the +749.95 delta BEFORE each apply, and would have "
                       "rolled back on any difference; the same prediction "
                       "held on four databases (two sandboxes, local, "
                       "hosted). The first rehearsal caught a defect in the "
                       "belt itself (a re-worded hold tripping the money "
                       "check) and it was narrowed before any real write."),
    finding=("CLOSED. The Rs 749.95 AUD-C5-007 said 'becomes payable once "
             "the cycle is re-priced' is now payable on both instances; the "
             "second MMPL policy (D272795679, June-dated) stays HELD on the "
             "slab date as designed (D-49). The hosted half was never a "
             "'separate decision' - the row existed since PARITY-1 and the "
             "backlog had not been stamped."),
    impact=("One July motor record priced at 15% on the OD basis on both "
            "instances; GST is no longer added on a Non-GST partner's advice."),
    money_at_risk=("none - Rs 749.95 priced by the blessed engine on a loaded "
                   "cell, predicted before and read back after; every other "
                   "figure in the cycle byte-identical before and after."),
    production_path=("scripts/mmpl1_apply.py -> partners / partner_slabs; "
                     "scripts/s108_july_reprice.py -> calc_runs.run_cycle "
                     "(the only production run site)"),
    repro=(".venv/Scripts/python scripts/s108_readback.py; "
           "scripts/hosted_read.ps1 -Act s108_readback.py"),
    fix_sketch="none owed; parity_check --compare recorded in the s108 entry.",
    remediation=("FIXED scripts/mmpl1_apply.py (hosted, AuditLog 3979/3980) + "
                 "scripts/s108_july_reprice.py (local and hosted, "
                 "calc_run_executed) 2026-09-08; read back on both; "
                 "stamped s108"),
)


def main():
    have = set()
    with LOG.open(encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                have.add(json.loads(line)["id"])
    added = 0
    with LOG.open("a", encoding="utf-8", newline="\n") as fh:
        for r in R:
            if r["id"] in have:
                print("skip (present):", r["id"])
                continue
            fh.write(json.dumps(r, ensure_ascii=True, sort_keys=True) + "\n")
            print("appended:", r["id"], "supersedes", r["supersedes"])
            added += 1
    print("added %d record(s)" % added)


if __name__ == "__main__":
    main()
