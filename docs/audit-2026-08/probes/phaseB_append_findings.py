"""Phase B: append the phase's findings records to FINDINGS.jsonl.

APPEND-ONLY writer for the audit log (the one file this phase adds records
to). Idempotent: an id already present in the log is skipped, never
rewritten. Every record was authored from probe output pasted in this
session; scripts/audit_log.py --validate is the gate.

Usage:  .venv\\Scripts\\python docs/audit-2026-08/probes/phaseB_append_findings.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
LOG = ROOT / "docs" / "audit-2026-08" / "FINDINGS.jsonl"
SESSION = "audit phase B, 2026-08-10"

R = []


def rec(**kw):
    base = dict(phase="B", supersedes=None, session=SESSION)
    base.update(kw)
    R.append(base)


rec(
    id="AUD-B1-001", area="B1 engine vs the blessed record",
    title=("engine compute region reconciled step-by-step against the "
           "blessed record: the operative money chain is client-written and "
           "ratified 3-of-3; seven HOLD dispositions rest only on "
           "package-level ratification or our own reviewed-spec disclosure"),
    severity="INFO", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=(
        "CLAUDE.md engine.py map row: 'FROZEN since s62 (BLESS, "
        "2026-08-03)... Formula: drop-tier + GST-inclusive /(1+gst%) "
        "divisor; ROUNDING round-at-END ROUND_HALF_UP to paise'"),
    method=(
        "Read backend/core/engine.py lines 1-389 first-hand; a 4-agent "
        "read-only lead sweep drafted the step->authority table; every "
        "quoted authority line was then re-opened and re-read first-hand: "
        "2026-07-24-rounding-decision-RECEIVED.md:29-33,53-55; "
        "2026-07-10-finance-reply-grid-calc-rules-ANSWER-LOG.md:49-53,"
        "141-146,202; 2026-07-15-domain-review-ANSWER-LOG.md:70-85,103-104,"
        "129-130,167-170; 2026-07-11-finance-reply-blockers-ANSWER-LOG.md "
        "items 1.3/2.9/2.10/3.5; 2026-07-22-finance-asks-ANSWER-LOG.md:"
        "18-22,97-110; 2026-07-29-bless-answers-RECEIVED.md:33,37,78-79; "
        "2026-08-04-engine-lock-signoffs-RECEIVED.md:67-76,88-89; "
        "2026-08-07-engine-lock-pooja-approved-RECEIVED.md:70-81; "
        "2026-08-10-money-answers-RECEIVED.md (whole); "
        "BLESS-signoff-ANSWER-LOG.md + BLESS-finance-signoff-package-"
        "FILLED.md (whole); 2026-07-15-concord-logic-and-validation-spec-"
        "for-domain-review-DRAFT.md:222-241."),
    evidence=(
        "Deepak 2026-08-04 (verbatim): '1. Rounding rule: Confirmed (Round "
        "at the END, ROUND_HALF_UP to paisa). 2. Referral rate: Correct - "
        "each rate exactly as the grid cell displays it. 3. Motor: Keep on "
        "hold for now under Phase 2. ... I approve locking the engine "
        "based on these parameters.' Rashi 2026-08-04: 'approved from my "
        "end.' Pooja 2026-08-07 WhatsApp: 'approved'. Divisor: 07-15 "
        "domain review 'correct we divide by 1.18'; 07-10 A1 row "
        "CONFIRMED. TDS: 07-11 item 2.10 '2% for organisations (with or "
        "without GST). / 1% for individuals.' Rounding supersession chain: "
        "Pooja 07-13 option (b) (07-11 log 1.4) -> Deepak 07-22 round-at-"
        "end logged as a CONFLICT ('Nothing has been changed', 07-22 log "
        "3.1) -> Pooja+Deepak 07-24 'rounding should be performed only at "
        "the end... You can proceed' -> applied s55 -> frozen s62 -> "
        "ratified 08-04. Engine 100%-hold divergence on record at 07-10 "
        "log G2 row: 'our engine currently HOLDs 100% of such a record, "
        "where the rule says pay 50% now' (CONTRADICTION row). "
        "[...trimmed - full quotes live in the named files at the cited "
        "lines...]"),
    second_derivation=(
        "The chain arithmetic itself was independently re-proven in "
        "AUD-B3-001 (exact-rational recompute + the client's own June "
        "sheet row reproduced to the paisa), so the written record and "
        "the running code were checked by different routes."),
    finding=(
        "Every money-affecting operation in the frozen region (engine.py "
        "75-364) traces to written authority. Client-written + 3-of-3 "
        "ratified: the /(1+gst%) divisor for every partner (G1), GST "
        "added back only when gst_registered, TDS on the ex-GST gross at "
        "2%/1% by entity type, net = fee + GST - TDS, round-at-END "
        "HALF_UP to paise, rate exactly as the cell displays (enforced at "
        "LOAD time via displayed_rate, not in the engine), motor "
        "platform-held, code-change pays NIL. Resting ONLY on the "
        "package's blanket 'anything unreadable or unresolvable is HELD' "
        "+ 3-of-3 ratification, or on our own reviewed-spec disclosure "
        "with no explicit client sentence: (1) unrecognised-transaction "
        "HOLD; (2) missing-date HOLD and the issue-before-start date "
        "preference (Q4 2026-08-10 says START date - flagged NOT APPLIED, "
        "no real row carries both); (3) missing/negative-premium HOLD; "
        "(4) missing GST/TDS config HOLD; (5) negative config/rate HOLDs "
        "(spec gate 7, never client-answered); (6) the non-NET-basis "
        "engine belt (never disclosed as a distinct gate); (7) extending "
        "the client's grid carry-forward answer (3.5) to CalcConfig "
        "latest-lte semantics. All seven fail toward a surfaced HOLD, "
        "never toward paying. Separately: the engine's 100% hold for "
        "renewal_hold_flag partners deliberately diverges from the "
        "client's written pay-50/hold-50 rule (on record as a "
        "CONTRADICTION note); the flag is set on 0 real partners and the "
        "blessed 50/50 lives at the payout layer (E7)."),
    impact=(
        "The authority chain for the frozen money path is sound; no "
        "formula step exists without either client words or a "
        "safe-side-HOLD posture disclosed in a document the client "
        "ratified. The Q4 start-vs-issue wording stays a real open point "
        "for the day a file carries both dates."),
    money_at_risk="none",
    production_path=(
        "Yes - engine.py lines 75-364 ARE the production compute region "
        "(freeze-pinned; record_commission at 364-389 persists it)."),
    repro=("grep -n \"round-at-END\" backend/core/engine.py "
           "correspondence/2026-07-24-rounding-decision-RECEIVED.md"),
    owner="us",
    fix_sketch=("none needed now; when the July export lands, check "
                "whether issue_date and start_date straddle 1 July and "
                "put Q4's start-vs-issue wording to finance if so"),
)

rec(
    id="AUD-B2-001", area="B2 resolver steps + hold matrix",
    title=("all 13 ResolveHoldCategory members have live producing sites "
           "and reachability tests; 8 observed firing against the real "
           "loaded grid, 5 latent today (0 RateRule rows, 0 ACTIVE OD "
           "cells, no tie/no-cell shape in the loaded grid)"),
    severity="INFO", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=(
        "docs/RATE_GRID_MODEL_DESIGN.md section 5 taxonomy + "
        "rate_resolver.py docstring 'resolve_rate() can only ever return "
        "(a) exactly one cell/rule outcome, or (b) a HOLD carrying one "
        "ResolveHoldCategory'"),
    method=(
        "Read rate_resolver.py 1-877 + partner_slabs.py + models.py "
        "1690-1752 first-hand; mapped every _hold() site to its category; "
        "ran resolve_rate against a byte-identical DB copy (md5 "
        "203e87e176c9c2ab46d3f90afb2c428a printed before and after, "
        "unchanged) using real policies where possible and unsaved "
        "synthetic Policy shells otherwise (probes/phaseB_money_orm.py "
        "[B2]); injections (ResolvedConfig with gst None / gst -1) are "
        "named as synthetic. Cross-checked category->site map against an "
        "agent sweep, then re-read each cited line."),
    evidence=(
        "PLATFORM real motor policy: HOLD [PLATFORM]; VERSION shell "
        "no-date: HOLD [VERSION] 'No policy issue/start date'; VERSION "
        "real June policy: HOLD [VERSION] 'partner 18 has effective-dated "
        "slab assignments but NONE effective on-or-before 2026-06-05'; "
        "BASE negative premium: HOLD [BASE]; CONFIG injected gst=None: "
        "HOLD [CONFIG]; GUARD injected gst=-1: HOLD [GUARD]; DIMENSION "
        "blank plan_type: HOLD [DIMENSION] 'required dimension "
        "business_type is underivable'; MEMBERSHIP 'HDFC ERGO General "
        "Insurance Company': HOLD [MEMBERSHIP] 'no cell is fully "
        "derivable'; BAND sum_insured=None: HOLD [BAND]; BAND LIFE ppt=2 "
        "(the deliberate 1-4 gap): HOLD [BAND]; controls: health "
        "Care/Fresh/SA-15L RESOLVED rate=10.0000, travel Care RESOLVED "
        "rate=10.0000. RateRule rows in DB: 0. OD-basis cells in ACTIVE "
        "versions: 0. Band intervals: LIFE PPT_0 [0,0], PPT_5..PPT_9, "
        "PPT_10_14, PPT_15_PLUS - the 1-4 gap is in the data."),
    second_derivation=(
        "Raw SQL route (probes/phaseB_money_sql.py): RateRule count 0, OD "
        "cells by status (ACTIVE all NET; OD only in ARCHIVED/DRAFT "
        "motor), membership entry counts 28/24/15/16/8, band intervals "
        "enumerated - agrees with the ORM route."),
    finding=(
        "The taxonomy is fully wired: every category has at least one "
        "producing site in rate_resolver.py (VERSION x4 sites incl. "
        "slab_for pass-through; MATCH x4 incl. named-cell guard, "
        "ambiguous-tie, tied-terminal-rules; MODIFIER x3 incl. tied "
        "deltas + underflow; GUARD x3; the rest 1-2 each) and a named "
        "test in tests_rate_resolver.py. Ties HOLD by construction "
        "(cells 637-644, deltas 772-780, terminals 782-788). Absent vs "
        "empty vs unrecognised: None and '' are both ABSENT in "
        "_raw_input; an unrecognised EXACT token outside a closed "
        "vocabulary is underivable; business_type is special - an "
        "unrecognised plan_type normalises to None so the resolver sees "
        "ABSENT, and in production the engine's GAP-S1h gate fires first "
        "with the precise 'Unrecognised transaction' message. Latent "
        "today: RULE_GATE / OVERRIDE_INPUT / MODIFIER (zero RateRule "
        "rows exist - the whole override/gate/modifier machinery is live "
        "code over an EMPTY table), BASIS (no ACTIVE OD cell; motor "
        "refuses at STEP 0 first), MATCH (the loaded grid has no "
        "tie/no-cell shape reachable with derivable inputs - test-only). "
        "LIFE note: life_plan_key derives from "
        "product_attributes['plan_name'] (LIFE table source_field "
        "'plan_name'); ingestion captures plan_name via ATTRIBUTE_FIELDS "
        "(ingestion.py:61), so consolidated LIFE rows carry it."),
    impact=(
        "No third best-guess branch exists; the two real latencies to "
        "know about are the empty RateRule table (nothing enforces the "
        "SME >=10L gross gate or EMI delta today because no rule rows "
        "were ever loaded - by design until finance pins them) and BASIS "
        "being reachable only after motor activation."),
    money_at_risk="none",
    production_path=(
        "Engine callers reach the resolver only after the engine's own "
        "gates, so the resolver's PLATFORM / no-date / BASE / CONFIG / "
        "negative-config GUARD sites are shadowed in production and fire "
        "only for direct resolve_rate calls; slab/version/rate-selection "
        "holds are production-live."),
    repro=(".venv\\Scripts\\python docs/audit-2026-08/probes/"
           "phaseB_money_orm.py"),
    owner="us",
    fix_sketch=("none - record the empty-RateRule fact in the run-week "
                "readiness note so nobody assumes the EMI/10L-gate rules "
                "are in force"),
)

rec(
    id="AUD-B2-002", area="B2 resolver steps + hold matrix",
    title=("three category-fidelity defects: the engine flattens the "
           "structured category to a text prefix; a slab-assignment gap "
           "surfaces as VERSION; an unrecognised-but-present transaction "
           "reads 'blank/absent' at the resolver"),
    severity="CORRECTNESS", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=(
        "s72 follow-on ledger note: 'the hold CATEGORY says VERSION where "
        "the cause is the slab - the category misleads anyone triaging by "
        "category alone' (WORKLOG s72 correction; also "
        "2026-08-10-money-answers-RECEIVED.md:142-144)"),
    method=(
        "Ran resolve_rate/calculate_for_policy on the DB copy "
        "(probes/phaseB_money_orm.py [B2]/[B4-prod]); read engine.py "
        "324-328 and rate_resolver.py 66-72, 303-315, 581-615 first-hand."),
    evidence=(
        "Observed: real June policy -> HOLD [VERSION] 'partner 18 has "
        "effective-dated slab assignments but NONE effective on-or-before "
        "2026-06-05' (the cause is the SLAB, the category says VERSION). "
        "Observed: shell plan_type='Top Up' at the RESOLVER -> HOLD "
        "[DIMENSION] 'business_type (business_type) is blank/absent' - "
        "the token is present, not blank; through the ENGINE the same "
        "shell reads 'Unrecognised transaction/plan type Top Up - not "
        "one of [FRESH, PORTABILITY, RENEWAL...]' (the engine gate "
        "shields production). Code: engine.py:325-327 reason = '[%s] %s' "
        "% (resolution.hold_category, resolution.hold_reason) truncated "
        "[:500] - the category survives only as a string prefix on "
        "CommissionRecord.hold_reason, no structured column."),
    second_derivation=(
        "Static route: grep of CommissionRecord fields shows no "
        "hold_category column (models.py CommissionRecord block); the "
        "only category carrier downstream is the reason-text prefix that "
        "payouts.py parses by string convention."),
    finding=(
        "(a) The resolver's structured hold_category is flattened to a "
        "'[CATEGORY] ' text prefix at the engine boundary and truncated "
        "with the reason at 500 chars; (b) STEP-0 slab misses are "
        "reported under VERSION - accurate reason text, misleading "
        "category label (now OBSERVED in this log, previously a ledger "
        "note); (c) the resolver's DIMENSION reason for a present-but-"
        "unrecognised transaction token says 'blank/absent' because "
        "normalize maps it to None before the vocabulary check - "
        "production is shielded by the engine gate, direct resolver "
        "consumers are not. Side note (derived, cannot be observed "
        "because the ratedimension_match_kind_valid CheckConstraint "
        "forbids the shape on a saved row): an unknown match_kind on a "
        "required dimension would raise KeyError at rate_resolver.py:586 "
        "instead of HOLDing - constraint-guarded today."),
    impact=(
        "Triage quality only: reasons stay loud and no number is minted; "
        "anyone bucketing holds by category (dashboards, run-week "
        "reports) over- or mis-counts VERSION and DIMENSION."),
    money_at_risk="none",
    production_path=(
        "Yes for (a) and (b): calc_runs -> record_commission persists "
        "the flattened prefix; (c) fires only on direct resolve_rate "
        "callers (payouts drawer, probes)."),
    repro=(".venv\\Scripts\\python docs/audit-2026-08/probes/"
           "phaseB_money_orm.py"),
    owner="us",
    fix_sketch=("post-audit: carry hold_category as its own column (or "
                "re-word the slab miss under a SLAB category) - a "
                "vocabulary addition, not an engine edit"),
)

rec(
    id="AUD-B3-001", area="B3 rounding and quantisation",
    title=("round-at-END proven field-by-field on real inputs: 45/45 "
           "stored figures equal an independent exact-rational "
           "recomputation; the documented one-paisa re-sum break occurs "
           "on a real policy; the client's own June row reproduces to "
           "the paisa"),
    severity="INFO", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=(
        "engine.py docstring 49-62: 'each stored/displayed money "
        "component is quantized HALF_UP to paise (2 dp) INDEPENDENTLY "
        "from its OWN full-precision value... stored gross+GST may "
        "differ from stored final by up to one paise'"),
    method=(
        "SIMULATION DECLARED: as_of forced to 2026-07-15 (no July book "
        "exists; the production path prices 0 of these policies - "
        "observed in the same probe: 18x HOLD [VERSION] + 1x GAP-S1h at "
        "production dating). For each of the 9 real policies that "
        "CALCULATE at the forced date, recomputed the whole chain with "
        "fractions.Fraction exact rational arithmetic and a hand-rolled "
        "HALF_UP quantizer (no engine import for the math), compared "
        "all 5 stored fields; scanned the stored figures for re-sum "
        "breaks; recomputed the superseded option (b) per row; read the "
        "client's June Master Payout row B4842729 and compared "
        "compute_amounts(67943, 10, 2, 18, True) to their six figures."),
    evidence=(
        "'field mismatches: 0; re-sum breaks: gross+gst!=final 0, "
        "final-tds!=net 1'. The break: 'RE-SUM BREAK 54503478: stored "
        "final-tds = 2171.70 != net 2171.71' (Care renewal, non-GST "
        "individual: gross=final=2193.64, tds=21.94, net=2171.71 - each "
        "independently quantized from full precision, exactly the "
        "documented D-1 trade). Option (a) vs (b) differ on 3 of 9 rows "
        "(54503478, `100068994000, `100069592400 - one paisa each). "
        "Totals: premium 327677.00, net 34202.44 (phase G's figures, by "
        "a third route). Client row B4842729: their sheet 'Gross "
        "Referral fee.' 5757.881355932203 / 'GST.' 1036.4186440677965 / "
        "'Referral fee Payable.' 6794.3 / 'TDS.' 115.15762711864407 / "
        "'NET PAYABLE (INCL- OF GST).' 6679.142372881356 vs engine "
        "compute_amounts(67943, rate=10, tds=2, gst=18, registered) = "
        "5757.88 / 1036.42 / 6794.30 / 115.16 / 6679.14."),
    second_derivation=(
        "Route 1 = the engine's Decimal path; route 2 = "
        "fractions.Fraction exact arithmetic with an independent "
        "quantizer; route 3 for the inputs = raw SQL dump of the 19 "
        "policies' premiums/bases (phaseB_money_sql.py [B3-1]). All "
        "agree."),
    finding=(
        "The blessed rounding rule is implemented exactly as written: "
        "full-precision intermediates, each stored figure quantized "
        "HALF_UP independently. The re-sum property is genuinely traded "
        "away (one real row breaks by one paisa TODAY); the platform's "
        "answer is the s65 advice-foot: outbound documents print a "
        "signed rounding_adjustment line so the printed arithmetic "
        "foots (invoices.py partner_payout_advice 'rounding_adjustment' "
        "+ 'ADVICE FOOT' comment) - the stored record keeps the "
        "per-figure-accurate values."),
    impact=(
        "Rounding is not a risk area on real data; the one-paisa re-sum "
        "class is real, bounded, and documented at both ends."),
    money_at_risk="none (the class is bounded at one paisa per figure)",
    production_path=(
        "The arithmetic is the production compute path; the DATING was "
        "forced (declared) because production dating holds all 19 at "
        "STEP 0 today."),
    repro=(".venv\\Scripts\\python docs/audit-2026-08/probes/"
           "phaseB_money_orm.py"),
    owner="us",
    fix_sketch="none",
)

rec(
    id="AUD-B3-002", area="B3 rounding and quantisation",
    title=("NEW: B4002618 and backtick-B4002618 are BOTH consolidated "
           "policies (different partners, same insurer and premium, "
           "issue dates one day apart) and both price at July dating - "
           "a probable single policy double-entered, unadjudicated"),
    severity="MONEY", verdict="OPEN", confidence="OBSERVED",
    claim_under_test=None,
    method=(
        "Found while listing the 19 non-motor consolidated policies for "
        "the B3 rounding proof (raw SQL, mode=ro), then identity fields "
        "dumped and both rows run through calculate_for_policy at the "
        "forced date on the DB copy (declared simulation, same as "
        "AUD-B3-001)."),
    evidence=(
        "core_policy rows: (12, 'B4002618', 'care health insurance "
        "ltd|B4002618|2026-06-01|', customer_name='', 2026-06-01, "
        "28941, partner 69 [XLNC E-COMMERCE], 'Care Health Insurance "
        "Ltd') and (83, '`B4002618', 'care health insurance "
        "ltd|`B4002618|2026-06-02|', customer_name='', 2026-06-02, "
        "28941, partner 9 [BeyondSure Private Limited], same insurer). "
        "Forced-date calc: 'OK B4002618: rate=12.0000 ... net=3414.06' "
        "and 'OK `B4002618: rate=10.0000 ... net=2845.05'."),
    second_derivation=(
        "Route 1 raw SQL identity dump; route 2 ORM forced-date "
        "calculation - both show two live policies whose dedup keys "
        "differ only by an Excel text-prefix backtick and one day."),
    finding=(
        "The DR-4 dedup key is insurer|policy_no|issue_date|customer - "
        "and on this book customer_name is EMPTY on every policy "
        "(source_templates deliberately does not map customer_name, "
        "OQ-9), so the identity degrades to insurer|policy_no|date; "
        "normalize_policy_no does not strip a leading backtick (an "
        "Excel text-prefix artifact - several `-prefixed policy_nos "
        "exist), and the two issue dates differ by one day. Whether "
        "these are genuinely two policies or one double-entered policy "
        "is NOT established here - if one, a July-shaped run pays both "
        "(~Rs 6,259 net combined at the forced-date rates). Peer of "
        "AUD-G1-006 (the staged pair B6894857); this pair is WORSE "
        "because both rows are already consolidated Policy rows."),
    impact=(
        "Phase C3 must adjudicate (customer identity lives only in the "
        "source file's unmapped column); until then the pair is a "
        "standing double-pay candidate on the first real run."),
    money_at_risk=("<= ~Rs 6,259 net on this pair; the backtick class "
                   "also touches `B4213357 and others, unquantified"),
    production_path=(
        "The consolidation already happened on the production ingestion "
        "path; only the pricing shown used a forced date (declared)."),
    repro=(".venv\\Scripts\\python -c \"import sqlite3; c=sqlite3.connect("
           "'file:backend/db.sqlite3?mode=ro', uri=True); [print(r) for "
           "r in c.execute(\\\"SELECT id, policy_no, dedup_key, "
           "partner_id, net_premium, issue_date FROM core_policy WHERE "
           "policy_no LIKE '%B4002618'\\\")]\""),
    owner="undecided",
    fix_sketch=("C3 adjudicates against the source rows (customer "
                "column); if one policy - strip the Excel text prefix "
                "in normalize_policy_no and re-validate the batch"),
)

rec(
    id="AUD-B4-001", area="B4 zero vs absent",
    title=("CONFIRMED BY RUNNING IT: a resolved 0-rate cell produces "
           "status=CALCULATED, every money field 0.00 and an EMPTY hold "
           "reason - and the only surfacing mechanism is a report "
           "nobody must open, while the client's own June book paid 4 "
           "such portability rows"),
    severity="MONEY", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=(
        "Plan B4: 'It is believed to produce status=CALCULATED, "
        "net_payable=0.00, empty hold reason... Confirm or refute by "
        "RUNNING it' + 2026-08-10-money-answers-RECEIVED.md:84-87 "
        "standing-risk paragraph"),
    method=(
        "Ran the real portability policy B4842729 through "
        "calculate_for_policy on the DB copy twice: production dating "
        "(no as_of) and forced as_of=2026-07-15 (declared simulation); "
        "ran resolve_rate for the resolver-level verdict; verified the "
        "zero-cell population by raw SQL; verified zero_sweep's "
        "gate-vs-report status by reading scripts/preship.py:381-391 "
        "first-hand (six gates enumerated), the management command "
        "(prints, exits 0), and grepping consumers."),
    evidence=(
        "PRODUCTION dating: status=HOLD '[VERSION] partner 69 has "
        "effective-dated slab assignments but NONE effective on-or-"
        "before 2026-06-12'. FORCED 2026-07-15: status=CALCULATED "
        "hold_reason='' rate_used=0.0000 gross=0.00 gst=0.00 final=0.00 "
        "tds=0.00 net=0.00; rate_cell id=820 version=11 key="
        "'business_type=PORTABILITY|rate_row=ROW_CARE|sa_band="
        "SA_GTE_10L' rate=0.0000; resolver: status=RESOLVED rate=0.0000. "
        "Zero population (raw SQL): 686 ACTIVE cells, 98 zero = 58 "
        "keyed PORTABILITY + 40 not (enumerated: 2x ROW_HDFC_NONPREF_"
        "NONDEDUCT_OTHER FRESH SA_LT_10L + 19x2 LIFE PPT_0 FRESH cells). "
        "preship.py:381-384 gate list: ascii, syntax, freeze, "
        "audit_log, behavior, then gate_audit - no zero_sweep. June "
        "book (AUD-B6-001): 4 portability rows PAID at 5%/10% where our "
        "cells are 0."),
    second_derivation=(
        "Resolver route (RESOLVED rate 0) vs engine route (CALCULATED "
        "0.00) - two layers observed independently; zero counts by raw "
        "SQL (route 1) and ORM cell dump (route 2)."),
    finding=(
        "Confirmed end to end: an explicit 0 cell is a REAL rate - the "
        "resolver returns RESOLVED, the engine computes a record "
        "indistinguishable in shape from a paid one (CALCULATED, empty "
        "reason, full provenance), and record_commission would persist "
        "exactly that shape (engine.py:364-389 - not run, it writes). "
        "zero_sweep is a REPORT, not a gate: preship's six gates "
        "exclude it, manage.py zero_sweep exits 0 on findings, and "
        "nothing in approvals/invoices/calc_runs consults it - the "
        "stated control is 'finance confirms every zero' "
        "(zero_sweep.py:31-32). Q2 portability is NOT CLOSED (the "
        "client's own chart pays two portability keys and reads 'n' on "
        "the disputed one), so the zero-pay shape is a live silent-"
        "underpayment risk exactly when the July book + July slab "
        "dating align - which is the intended first real run."),
    impact=(
        "Every health portability policy in a July-shaped run "
        "CALCULATES at 0.00 with no hold; 58 of 98 zeros are the "
        "portability column; the LIFE PPT_0 zeros are the real "
        "single-pay 0 column and the HDFC 'Other' fresh <10L zero is "
        "book-literal."),
    money_at_risk=(
        "Rs 8,989.41 gross on the June book's own 4 paid portability "
        "rows (AUD-B6-001); scales with the July book while Q2 stays "
        "open"),
    production_path=(
        "Production dating today holds everything at the slab step "
        "first; the zero-pay shape is what the intended July run "
        "produces once slabs+book align. Both datings shown above."),
    repro=(".venv\\Scripts\\python docs/audit-2026-08/probes/"
           "phaseB_money_orm.py"),
    owner="client",
    fix_sketch=("hold portability until Pooja answers which chart "
                "governs (already drafted into SEND-1); consider making "
                "the zero-sweep a blocking check on the first real "
                "batch generate"),
)

rec(
    id="AUD-B4-002", area="B4 zero vs absent",
    title=("the ZERO vs ABSENT mapping verified end to end: books hold "
           "fractions / literal zeros / dashes / text-rates, the loader "
           "maps blank+dash to NO-CELL and 0 to a real 0-cell, and no "
           "single-letter cell exists in the July books - the 'n' lives "
           "only in the client's June chart"),
    severity="INFO", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=(
        "models.py RateGridCell docstring: 'An explicit rate of 0 is a "
        "REAL 0.00 payout (Portability, Pure-Term PPT-0); a source dash "
        "is NO CELL AT ALL, never a 0-cell'"),
    method=(
        "Parsed both md5-pinned July books via grid_loader.parse_book "
        "(probes/phaseB_books.py); reclassified every parsed cell's "
        "raw_value with this probe's OWN rules (blank/dash/single-"
        "letter/text-with-pct/literal-zero/fraction) and compared to "
        "the loader's kind census; read parse_rate_value "
        "(grid_loader.py:144-180) first-hand."),
    evidence=(
        "85pct book: health {fraction 59, literal_zero 30, "
        "text_with_pct 1} absent 0; life {197, 19} absent 0; motor "
        "{26, 5 text, 1 zero} absent 8; sme {36} absent 2. 70pct book: "
        "health {59, 30, 1} absent 0; life {197, 19}; motor {23, 5 "
        "text} absent 6; sme {36} absent 2. No 'single_letter' class "
        "anywhere in either book's parsed blocks. parse_rate_value: "
        "None/''/'-' -> ('absent', None); 0 -> ('rate', 0); bool/#REF/"
        "magnitude>1/patternless text -> ('error', surfaced)."),
    second_derivation=(
        "The stored-cell side (raw SQL): the zero census (98 = 58+40) "
        "and the absent cells' absence from storage (686 stored non-"
        "motor cells == book-parsed cells exactly, AUD-B5-001) - both "
        "routes agree the mapping held through load."),
    finding=(
        "Every source-cell class maps to the documented internal "
        "state: dash/blank -> NO CELL (motor 8+6 and sme 2+2 absents "
        "are simply not stored -> resolver MATCH/blocked holds), "
        "literal 0 -> a real stored 0-cell (98 of them), text rates "
        "extracted with provenance, errors refused. The letter-cell "
        "case the plan flags ('a letter such as n') does NOT occur in "
        "the referral books; it occurs in the client's OTHER artifact "
        "(Rate Chart Health keys read 'n'), where our model rule says "
        "NO CELL -> HOLD - and the client's own June handling of the "
        "'n' Care case was a human one-off 10% (2026-08-10 money "
        "answers), consistent with our rule, not with paying 0."),
    impact="none - the distinction is faithfully preserved",
    money_at_risk="none",
    production_path="yes - these are the loaded production grid tables",
    repro=(".venv\\Scripts\\python docs/audit-2026-08/probes/"
           "phaseB_books.py"),
    owner="us",
    fix_sketch="none",
)

rec(
    id="AUD-B5-001", area="B5 grid data vs the client books",
    title=("stored-vs-book drift REFUTED: 0 differences across all 746 "
           "compared cells, on-disk md5s equal the pins, and the only "
           "membership deltas are the 6 audited human aliases plus one "
           "cross-book union artifact"),
    severity="INFO", verdict="REFUTED", confidence="OBSERVED",
    claim_under_test=(
        "Plan B5: 'Cell-by-cell, for every ACTIVE version, against the "
        "md5-pinned source workbook named in its source_ref. Any "
        "mismatch is a MONEY finding.'"),
    method=(
        "parse_book over both books (asserts the spec md5 pin BEFORE "
        "parsing); displayed_rate per parsed cell -> "
        "grid_key_signature -> compared against every non-archived "
        "cell of the matching ACTIVE (DRAFT for motor) version on the "
        "DB copy; plus 28 independent hand spot-checks re-reading "
        "sampled cells (value + number_format) straight off the "
        "workbook and re-deriving the displayed rate with this "
        "probe's own regex/quantizer. Layout independence caveat "
        "stated in the probe docstring: cell LOCATIONS come from the "
        "tracked parse specs; content classification and display math "
        "were re-derived independently."),
    evidence=(
        "85pct book md5 f21131e5ac7ca8c2a23f586212da87fc == spec pin; "
        "70pct book 0e6de6ee9b02de67cb9aa7b12234ab38 == pin (both also "
        "appear verbatim in every version's source_ref). Per block: "
        "health 90/90, travel 1/1, life 216/216, motor 32/32 + 28/28 "
        "(DRAFT), sme 36/36 - 'in book NOT stored: 0 / stored NOT in "
        "book: 0 / rate-basis DIFFS: 0' for every block, GRAND TOTAL "
        "0. Spot-checks 28/28 MATCH (e.g. Health C7 raw "
        "0.29142857142857137 fmt '0%' -> 29 == stored 29.0000; Life "
        "D28 raw 0.01 fmt '0.0%' -> 1.0 == stored 1.0000). Membership: "
        "health book 22 vs stored 28 - the 6 extras are exactly the 6 "
        "MEMBERSHIP_ALIAS_ADDED audit rows (Care Health Insurance Ltd, "
        "Go Digit..., ICICI Lombard..., IFFCO Tokio..., Tata AIG..., "
        "Zuno...); motor 70-book 14 vs stored 15 - the extra "
        "('Sriram', CAT_A) comes from the 85 book via the SHARED "
        "per-product membership table."),
    second_derivation=(
        "The zero-cell and cell-count censuses were derived "
        "independently by raw SQL (phaseB_money_sql.py) and agree "
        "(686 ACTIVE / 98 zero / per-version counts)."),
    finding=(
        "The stored grid IS the books under the blessed DISPLAYED "
        "rule - no drift, no missing cell, no extra cell, no basis "
        "flip. One nuance worth keeping: membership tables are shared "
        "per (product, month) across slabs, so the 85 book's motor "
        "category list ('Sriram') silently extends the 70 slab's "
        "membership - harmless while motor is DRAFT/platform-held, "
        "but on activation day a TYPE_1 Sriram motor policy would "
        "resolve via a list its own book does not carry."),
    impact="confidence in the loaded rates is re-established first-hand",
    money_at_risk="none",
    production_path="yes - ACTIVE versions are the production rate source",
    repro=(".venv\\Scripts\\python docs/audit-2026-08/probes/"
           "phaseB_books.py"),
    owner="us",
    fix_sketch=("on motor activation, re-check the motor membership "
                "union against BOTH books' own lists"),
)

rec(
    id="AUD-B6-001", area="B6 the second rate chart",
    title=("the client's June payout vs our loaded grid, quantified: 50 "
           "of 66 in-scope rows match exactly; 5 rows disagree (4 "
           "portability + a NEW Manipal renewal 10.5-vs-10) worth Rs "
           "9,073.30 gross; 11 rows we hold they paid Rs 25,689.87 net"),
    severity="MONEY", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=(
        "2026-08-10-money-answers-RECEIVED.md Q2 consequence: 'her own "
        "chart PAYS portability on two combinations... The two charts "
        "disagree' + plan B6: 'assume there is more in it'"),
    method=(
        "Extracted BOTH chart sheets in full (bounded scan; "
        "probes/phaseB_second_chart.py, dump mode) and re-derived the "
        "seven portability keys first-hand; then compared the June "
        "Master Payout sheet's own PAID rows (the operative rates) "
        "against the loaded ACTIVE grid row-by-row on the DB copy "
        "(--compare mode): their Partner Type Regular->TYPE_1 / "
        "SAAS->TYPE_2, business_type via the production normaliser, SA "
        "band at the >=10L boundary, insurer joined by an AUDIT-ONLY "
        "normalized/prefix map built from the stored membership table "
        "(production matching is byte-exact and would HOLD; the join "
        "exists to separate rate-differs from name-unmapped). Rupee "
        "delta at the gross level: premium x (theirs - ours)/100/1.18 "
        "(their sheet uses the same divisor chain - proven on "
        "B4842729 in AUD-B3-001)."),
    evidence=(
        "Segment census: Health 63, Health-Travel 3, Motor 138, SME "
        "36, Life 1. counts: {match 50, rate_diff 5, "
        "we_hold_they_paid 11, oos_product 175}. RATE DIFFS: 3x Niva "
        "Bupa SAAS Portability theirs=5.00 ours=0 (gross deltas "
        "1013.18 + 1303.43 + 914.92), B4842729 Care SAAS Portability "
        "theirs=10.0 ours=0 (5757.88), LIFETM050060502 manipalcigna "
        "Regular Renewal theirs=10.500 ours=10.0000 (83.89; stored "
        "Manipal TYPE_1 RENEWAL cells are 10 at BOTH SA bands - "
        "checked). HOLD rows include: 3x HDFC ERGO renewals paid "
        "2.8%, National renewal paid 10.5% (NO grid row exists), "
        "Zurich Kotak fresh 14.5% (no row), 2x Universal Sompo fresh "
        "15% (blocked ONLY by the book's 'Universal Sampo' spelling; "
        "cluster-9 SAAS fresh <10L stores 15), 3x 'Top Up', 1x 'Fresh "
        "Multi Year'. Their net paid on the 11: 25,689.87. Chart "
        "archaeology (dump): five-plus partner classes (Regular/SAAS/"
        "Agent/Large/Aggregate/T); the sheet's TWO insurer->category "
        "maps disagree with each other (Care '_b2' vs '_a', ICICI "
        "'_b1' vs '_e'); the LIFE section is a FORMULA over incoming "
        "commission ('*=IF(incoming<=5%,S8-$R$3,...)'); the motor "
        "section carries a 'Flat Rates -July' column. The seven "
        "portability keys re-derived verbatim incl. "
        "SAAS_b2>10LPortability -> 'n'."),
    second_derivation=(
        "The four portability disagreements were independently "
        "established twice: once at CHART level (the seven keys, "
        "matching 2026-08-10-money-answers-RECEIVED.md:55-63 exactly) "
        "and once at PAID-ROW level (four actual June rows paid "
        "above-zero portability). The Manipal cell values were "
        "re-checked by direct SQL against the stored cells."),
    finding=(
        "For the mainline (fresh/renewal on mapped insurers) the "
        "client's June payments and our loaded grid agree exactly - "
        "50/50 rows incl. every raheja/niva-bupa fresh and renewal at "
        "cluster rates. The disagreements are concentrated and now "
        "fully enumerated for this book: (1) portability - they paid "
        "4 rows we price at 0 (the AUD-B4-001 class); (2) ONE genuine "
        "non-portability rate disagreement: Manipal Cigna Regular "
        "renewal paid at 10.5% where the July book displays 10% at "
        "both SA bands - a chart-vs-book conflict beyond portability; "
        "(3) three insurers they pay that the referral book has no "
        "row for (National, Zurich Kotak) or only a misspelled row "
        "for ('Universal Sampo'); (4) the transaction vocabulary "
        "gaps (Top Up / Fresh Multi Year) they pay and we hold. "
        "HONEST CAP: SME (36 rows), LIFE (1 row, formula-based model) "
        "and MOTOR (138 rows, D-2 held) were NOT compared - the SME "
        "join needs the sub-line mapping and their LIFE model derives "
        "from incoming commission, a different shape from our "
        "per-plan grid."),
    impact=(
        "Run-week: if the July book resembles June, ~9k gross sits in "
        "rate disagreements needing a finance answer (which chart "
        "governs), ~26k net in rows we will hold that they habitually "
        "pay; the Manipal renewal line means 'go by the grid' does "
        "not fully close even non-portability rates."),
    money_at_risk=(
        "Rs 9,073.30 gross (client-paid-above-our-grid direction) + "
        "Rs 25,689.87 their-net on we-hold rows, on THIS book; scales "
        "with the July book"),
    production_path=(
        "Comparison analysis, not a production run: production would "
        "HOLD all unmapped names byte-exactly; the audit join is "
        "declared and exists to classify the disagreement honestly."),
    repro=(".venv\\Scripts\\python docs/audit-2026-08/probes/"
           "phaseB_second_chart.py --compare"),
    owner="client",
    fix_sketch=("fold the Manipal-renewal 10.5-vs-10 line and the "
                "National/Zurich-Kotak missing-row list into the "
                "which-chart-governs ask already drafted in SEND-1"),
)

rec(
    id="AUD-B7-001", area="B7 config + TDS snapshot",
    title=("the ONLY edit-in-place route for Partner.tds_basis / "
           "gst_registered on an existing partner is the bare Django "
           "admin - ungated by app roles and writing NO audit row; the "
           "CommissionRecord admin likewise leaves every money "
           "snapshot hand-editable"),
    severity="CONTROL", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=(
        "Plan B7: 'Check the TDS basis snapshot on Partner: is there "
        "any edit route...'"),
    method=(
        "Enumerated every write surface for the two fields (agent "
        "sweep -> every cited line re-read first-hand): partners."
        "create_partner (create-only, gated, audited), vendor_sync "
        "commit (create-only; a changed gst/tds on a matched partner "
        "is a CONFLICT never applied), seed commands (get_or_create "
        "defaults), approvals EDIT (record snapshot fields only, "
        "reason + audit), engine.record_commission (the snapshot "
        "writer, calc-run gated) - and the admin registrations read "
        "directly."),
    evidence=(
        "admin.py:209 'admin.site.register(models.Partner)' (bare - "
        "every field editable/deletable, no AuditLog; Partner.save() "
        "only recomputes normalized_key). admin.py:182-186 "
        "'@admin.register(models.CommissionRecord) class "
        "CommissionRecordAdmin(admin.ModelAdmin)' with only "
        "list_display/list_filter - tds_pct, rate_used, net_payable, "
        "status, current_step all hand-editable, no audit, bypassing "
        "the approvals EDIT discipline (mandatory reason + before/"
        "after). Deliberate contrast in the SAME file: ApprovalAdmin "
        "189-206 read-only ('A hand-added row would forge a "
        "sign-off'), ReadOnlyGridAdmin 222-230 for all D2 tables. "
        "There is NO API update route for the two fields: urls.py "
        "partners routes are list/create/detail-GET/alias/slab only. "
        "Exploitability: requires is_staff; bootstrap_users.py:25 "
        "'Never touches is_staff/is_superuser' - so no real account "
        "gains admin via provisioning; /admin is mounted in "
        "concord/urls.py:27 (hosted state = phase F)."),
    second_derivation=(
        "grep for AuditLog writers around Partner saves finds none "
        "outside the gated services; the vendor_sync material-field "
        "CONFLICT rule (vendor_sync.py:146-147, 439-445, 570-574) "
        "re-read first-hand confirms commit can never flip gst/tds "
        "on an existing partner."),
    finding=(
        "The app-layer discipline (gated create, conflict-never-"
        "applied, audited money override) is complete - and the "
        "Django admin sits outside all of it for exactly the tables "
        "where in-place edits move money: Partner (tax-steering "
        "fields), CommissionRecord (blessed money snapshots), plus "
        "RateGrid/PayoutBatch/Invoice registered bare on the "
        "adjacent lines. Only DB CheckConstraints still apply there."),
    impact=(
        "A staff account can silently retype a partner's TDS basis "
        "or a record's money with no trace outside DB history; today "
        "that surface is local-dev-only unless a hosted superuser "
        "exists (phase F establishes)."),
    money_at_risk="none directly (a surface, not an occurrence)",
    production_path=(
        "Yes - /admin is mounted on the same URL conf production "
        "serves."),
    repro="grep -n \"admin.site.register(models.Partner)\" backend/core/admin.py",
    owner="us",
    fix_sketch=("register Partner/CommissionRecord/RateGrid/"
                "PayoutBatch/Invoice read-only (ApprovalAdmin "
                "pattern) or route admin writes through the audited "
                "services - post-audit fix"),
)

rec(
    id="AUD-B7-002", area="B7 config + TDS snapshot",
    title=("a Partner.tds_basis edit after calculation never re-reaches "
           "protected money and nothing re-validates the snapshot: the "
           "batch silently pays the OLD rate while the advice prints "
           "the NEW basis label; a gst_registered flip desyncs the "
           "advice GST note from the money with no refusal outside the "
           "50/50 belt"),
    severity="MONEY", verdict="CONFIRMED", confidence="DERIVED",
    claim_under_test=(
        "Plan B7: '...can a stale snapshot produce a wrong TDS?'"),
    method=(
        "Full code-path trace, every line re-read first-hand after an "
        "agent sweep. This finding cannot be observed because "
        "demonstrating it requires editing a real Partner row and "
        "generating a payout batch - database writes this read-only "
        "audit forbids; the E7 test suite exercises the belt but not "
        "the label/money desync."),
    evidence=(
        "engine.py:281 mints tds_pct from the LIVE basis at calc time; "
        "record_commission persists it (engine.py:381). No signal or "
        "hook watches Partner.save (models.py Partner.save recomputes "
        "normalized_key only). invoices totals sum payout_holds."
        "contribution which returns the STORED snapshot figures "
        "verbatim for non-held records (payout_holds.py:250-251). The "
        "advice prints 'basis_label': models.TdsBasis(partner."
        "tds_basis).label - LIVE - at invoices.py:899, beside 'pct' "
        "from the record snapshots (_tds_rate over r.tds_pct, "
        "invoices.py:833-839). GST: invoices.py:794 'applicable = "
        "bool(partner.gst_registered) and gst_total > ZERO' and the "
        "no-GST note at invoices.py:915-917 read the LIVE flag while "
        "net_payable sums snapshot GST. payout_holds reads "
        "gst_registered LIVE (159/167/175) and tds from the SNAPSHOT "
        "(124/176), so only 50/50-plan candidates can trip the "
        "one-paisa belt on a gst flip; a tds_basis flip leaves the "
        "stored chain self-consistent and can never trip it. "
        "calc_runs.classify (calc_runs.py:168-179) skips APPROVED/"
        "REJECTED/in-chain/batched/recon-verified records, so a "
        "recalc picks up a corrected basis only for unprotected "
        "records - by design. Nothing anywhere compares record."
        "tds_pct to the live partner.tds_basis."),
    second_derivation=(
        "Two independent code routes agree: the invoices/payout_holds "
        "read path (documents + totals) and the calc_runs write path "
        "(recompute guards) were traced separately and neither "
        "carries a snapshot-vs-live cross-check; grep for tds_pct "
        "consumers confirms the set is closed (engine, approvals "
        "EDIT whitelist, payout_holds, invoices, serializers "
        "read-only)."),
    finding=(
        "The snapshot is trusted absolutely once written. If the "
        "basis was WRONG at calc time and later corrected (the "
        "realistic direction - the partner sheet carries no TDS "
        "column and the API returns 2-or-1 per partner), every "
        "already-protected record keeps paying TDS at the wrong "
        "rate with no warning, and the outbound advice prints the "
        "corrected basis label beside the uncorrected figures. The "
        "only trigger surface for the edit is the unaudited admin "
        "(AUD-B7-001) today, but the same class fires the day a "
        "legitimate partner-edit route lands."),
    impact=(
        "Silent wrong-TDS class: 1 percentage point of gross per "
        "mis-based record (org 2 vs individual 1). On the June "
        "book's largest health row (premium 84,443 -> gross ~2,004) "
        "that is ~Rs 20 per row - small per row, invisible in "
        "aggregate, and a compliance mislabel on the advice."),
    money_at_risk=(
        "1pp of gross per affected record; unquantifiable until a "
        "real mis-basis occurs - the class, not an instance, is the "
        "finding"),
    production_path=(
        "Yes - these are the production read/write paths; only the "
        "triggering edit lacks a production route today."),
    repro=("grep -n \"basis_label\" backend/core/invoices.py"),
    owner="us",
    fix_sketch=("post-audit: generate-time belt comparing record."
                "tds_pct to the live basis rate (peer of the 50/50 "
                "chain belt), refusing LOUD on drift"),
)

rec(
    id="AUD-B7-003", area="B7 config + TDS snapshot",
    title=("config resolution has no silent default anywhere in the "
           "money layer: unset resolves to None and the engine HOLDs; "
           "GST 18 / TDS 2-1 effective 2026-01-01 are the only rows; "
           "RENEWAL_HOLD_PCT has NO row; local document config prints "
           "'not on record' for HSN/terms and carries the wrong home "
           "state"),
    severity="INFO", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=(
        "Plan B7: 'whether any config read can silently default "
        "rather than refuse'"),
    method=(
        "Ran resolve_config at 2025-12-31 / 2026-01-01 / 2026-07-15 "
        "on the DB copy; ran calculate_for_policy at as_of "
        "2025-12-31; ran payout_holds.resolve_hold_pct and the three "
        "document_config resolvers; dumped all CalcConfig/ReconConfig/"
        "DocumentConfig rows by raw SQL; read config_service.py "
        "validation (GAP-S1e/S1f at entry, WRITABLE_KEYS excludes the "
        "retired TIER_PCT)."),
    evidence=(
        "resolve_config(2025-12-31): gst=None tds={ORGANISATION: "
        "None, INDIVIDUAL: None} renewal_hold=None; engine at that "
        "date: HOLD 'No TDS % configured for tds_basis=INDIVIDUAL "
        "on-or-before 2025-12-31.' resolve_config(2026-01-01): "
        "gst=18.0000 tds={2.0000, 1.0000}. CalcConfig rows (all): "
        "GST_PCT 18 @2026-01-01, TDS_PCT INDIVIDUAL 1 / ORGANISATION "
        "2 @2026-01-01 - none archived, no other rows. "
        "resolve_hold_pct(2026-07-01): None. document_config: "
        "home_state_code '27', hsn_sac_code None, payment_terms None "
        "(documents print 'Not on record'; the '27'-vs-finance-'19' "
        "contradiction is already logged as AUD-G1-010). ReconConfig "
        "rows: none (code defaults tolerance 0 / SLA 7d - the recon "
        "layer, not the money path)."),
    second_derivation=(
        "Raw SQL dump of the three config tables (route 1) matches "
        "the resolver outputs (route 2)."),
    finding=(
        "The engine/config layer refuses rather than defaults, "
        "observed at every edge probed. The carry-forward semantics "
        "(latest non-archived effective_month <= as_of) mean the "
        "January values silently govern July - correct under the "
        "client's grid carry-forward answer (3.5), but note 3.5's own "
        "impact line requires carried-forward provenance to be "
        "SURFACED; config provenance is recorded in applied_rules "
        "(gst/tds under 'config') per calc, satisfying that for "
        "records."),
    impact="none - posture verified",
    money_at_risk="none",
    production_path="yes",
    repro=(".venv\\Scripts\\python docs/audit-2026-08/probes/"
           "phaseB_money_orm.py"),
    owner="us",
    fix_sketch="none",
)

rec(
    id="AUD-B8-001", area="B8 the 50/50 renewal hold",
    title=("the 50/50 hold refuses LOUD today: RENEWAL_HOLD_PCT has no "
           "row and the June book carries THREE renewal-only-health "
           "partners, so the first real generate for any of them 400s "
           "until finance sets the percent; RELEASE has no writer "
           "anywhere"),
    severity="CONTROL", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=(
        "CLAUDE.md E7 row: 'missing pct = LOUD refusal... RELEASE "
        "unbuilt pending Rashi's Q2 answers'"),
    method=(
        "Ran payout_holds.derive_holds itself on unsaved record "
        "shells against the DB copy (the config lookup is real): a "
        "renewal-only-health shape, then the same with a FRESH health "
        "in scope; derived the real book's per-partner health "
        "composition via the production normaliser (ORM) and raw SQL "
        "(both routes); grepped for HoldStatus.RELEASED writers; read "
        "payout_holds.py 1-330 first-hand."),
    evidence=(
        "derive_holds LOUD refusal (pct unset): 'The 50/50 renewal "
        "hold selects 1 health renewal policy of this renewal-only "
        "partner, but RENEWAL_HOLD_PCT has no configured value "
        "on-or-before 2026-07-01. Set it on the Calculation Config "
        "screen (finance rule, 2026-08-05) - the payout is never "
        "silently paid full while the rule is in force.' With a "
        "FRESH health in scope: plan={} (hold defeated, full pay). "
        "Real book composition: renewal-only-health partners = "
        "Greenback Financial Services LLP, Money Mantra, Param "
        "Investopedia Private Limited (1 health renewal each); "
        "XLNC and BeyondSure carry FRESH health. RENEWAL_HOLD_PCT "
        "rows: [] (raw SQL). renewal_hold_flag partners: 0 - the "
        "engine's GAP-S1b 100%-hold never fires on real data. "
        "RELEASED writers: grep finds only the vocabulary "
        "(models.py:1249), the constraint (models.py:1337) and the "
        "READ at payout_holds.py:272 whose purpose is to REFUSE "
        "re-generation over a released hold. CommissionHold rows: 0."),
    second_derivation=(
        "Composition derived twice: raw SQL partner x plan_type "
        "GROUP BY (route 1) and ORM with the production "
        "normalize_transaction_type (route 2) - identical."),
    finding=(
        "The refusal path is real and observed on the production "
        "function; it is also a BLOCKER-IN-WAITING for run week: the "
        "moment the three renewal-only partners' records price and a "
        "batch generate is attempted, generation 400s until "
        "RENEWAL_HOLD_PCT is set (a finance config act). RELEASE is "
        "confirmed unbuilt - held money has no exit path except the "
        "future release sprint. One composition nuance on record: "
        "the FRESH-defeat test scans the partner's whole cycle scope "
        "including calc-HELD records, so an unpriced (held) fresh "
        "health policy still defeats the hold and the renewals pay "
        "FULL - defensible under 'business is only renewals' "
        "(composition, not payment), but worth one line to finance "
        "with the Q2 trigger questions."),
    impact=(
        "Three named real partners hit the refusal on the first "
        "real generate; nothing can silently full-pay a "
        "renewal-only book."),
    money_at_risk="none directly (the failure mode is a loud 400)",
    production_path=(
        "derive_holds IS the production derivation (same function "
        "backs projection, documents and generate); the record "
        "shells were synthetic (declared) because no real "
        "CommissionRecord exists yet."),
    repro=(".venv\\Scripts\\python docs/audit-2026-08/probes/"
           "phaseB_money_orm.py"),
    owner="us",
    fix_sketch=("run-week checklist: finance sets RENEWAL_HOLD_PCT "
                "(50) on the Calc Config screen BEFORE the first "
                "generate; put the held-fresh-defeats nuance to "
                "Rashi with Q2"),
)

rec(
    id="AUD-B9-001", area="B9 motor basis matrix",
    title=("motor is double-held as designed (resolver STEP 0 + engine "
           "gate observed) - but the versioned MotorBasisRule config "
           "is loaded NOWHERE locally (0 rows), so activation day "
           "needs a matrix load on top of the grid answer and the "
           "frozen-region edit"),
    severity="CONTROL", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=(
        "CLAUDE.md motor_basis.py row: 'the finance-1.3 motor OD/TP "
        "basis matrix as versioned+audited MotorBasisRule config'"),
    method=(
        "Ran resolve_rate on a real motor policy (DB copy); dumped "
        "MotorBasisRule by raw SQL; ran motor_basis."
        "resolve_motor_basis(PVT_CAR, OD, 2026-07-15); compared the "
        "in-code MATRIX_1_3 against the finance 1.3 text "
        "(correspondence/2026-07-11-finance-reply-blockers-ANSWER-"
        "LOG.md item 1.3, re-read first-hand); counted DRAFT motor "
        "cells by basis."),
    evidence=(
        "Real motor policy: HOLD [PLATFORM] 'Motor is platform-held "
        "until the OD/TP basis conflict is reconciled...'. "
        "MotorBasisRule rows: none (query over all rows returned "
        "empty). resolve_motor_basis(PVT_CAR, OD, 2026-07-15) = "
        "(None, 'no active motor basis cell for (PVT_CAR, OD) "
        "on-or-before 2026-07-15 - the matrix is versioned config; "
        "load it before motor activates'). MATRIX_1_3: 16 entries; "
        "PVT_CAR row = OD/OD/OD/NET matching the 07-11 answer "
        "verbatim ('PVT CAR = OD Amount for Bundle/OD/Package-"
        "Comprehensive, Net for TP; Two Wheeler / Commercial Vehicle "
        "/ MISD-PCV = Net Premium Amount for ALL policy types'). "
        "DRAFT motor cells: v14 30 NET + 2 OD, v19 26 NET + 2 OD. "
        "77 of 96 real consolidated policies are MOTOR. The client's "
        "own June chart motor section carries a 'Flat Rates -July' "
        "column (their operational July motor rates exist while D-2 "
        "holds motor)."),
    second_derivation=(
        "Raw SQL (rows/cells) and ORM (resolver + matrix compare) "
        "routes agree; the engine's own motor gate at engine.py:"
        "241-244 fires before the resolver in production (code read)."),
    finding=(
        "Motor cannot mint a number today by construction (three "
        "independent refusals: engine gate, resolver STEP 0, and - "
        "even if both lifted - the empty basis-matrix config would "
        "HOLD every OD-basis lookup). The flip side: seed_motor_basis "
        "has never been run against this DB, so the activation-day "
        "package is FOUR acts, not three: finance's motor grid "
        "answer, the matrix config LOAD, motor version activation, "
        "and the frozen-region engine edit under a fresh seam-(a) "
        "sign-off - while 77 of 96 real policies (and 138 of the "
        "June payout's 312 rows) wait on it, and the client's own "
        "chart already carries July motor flat rates."),
    impact=(
        "No motor money risk today; the activation-day checklist is "
        "now on the record so the day it lifts is not a surprise "
        "(the plan's stated purpose for B9)."),
    money_at_risk="none",
    production_path="yes - both gates observed on the production objects",
    repro=(".venv\\Scripts\\python docs/audit-2026-08/probes/"
           "phaseB_money_orm.py"),
    owner="client",
    fix_sketch=("activation-day runbook line: seed_motor_basis + "
                "activate DRAFT versions + engine edit + fresh "
                "seam-(a), only after D-2 lifts in writing"),
)


def main():
    existing = set()
    if LOG.exists():
        for line in LOG.read_text(encoding="ascii").splitlines():
            line = line.strip()
            if line:
                existing.add(json.loads(line).get("id"))
    added = 0
    with open(LOG, "a", encoding="ascii", newline="\n") as f:
        for record in R:
            if record["id"] in existing:
                print("skip (already logged):", record["id"])
                continue
            f.write(json.dumps(record, ensure_ascii=True) + "\n")
            added += 1
            print("appended:", record["id"])
    print(f"appended {added} of {len(R)} phase-B records")


if __name__ == "__main__":
    main()
