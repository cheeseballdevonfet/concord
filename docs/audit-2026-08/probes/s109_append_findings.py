"""s109 (2026-09-10): append the register record for the partner-details
chase that Pooja's 2026-09-09 mail answered.

APPEND-ONLY writer for the audit log. Idempotent: an id already present in
the log is skipped, never rewritten. scripts/audit_log.py --validate is the
gate.

Usage:  .venv\\Scripts\\python docs/audit-2026-08/probes/s109_append_findings.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
LOG = ROOT / "docs" / "audit-2026-08" / "FINDINGS.jsonl"
SESSION = "s109, 2026-09-10"

R = []


def rec(**kw):
    base = dict(session=SESSION, confidence="OBSERVED", verdict="CONFIRMED")
    base.update(kw)
    R.append(base)


rec(
    id="AUD-C5-009", phase="C", area="C5 master data vs client sources",
    severity="MONEY", supersedes="AUD-C5-004", owner="client",
    title=("AUD-C5-004 remediation: the one-line chase went on 2026-09-09 "
           "(item 7) and was answered the same day - Arya Chanakya's GSTIN "
           "is in the partner API, the API is the source of truth going "
           "forward, and July's cases follow her master payout; what "
           "remains is a fresh API pull, which is Tanish's access, not the "
           "platform's"),
    claim_under_test=("AUD-C5-004 fix_sketch: 'one line in the next mail "
                      "chasing the three GST statuses, Arya's and GNC's "
                      "GSTIN + state, and Flexasst'"),
    method=("Read the SENT mail's item 7 and her reply verbatim; indexed "
            "the answer (docs/CLIENT_ANSWER_INDEX.jsonl, 2026-09-09 rows); "
            "read the five masters off the read-only local copy during the "
            "mail's research (all still gst_registered=True with gstin "
            "blank); confirmed the platform has no live fetch "
            "(sync_vendors --file stages a payload someone else pulled)."),
    evidence=("correspondence/2026-09-08-release-rule-sme-lines-and-small-"
              "things-SENT.md item 7 (sent 2026-09-09 08:00); her reply "
              "correspondence/2026-09-09-pooja-answers-RAW.md, verbatim: "
              "'for Arya i have shared the GST for API details so you will "
              "receive it from API itself. Going forward keep API as our "
              "source of Truth. For current cases, follow what I did in the "
              "master payout.' docs/DECISIONS.md D-67. Partner STATE was "
              "deliberately not chased - she answered 'States not IMP you "
              "can discard' on 2026-08-11 (D-29's companion row). GNC "
              "Online's GSTIN is not mentioned in her reply."),
    second_derivation=("Her 'for current cases, follow what I did in the "
                       "master payout' is D-29 restated: July's partners "
                       "carry the 25-Aug sheet's type / GST status / TDS "
                       "already, so nothing on the July payable set changes. "
                       "The register's own sketch (a chase, then vendor-sync "
                       "on the answer) is therefore half done by the "
                       "answer and half owed to the pull."),
    finding=("PARTIAL, and the remainder has moved off the client: the "
             "values now live in their API by her word; the platform reads "
             "them only from a payload Tanish fetches (`sync_vendors "
             "--file`, then the reviewed commit). Until that pull, GNC "
             "Online's advice prints the withheld-split banner (no GSTIN) "
             "and the other four masters keep their fixture-era flags."),
    impact=("Presentation on up to five partners' documents; GNC Online is "
            "the only one with July payable business (net Rs 5,973.63)."),
    money_at_risk=("none in the July payable set - presentation, not "
                   "amount, on the awaited five."),
    production_path=("partners master -> invoices (GSTIN / split lines); "
                     "vendor_sync.stage_payload -> commit_batch is the way "
                     "the API's values land"),
    repro=("grep -n 'source of Truth' correspondence/2026-09-09-pooja-"
           "answers-RAW.md; grep -n '^| D-67' docs/DECISIONS.md"),
    fix_sketch=("Tanish pulls /api/vendors/list (his access), stages it "
                "with sync_vendors --file and commits the additive "
                "outcomes; GNC's GSTIN is chased only if the pull lacks it."),
    remediation=("PARTIAL correspondence/2026-09-09-pooja-answers-RAW.md "
                 "(chased 2026-09-09 item 7, answered the same day; D-67) - "
                 "the API pull is Tanish's act"),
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
