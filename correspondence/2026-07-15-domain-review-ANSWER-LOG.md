# Domain-review answers (received 2026-07-15) - ANSWER LOG

INBOUND analysis record. Logs what the reviewer answered on the domain-review
spec, what it SETTLES, and what it CHANGES vs the current build. NOT an outbound
draft; NOTHING was sent by the platform.

- Reply to / marked up on: `correspondence/Concord Logic and Validation Spec -
  Domain Review 2026-07-15.docx` (our own spec = `correspondence/
  2026-07-15-concord-logic-and-validation-spec-for-domain-review-DRAFT.md`).
- Answered file: `correspondence/Concord Logic and Validation Spec - Domain
  Review 2026-07-15 ANSWERED.docx` (moved from repo root s34; md5 unchanged
  `a0d8f0147e857fd30e9977738065cf1b`).
- HOW the answers arrived: typed INLINE as plain paragraphs appended after each
  question (markers `---`, `___`, `--`). NOT Word comments and NOT tracked
  changes (`<w:ins>=0, <w:del>=0, commentReferences=0`), so a normal review-
  markup scan shows nothing - the answers were recovered by diffing the answered
  docx body against our original. Verbatim answers preserved in the diff at
  scratchpad `compare_docx.py` output.
- Author: not stamped in the file (no comment metadata). Voice is a
  finance/domain reviewer ("as per new rule by management", "discuss this with
  me in the meeting"). Attribute cautiously until confirmed with Tanish.
- APPROVAL: NOT yet approved-to-proceed. These are review answers; several say
  "discuss in the meeting". Treat as actionable-DIRECTION, not sign-off. The
  calculation logic (seam a) is NOT blessed by this document.

Seams: (a) NOT touched - engine.py byte-identical, NO grid loaded, nothing
blessed/frozen. (b) NOTHING sent. (c) no real data written. This log only
records answers.

---

## 1. Headline

The formula core is CONFIRMED CORRECT (GST-inclusive /1.18, tier baked into the
per-type grid, TDS on ex-GST gross as a pure entity test). Most OQ-15 grid
blockers cleared (month = PDF-filename convention; hidden Large-Partner/Life-
Regular tiers NOT in use; use the grid's stated whole-number percent directly).
SAAS going forward = 85%. The 50/50 renewal hold releases on ANY fresh policy
and applies to the HEALTH segment ONLY. The min-business gate is ADVISORY.
Annuity + Life PLUS + terrorism cases are SCRAPPED for now. Partner Data sheet:
yes (coming).

BUT five answers CHANGE built behaviour, and one is a CONFLICT with an earlier
finance sign-off:

- ROUNDING CONFLICT: the reviewer recommends round-at-the-END (full-precision
  intermediates), which is the OPPOSITE of Pooja's 2026-07-13 approval
  (round-each-figure = option b, which we built; GAP-S1i). Must be reconciled
  before the engine is blessed. Seam (a).
- De-dup identity gains Customer Name (+ a policy-number "extra 0" variance to
  discuss with ops).
- Reconciliation premium match: use a rounding TOLERANCE, not exact equality.
- NOT_FOUND becomes a softer "pending / awaiting insurer" status distinct from a
  true mismatch, plus a 7-day SLA escalation on aged holds.
- Approvals need TRUE SEGREGATION (distinct approver per stage), and the audit
  trail must broaden to a named event list BEFORE go-live.

---

## 2. Answer log (question -> answer -> settles/changes -> id + tag)

Tags: LOCK = confirmed, matches build, lock the decision (no code change).
BUILD = additive, no seam, buildable now. MODEL = small model/logic change.
CONFLICT = disagrees with a prior decision, resolve first. DISCUSS = reviewer
deferred to a meeting. SEAM-A = business decision that moves money (needs a
formal bless even though the direction is given).

### 2a. The money formula (spec Section 4 / 15A)

- Grid rate GST-inclusive, divide by (1+GST%)?  -> "correct we divide by 1.18".
  Confirms engine G1 exactly. [G1] LOCK (+SEAM-A at bless).
- TDS on ex-GST gross, pure entity test (2% org / 1% individual)?  -> "Correct".
  Confirms the TDS base + TdsBasis entity test. [TDS] LOCK (+SEAM-A at bless).
- Non-registered partner nets ~GST% below headline?  -> "Correct". Confirms the
  divisor applies to all partners; GST re-added only if registered. [G1b] LOCK.
- Partner tier removed, baked into each grid?  -> "Yes. Each partner type has
  its own referral grid ... rates used directly ... No additional partner tier
  adjustment is required." Confirms engine G2 (tier dropped from the money
  path). [G2] LOCK (+SEAM-A at bless).
- Rounding: round-half-up to paise, gross rounded first?  -> "Discussed Earlier.
  But best practice would be: 1) full precision on intermediates, 2) round only
  when finalized/stored/displayed, 3) round-half-up to 2dp on FINAL values. We
  can discuss this further." = round-at-END. CONFLICTS with Pooja 2026-07-13
  (round-each-figure = option b, built; GAP-S1i resolved that way). [ROUNDING]
  CONFLICT + SEAM-A. DO NOT change the engine until reconciled.

