# Sprint 1 plan - Commission Calculation Engine (M3)

> EXECUTOR BRIEF for the NEXT chat. Authored 2026-07-05 at HEAD
> `bc7fbb0` (drift-stamp per FM-9). FIRST STEP in the S1 chat:
> `git log --oneline -5` and `git diff --stat bc7fbb0..HEAD` - if anything
> under backend/ or docs/ moved, reconcile before trusting the line numbers
> and decisions below. This plan is a HYPOTHESIS until re-verified against
> the tree (Rule 5).

## 0. Gate before touching anything (seam (a))

The calc engine IS sign-off seam (a) - BLESSED CALCULATION LOGIC, moves real
money. The user gave the go-ahead on 2026-07-05, but the rule is explicit
approval EVERY session: **re-confirm the seam-(a) go-ahead with the user at
the start of the S1 chat before writing engine code.** Nothing computes a
payable figure until that is on the record for that session.

## 1. Scope (locked by user, 2026-07-05)

IN:
- Config-driven commission engine for **Health, Life, SME, Travel**.
- The per-policy chain from PROPOSAL section 5:
  `net premium -> x referral rate (from grid) -> x partner tier % -> gross
  referral -> + GST -> final referral -> - TDS -> net payable`.
- Config values as versioned DATA, never code constants: GST %, TDS %
  (org 2% / individual 1%), partner-tier % (Type 1 70% / Type 2 85%),
  renewal-only 50% release / 50% hold rule.
- HOLD routing: missing/ambiguous rate, no grid row, renewal-hold, or any
  unresolved input -> CommissionRecord.status=HOLD with hold_reason, money
  fields left NULL (never a fabricated number). This is the core value.
- Golden tests proving the engine against reality (see section 3).

OUT (deferred, by user decision):
- **MOTOR** (OD/TP basis matrix). Finance has not confirmed the matrix
  (OQ-8). Until then: motor policies route to HOLD with a clear reason;
  no motor payout figure is computed. Fold motor in only after finance
  signs off the matrix (its own sign-off + red/green).
- Ingestion/UI/reports (later sprints). S1 may seed data via fixtures or a
  small management command; it does NOT build M1 upload.

## 2. Config-not-code: where the numbers live

Rates/percentages are versioned, audit-logged DATA (CLAUDE.md rule). S1 adds
the engine config model(s) - e.g. a `CalcConfig` / rule table carrying GST %,
TDS % per basis, tier % per partner type, renewal-hold %, each with an
effective-month/version key and archive-on-supersede (mirror RateGrid's
partial-unique + archive pattern already in backend/core/models.py). The
engine READS the active config; it never hardcodes 18 / 70 / 85 / 2 / 1 / 50.
`RateGrid` already exists for referral rates - reuse it.

Design the engine as a pure function boundary: `(policy, resolved config)
-> CommissionRecord fields | HOLD(reason)`. Pure + deterministic = golden-
testable and explainable (rate_used, tier_pct_used, tds_pct snapshotted onto
the record, which already has those columns).

## 3. Golden testing (the proof it is correct)

Source (user decision): the REAL sheet
`Online data Workings/Master Payout Sheet Format.xlsx`.
HARD CONSTRAINTS:
- It is **24 MB - NEVER read it into context** (FM-8). Extract via a script
  (openpyxl - NOT yet installed; add to backend/requirements.txt or a
  dev-only requirement and pin it). The script reads specific rows/columns
  and prints only the numbers needed.
- It is **seam (c) real client data**: read-only. Commit ONLY sanitized,
  de-identified golden cases (strip partner/customer names, policy numbers ->
  synthetic IDs; keep the numeric logic: premium, rate, tier, gst, tds, net).
  Raw client data NEVER enters the repo (the folder stays gitignored).
- Build a handful of representative golden cases per product (Health/Life/
  SME/Travel) spanning: org vs individual TDS, Type 1 vs Type 2 tier, a
  renewal-hold case, and at least one that must route to HOLD. Each golden
  case = inputs + expected net payable (+ intermediate figures), committed as
  a fixture; the test recomputes and asserts equality to the paise.
- RED/GREEN discipline (LESSONS_FROM_SHIPS ladder): every golden case must
  fail on a deliberately-wrong engine first (prove red), then pass.
- Also validate against the sheet's own totals where feasible, but MIND
  GAP-S1d: SQLite sums Decimal via float - assert engine figures with Decimal
  arithmetic in Python, not via a SQLite Sum(), or assert within a paise
  tolerance and note it.

## 4. Backlog items this sprint must honor (from section 4)

- GAP-S1a: motor NULL ambiguity -> deferred (motor is out), but keep the
  HOLD-not-fallback principle for any missing basis.
- GAP-S1b: renewal 50/50 has no data home yet - S1 either adds a minimal
  partial-payout representation or routes renewal-hold to HOLD with the
  reason and defers the split (decide with the user at kickoff).
- GAP-S1c: once the engine fills money fields per status, add the conditional
  CheckConstraint (status in CALCULATED/APPROVED => money NOT NULL) in the
  SAME migration.
- GAP-S1d: Decimal vs float parity (above).

## 5. Bless + freeze (end of S1)

Once finance signs off the computed formulas/rates, PIN them:
`scripts/freeze_region.py` turns the blessed engine + config into a hard
correctness freeze (hash). A later change to a blessed number needs sign-off
and lands with red/green in the same commit. Wire the freeze into preship.

## 6. Definition of done (S1)

- Engine computes Health/Life/SME/Travel; motor -> HOLD; all config is data.
- Golden tests (sanitized, from the real sheet) pass to the paise; red proven.
- Behavior gate green (new tests run by scripts/behavior_gate.py); full
  preship 0-failed; migration in sync; conditional constraint (GAP-S1c) added.
- WORKLOG session entry + this plan's outcome recorded; blessed region frozen
  (or a note on what still awaits finance sign-off).
- No seam (b) send; no real data committed (only sanitized goldens).
