# The config boundary - what becomes data, and what must stay code

> **STATUS: PARKED, NOT STARTED.** Tanish, 2026-08-15: "we log this and ask
> for approval from the team after we get our answers". Nothing here is built.
> This document exists so the decision is made once, deliberately, against a
> written test - rather than case by case under time pressure.
>
> **Trigger to revisit:** after the client answers from
> `correspondence/2026-08-15-concord-status-and-open-items-SENT.md` land.

## Why this exists

The project rule is CONFIG, NOT CODE: rates, GST %, TDS %, tier % and the
motor basis matrix are versioned, audit-logged DATA so finance and ops change
them without a release. Several things that are equally *decisions* are still
Python constants, so every time the client invents a word we ship a release.

Tanish, 2026-08-15: *"this config thing is our saviour... so that we dont need
to modify code every single time... we make it a standalone system"* - and,
on the risk: *"its very imp to draw the line"*.

**The honest sizing, measured the same day.** Of the six questions in the
status mail, exactly ONE would need a code change once answered ("Fresh
Multi-Year", because `normalize.TRANSACTION_TYPES` is a tuple). The other five
are already data. So config buys back the DEPLOY, not the DECISION - and today
the decision is the slow half by a wide margin. Worth knowing before anyone
budgets a sprint expecting the holds to drop.

---

## THE LINE

**It is CONFIG if a business person can state it as a FACT about their
business.**

> "Multi-Year is fresh business." "Asia is travel." "IndusInd is Category A."
> "GST is 18%." "Our SAC code is 9983."

Values. They change because the business changed. A wrong one is caught by a
HOLD, or is visibly wrong on a document.

**It is CODE if stating it needs an if/then, or if it defines the vocabulary
itself, or if it is arithmetic derived from a blessed rule.**

> "A record with a resolved rate of zero on a positive premium, that no rule
> explains, is a finding." That is a predicate, not a fact. Expressed as
> config it becomes a rules language - and a rules language has no tests.

**And the rule that overrides both: NEVER make a REFUSAL configurable.**

Every guard in this codebase exists to stop money moving when something is not
understood. A config row that relaxes one does it silently, to a database, with
no diff and no test going red. That is the precise failure this platform was
built to prevent. Concretely, these stay code no matter how tempting:

- the rounding-drift bound on payout documents (arithmetic derived from D-06,
  and the guard that caught a -40,968.41 override)
- the ledger's evidence requirements (a payment without its UTR/date/challan)
- the negative-amount refusal on an approval edit
- `PAYABLE_STATUSES` - the single source keeping dashboard, report and
  document totals equal
- the zero-payout finding predicate

A useful phrasing for review: *if the config row could be set to a value that
makes the platform pay something it would otherwise refuse to pay, it is not
config.*

---

## The inventory

**READ THIS FIRST.** A background sweep enumerated ~29 candidates across the
front door, the money path and the downstream surfaces. **Only the four marked
VERIFIED below were opened and confirmed first-hand.** Everything else is
sweep output and is a CLAIM until re-checked at its cited line. Do not act on
an unverified row - the sweep was accurate in substance but wrong in detail
more than once (line numbers off by a few, and one verdict overstated - see
`calc_basis_label`).

### Strong candidates - decisions that are facts, and bite often

| What | Where | Why it qualifies |
|---|---|---|
| Transaction/plan vocabulary | `normalize.TRANSACTION_TYPES` | The client invents plan names. "Fresh Multi-Year" is held today on exactly this. A new member is a fact, not logic. |
| Product classification overrides | `ingestion.SEGMENT_PRODUCT_OVERRIDES`, `ingestion.TYPE_OF_POLICY_PRODUCT_OVERRIDES` | Both are answers Pooja already gave. Adding "Europe" needs a release today. |
| In-house entity spellings | `inhouse_entities.IN_HOUSE_EXACT_SPELLINGS` | A list of the client's own company names. Hand-edited twice already. |
| Inbound column layout | `SourceTemplate.column_map` | **Already a DB row in shape** - but the sweep reports no write path outside code (read-only API, read-only admin, and the management command only writes maps from `source_templates.TRACKED`). If true, the fix is a write path, not a new model. VERIFY BEFORE BUILDING. |

### Stays code - and why, so nobody re-litigates it

The refusals listed under THE LINE, plus:

- **`engine.py`'s frozen compute region** - blessed and md5-pinned; changing
  it needs a fresh seam-(a) sign-off, never a row.
- **`CANONICAL_FIELDS`** - the field vocabulary a column map may address. Not
  a client decision.
- **The approval chain composition** - a control, not a preference.

### Defects found while sweeping (not config questions)

1. **VERIFIED - `approvals.py` comment contradicted its own guard.** It read
   "Sign is deliberately NOT bounded: a recovery/clawback correction can be
   legitimately negative", which PAY-10 made untrue in the same file - a
   negative edit is now refused outright. Anyone reading the comment could
   "restore" the arm that was deliberately closed. **FIXED s98** (comment
   only; no behaviour change).
2. **VERIFIED - `ingestion.REQUIRED_FIELDS` is dead at runtime.** Its only
   references anywhere in `backend/` are its own definition (`ingestion.py:83`)
   and two test files. The gate that actually runs is a hand-written if-chain
   from `ingestion.py:507`. The constant and the behaviour can drift with
   nothing catching it. Low risk today, wrong-looking forever. Fix: make the
   gate read the constant.
3. **VERIFIED - aging bucket labels are duplicated.** `dashboard._bucket`
   returns `'0-30'/'31-60'/'61-90'/'90+'`; `reports.py:404-405` rebuilds the
   same four as its own literal. The BOUNDARIES are single-sourced (reports
   calls `_bucket`), the LABELS are not - so changing a bucket in one place
   `KeyError`s the Pending Payout report on the first hold that lands in the
   new one.
4. **VERIFIED, with the sweep's verdict CORRECTED - `payouts.calc_basis_label`
   returns `'Unresolved (OD vs TP)'` for every motor record.** The sweep
   called this a surface "contradicting the data that produced the number".
   That overstates it **today**: `MotorBasisRule` has 0 rows, both motor grid
   versions are DRAFT, and all 95 motor records are HOLD - so the label is
   currently ACCURATE. It becomes a false statement the moment motor is
   activated, which is precisely when nobody will be looking at it. Treat it
   as a motor-activation checklist item, not a live defect.

---

## If it is approved, how it should land

1. **One small versioned table**, mirroring the shape the project already
   repeats (`CalcConfig` / `DocumentConfig` / `ReconConfig`): what to match on,
   the value, what it becomes, effective from, and a note recording who
   decided it.
2. **Not `MembershipTable`.** Those rows feed the rate resolver - they answer
   "which grid ROW prices this". Classification answers "which grid at all".
   One migration keeps the two questions apart; sharing the table saves a
   migration and confuses the money path later.
3. **Behaviour-neutral by proof, not by assertion.** Re-classify every existing
   policy through the new path and require each one to land on the same
   product line it has today. One movement means the change is wrong and does
   not ship.
4. **Seeded as an act** on both instances - dry-run default, proven backup,
   typed APPLY - the pattern `s98_travel_reclassify.py` and
   `s98_remark_map_apply.py` established.
5. **An ops screen is a separate, later decision.** It needs a signed-off
   mockup first, and it is only worth building once the rules have stopped
   moving.

One scope note worth flagging at approval time: `ingestion.map_product` is
also used when loading rate-grid books (`grids.py:140`), not only client
files. The overrides were written for the client's sheet but currently apply
to grid books too. Scoping the new table to the client file is a live
behaviour change, not a tidy-up.