### 2b. Data intake + identity (spec Section 5 / 15B)

- De-dup identity = insurer + policy number + issue date?  -> reviewer amended
  it to "+ Customer Name", and noted policy numbers can vary ("extra 0"),
  "discuss with the operations team." Today `policy_dedup_key(insurer,
  policy_no, issue_date)` (normalize.py:101) has NO customer name, and Policy
  carries no customer-name field. [DEDUP] MODEL (add a customer-name field on
  Policy + IngestionRow, fold into the key) + DISCUSS (the extra-0 normaliser).
- Hard-required fields per product?  -> left BLANK. [REQFIELDS] DISCUSS (open).
- Manual alias mapping, no auto-create/fuzzy - acceptable?  -> "yes alias used".
  Confirms the PartnerAlias approach. [ALIAS] LOCK.

### 2c. Rate selection + holds (spec Section 6 / 15C)

- Dash = route-to-human, explicit 0 = pay-zero?  -> "need to discuss".
  [DASH-VS-0] DISCUSS (open; the blank-vs-0 distinction is unconfirmed).
- Rates/rules tie -> HOLD?  -> "Hold. For manual review". Confirms the resolver
  tie -> HOLD. [TIE] LOCK.
- Insurer category varies by product + month?  -> "Not frequently, but it can
  change." Confirms per-product/per-month grid dimension (D2 already models it
  as data, not a fixed insurer property). [CATEGORY] LOCK.

### 2d. Motor (spec Section 7 / 15D)

- Basis matrix + two-value (OD or net) sufficient?  -> "Current State: Only OD
  Premium and Net Premium are used for referral calculation." Confirms the
  two-value model is enough TODAY. "Future Consideration: accommodate Vehicle
  Age, Vehicle Weight (CV), Pincode, Total Passenger/Seating Capacity" =
  future axes, not now. [MOTOR-BASIS] LOCK (two-value) + future note.
- The four diverging motor rates / 85-only rows (OQ-15b)?  -> "discuss this with
  me in the meeting ... Motor rates change frequently ... the latest approved
  version will be treated as the source of truth." Principle given, specific
  grid NOT confirmed. [OQ-15b] DISCUSS (blocks grid load/bless for motor).

### 2e. Reconciliation (spec Section 9 / 15E)

- Exact premium match or tolerance?  -> "rounding tolerance". Today Check 2 is
  `premium_matched = (premium_variance == ZERO)` (recon.py:317), exact. Change
  to a configurable tolerance. [RECON-TOL] MODEL (mechanism buildable;
  the tolerance VALUE is a finance input - still owed).
- Strictly-greater margin, or accept break-even?  -> "hold for review". Confirms
  zero-margin -> hold (current behaviour). [RECON-MARGIN] LOCK.
- Net payable the right "outgoing"?  -> "yes". Confirms out=net_payable.
  [RECON-OUT] LOCK.
- NOT_FOUND a softer state than a mismatch?  -> "Yes. NOT_FOUND ... separate,
  softer status ... policy data not yet received ... remain on hold until
  insurer data is available, whereas a mismatch indicates a genuine
  discrepancy." [RECON-PENDING] BUILD (add a pending/awaiting-insurer state
  distinct from mismatch; additive, no seam).
- Hold-aging escalation threshold?  -> "no predefined threshold today; best
  practice a 7-day SLA for first escalation, reminders after; finalize at
  implementation." [RECON-SLA] BUILD (config + notification; additive).

### 2f. Approvals + controls + audit (spec Section 10, 13 / 15F)

- Middle stages need distinct approvers (true segregation)? Admin-universal ok?
  -> "Yes, need segregation." Today the same role can sign two consecutive
  stages and Admin is universal (STEP_ROLE_POLICY). [SEGREGATION] MODEL (needs
  the staffing/role model confirmed: is it a distinct-role gate per stage, a
  distinct-PERSON guard, or both? Admin-universal disposition?).
- Per-record money override an accepted control?  -> "Yes ... restricted to
  authorized users, MANDATORY reason, full audit trail (original amount,
  overridden amount, user, timestamp, reason), applies only to that record,
  never modifies the grid or future calcs." We have the override + audit;
  enforce the mandatory-reason. [OVERRIDE] LOCK (control accepted) + BUILD
  (enforce mandatory reason if not already required).
- Which unaudited events must be on the compliance trail before go-live?  ->
  named list: Data Ingestion; Referral Grid Changes; Configuration Changes;
  Reconciliation Activities; Manual Overrides; Referral Calculation Execution;
  Approval & Release (each with before/after, user, timestamp). [AUDIT-BROADEN]
  BUILD (additive instrumentation; now a GO-LIVE REQUIREMENT, not optional).

### 2g. Open business decisions (spec Section 14)

- Grid governing month (OQ-15a)?  -> "identified from the PDF file name ... Excel
  has no explicit month identifier ... recommend an explicit Effective
  Month/Date in future." [OQ-15a] LOCK (key effective month off the PDF-filename
  convention) + future-enhancement note.
