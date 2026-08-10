"""Phase F: append the phase's findings records to FINDINGS.jsonl.

APPEND-ONLY writer for the audit log (the one file this phase adds records
to). Idempotent: an id already present in the log is skipped, never
rewritten. Every record was authored from probe output pasted in this
session, then survived a 14-agent adversarial verify pass whose two
material refutations and coverage gaps were re-verified first-hand and
folded in BEFORE this script ever ran; scripts/audit_log.py --validate is
the gate.

Usage:  .venv\\Scripts\\python docs/audit-2026-08/probes/phaseF_append_findings.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
LOG = ROOT / "docs" / "audit-2026-08" / "FINDINGS.jsonl"
SESSION = "audit phase F, 2026-08-10"

R = []


def rec(**kw):
    base = dict(phase="F", supersedes=None, session=SESSION)
    base.update(kw)
    R.append(base)


DUMP = "C:/Users/tanix/concord-backups/concord-hosted-2026-08-09-post-writes.json"
PROBE = (".venv\\Scripts\\python docs/audit-2026-08/probes/"
         "phaseF_f1_local_vs_hosted.py --local "
         "<byte-copy-of-backend/db.sqlite3> --dump " + DUMP)

rec(
    id="AUD-F1-001", area="F1 local vs hosted divergence",
    title=("the local/hosted split is now mapped field-by-field off the "
           "PROVEN 2026-08-09 hosted dump: the money state matches exactly "
           "(686/686 ACTIVE grid cells, 8/8 versions, 72/72 real partners "
           "0 field flips, 72/72 slab assignments) while everything around "
           "it diverges as the ledger recorded"),
    severity="INFO", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=(
        "docs/SPRINT_SYSTEM_AUDIT_PLAN.md:415-421 (F1: 'Batch 6 is "
        "believed to be a DIFFERENT file on hosted than locally - "
        "confirm' + 'Until this is done, no readiness number means "
        "anything') + README standing lead 5"),
    method=(
        "No live connection (the external DATABASE_URL is deleted "
        "everywhere and connecting is gated on Tanish). Instead: "
        "field-by-field diff of a byte-identical local DB copy (md5 "
        "1d9b8c90d42f36e76583715ae064428c, mode=ro) against "
        "concord-hosted-2026-08-09-post-writes.json - the SECOND dump of "
        "the s71 top-up 3 act (taken after that act's writes; "
        "restore-proved per its ledger record '2947 rows, restore "
        "verified'). DECLARED per rule 1.2: the hosted side is the "
        "database AS OF 2026-08-09 16:36 (file mtime), NOT live state; "
        "drift since then is invisible here and slice 4's own fresh "
        "pre-write dump is the act that closes that window. Probe lands "
        "tracked with this phase as probes/phaseF_f1_local_vs_hosted.py "
        "and prints every number quoted below; cell parity compares "
        "key_signature (the canonical coord string rendered identically "
        "by both sides) + Decimal-normalised rate + basis + is_archived "
        "per ACTIVE version."),
    evidence=(
        "ACTIVE versions: hosted=8 local=8 / ACTIVE version cell parity: "
        "8 identical, 0 mismatched / cells by version status: "
        "hosted={'ARCHIVED': 8, 'ACTIVE': 686, 'DRAFT': 60} "
        "local={'ACTIVE': 686, 'ARCHIVED': 746, 'DRAFT': 60}. PARTNERS: "
        "hosted=72 local=80 shared=72, hosted-only 0, per-field "
        "disagreements on shared names: 0; local-only 8 (all seed "
        "fixtures: Anand Insure, Bright Referrals, GreenCabs Mobility, "
        "GreenLeaf Advisors, MMPL - Naman Pansari, Meridian Risk "
        "Advisors, Patel and Co, Sundar Associates). SLABS field-level: "
        "hosted=72 local=76, hosted-only assignments [], local-only = "
        "the 4 seed-partner rows; slab catalogue identical "
        "[(1,'TYPE_1'),(2,'TYPE_2')]. INSURERS: hosted=11 local=23; "
        "hosted-only ['Royal Sundaram'] (AUD-F1-004). USERS: hosted = 5 "
        "real accounts ACTIVE (pooja.shedge, rashi.ops, "
        "deepak.choudhary, finance.exec, tanish.ahire) + 6 demo "
        "accounts DEACTIVATED; local = the 6 demo accounts all active. "
        "BATCH 6 CONFIRMED DIFFERENT: hosted (6, '2026-07-01', "
        "'CONSOLIDATED', 'concord testing data.xlsx') rows HELD "
        "339/ERROR 40/CONSOLIDATED 5 vs local (6, '2026-06-01', "
        "'CONSOLIDATED', 'client_data/concord testing data june.xlsx'); "
        "full local batch inventory printed by the probe: 1-5 are the "
        "seed/demo batches, 6-7 the real June pair. CONFIG: CalcConfig "
        "hosted has RENEWAL_HOLD_PCT (AUD-F1-005); DocumentConfig "
        "HOME_STATE_CODE hosted '19' vs local '27' (AUD-G1-010 "
        "re-observed at field level); ReconConfig 0/0 and "
        "MotorBasisRule 0/0 - recon thresholds ride code defaults and "
        "the motor matrix is loaded on NEITHER side. SME sub_line "
        "dimension: hosted MEMBERSHIP vs local EXACT (the recorded s68 "
        "act-4 deviation, now observed). membership (table, source_key, "
        "member): hosted=91 local=98, the +7 local-only being EXACTLY "
        "the seven s78 grid pairs, 0 hosted-only. Policies hosted=5 "
        "local=221; CommissionRecord 0 vs 11 (local 11 all synthetic); "
        "PayoutBatch 0 vs 4; Document 0 vs 0. Probe section I: hosted "
        "batch-6 HELD rows re-resolved through core.normalize against "
        "the dump's own masters = 25 unresolved insurer spellings / 77 "
        "rows - EXACTLY the s71 top-up 3 numbers (one nit: that "
        "entry's illustrative list names 'Hdfc Ergo Health', which IS "
        "resolvable via pooja.shedge's 2026-08-07 alias; the counts "
        "verify, that one example is stale)."),
    second_derivation=(
        "Money route 2: status-grouped cell counts - ACTIVE 686 == 686 "
        "with the totals fully explained (hosted 754 = 686+8+60, local "
        "1492 = 686+746+60, the archived surplus being the 10 "
        "local-only ARCHIVED BLESS versions), and the shared ACTIVE "
        "version tuples carry the same md5-pinned source_ref strings "
        "the s62 bless proved cell-by-cell against the books "
        "(AUD-B5-001), so both sides equal the books, not merely each "
        "other; the s68 act-4 record of a full canonical dump-and-diff "
        "('versions+cells MATCH, bands MATCH, membership MATCH, config "
        "MATCH') is the same parity seen at load time (recorded "
        "corroboration, provenance stated). Batch-6 route 2: the "
        "dump's ingestionrow status split (339/40/5) matches the s71 "
        "top-up 3 ledger record derived from the live DB."),
    finding=(
        "Where money resolves, hosted and local were IDENTICAL as of "
        "2026-08-09: same 8 ACTIVE grid versions, same 686 ACTIVE "
        "cells to the key_signature/rate/basis, same 72 real partners "
        "with zero commercial-field flips, same 72 slab assignments "
        "field-for-field. The divergence is everything around the "
        "money: local carries 8 seed partners + Acme Gen + 12 more "
        "insurer masters (s78) + 7 more membership pairs + the June "
        "batches 6/7 with 210 real policies + 5 synthetic demo "
        "batches; hosted carries the real accounts, RENEWAL_HOLD_PCT, "
        "the correct HOME_STATE_CODE '19', Pooja's own creates/aliases, "
        "and its batch 6 is a DIFFERENT FILE on a DIFFERENT cycle "
        "(2026-07-01 test upload, 5 MOTOR test policies) - confirmed, "
        "closing the plan's F1 question."),
    impact=(
        "Every local readiness number now has a stated relationship to "
        "the hosted run: rates/partners/slabs transfer exactly; "
        "name-mapping state, batches and policies do NOT (slice 4 "
        "re-applies them). The as-of caveat is the residual: 08-09 to "
        "now is unobserved."),
    money_at_risk="none",
    production_path=(
        "The July run happens on hosted; this diff describes hosted as "
        "of the 08-09 dump. Slice 4's first act should be a fresh "
        "pre-write dump (runbook act-0 pattern), which both refreshes "
        "the backup and closes the drift window."),
    repro=PROBE,
    owner="us",
    fix_sketch=("none needed for the parity; slice 4 re-applies the s78 "
                "mapping acts hosted-side per its brief"),
)

rec(
    id="AUD-F1-002", area="F1 local vs hosted divergence",
    title=("re-observed from the dump itself: hosted's ONLY batch is a "
           "TEST upload consolidated into the REAL July cycle - 5 MOTOR "
           "test policies stamped cycle 2026-07-01 with no delete route "
           "on the deployed code, and the retire command built to fix it "
           "sits UNPUSHED on local main"),
    severity="CORRECTNESS", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=(
        "WORKLOG s71 top-up 4 item (1): 'THE JULY CYCLE IS NOT CLEAN - "
        "hosted batch 6 is stamped cycle_month 2026-07-01 and "
        "calc_runs.scope_for_cycle [...] selects on exactly that field, "
        "so its 5 TEST policies would be computed [...] there is NO "
        "delete route'"),
    method=(
        "Read the dump's core.ingestionbatch + core.policy records "
        "first-hand (probe section H); confirmed the deployed code lacks "
        "the fix command via git: the hosted build stamp equals "
        "origin/main tip c4681b6 and retire_ingestion_batch.py exists "
        "only in the unpushed origin/main..HEAD range."),
    evidence=(
        "hosted batches: [(6, '2026-07-01', 'CONSOLIDATED', 'concord "
        "testing data.xlsx')]; hosted policies by product: {'MOTOR': 5}; "
        "core.commissionrecord hosted=0. git diff --stat "
        "origin/main..HEAD -- 'backend/core/*.py' includes "
        "management/commands/retire_ingestion_batch.py | 224 +++ (new, "
        "unpushed). /api/health/ build=c4681b617964... == origin/main "
        "tip (git log origin/main -1: c4681b6)."),
    second_derivation=(
        "Route 2: the dump's ingestionrow statuses for batch 6 "
        "(CONSOLIDATED 5 of 384) independently reproduce the 5-policy "
        "count the s71 ledger reported from the live DB."),
    finding=(
        "The July cycle on hosted still contains exactly the 5 MOTOR "
        "test policies as of 08-09; the mechanism to retire them exists "
        "locally (retire_ingestion_batch.py, s71 buildable-now sprint) "
        "but is NOT deployed, and the hosted July scope stays dirty "
        "until a deploy + the gated retire act run."),
    impact=(
        "A July --apply on hosted today would sweep 5 test policies "
        "into the client's first real cycle (they HOLD on the motor "
        "deferral rather than pricing, but they enter every count, "
        "queue and approval surface; they price the day motor "
        "activates)."),
    money_at_risk=(
        "none while motor stays platform-held; the 5 rows become "
        "computable the day motor activates with the test premiums"),
    production_path=(
        "Describes the deployed hosted instance as of the 08-09 dump + "
        "today's build stamp; the cleanup is an enumerated slice-4-era "
        "act (deploy, then retire under its own go)."),
    repro=("curl -s https://concord-81gy.onrender.com/api/health/ ; git "
           "log origin/main -1 --oneline ; git diff --stat "
           "origin/main..HEAD -- backend/core/management/commands/"
           "retire_ingestion_batch.py ; " + PROBE + "  (section H)"),
    owner="us",
    fix_sketch=("slice 4: push+deploy, fresh pre-write dump, then "
                "retire_ingestion_batch on hosted batch 6 under its own "
                "recorded go"),
)

rec(
    id="AUD-F1-003", area="F1 local vs hosted divergence",
    title=("the live instance runs code 23 commits behind local main - "
           "no Tirupati guardrail, no zero_sweep, no unresolved export, "
           "no retire command - while the client is ACTIVELY writing "
           "insurer masters through the app (pooja.shedge, 2 creates + "
           "4 aliases, 2026-08-07)"),
    severity="CONTROL", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=None,
    method=(
        "GET /api/health/ on the live instance (public endpoint, no "
        "credential) -> build stamp; git fetch + git log origin/main -1 "
        "+ git log origin/main..HEAD --oneline (23 commits); git diff "
        "--stat over the range for backend modules; read the dump's "
        "core.auditlog insurer rows + core.user pks first-hand for the "
        "client-activity evidence. The write SURFACE she used is an "
        "inference stated as such: the s60 Closure resolve UI over POST "
        "/api/insurers/ is the only built master-write surface an "
        "OPERATIONS login has."),
    evidence=(
        '/api/health/: {"status":"ok","app":"concord","build":'
        '"c4681b617964fee730765abe6d8973159b965acf"} == origin/main tip '
        "c4681b6 's71 slice G'. git status -sb: main...origin/main "
        "[ahead 23]. Unpushed backend modules include: "
        "inhouse_entities.py (123 lines - the Tirupati/W-3 guardrail), "
        "zero_sweep.py + its command (W-1), unresolved_names.py + "
        "unresolved_export.py + command (W-2), "
        "retire_ingestion_batch.py, partners.py/insurers.py/audit.py/"
        "reports.py updates. Dump audit rows: insurer_created pk 10 "
        "'Royal Sundaram' 2026-08-07T11:11:27Z + pk 11 'Raheja QBE "
        "General Insurance Co Ltd' 11:12:01 by actor 7 = pooja.shedge; "
        "insurer_alias_added x4 same minutes ('Hdfc Ergo Health', "
        "'Care Health', 'GO DIGIT', 'ICICI')."),
    second_derivation=(
        "Route 2 for 'behind': the ledger's slice-G verification "
        "recorded build 06f753a live; git shows exactly ONE commit "
        "after it on origin/main - c4681b6, the docs-only WORKLOG "
        "append (git log 06f753a..origin/main = c4681b6 alone) - and "
        "today's stamp equals that tip, so one further docs deploy "
        "landed and NOTHING since; the 23 unpushed commits begin "
        "immediately after it."),
    finding=(
        "The one instance where client operators hold live logins runs "
        "pre-s71-top-up-6 code: the 'never create Tirupati' rule is "
        "convention with NO machine guard there, the zero-payout sweep "
        "and unresolved-name export do not exist there, and Pooja has "
        "already demonstrated she uses the master-write routes (her "
        "own creates are in the audit trail). 'Tirupati'/'TIRUPATI' "
        "spellings sit in hosted batch 6's held rows as names the "
        "resolve flow will surface to her."),
    impact=(
        "Until a push+deploy lands, every guardrail and tool built "
        "since s71 top-up 5 protects only the local box; the demo "
        "would also show 23-commit-old behaviour."),
    money_at_risk="none directly; the guarded failure modes are the exposure",
    production_path=(
        "Describes the LIVE deployed instance (build stamp read today) "
        "+ client activity as of the 08-09 dump."),
    repro=("curl -s https://concord-81gy.onrender.com/api/health/ && git "
           "fetch origin && git log origin/main..HEAD --oneline | wc -l"),
    owner="us",
    fix_sketch=("push origin main (deploy is act 1 of the hosted slice; "
                "Render auto-deploys) before the demo"),
)

rec(
    id="AUD-F1-004", area="F1 local vs hosted divergence",
    title=("slice-4 collision trap: hosted's canonical insurer is "
           "pooja.shedge's own 'Royal Sundaram' (short) while local's "
           "s78 canonical is the LONG spelling - a verbatim act-1 replay "
           "would twin the master, and the s78 grid pair keys a name "
           "that does not exist on hosted"),
    severity="CORRECTNESS", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=(
        "docs/SPRINT_DEMO_READY_PLAN.md section 4: 'Repeat acts 1-4 "
        "... against hosted' (the replay this record constrains)"),
    method=(
        "Insurer canonical-name set diff local-vs-dump with hosted-only "
        "provenance (probe section D now prints pk/created_at/"
        "audit_actor); membership-pair identity diff (probe section E "
        "now prints the local-only pairs incl. the long-name -> "
        "ROW_CLUSTER_9 entry); collision semantics re-verified in "
        "backend/core/insurers.py first-hand."),
    evidence=(
        "probe: hosted-only 'Royal Sundaram': pk=10 "
        "created_at=2026-08-07T11:11:27.824Z audit_actor=pooja.shedge; "
        "local-only canonical includes 'Royal Sundaram General "
        "Insurance Company Limited' (s78 act-1 create); local-only "
        "membership pair ('Royal Sundaram General Insurance Company "
        "Limited', 'ROW_CLUSTER_9') in the July health_rate_row table. "
        "Her 4 aliases ('Hdfc Ergo Health', 'Care Health', 'GO DIGIT', "
        "'ICICI') are HOSTED-ONLY - they exist nowhere locally (a "
        "hosted-side extra colliding with nothing in the replay; the "
        "verify pass caught the draft stating the inverse). 'Raheja "
        "QBE General Insurance Co Ltd' is her create too and matches "
        "the local canonical byte-exact - no trap there."),
    second_derivation=(
        "Route 2: resolution semantics - the dump's insurer "
        "normalized_key set contains 'royal sundaram', so any FUTURE "
        "policy row carrying that spelling resolves to her row (no "
        "hosted row today carries a Royal Sundaram spelling - this is "
        "the semantics, not an existing-row fact); "
        "normalize_name(short) != normalize_name(long), so "
        "create_insurer(long) collides with nothing and succeeds - "
        "the twin is creatable, not refused."),
    finding=(
        "Act 1 replayed verbatim on hosted would create 'Royal "
        "Sundaram General Insurance Company Limited' BESIDE her 'Royal "
        "Sundaram' - two master rows for one insurer - and the "
        "grid-membership pair riding the long name would never fire "
        "for policies resolved to the short row (they would HOLD at "
        "membership - fail-safe, not mispriced, but permanently held "
        "plus a split identity in every rollup)."),
    impact=(
        "Slice 4's dry-classify must reconcile Royal Sundaram "
        "explicitly; every other act-1 name lands clean against the "
        "dump state (Raheja QBE already present, the other 11 creates "
        "absent hosted)."),
    money_at_risk=("none (the failure direction is HOLD, not a wrong "
                   "figure)"),
    production_path=(
        "Describes hosted as of the 08-09 dump; if Pooja has created "
        "more masters since, the same reconciliation applies to those "
        "- the fresh pre-write dump reveals them."),
    repro=PROBE + "  (sections D and E)",
    owner="us",
    fix_sketch=("slice 4: key the membership pair to her short row - "
                "the only branch executable as built (insurers.add_alias "
                "refuses an alias equal to ANY canonical normalized_key "
                "including hers, per _collision; insurers.py has no "
                "rename service) - or an explicit master-merge decision "
                "at the hosted dry-classify; never a blind replay"),
)

rec(
    id="AUD-F1-005", area="F1 local vs hosted divergence",
    title=("RENEWAL_HOLD_PCT=50 is present un-archived on hosted as of "
           "the 08-09 dump (appended by tanish.ahire, effective "
           "2026-07-01) and ABSENT locally BY RECORDED DESIGN - "
           "AUD-B8-001's loud-400 truth is a LOCAL truth; a hosted "
           "generate would derive 50 percent holds instead"),
    severity="INFO", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=(
        "AUD-B8-001: 'RENEWAL_HOLD_PCT has no row and the June book "
        "carries THREE renewal-only-health partners, so the first real "
        "generate for any of them 400s until finance sets the percent'"),
    method=(
        "Config-row diff (probe section G) + the dump's "
        "calc_config_created audit row for provenance; local side from "
        "the mode=ro byte copy; the deliberate-local-absence record "
        "re-read at its source (WORKLOG s68 entry)."),
    evidence=(
        "hosted CalcConfig rows: [('GST_PCT','','18.0000','2026-01-01',"
        "False), ('RENEWAL_HOLD_PCT','','50.0000','2026-07-01',False), "
        "('TDS_PCT','INDIVIDUAL','1.0000',...), ('TDS_PCT',"
        "'ORGANISATION','2.0000',...)]; local rows: GST_PCT + TDS_PCT "
        "x2 ONLY. Dump audit: calc_config_created | actor: "
        "tanish.ahire. WORKLOG s68 (verbatim): 'E7 APPEND: "
        "RENEWAL_HOLD_PCT=50 effective 2026-07-01 appended on hosted "
        "via /api/config/append/ as tanish.ahire (201...; note records "
        "the Pooja 2026-08-05 chat basis). The LOCAL real DB "
        "deliberately NOT appended (the July cycle runs HOSTED per the "
        "s64 WHERE decision; the local append stays E7's own gated "
        "act).'"),
    second_derivation=(
        "Route 2: per-model row counts (hosted 4 vs local 3 CalcConfig "
        "rows in probe section A) - a different computation over the "
        "same two artifacts, stated as such; money_at_risk is none so "
        "rule 1.3 does not bind here."),
    finding=(
        "AUD-B8-001 stands as written for LOCAL and for the config-gap "
        "class, but its refusal consequence does not describe hosted: "
        "there the pct exists with recorded provenance, so a hosted "
        "generate for a renewal-only-health partner derives the 50/50 "
        "hold rather than 400ing. The local absence is not drift - it "
        "is the s68 session's recorded deliberate decision, and the "
        "slice-5 H-6 act (append locally on finance's mail-item-5 "
        "confirm) is exactly that reserved act."),
    impact=(
        "Demo/generate behaviour differs by environment for "
        "renewal-only-health partners until the local append lands; "
        "mail item 5 remains the client's written ratification of what "
        "hosted already carries."),
    money_at_risk="none (the hosted value carries recorded provenance)",
    production_path=(
        "Hosted-as-of-08-09; the append path (config_service, "
        "supersede-by-archive) can also ARCHIVE a row, so later drift "
        "could archive it as well as add rows - the row's existence "
        "and provenance AT the dump moment is what this record pins."),
    repro=PROBE + "  (sections A and G)",
    owner="us",
    fix_sketch=("slice 5 H-6 appends the same 50 locally once mail item "
                "5 confirms; no hosted act needed"),
)

rec(
    id="AUD-F2-001", area="F2 hosted DB durability",
    title=("db_backup.py's dump-and-prove claim CONFIRMED by running "
           "it: 5047 rows dumped of 5309 source rows across 44 models, "
           "restored into a throwaway sqlite and verified 'Backup is "
           "PROVEN' exit 0, and the refuses-inside-the-repo belt fires "
           "exit 2"),
    severity="INFO", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=(
        "CLAUDE.md scripts/db_backup.py row: 'dump the DB and prove it "
        "restores - dumpdata, then loaddata into a throwaway sqlite, "
        "then compare per-model row counts and FAIL on any difference' "
        "+ 'REFUSES to write inside the repo'"),
    method=(
        "Ran scripts/db_backup.py twice against the local DB: --out "
        "inside backend/ (expect refusal), then --out in the session "
        "scratchpad outside the repo (the real run). HYGIENE, stated "
        "honestly: the draft of this record claimed the dump was "
        "deleted before it had been - the verify pass caught it; the "
        "dump AND the restore throwaway were then actually deleted and "
        "the deletion verified by ls BEFORE this record entered the "
        "log."),
    evidence=(
        "REFUSED: ...backend\\should-refuse.json is inside the "
        "repository. ... exit 2. Real run: 'Source: the local sqlite "
        "database / Dumped ...concord-local-2026-08-10.json (3963476 "
        "bytes) / Source rows: 44 models, 5309 rows total / Installed "
        "5047 object(s) from 1 fixture(s) / Restore verified: every "
        "backed-up model matches (41 models, 5047 rows; the 3 excluded "
        "models are not compared). / Backup is PROVEN.' exit 0. "
        "Post-deletion ls of the scratchpad shows neither the dump nor "
        "restore_test.sqlite3."),
    second_derivation=(
        "Route 2 (raw SQL over the mode=ro byte copy, like-for-like "
        "with the CHECKED counter): 4992 rows across the dump's "
        "25-model set + 55 rows across the eight local-only tables "
        "(16 approvals + 11 commissionrecords + 7 insurermisrows + 4 "
        "invoices + 4 ledger entries + 4 payoutbatches + 8 recon "
        "items + 1 recon run) = 5047 = the script's restored/checked "
        "count exactly."),
    finding=(
        "The backup mechanism works as documented on today's DB state, "
        "including the restore proof and the repo refusal."),
    impact="the run-week re-dump discipline has a proven local tool",
    money_at_risk="none",
    production_path=(
        "This run exercised the LOCAL database; the hosted dump uses "
        "the same script over DATABASE_URL (proven 08-09, AUD-F2-002)."),
    repro=(".venv\\Scripts\\python scripts\\db_backup.py --out "
           "<any-path-outside-the-repo>.json"),
    owner="us", fix_sketch="none",
)

rec(
    id="AUD-F2-002", area="F2 hosted DB durability",
    title=("REFUTING the runbook's act-0 status line: TWO proven hosted "
           "dumps EXIST (2026-08-09 pre/post, delta +22 fully "
           "accounted) and the post-writes dump still RESTORES TODAY at "
           "local HEAD - 2707 objects, loaddata exit 0"),
    severity="INFO", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=(
        "docs/HOSTED_REAL_RUNBOOK.md:120-121: 'The HOSTED dump is "
        "still an untaken act - it needs the external connection "
        "string.' (stale: written s71 slice F, overtaken by s71 "
        "top-up 3 the same day and never updated)"),
    method=(
        "Found C:/Users/tanix/concord-backups/ in the F2 dump search; "
        "checked both files against the s71 top-up 3 ledger record; "
        "recomputed the pre->post delta from the two files first-hand; "
        "then proved restorability TODAY: migrate a fresh throwaway "
        "sqlite at local HEAD (git diff origin/main..HEAD -- "
        "backend/core/migrations is EMPTY, so the schema matches the "
        "dump era) and loaddata the post-writes dump into it."),
    evidence=(
        "ls: concord-hosted-2026-08-09-pre-writes.json 2049900 bytes "
        "16:25 - the ledger sizes exactly this first dump ('2049900 "
        "bytes') byte-for-byte; -post-writes.json 2059610 bytes 16:36 "
        "(the ledger sizes it only by row count). Delta recomputed: "
        "pre rows=2685 post rows=2707 delta=+22 = core.auditlog +11, "
        "core.insureralias +3, core.partneralias +7, "
        "core.sourcetemplate +1 (the ledger's '1 SourceTemplate + 10 "
        "aliases + 11 audit rows' exactly; the file counts sit 240 "
        "below the script's source-row counts 2925/2947 because the "
        "dump excludes 3 framework models - the same arithmetic as "
        "the local run's 5309 vs 5047). Both mtimes are consistent "
        "with the ledger's same-day narrative (mtimes themselves are "
        "not independently provable). Restore today: 'Installed 2707 "
        "object(s) from 1 fixture(s)' loaddata_exit=0."),
    second_derivation=(
        "Route 2: the +22 composition was derived once by me from the "
        "raw files and once by the s71 session from the live DB - two "
        "independent derivations agreeing field-for-field."),
    finding=(
        "A restorable copy of the hosted database EXISTS and is "
        "loadable at today's code; the runbook's act-0 'untaken' line "
        "and the plan's own F2 premise are stale. What the backup "
        "does NOT cover is anything written to hosted after "
        "2026-08-09 16:36."),
    impact=(
        "Run-week planning can stop treating the hosted backup as "
        "nonexistent; the runbook doc needs its status refreshed so "
        "the next reader does not re-derive this."),
    money_at_risk="none",
    production_path=(
        "The dump restores into sqlite here; a Postgres-side restore "
        "on Render has NOT been exercised (no shell on the free plan) "
        "- recovery would be loaddata over a fresh DATABASE_URL, the "
        "same mechanism just proven."),
    repro=("ls -la C:/Users/tanix/concord-backups/ && DATABASE_URL="
           "sqlite:///<scratch>/restore_test.sqlite3 "
           "CONCORD_SECRET_KEY=throwaway python backend/manage.py "
           "migrate --noinput && ... loaddata <the post-writes dump>"),
    owner="us",
    fix_sketch=("one-line runbook act-0 status update recording the "
                "08-09 dumps (a docs fix, not this sprint)"),
)

rec(
    id="AUD-F2-003", area="F2 hosted DB durability",
    title=("durability is still UNRESOLVED where it matters: the free "
           "DB expires 2026-08-19, the funded paid upgrade is a "
           "dashboard act NOBODY has yet taken, and the newest hosted "
           "backup predates everything slice 4 is about to write"),
    severity="CONTROL", verdict="CONFIRMED", confidence="DERIVED",
    claim_under_test=(
        "docs/SPRINT_DEMO_READY_PLAN.md slice 3: 'The paid-DB act with "
        "Srinivas runs the same day (Tanish's call: \"tomorrow\"); "
        "free-DB expiry 2026-08-19 stands until proven otherwise'"),
    method=(
        "Collated the observable half first-hand (the 08-09 dumps on "
        "disk; no newer dump anywhere in the searched locations; no "
        "WORKLOG/OUTBOUND record of the dashboard act being taken; "
        "Deepak's funded yes in correspondence/2026-08-06-paid-db-"
        "goahead-RECEIVED.md; Tanish's 'paid database thing can be "
        "done tomorrow' verbatim in WORKLOG s77). The dashboard state "
        "itself cannot be observed because the Render dashboard is "
        "reachable only from Tanish's browser session, not from this "
        "machine or repo."),
    evidence=(
        "Newest hosted dump mtime: 2026-08-09 16:36. grep of WORKLOG "
        "s77-s79 + OUTBOUND_RECORD: no 'upgrade applied' / 'expiry "
        "banner gone' record exists. Expiry date source: the WORKLOG "
        "s68 entry, verbatim: 'HARD DATE FLAGGED: the free Postgres "
        "EXPIRES 2026-08-19 (dashboard-confirmed)'. Funding source: "
        "Deepak 2026-08-06 'Please proceed / Take me on any desk I "
        "will pay'."),
    second_derivation=(
        "Route 2: the runbook act-0 UPDATE block independently records "
        "the same remaining step ('the DASHBOARD ACT ... + verify the "
        "expiry banner is GONE + pin CONCORD_SECRET_KEY in the same "
        "visit')."),
    finding=(
        "Nine days before expiry and three days before the 08-13 "
        "launch, the paid upgrade remains an untaken 5-minute "
        "dashboard act, and the backup that exists covers only the "
        "pre-slice-4 state. The run-week rule stands: no real figure "
        "lands on a database whose survival past the 19th is "
        "unproven."),
    impact=(
        "If the act slips past slice 4's writes, the only copy of the "
        "newly-applied hosted mappings + any July data rides an "
        "expiring instance."),
    money_at_risk=(
        "none today; the exposure is the only live real dataset after "
        "2026-08-19"),
    production_path=(
        "The act is Tanish's (with Srinivas) in the Render dashboard; "
        "its evidence lands as a ledger record + the banner-gone "
        "screenshot."),
    repro=("ls -la C:/Users/tanix/concord-backups/ ; grep -c 'upgrade "
           "applied' docs/WORKLOG.md"),
    owner="client",
    fix_sketch=("Tanish + Srinivas take the dashboard upgrade today "
                "per his own 'tomorrow'; fresh dump immediately before "
                "slice 4's writes either way"),
)

rec(
    id="AUD-F3-001", area="F3 secrets and credential hygiene",
    title=("the HOSTED-ACCOUNTS-HANDOUT is still on disk 4+ days past "
           "its distribute-then-DELETE purpose, and after the s68 "
           "rotation it carries the CURRENT live passwords for all "
           "five real accounts"),
    severity="CONTROL", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=(
        "docs/HOSTED_REAL_RUNBOOK.md act 2: 'written to an UNTRACKED "
        "local handout file for Tanish to distribute privately and "
        "then delete'"),
    method=(
        "ls -la on the path; password-mention count via grep -c "
        "(values NEVER read into the session - the file's contents "
        "were not opened); git log --all over the path (never "
        "committed); check-ignore -v (the belt holds); the "
        "regenerated-in-place provenance from the s68 ledger records "
        "(both the generation and the rotation are s68 acts, "
        "2026-08-06)."),
    evidence=(
        "-rw-r--r-- 1 tanix 197611 3092 Aug  6 01:00 "
        "correspondence/HOSTED-ACCOUNTS-HANDOUT.md; grep -ci password "
        "= 7; git log --all -- <path> = empty; .gitignore:38 covers "
        "it. WORKLOG s68 (verbatim): 'ONE exposure: Pooja's password "
        "appeared in Tanish's own dashboard screenshot -> ROTATED "
        "same session (handout regenerated in place; hosted updated "
        "via a single-user bootstrap block over DATABASE_URL, \"0 "
        "created, 1 updated\")' - so the file's contents are the "
        "post-rotation, currently-live credentials."),
    second_derivation=(
        "Route 2: the file's mtime (Aug 6 01:00) falls inside the s68 "
        "session window; since generation and rotation are the same "
        "session, the mtime is consistent with but does not alone "
        "prove post-rotation contents - the regenerated-in-place "
        "statement is the ledger's own, quoted as such."),
    finding=(
        "The passwords for all five real accounts (the four "
        "chain-role accounts + the Tanish admin) sit in a plaintext "
        "file on the dev box past their distribution purpose. Never "
        "committed and belt-covered against git; the risk is the box, "
        "not the repo."),
    impact=(
        "Anyone with this machine reads the live hosted logins - on "
        "the instance holding real partner data."),
    money_at_risk="none directly; account takeover is the exposure",
    production_path="n/a - a local file, not a code path",
    repro=("ls -la 'correspondence/HOSTED-ACCOUNTS-HANDOUT.md' && grep "
           "-ci password 'correspondence/HOSTED-ACCOUNTS-HANDOUT.md'"),
    owner="client",
    fix_sketch=("Tanish confirms distribution is done and deletes the "
                "file (his act per the runbook; the audit fixes "
                "nothing)"),
)

rec(
    id="AUD-F3-002", area="F3 secrets and credential hygiene",
    title=("the connection-string file class has NO gitignore belt: "
           "the s71 in-tree-credential incident's lesson was applied "
           "to other sensitive files but never to concord_db_url.txt - "
           "and the imminent hosted slice re-needs that exact file"),
    severity="CONTROL", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=(
        "WORKLOG s71 top-up 3: 'the connection string arrived at "
        "<repo>/concord_db_url.txt - INSIDE the git working tree, "
        "untracked but NOT gitignored, i.e. one git add . away from "
        "the private GitHub remote'"),
    method=(
        "grep .gitignore for the filename (exit 1 = no rule); ls + "
        "git log --all for the file's current absence everywhere "
        "(tree, history, C:/Users/tanix); contrast with the belts the "
        "OTHER sensitive files carry."),
    evidence=(
        "grep -n concord_db_url .gitignore -> exit 1 (no rule). ls "
        "concord_db_url.txt -> No such file (tree); git log --all -- "
        "concord_db_url.txt -> empty (never committed); ls "
        "C:/Users/tanix/concord_db_url.txt -> No such file (the moved "
        "copy was deleted as the ledger records). .gitignore:38 belts "
        "the credential-bearing handout; :33 belts the "
        "finance-confidential FILLED sign-off package (real rates, "
        "not credentials) - the belt pattern exists, this file class "
        "just never joined it."),
    second_derivation=(
        "Route 2: git check-ignore -v on a hypothetical "
        "concord_db_url.txt path returns nothing (no pattern "
        "matches), while the same command on the handout path "
        "returns .gitignore:38."),
    finding=(
        "The one credential file that RECURS (every hosted DB act "
        "needs the URL available) is the one with no belt. The "
        "runbook itself prescribes shell-env-only handling ('set it "
        "in the shell environment for the one command, NEVER in a "
        "tracked file'); the drop-a-file-outside-the-repo pattern "
        "was the s71 session's own request to Tanish - and the "
        "recorded incident shows the file landed INSIDE the tree "
        "once already."),
    impact=(
        "A repeat of the s71 arrival path during the hosted slice "
        "(scheduled the 11th - imminent) is one 'git add .' from "
        "pushing live DB credentials to the remote (private, but a "
        "credential in git history forces rotation)."),
    money_at_risk="none directly",
    production_path="n/a - working-tree hygiene",
    repro=("grep -n concord_db_url .gitignore ; echo exit=$?"),
    owner="us",
    fix_sketch=("one .gitignore line 'concord_db_url*.txt' (a fix for "
                "the hardening slice, not this read-only phase)"),
)

rec(
    id="AUD-F3-003", area="F3 secrets and credential hygiene",
    title=("REFUTED: no credential and no partner GSTIN/commercial "
           "identifier is tracked or ever was across all 226 commits - "
           "the one real GSTIN tracked is the client company's own "
           "certificate value; partner names/figures DO ride the "
           "tracked working records deliberately"),
    severity="INFO", verdict="REFUTED", confidence="OBSERVED",
    claim_under_test=(
        "docs/SPRINT_SYSTEM_AUDIT_PLAN.md F3: 'Scan the repo and its "
        "history for credentials... confirm .gitignore covers every "
        "real-data path; confirm no real partner data is tracked'"),
    method=(
        "git rev-list --all --count (226); git log --all -G over "
        "credentialed-URL / Render-host / AWS / API-key patterns; "
        "inspected the single hit's hunk with values masked; "
        "never-committed checks over db.sqlite3, the client "
        "workbooks, the two sensitive correspondence files, "
        "client_data/ and 'Online data Workings/'; per-path git "
        "check-ignore -v; unauthenticated GET of the GitHub repo "
        "page; tracked-GSTIN sweep: every 15-char GSTIN-pattern "
        "string in tracked files intersected against the 51 real "
        "partner GSTINs in the DB (mode=ro byte copy), masked "
        "output."),
    evidence=(
        "History scan: ONE -G hit for postgres URLs = "
        "tests_hosted_real.py fixtures 'postgres://u:p@localhost:"
        "5432/db' (synthetic); dpg-/AKIA/sk- patterns: 0 hits. "
        "Never-committed: all empty. check-ignore -v: "
        ".gitignore:43/38/33/20/15 each match their path. GitHub "
        "page: HTTP 404 (private). GSTIN sweep: 5 distinct tracked "
        "GSTIN-pattern strings, intersection with the 51 real "
        "partner GSTINs = 1 = '19***********ZF' = partner 'BeyondSure "
        "Private Limited' - the client's OWN registration off their "
        "certificate (sent 2026-08-05, the correspondence file dated "
        "2026-08-06), present in SIX tracked files (2 correspondence "
        "+ 2 sprint docs + WORKLOG + FINDINGS.jsonl), all as the "
        "document-config record. The other 50 real partner GSTINs "
        "appear in NO tracked file. Known-and-guarded: settings.py's "
        "published dev SECRET_KEY fallback (the s71 refusal fires - "
        "AUD-F4-001's probe A)."),
    second_derivation=(
        "The GSTIN intersection is ONE method with two independently "
        "sourced halves (git grep extraction vs raw SQL over the "
        "mode=ro copy), stated as such - no second derivation is "
        "required (money_at_risk none)."),
    finding=(
        "Repo-side credential hygiene is clean: nothing "
        "credential-bearing is tracked or ever was, every real-data "
        "path is belt-covered (except the AUD-F3-002 gap), and the "
        "remote is private. SCOPE, stated at headline level too: "
        "tracked docs DO carry partner NAMES, policy numbers and "
        "rupee figures as the project's own working records on the "
        "private remote - the accepted posture; what is refuted is "
        "credentials/identifiers, not all mention of partners."),
    impact="none - a clean sweep, logged so coverage is provable",
    money_at_risk="none",
    production_path="n/a",
    repro=("git log --all --oneline -G 'postgres(ql)?://[^ ]*@' ; git "
           "log --all --oneline -- backend/db.sqlite3 "
           "'correspondence/HOSTED-ACCOUNTS-HANDOUT.md'"),
    owner="us", fix_sketch="none",
)

rec(
    id="AUD-F3-004", area="F3 secrets and credential hygiene",
    title=("the dashboard-screenshot exposure is CLOSED by the "
           "recorded same-session rotation and no screenshot artifact "
           "exists in the tree; where the image itself persists "
           "outside this machine is unknowable and inert for this "
           "credential"),
    severity="INFO", verdict="CONFIRMED", confidence="DERIVED",
    claim_under_test=(
        "docs/SPRINT_SYSTEM_AUDIT_PLAN.md F3: 'The ledger records ... "
        "dashboard credentials sent by screenshot. Confirm the "
        "current state'"),
    method=(
        "Swept the tree for image artifacts (git ls-files over "
        "png/jpg/jpeg; find over correspondence/ and docs/); re-read "
        "the s68 incident + response record at its source. The "
        "screenshot's continued existence cannot be observed because "
        "it lives in Tanish's own device/chat channels outside this "
        "machine and repo - what IS observable is the tree (no "
        "screenshot artifact anywhere) and the recorded rotation "
        "that killed the exposed password."),
    evidence=(
        "Tracked images: 4 brand assets only (concord-mark.png x3, "
        "concord-book-still.jpeg) - no screenshot; find over "
        "correspondence/ + docs/ for png/jpg: none. WORKLOG s68 "
        "(verbatim): 'ONE exposure: Pooja's password appeared in "
        "Tanish's own dashboard screenshot -> ROTATED same session "
        "(handout regenerated in place; hosted updated via a "
        "single-user bootstrap block over DATABASE_URL, \"0 created, "
        "1 updated\")'."),
    second_derivation=(
        "Route 2: the quoted boot line '0 created, 1 updated' in the "
        "same record is the independent sign the rotation reached "
        "the live instance (the ledger's own recorded evidence, "
        "cited as such)."),
    finding=(
        "The exposed password is dead by rotation; no screenshot "
        "artifact is tracked or present under the correspondence/"
        "docs trees. The residual - copies of the image in personal "
        "channels - is outside this audit's reach and carries a "
        "rotated, non-working credential."),
    impact="none remaining for this credential",
    money_at_risk="none",
    production_path="n/a",
    repro=("git ls-files | grep -iE '\\.(png|jpg|jpeg)$' ; grep -o "
           "'ONE exposure.\\{0,120\\}' docs/WORKLOG.md"),
    owner="us", fix_sketch="none",
)

rec(
    id="AUD-F4-001", area="F4 the boot path",
    title=("the boot path cannot seed and every probed refusal fires: "
           "start command = migrate+bootstrap+gunicorn only, seed "
           "REFUSES real markers (exit 1, verbatim, md5-unchanged "
           "copy), bootstrap no-ops absent its var, and "
           "DATABASE_URL-without-key refuses at import"),
    severity="INFO", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=(
        "docs/SPRINT_SYSTEM_AUDIT_PLAN.md F4: 'Confirm the hosted "
        "start command cannot seed or reset real accounts, and that "
        "seed_dev_data refuses a DB carrying real-data markers'"),
    method=(
        "Read render.yaml startCommand + render_build.sh first-hand "
        "(no seed in build or start). Then RAN the refusals against a "
        "byte-identical scratch copy of the real DB (md5 "
        "1d9b8c90d42f36e76583715ae064428c before AND after): probe A "
        "= manage.py check with DATABASE_URL set (fake host, never "
        "connected) and no CONCORD_SECRET_KEY; probe B = "
        "seed_dev_data over sqlite:///<copy>; probe C = "
        "bootstrap_users over the copy with no payload var."),
    evidence=(
        "startCommand: 'cd backend && python manage.py migrate "
        "--noinput && python manage.py bootstrap_users && gunicorn "
        "...' (render.yaml:27; render_build.sh: pip/npm/build-stamp/"
        "collectstatic only). Probe A: ImproperlyConfigured: "
        "'CONCORD_SECRET_KEY is required whenever DATABASE_URL is "
        "set. Refusing to run a database-backed instance on the "
        "published local-dev key.' exit 1. Probe B: \"CommandError: "
        "REFUSED: this database shows real-data markers (51 "
        "partner(s) carrying a 15-char GSTIN; 20 grid version(s) "
        "with 'BLESS load' provenance)...\" exit 1. Probe C: "
        "'CONCORD_BOOTSTRAP_USERS not set - no-op, no user touched.' "
        "exit 0. Copy md5 after both: "
        "1d9b8c90d42f36e76583715ae064428c (unchanged)."),
    second_derivation=(
        "Route 2: the s71 top-up 2 ledger record of Tanish's "
        "dashboard paste - the RUNNING start command compared "
        "byte-for-byte to render.yaml (md5 e9a92b94..., 199 chars, "
        "identical) - independently ties the file I read to what the "
        "live service executes (recorded corroboration, provenance "
        "stated)."),
    finding=(
        "The machine-guarded half of F4 holds: a hosted wake cannot "
        "seed, a seed cannot run over real data without "
        "--force-synthetic, and a local command cannot touch a "
        "DATABASE_URL instance on the published dev key. The "
        "account-RESET half is procedural, not machine-guarded - "
        "AUD-F4-002."),
    impact="the boot path is safe as deployed",
    money_at_risk="none",
    production_path=(
        "Probes B/C ran over sqlite DATABASE_URL against a scratch "
        "copy - DECLARED: production is Postgres, but the refusal "
        "code paths under test are dialect-independent (marker "
        "queries + env checks)."),
    repro=("DATABASE_URL=postgres://x.invalid/none python "
           "backend/manage.py check ; DATABASE_URL=sqlite:///<copy> "
           "CONCORD_SECRET_KEY=t python backend/manage.py "
           "seed_dev_data"),
    owner="us", fix_sketch="none",
)

rec(
    id="AUD-F4-002", area="F4 the boot path",
    title=("the one path a boot CAN still reset real accounts is "
           "procedural, not machine-guarded: bootstrap_users runs "
           "unconditionally on every wake and re-applies whatever "
           "CONCORD_BOOTSTRAP_USERS still holds - the recorded s68 "
           "incident did exactly this to all five real passwords"),
    severity="CONTROL", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=(
        "docs/SPRINT_SYSTEM_AUDIT_PLAN.md F4: 'Confirm the hosted "
        "start command cannot ... reset real accounts' (the honest "
        "answer is: only while the env var stays removed)"),
    method=(
        "render.yaml startCommand read (bootstrap_users is "
        "unconditional on boot); bootstrap_users semantics observed "
        "(probe C: no-op absent the var; the apply path is what act "
        "2 uses by design). OBSERVED covers the MECHANISM (the code "
        "path + my no-op run); the incident itself is the ledger's "
        "record, quoted as such, not something re-observed here."),
    evidence=(
        "render.yaml:27 runs bootstrap_users on EVERY boot. Runbook "
        "act 2 step 3 (verbatim): 's68 incident: a delete that did "
        "not save left the var live, and every free-tier WAKE re-ran "
        "the boot bootstrap and silently reset all five passwords to "
        "the payload's originals - caught only because the "
        "post-rotation login CHECK failed'. Probe C shows the no-op "
        "branch; nothing in code prevents a set var from re-applying "
        "on wake by design (that IS the provisioning mechanism on a "
        "shell-less host)."),
    second_derivation=(
        "Route 2: the recorded incident is the empirical sign the "
        "mechanism fires on wake - one occurrence in the ledger, "
        "independent of my code read (recorded, provenance stated)."),
    finding=(
        "'Cannot reset real accounts' is TRUE only while "
        "CONCORD_BOOTSTRAP_USERS stays deleted in the Render "
        "dashboard; the guard is the runbook's verify-the-var-is-"
        "GONE step, which has already failed once. No machine check "
        "(e.g. refuse-if-users-exist without an explicit override) "
        "exists."),
    impact=(
        "A future bootstrap act that forgets the verified delete "
        "silently reverts every real password on the next wake - "
        "account lockout plus credential reversion to a value "
        "sitting in the handout file (AUD-F3-001)."),
    money_at_risk="none directly",
    production_path=(
        "Describes the deployed boot path (render.yaml is what runs, "
        "per the s71 top-up 2 byte-compare)."),
    repro=("grep -n bootstrap_users render.yaml ; grep -n 'no-op' "
           "backend/core/management/commands/bootstrap_users.py"),
    owner="us",
    fix_sketch=("a refuse-unless-forced belt in bootstrap_users when "
                "ANY non-demo user already exists (hardening-slice "
                "candidate, needs its own design look)"),
)


def main():
    existing = set()
    if LOG.exists():
        for line in LOG.read_text(encoding="utf-8").splitlines():
            if line.strip():
                existing.add(json.loads(line)["id"])
    added = 0
    with LOG.open("a", encoding="utf-8", newline="\n") as fh:
        for r in R:
            if r["id"] in existing:
                print("skip (exists):", r["id"])
                continue
            fh.write(json.dumps(r, ensure_ascii=True) + "\n")
            added += 1
            print("appended:", r["id"])
    print("added %d record(s); log now has %d ids" % (added, len(existing) + added))


if __name__ == "__main__":
    main()
