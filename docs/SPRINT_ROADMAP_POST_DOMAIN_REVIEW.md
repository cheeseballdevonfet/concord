# Sprint roadmap - post domain-review (planned 2026-07-15)

PLANNING doc. Sequences the next sprints off the answers logged in
`correspondence/2026-07-15-domain-review-ANSWER-LOG.md`. One sprint per chat;
each block below is scoped to become its own executor brief when picked up.
Statuses here are PLAN, not done - the ledger (`docs/WORKLOG.md`) remains the
live truth. Nothing in this doc crosses a seam; the seam-gated work is called
out and deferred.

Context: the omnibus (U-1..U-10) is COMPLETE - every spec'd screen is built on
synthetic data. The 2026-07-15 domain-review answers CONFIRMED the formula core
and unlocked a cluster of no-seam, no-refactor, go-live-required work. This
roadmap turns that into an ordered queue.

---

## THE READY QUEUE (re-planned 2026-08-03, session 61 - Pooja's answer mail
## closed every finance gate; each item below has a CURRENT executor brief)

| # | Sprint | Brief | Gates at its session start |
|---|--------|-------|----------------------------|
| 1 | BLESS - July grids load + engine wire + prove + freeze (non-motor) | **DONE session 62 (2026-08-03)** under the seam-(a)+(c) session sign-off: July books loaded (md5-pinned, DISPLAYED = per-CELL-format rendering - the s61 "integer percent" gloss was corrected against the books+PDF cards), 8 non-motor versions ACTIVE on the LOCAL DB (motor DRAFT, D-2), D2 resolver + GAP-S1h gate wired into the engine, 686 cells x 2744 paise comparisons 0 failures, engine region FROZEN (freeze_region GREEN), sign-off package FILLED (untracked) for Tanish to send. See WORKLOG s62. | (was: seam sign-off) - CLOSED |
| 2 | PARTNER LOAD - the real 72 + segment mapping + demo unblock | `docs/SPRINT_PARTNER_LOAD_PLAN.md` (new s61) | DONE s63 (2026-08-03, Tanish's session green-flag): S-0..S-3 executed - segments->TRAVEL, gstin full-chain carry + GSTIN-prefix state decode, the 72 COMMITTED to the LOCAL master via the finance-gated review surface + slabs 56xTYPE_1/16xTYPE_2 assigned (audited, effective 2026-07-01). REMAINING op items: S-4 upload-spelling aliases (human per-name via the Closure resolve UI) + S-5 hosted-demo acts (separate seam-(c) call - hosted instance untouched) |
| 3 | ADVICE FOOT - outbound documents add up (presentation only) - DONE s65 | `docs/SPRINT_ADVICE_FOOT_PLAN.md` (HISTORICAL) | none - landed; engine byte-identical |
| 4 | RUN-SITE - the production calc-run (record_commission over consolidated policies + the DR-2 calc-run audit + a surface to trigger it) | `docs/SPRINT_RUN_SITE_PLAN.md` (authored + adversarially verified s64) | BUILT s64 (2026-08-04), NO seam crossed: the calc-run site EXISTS (calc_runs.run_cycle + POST /api/payouts/run/ + the Master Payout Run-calculation action + the run_calc_cycle command), the DR-2 calc-run audit is MET (calc_run_executed), and the canonical-name -> grid-token MAPPING MECHANISM is built (grid_membership.add_alias + map_grid_names + the SME sub_line MEMBERSHIP re-declaration). REMAINING - all three GATED acts, none taken: (i) the July RE-LOAD that applies the SME dimension flip to the real DB, (ii) map_grid_names --list/--apply of the real pairs, (iii) the first real run (also waits on a real consolidated closure book - none exists yet). Tracked pair DATA is partial by design: HDFC health rows + travel/SME-category/Life spellings await the section-5 finance answers |

Recommended order: 1 then 2 (either order is safe - but BOTH plus 4 must land
before Pooja's July-cycle test produces real figures); 3 slots anywhere (small,
independent, best before any real advice is generated). THREE EXPECTATION
NOTES for that test (verify-pass, s61): (i) WHERE - the briefs load real
rates/partners into the LOCAL DB; showing real figures on the HOSTED demo
requires the explicit per-instance seam-(c) acts both briefs name (and the
BLESS plan's KEY-COLLISION HAZARD: the hosted synthetic July grid versions
must be archived before any real run there); (ii) the SAAS slab line - 16
partners rate at 85% only once finance signs the SAAS = Type 2 line in the
sign-off package (else they HOLD, correctly); (iii) CLOSED s66: E7's hold
side is BUILT - a renewal-only-health partner's batch withholds at generate
(and REFUSES if RENEWAL_HOLD_PCT is unset on that DB - the real-DB config
append is one of E7's gated acts, never a silent 100%). The fresh API
sample LANDED 2026-08-07 (the three money keys are LIVE on the wire, s68
re-firm - see A-1 below; open remainders = the rate-0 meaning + the 6+6
sheet-vs-API discrepancies + the no-auth flag, all asked back). Still owed
BY THEM: the master-ledger note, ask-4 rows - none of it gates sprints
1-3. Queued for the next outbound mail: the 75%-vs-70% and
plain-"Health" read-backs.

GRID-HOLD ANSWERS RECEIVED (2026-08-05 mail, Pooja - see
correspondence/2026-08-05-grid-holds-answers-RECEIVED.md): Super Top-up =
Fresh Policy rates (recognition + renewal interaction open for the call);
Travel allowlist = the grid's Column C (source confirmed, authoring stays
the gated --list act); Life PPT 1-4 = the PPT 5 slab IN WRITING (July
applicability to confirm; applying to the real July table = a seam-(a)
gated grid-data act); SME segment->row settled on a CALL she requested
(holds stand until then). HDFC five-row discriminator / Life plan
spellings / Jewellers Block remain open.

NUMBERED ANSWERS RECEIVED (2026-08-07 mail, Pooja, on her "clarify a few
points" thread - see
correspondence/2026-08-07-grid-numbered-answers-RECEIVED.md, code-verified
item by item): (1) Top-up recognition = the Plan Type column, "Top-up" ->
Fresh, BUT Super Top-up arrives as a RENEWAL and pays RENEWAL rates
(supersedes the 2026-08-05 blanket fresh-rates line for renewals; the
written pin normalize.py:73-77 reserved - applying = _TRANSACTION_MAP
entries from real file spellings, a seam-(a) money-behavior act with the
E7 defeater/candidate flags stated in the record); (2) Life PPT 1-4 =
PPT 5 CONFIRMED FOR JULY (the caveat above is CLOSED; applying = widen
the PPT_5 band via spec edit + archive + re-load, seam (a)+(c), re-proof
owed); (3) Fire (Decline) verbatim in Plan Type, all other Fire = "Fire
Insurance" -> Preferred/Referred (encoding choice open: table
source_field vs attr; note the product-independent GAP-S1h gate holds
SME rows whose plan_type is a product descriptor); (4) CAR/EAR 500Cr +
CPM 10Cr = the captured sum_insured (NO consuming mechanism yet - needs
a spec BAND dim + re-load; exactly-500Cr / upto-inclusive boundaries to
pin); (5) HDFC: Plan Name decides Optima-Secure-or-not - ONE of three
row axes; preferred-vs-non-preferred + deductible STILL OPEN, no
complete pair set authorable; (6) Life plan names ON the sheet,
spellings will differ -> life_plan_alias pairs off the real file; (7)
Jewellers Block verbatim in Type of Policy -> a match_attrs entry, but
the row still cannot PAY (EXACT insurer dim over book tokens,
unbridgeable by alias - a separate act). Remaining asks travel WITH the
real held-cases list after the closure file lands (Mon/Tue
2026-08-10/11), not as a fresh mail.