- Hidden Large-Partner tier / Life-Regular sheet in force (OQ-15c)?  -> "no not
  in use". [OQ-15c] LOCK (ignore the hidden sheets).
- Exact fractional rate vs displayed percent (OQ-15d)?  -> "use the exact rate in
  the approved grid; currently whole-number percentages (e.g. 29%), used
  directly." So use the grid's stated whole-number percent as-is; no 4dp
  widening needed. [OQ-15d] LOCK.
- SAAS-labelled-at-0% disposition (OQ-11)?  -> "As discussed ... it will be 85%".
  Going forward SAAS = 85% (Type 2). [OQ-11] SEAM-A (business decision given;
  still needs a formal bless as it moves money; existing 0% rows remain a
  data-migration question).
- 50/50 renewal-hold release trigger?  -> "Any fresh policy in that segment
  (applies to only the HEALTH segment per new management rule)." [GAP-S1j-trig]
  answered: any-fresh + HEALTH-only. SEAM-A (drives money release; needs the
  partner-period aggregate layer, E7).
- Min-business gate (30% yr / 7.5% qtr)?  -> "it's advisory." Not a hard gate;
  do not suppress payout. [GAP-S1j-gate] LOCK (advisory).
- Annuity rates + Life PLUS?  -> "Scrap till new rules in place." [ANNUITY/PLUS]
  LOCK (scrapped for now; the resolver simply HOLDs/omits until re-specified).
- Declined / terrorism NIL recognition?  -> "Scrap Terrorism Cases part."
  Terrorism scrapped; declined-case recognition still unspecified. [NIL]
  partial: terrorism LOCK-scrap; declined DISCUSS.
- Partner Data sheet (name -> type)?  -> "yes". [PARTNER-DATA] coming; feeds the
  vendor-sync sprint + real-partner load (seam c).
- Multi-member health age band?  -> "Insured person's age." [AGE-BAND] LOCK.
- SME 10-lakh review threshold basis?  -> "Measured on net premium." [SME-10L]
  LOCK (threshold on premium, not sum assured).

---

## 3. What is now LOCKABLE (rock solid; record the decision, no refactor)

Formula shape: G1 (GST-inclusive /1.18), G1b (non-registered nets below), G2
(tier baked in, no multiplier), TDS base + entity test. Resolver: tie -> HOLD;
insurer category is per-product/per-month data; two-value motor basis (OD or
net) is sufficient today. Recon: net_payable is the outgoing; zero-margin ->
hold. Controls: alias-only name resolution; per-record override accepted.
Business: grid month from PDF-filename; hidden tiers not in use; use the grid's
whole-number percent directly; min-business gate advisory; annuity/PLUS/terrorism
scrapped; age = insured person's age; SME threshold on net premium.

Caveat: "lockable as a business DECISION" is not the same as "freeze the engine
region". The full money-path freeze (freeze_region.py) still waits on the
ROUNDING conflict + the real grid load + OQ-15b. The decisions above can be
recorded/pinned now; the engine bless is a later, separate seam-(a) act.

## 4. Build punch-list from these answers (no engine bless required)

Clean / additive (no seam, buildable now):
- [RECON-PENDING] add an awaiting-insurer "pending" recon status, distinct from
  mismatch (NOT_FOUND -> pending, not the same hold class).
- [RECON-SLA] configurable hold-aging SLA (default 7 days) + escalation notify.
- [AUDIT-BROADEN] widen AuditLog coverage to the named go-live event list
  (ingestion / grid / config / recon / overrides / calc-exec / approval-release).
- [OVERRIDE] enforce a mandatory override reason (if not already required).

Small model/logic change (minor, acceptable in early dev):
- [DEDUP] add a customer-name field (Policy + IngestionRow) and fold it into
  policy_dedup_key; the "extra 0" policy-number normaliser is a separate
  ops-discussion.
- [RECON-TOL] make Check 2 use a configurable tolerance (mechanism now; the
  tolerance VALUE is still owed from finance - default 0 preserves today's
  behaviour until set).
- [SEGREGATION] enforce distinct-approver-per-stage (needs the staffing/role
  model confirmed first: distinct role, distinct person, or both; Admin-
  universal disposition).

## 5. Still OPEN (do not build/lock yet)

- [ROUNDING] CONFLICT (reviewer round-at-end vs Pooja round-each). Seam (a).
  Reconcile before any engine change.
- [OQ-15b] motor rate divergence - meeting pending (blocks motor grid bless).
- [DASH-VS-0] "need to discuss".
- [REQFIELDS] per-product hard-required fields - unanswered.
- [DEDUP] the "extra 0" policy-number variance - "discuss with operations".
- [NIL] declined-case recognition (terrorism scrapped; declined still open).
- [RECON-TOL] the tolerance VALUE (rupees/paise) still owed.
- The tolerance/tie/dash items and the rounding conflict are the natural agenda
  for the next finance/ops meeting.