E7 HOLD SIDE DONE (session 66, 2026-08-05 - built to the chat answers;
see the brief's section 8 execution design + WORKLOG s66): the 50/50
HEALTH renewal hold derives at batch generation (CommissionHold ledger +
payout_holds.py; half of GROSS before TDS/GST, GST+TDS on the paid half;
renewal-only composition, FRESH-health-only defeat; missing pct = LOUD
refusal; every surface + both frozen documents show it; engine
byte-identical). RENEWAL_HOLD_PCT is WRITABLE (read_payout) + dev-seeded
50 effective July. The RELEASE act stays unparameterized until Rashi's
answers land in writing (Q2 a/b/c - health-of-fresh / portability /
quarter-bound); no release surface exists, and a RELEASED hold refuses
re-generation (double-pay guard). E7's own gated acts: the REAL-DB
RENEWAL_HOLD_PCT append + the first real July generate (seam (a)+(c)).

PRE-15TH BRIEFS AUTHORED (2026-08-04 follow-on, recon-grounded +
first-hand-verified): docs/SPRINT_E7_5050_PLAN.md (the 50/50 HEALTH
renewal hold - payout-layer design, engine untouched, four finance asks
queued in its section 5) and docs/SPRINT_HOSTED_REAL_PLAN.md (real July
data on the hosted instance - seed retirement, user bootstrap, synthetic
retirement incl. the July-cycle mixing hazard, the grid-archive act, the
external-DATABASE_URL vector, DB durability act 0). Execution order:
ADVICE FOOT -> E7 -> HOSTED-REAL, one chat each. CORRECTED FACT recorded
while grounding: the hosted DB already holds the REAL 72-partner master
(s63 top-up 2) - "hosted is synthetic-only" is no longer true; grids +
figures there remain synthetic.

HOSTED-REAL BUILD DONE (session 67, 2026-08-05 - docs/SPRINT_HOSTED_REAL_PLAN.md
S-0..S-4; WORKLOG s67): the seed is OFF the hosted boot path (render.yaml =
migrate + bootstrap_users + gunicorn; test-pinned) + refuses a real DB;
bootstrap_users provisions real accounts from an env var (audited, no
credential ever logged - the Login-page demo-credential display was caught by
the sprint's adversarial review and removed); retire_dev_fixtures is the
explicit archive/cleanup act (dry-run default, abort-whole belts, the BLESS
key-collision table); hardening landed (10h sessions, SSL redirect, login
throttle w/ XFF-bypass shut). docs/HOSTED_REAL_RUNBOOK.md orders the SIX
GATED ACTS (the git push itself is act 1): DB durability -> deploy ->
bootstrap -> retire -> grid load -> home state -> the real July cycle.

RUNBOOK ACTS 1-4 EXECUTED (session 68, 2026-08-05/06 - WORKLOG s68 + the
runbook's EXECUTION STATUS block are the record): the s64-s67 code is
deployed and verified on the hosted instance, the five REAL accounts are
live (demo users deactivated, demo login refused), the demo fixtures are
retired (Pooja's seven failed 2026-07-30 test batches explicitly deleted
first on Tanish's go; her batch 6 KEPT as the act-6 on-ramp), the REAL
July grids are ACTIVE (686 cells, full-dump parity vs the local blessed
DB; motor held DRAFT; the six s64 health aliases mirrored) and
RENEWAL_HOLD_PCT=50 is appended (Pooja 2026-08-05 basis). ACT 5 TAKEN
same session (s68 follow-on): HOME_STATE_CODE='19' West Bengal, set on
Pooja's WhatsApp answer + the GST certificate (GSTIN 19ABHCS7367M1ZF,
SHRIGODA INSURANCE BROKERS LIMITED, Kolkata - verified first-hand;
correspondence/2026-08-06-gst-state-answer-RECEIVED.md). STILL OPEN:
act 6 (the real July closure book) and the DB cost call - the free DB
EXPIRES 2026-08-19, four days after the 15th, so the client's paid-DB
answer or a tested pg_dump must land before real figures. ACT 6 IS THE
NAMED NEXT SPRINT: docs/SPRINT_JULY_CYCLE_PLAN.md (authored s68) is the
executor brief - fresh chat, "run the July cycle", on the closure
book's arrival + the section-1 durability gate.

"THE 15TH" ANSWERED (2026-08-04, Deepak on chat: "First payout / Then
restwork" - see correspondence/2026-08-04-the-15th-answer-RECEIVED.md):
15 August = the FIRST REAL PARTNER PAYOUT for the July cycle. That upgrades
expectation note (iii): E7's 50/50 health renewal hold is no longer a
pre-explain item but a MUST-before-payout (or finance's explicit written
word that July renewals pay full), and forces the WHERE decision in note
(i) - finance clicking Approve needs real data reachable by THEM (hosted
seam-(c) acts re-planned, or a supervised local run). "First payout" still
does NOT mean the platform sends anything - no dispatch path exists (seam
(b)); the platform computes/approves/generates, finance executes the bank
payment as today.

---

## 0. Gating decisions (NOT sprints - inputs owed before certain sprints/bless)

These are chased in parallel; they gate the sprints that name them.

- D-1 ROUNDING CONFLICT (seam a). RESOLVED 2026-07-24: Pooja's mail (Deepak
  concurring), citing Domain Review Section 15(B), confirms round-at-END,
  ROUND_HALF_UP to paise on the final/stored/displayed figure only, intermediates
  full-precision. This SUPERSEDES Pooja's 2026-07-13 round-each-figure approval.
  Logged correspondence/2026-07-24-rounding-decision-RECEIVED.md. APPLIED
  session 55 (2026-07-24, commit 1a0fa3b) under the seam-(a) go-ahead: engine +
  oracle + goldens moved to round-at-END RED->GREEN in one commit. Nothing left
  to gate; SPRINT_BLESS_PLAN step 2 is the historical record.
- D-2 OQ-15b MOTOR RATES. The four diverging Cat-A rates / 85-only rows -
  "discuss in the meeting"; latest approved grid = source of truth.
  CLOSED 2026-07-29 as a DEFERRAL (Deepak): "keep Motor on hold for now until
  we discuss the final grid. Please proceed with the other products so we can
  stay on track for the 15th." NO code change follows - motor is already
  platform-HOLD (OQ-14); the diverging cells stay unresolved and motor is simply
  not activated. The BLESS sprint proceeds NON-MOTOR; motor activation waits for
  finance to settle the motor book.
  Logged correspondence/2026-07-29-bless-answers-RECEIVED.md.
- D-3 APPROVAL-SEGREGATION MODEL. CLOSED 2026-07-20 (s41): Tanish delegated
  the shape to the recommended approach - a SAME-ACTOR guard (the human who
  signed stage N cannot sign stage N+1; distinct PERSON, the STEP_ROLE_POLICY
  role map unchanged, so no distinct-role requirement that could deadlock a
  small team) and Admin is NOT exempt (a DIFFERENT Admin may sign;
  Admin-universality stays a ROLE property, never an identity bypass).
  DR-5 is UNBLOCKED.
- D-4 RECON TOLERANCE VALUE. CLOSED 2026-07-22: finance answered EXACT, which
  is already the shipped default (tolerance 0). No code change; the mechanism
  stays configurable if they revise it.
- A-1 VENDOR API SAMPLE. PARTLY LANDED, PARTLY SUPERSEDED: a real sample
  arrived 2026-07-23 (client_data/partner_details_api_sample_2026-07-23.json)
  and vendor_sync was RE-FIRMED to it s49 (envelope + identity keys FIRM).
  What is STILL OWED is a FRESH sample proving the three NEW money keys
  (GST Registered / Partner Type / Status for TDS - promised "through API
  only", Pooja 2026-08-03); until it lands the commercial keys stay
  PROVISIONAL and a NEW partner from the API stays commit-BLOCKED. Does NOT
  gate the PARTNER LOAD sprint (the Excel is the load source).
  2026-08-05 CHECKED ON THE WIRE: Pooja said the update "was supposed to
  be active by now" - a fresh one-page pull the same morning (Tanish-run)
  shows the SAME 18-key schema as 2026-07-23, the three fields STILL
  ABSENT (docs/PARTNER_DETAILS_API.md 2026-08-05 update). Asked back:
  live yet, or which endpoint carries them.
  LANDED 2026-08-07 (A-1 CLOSED): a full 5-page pull on Pooja's "check
  API once" shows the three fields LIVE on all 73 records (keys
  partner_type / GST_registered / tds_percentage_rate - the TDS field is
  a RATE, not the promised org/individual label; finance 2.10 makes 2/1
  an exact basis reconstruction, 0 reconstructs nothing). Code re-firmed
  s68 (RealApiCommercialKeyTests, RED->GREEN). Residual opens: the
  rate-0 meaning, the 6+6 sheet-vs-API discrepancies, the endpoint's
  vanished authentication - all in
  correspondence/2026-08-07-api-check-reply-DRAFT.md; details
  docs/PARTNER_DETAILS_API.md UPDATE 2026-08-07.
- D-5 BMS PAY COMMITMENT GRIDS (new, 2026-07-22). A commitment/volume-based
  grid family for BMS Pay - updated Health + Motor rates from Kunal, Life on
  the originals. The term appears NOWHERE in the repo or prior correspondence.
  Structurally it maps to a D2 slab + effective-dated grid version (no model
  change implied), but we hold NO such rates, and "updated based on fresh
  business volume" leaves the re-versioning cadence + who authorises it
  unanswered. Gates any BMS Pay rating.

---

## 1. The buildable queue (recommended order - all no-seam)

### DR-1  Reconciliation hardening + real insurer-MIS mappings  [DONE: DR-1a s35 + DR-1b editor s36 + DR-1c formats s40]

STATUS (2026-07-20, session 40): DR-1c BUILT - the on-disk format importer.
recon.parse_mis_workbook now byte-SNIFFS the container (core/misfile.py, a
pure module): real XLSX via openpyxl, HDFC-style TAB-SEPARATED-TEXT-named-
.xls and ICICI-style CSV via one shared header/row pipeline; OLE2 legacy
binaries / UTF-16 / undelimited content are LOUD ValueErrors through the
unchanged FAILED-run/400 plumbing. INSURER_SPECS exercises every schema in
its TRUE container; all six REAL statements dry-parsed read-only with
footings matching an independent oracle (zero DB writes - WORKLOG s40).
ImportPanel accepts .xlsx/.xls/.csv (server stays extension-blind). The
remaining follow-ups (incoming reward-vs-base semantics, D-4 tolerance
value) are finance-gated and unchanged.

STATUS (2026-07-19, session 36): DR-1b BUILT - the standalone /mis-mappings
editor screen (the FIRST Mockup-Spec-Protocol screen: spec -> Claude Design
mockup -> sign-off -> rebuilt from production components) + the read-only
GET /api/insurers/ picker endpoint. Preship 0, every spec state
browser-verified both themes, NO seam crossed (WORKLOG s36).

STATUS (2026-07-19, session 35): DR-1a BUILT - RECON-PENDING + RECON-SLA +
RECON-TOL + RECON-MIS-MAP seeds/fixtures/tests + the small in-place UI (pending
chip, SLA aged badge, import layout picker), preship 0, browser-verified both
themes, NO seam crossed (WORKLOG s35). DEFERRED to DR-1b (Tanish's call s35, the
UX mockup-gate): the standalone MIS mapping EDITOR screen. Real on-disk format
quirks (HDFC TSV-as-.xls, ICICI CSV, Go-Digit broker-code sheet) + the
reward-vs-base "incoming" semantics + the tolerance VALUE remain follow-ups
(the last is D-4, finance).

Goal: apply the three confirmed recon answers AND seed the per-insurer MIS
column mappings from the 2026-07-15 reference pack (docs/INSURER_MIS_FORMATS.md).
No seam - recon computes no money, notifications stay STAGED (seam b uncrossed),
all data synthetic (the real MIS pack informs the MAPPING only; NO row loaded).

Scope (ANSWER-LOG ids):
- [RECON-PENDING] Treat NOT_FOUND as a softer "pending / awaiting-insurer"
  status distinct from a real mismatch. MatchResult.NOT_FOUND already exists
  (models.py:149); the work is downstream: split it out in the composite
  display-status (payouts.display_status - currently folds NOT_FOUND into
  "hold") into a distinct "pending" state, give the Dashboard its own pending
  bucket/count, and label it in the Reconciliation + Master Payout UIs. A
  pending item stays held (awaiting insurer data), it is simply not classed or
  aged as a discrepancy.
- [RECON-SLA] Configurable hold-aging SLA (default 7 days) + an escalation
  notification. Reuse the existing first-held date + cycles-carried counter;
  add a NotificationKind (e.g. RECON_HOLD_AGED) emitted (STAGED) when a hold
  crosses the SLA. Threshold is CONFIG, not code.
- [RECON-TOL] Make Check 2 use a configurable premium-match tolerance. Today
  `premium_matched = (premium_variance == ZERO)` (recon.py:317). Add a config
  key (default 0 -> exact -> today's behaviour byte-identical); wire the real
  value when D-4 lands. Variance is still recorded and shown.
- [RECON-MIS-MAP] Seed the per-insurer MIS column mappings + the U-4 mapping
  editor from the real reference pack (docs/INSURER_MIS_FORMATS.md section 2):
  Care / HDFC (TSV-as-.xls) / ICICI Lombard / Go Digit each name policy-no,
  premium and incoming-commission columns DIFFERENTLY - MisColumnMapping per
  insurer is the only safe reader (closes spec 9c "MIS format not locked").
  Build SYNTHETIC fixtures mirroring each schema (fake values, real headers);
  NO real row loaded (seam c). NOTE the reward-split question (INSURER_MIS_
  FORMATS 3.1): "incoming" = base commission vs base+reward is a finance
  confirm (D-4-adjacent) - hold, do not guess, until answered.

Files: models.py (a pending display value + tolerance/SLA config key +
possibly migration), recon.py (Check 2 tolerance; NOT_FOUND handling; per-
insurer mapping resolution), payouts.py (composite status +pending),
dashboard.py (bucket), notifications.py (+kind, emit at aging), the
MisColumnMapping seeds + a mapping-editor surface (U-4), serializers + frontend
Reconciliation/Dashboard + types.ts, tests_recon + tests_api_dashboard/payouts
+ synthetic per-insurer MIS fixtures.
Seam: none (the real pack informs the mapping CONFIG only; no row loaded). DoD:
new tests RED->GREEN incl. a parse+match test per insurer schema; preship exit
0; browser-verify the pending chip + the SLA/aged badge + the mapping editor in
both themes.
Size: ~1-1.5 sprints (bigger now it absorbs the MIS mappings). Depends on:
nothing to start (D-4 refines RECON-TOL + the reward semantics later).

### DR-2  Audit coverage broadening + mandatory override reason

STATUS: DONE session 37 (WORKLOG s37). The survey found U-2 had ALREADY
broadened the write layer (6 of the 7 events; tests_audit_coverage proves each
writer), so the landed work was: EDIT override reason MANDATORY server-side +
recorded on the audit row; the read surface labels all 32 production actions;
the calc-execution audit write recorded as a bless-sprint REQUIREMENT (no run
site exists); a segment-strip overflow fix the broadening exposed.

Goal: make the compliance trail cover the reviewer's named go-live event list,
and enforce a reason on money overrides. No seam - additive instrumentation.

Scope:
- [AUDIT-BROADEN] The reviewer's before-go-live list: Data Ingestion, Referral
  Grid Changes, Configuration Changes, Reconciliation Activities, Manual
  Overrides, Referral Calculation Execution, Approval & Release. Two parts:
  (1) ensure an AuditLog WRITE exists at each site (some already do - config
  edits via calc_config_created, recon release, approvals; ingestion
  consolidate / grid load-activate / recon import+reconcile likely do not);
  (2) broaden the unified Audit read service (audit.py) + the /audit screen
  filters/facets to SURFACE them - this closes the Section-13 scope-honesty gap
  (today the screen shows approvals + user-admin only).
- [OVERRIDE] Enforce a mandatory, non-empty reason on an EDIT money override.
  `decide(record, actor, decision, comment='', ...)` (approvals.py:200)
  currently allows an empty comment; require it for EDIT and record it in the
  Approval + AuditLog (original amount, new amount, user, timestamp, reason -
  the reviewer's exact ask).

Files: ingestion.py, grid_loader.py/grids.py, recon.py, config_service.py
(audit writes where missing), approvals.py (mandatory reason), audit.py
(read + facets + new action types), frontend Audit Log screen, tests_api_audit
+ tests_approvals + per-service tests.
Seam: none. DoD: the Audit screen shows the broadened event set; override
without a reason is rejected (test); preship 0.
Size: ~1 sprint. Depends on: nothing.

### DR-3  Vendor / Partner sync  (the real-data on-ramp)

STATUS: DR-3a BACKEND DONE session 39 (WORKLOG s39): VendorSyncBatch/
VendorRow staging + vendor_sync.py (stage/classify NEW-MATCHED-CONFLICT-
ERROR; partner_code match FIRST then the imported name/alias resolution;
commit_batch Finance/Admin-gated, audited, ADDITIVE-only - create /
NULL-code-fill / alias-add; a changed code/gst/type/tds is NEVER applied) +
the four /api/vendors/sync/ endpoints + the sync_vendors command + 37 tests
RED->GREEN. The s49 RE-FIRM landed the real envelope + identity keys
(vendor_sync.ENVELOPE_KEYS); the three COMMERCIAL keys re-firmed s68 once
the fields went live on the wire (see A-1); NO live fetch built. DR-3b REVIEW SCREEN DONE session 41 (WORKLOG s41):
the signed-off mockup (docs/mockup-specs/DR-3b-vendor-sync-review.mockup.html,
verified against the spec first) rebuilt from production components at
/vendor-sync - import panel / batch strip / count chips / segmented filter /
rows table / row drawer (current-vs-vendor diff + raw payload) / apply+skip
commit confirm; commit bar mirrors the server-sent can_commit. No real
payload committed - seam (c) untouched (dev/synthetic fixtures only).

Goal: a READ-ONLY vendor importer -> Partner master, mirroring the
ingestion / grid_loader dry-run discipline. Turns `/api/vendors/list` into real
Partner rows + codes. "Partner Data sheet = yes" (ANSWER-LOG PARTNER-DATA) makes
this the sanctioned partner source.

Scope: fetch (or a synthetic fixture payload until A-1) -> parse -> STAGE into a
VendorRow table (mirrors IngestionRow) -> classify each NEW / MATCHES / CONFLICT
(match on partner_code first, normalized_key fallback; a changed code/gst/type
is a CONFLICT, never a silent update) -> a human REVIEW -> COMMIT to canonical
Partner + PartnerAlias. Every write audited; commit Finance/Admin-gated.

Seam discipline: fetch + stage is safe/reviewable; the COMMIT to canonical
Partner rows is the seam-(c) act and needs sign-off. UPDATE 2026-08-03: the
partner type/GST/TDS fields were DELIVERED in the Sub-Brokers Excel (72/72
populated) - slab/type assignment now lives in the PARTNER LOAD sprint
(SPRINT_PARTNER_LOAD_PLAN.md) under the finance-pinned mapping; the OQ-11
SAAS-at-0% note survives as history only.
Engine stays byte-identical (partner_code/name/gst/tds are not read pre-bless).

Files: new vendor_sync.py + VendorRow model + migration + management command +
serializers/views + a review UI (reuse the Business Closure staging pattern) +
tests. Partner.partner_code (models.py:237) already exists for this.
Seam: (c) at COMMIT only - sign-off. DoD: full flow on a synthetic payload;
CONFLICT-not-overwrite proven; audited; role-gated; preship 0.
Size: ~1-1.5 sprints. Depended on: A-1 (identity schema FIRMED s49; the
commercial keys await the fresh sample - see A-1 above).

### DR-4  De-dup identity + customer name

STATUS: DONE session 38 (WORKLOG s38). The "add a customer-name field" half
was STALE - U-1 had already built capture (Policy.customer_name +
IngestionRow + content sig); the landed work was the KEY (policy_dedup_key
4th REQUIRED arg), the column growth (400->600 x2, migration 0017) and the
stored-key recompute (0018, the repo's first data migration). Same
number/date under a different customer = DISTINCT policy now; same identity
incl. customer with different values = still a HELD conflict. The "extra 0"
normaliser remains DEFERRED (ops discussion, below).

Goal: add customer name to the de-dup identity per the reviewer's amendment.

Scope: [DEDUP] add a customer-name field (Policy + IngestionRow + migration),
capture it at ingestion, and fold it into `policy_dedup_key(insurer, policy_no,
issue_date)` (normalize.py:101 -> +customer). The "extra 0" policy-number
variance is a SEPARATE ops discussion (defer that normaliser). Note this
changes de-dup behaviour, so refresh any synthetic fixtures that rely on the
old key.
Files: models.py (+field, migration), normalize.py (key signature),
ingestion.py (capture + key + the duplicate-vs-conflict content sig),
tests_ingestion + tests_normalize.
Seam: none (ingestion/test data). DoD: dedup-with-customer-name tests
RED->GREEN; preship 0. Size: ~0.5-1 sprint. Depends on: nothing (the extra-0
part waits on ops).

### DR-5  Approval segregation  [DONE s43 2026-07-20]

STATUS: DONE 2026-07-20 (s43). Built exactly to D-3: approvals.decide now
refuses an APPROVE by the human whose LATEST prior-step APPROVE moved the
record here (NotAuthorized -> 403; send-back loops supersede older
signatures; no recorded prior signature = no guard). STEP_ROLE_POLICY
unchanged; Admin NOT exempt (a different Admin may sign). Guard scope is
APPROVE only - REJECT/SEND_BACK/EDIT by the prior signer stay allowed (they
stop/return/correct, never advance money). prior_step_approval() is the
single source; the queue/decide serializer mirrors it (prior_signer /
same_actor_blocked, request-context-aware; queue prefetched) and the
Approvals screen renders the server-sent verdict (amber pane note + disabled
Approve + queue dot - the client never rederives the rule).
seed_dev_data gained the 2nd approvers (rashi/deepak, BRD chain names) so
the seeded walk satisfies the guard on every Render boot. Evidence: new
SegregationTests + 3 API tests RED->GREEN; suite 797 OK; fresh-DB
migrate+seed + idempotent re-run proven; browser-verified (ops blocked at
Review with the note, rashi clean). D-3 closed s41; scope below is the
original brief, kept for the record.

Goal: enforce distinct-approver-per-stage ("Yes, need segregation").

Scope: [SEGREGATION] per D-3's decision - a distinct-role gate per stage and/or
a same-actor guard (a human who signed stage N cannot sign stage N+1) in
approvals.decide + STEP_ROLE_POLICY; decide the Admin-universal disposition.
Full-chain: STEP_ROLE_POLICY is a single source (CLAUDE.md) - the UI gate + the
permissions matrix update with it.
Files: approvals.py (policy + guard), users.permission_matrix (if the gate
shape changes), frontend Approvals messaging, tests_approvals +
tests_api_approvals_overview.
Seam: none (RBAC/workflow, no money). DoD: a same-actor / wrong-role second
sign-off is rejected (test); preship 0. Size: ~0.5-1 sprint. Depends on: D-3
(the staffing-model decision).

---

## 2. Later phase - the first-real-rupee critical path (seam-gated)

### BLESS  Grid load + bless + freeze  (seam a + c)

The whole reason no real rupee moves. **EVERY FINANCE GATE CLOSED as of
2026-08-03 (s61)** - D-1 applied (s55), OQ-15(d) closed (displayed percent),
D-2 closed as a motor deferral, and OQ-10 closed by Pooja RE-ATTACHING the
in-force JULY books (value-verified against the on-disk May-June books:
non-motor scope identical). The sprint is SCHEDULABLE NOW; what it needs is
the seam-(a)+(c) session sign-off. The brief was REWORKED s61
(`docs/SPRINT_BLESS_PLAN.md`): July-book re-point + md5 pins, the
DISPLAYED-representation build, activate_version, the NEW D2-resolver->
engine wiring step (without which loaded grids are never read by production
compute), the proof incl. wired-path spot-proofs, freeze, package. Motor
stays HELD (D-2); the production calc-RUN site is the NEXT sprint
(RUN-SITE, ready queue #4). Working target: "the 15th" (still unconfirmed
what falls due).

---

## 3. Later phase - the new product layer (demo 2026-07-14; mockup-gated)

Sprint-sized epics from the earlier survey; each needs a scoping brief +
high-fidelity mockup sign-off (UX-first rule) before screens are built. The
domain answers refined two of them (noted).

- E1 Partner-code as backend key - field exists (migration 0013); downstream
  join/export adoption is buildable now, overlaps DR-3. Real-code backfill waits
  on the Excels.
- E2 Document / object-storage layer - shared substrate for E3 + E4. DONE s54
  (docs/SPRINT_E2_PLAN.md): models.Document (the first durable byte store) + a
  pluggable storage seam (core/documents.py; DB-bytea default for Render-free
  durability, FILESYSTEM/S3 by env) + generate_batch now freezes the payout
  advice + partner MIS as real stored bytes (the dead mis_file_ref/doc_ref refs
  made real; the export serves the frozen copy). Backend-only (no screen; the
  Mockup-Spec-Protocol gates E3/E4 screens, not this substrate); NO seam crossed.
  DEFERRED to E3: freezing the JSON preview payload (the download is frozen; the
  preview re-derives live - display-only, tracked, extends the U-10 snapshot-vs-
  live follow-up). Inbound-upload retention + encryption-at-rest + retention
  policy also fold into E3/E4 + the Open-Q9 answer.
- E3 Partner->company billing (partner-raised invoice upload + reconcile vs the
  computed figure) - needs E2; final bill FORMAT blocked; seam (b).
- E5 Accounting ledger (payment / TDS / GST-deposited) - buildable now on
  synthetic data.
- E4 Partner portal + KYC (second external login) - biggest security surface;
  deferred as a separate future epic; needs E2 + E1.
- E7 Partner-period aggregate (50/50 hold + min-business gate) - HOLD SIDE
  DONE s66 (see THE READY QUEUE note + WORKLOG s66): the hold derives at
  batch generation per Pooja's 2026-08-05 parameters. STILL OPEN under this
  epic: the RELEASE act (unparameterized with Rashi, Q2 a/b/c - the run-2
  supplementary batch + HOLD_RELEASE_ROLES + payout_hold_released land with
  it), the partner-quarter aggregate primitive, and the ADVISORY
  min-business gate (GAP-S1j-gate). Release remains seam-a (moves money).
- E8 Upload format contract (opened 2026-08-02 by Tanish, DEFERRED on purpose)
  - a declared format per upload kind across ALL six upload surfaces, WITH a
  tolerance layer for slightly messy data. Not a new mechanism: unifies the two
  per-source column maps (SourceTemplate / MisColumnMapping) + the alias tables
  already proven in production. The grid half must target the D2 dimensional
  model, per product shape - the existing flat GRID_COLUMNS template cannot hold
  bands/matrices and the resolver ignores sum_insured_band (GAP-S2c), so a strict
  template on the flat model would silently resolve a wrong rate. Highest-value
  piece is a header block (effective month / version / partner type / product),
  which permanently kills the OQ-10 class of question. STRICTLY AFTER the bless -
  never a prerequisite. Full entry: WORKLOG section 5.
- E6 Cancellation clawback / recovery (GAP-S5a) - no written rule, no data
  model; seam (a); needs E7's cross-period primitive. Blocked.

---

## 4. Sequencing rationale

[HISTORICAL as of 2026-08-03 - the DR queue is DONE (DR-1/2/3/4/5 all landed)
and every named gate has since closed; the LIVE queue is THE READY QUEUE at
the top of this doc.] Original rationale, kept for the record: DR-1 then DR-2
first: both 100% confirmed by the domain answers, cross no seam, need no
external input, carry no refactor risk, and clear go-live requirements. They
keep momentum while D-1 (rounding), A-1 (vendor sample) and the meeting items
come back. DR-3 (vendor sync) is the strategic on-ramp to real data and slots
in the moment the API sample lands (A-1). DR-4 (small) and DR-5 (needs D-3)
follow. The BLESS sprint - the first real rupee - waits on D-1 + D-2 and is
the priority the instant those close. The product-layer epics (E1-E7) are a
later, mockup-gated phase. Nothing here touches engine.py or dispatches
anything without the corresponding sign-off.
