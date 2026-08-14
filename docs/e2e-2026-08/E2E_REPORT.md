# End-to-end run, 2026-08-14/15 - what ran, what it produced, what broke

> Phase 6 narrative of `docs/SPRINT_E2E_PLAN.md`. Session 98.
> Findings live in the ONE register: `python scripts/audit_log.py --report
> --phase E2E` (8 records, AUD-E2E-001..008). This file is the story; the
> register is the evidence.

## 1. What actually ran

The whole payout pipeline, once, on the REAL July book against the LIVE
database: ingest -> calculate -> approve -> generate -> stage -> documents ->
ledger, plus reconcile against a synthetic insurer statement (the client has
never sent a real one). Seam (b) was never touched: **nothing was sent to
anybody**, and there is no send code in the backend to touch.

Two prior blockers were cleared inside the run rather than deferred:

* the **SME sub-line mapping** (D-15/16/18/19) was applied, which unblocked
  Rs 7,06,400.94 of SME premium and made three more partners payable;
* the **rehearsal PAID claim** on the live ledger was reset to PENDING - no
  partner had been paid, and a rehearsal must never leave a payment claim
  behind (D-21).

## 2. What it produced

| | at the end |
|---|---:|
| July book | 142 policies, Rs 20,52,339.26 net premium |
| records with a computed figure | 39 (63.2% of the book BY PREMIUM) |
| payout batches | 14 - 13 STAGED, 1 GENERATED |
| documents frozen | 28 (a payout advice + a partner MIS each) |
| advisory total (batch-footed) | **Rs 1,29,713.77** across 14 partners |
| dashboard net payable (live) | **Rs 1,28,392.04** |
| ledger rows claiming PAID | **0** |

**The two totals differ by Rs 1,321.73 and both are right.** The dashboard
recomputes live; the invoice index reports what each batch was FOOTED on. The
whole gap is XLNC, whose batch says 62,436.51 against a live 61,114.78 - a
REDUCTION caused by the synthetic rehearsal statement, which PAY-1
deliberately refuses to apply to a real advice. Every other partner agrees to
the paise. That row is the one still marked STALE, on purpose, and it clears
the day a real insurer statement arrives.

**Every document foots on its face.** All 14 payout advices were opened and
checked: `taxable + GST - TDS + rounding = net`, 0 that do not foot. Four
carry an explicit `Rounding adjustment` line (XLNC -0.01, Jericho -0.02,
Plantrich -0.01, Prithvi -0.01) which matches that batch's paise gap exactly
and is absent where there is no gap - so it is computed, not decorative.

**Rs 4,248.28 was recovered** that I had already reported as unrecoverable.
See AUD-E2E-005: I quoted `regenerate_block`'s refusal as the end of the road
when `withdraw_batch` exists for exactly that dead end.

## 3. What broke, ranked by what reaches a partner first

| id | severity | what | state |
|---|---|---|---|
| AUD-E2E-005 | MONEY | Rs 4,248.28 reported unrecoverable; it was recoverable | FIXED, applied |
| AUD-E2E-001 | CORRECTNESS | the printed GST RATE was hardcoded at **eight** sites while the amount came from config | FIXED |
| AUD-E2E-004 | CORRECTNESS | `stage_blocked_reason` emitted by the server, rendered by nothing | FIXED |
| AUD-E2E-003 | CONTROL | a batch could be marked READY TO SEND with zero signatures (PAY-12) | FIXED |
| AUD-E2E-002 | CONTROL | the in-house guard caught 1 of the 5 spellings its own docstring names | FIXED |
| AUD-E2E-006 | CONTROL | "hosted" named two states, so a measured result was reported about the wrong one | FIXED (FM-10, machine-guarded) |
| AUD-E2E-007 | HYGIENE | policy numbers rendered on top of partner names on the dashboard | FIXED |
| AUD-E2E-008 | HYGIENE | the UI cycle selector is pinned to `2026-07` | **OPEN** |

Two of these are about the platform describing itself wrongly rather than
computing wrongly (005 and 006), and both were caught by Tanish, not by me.
That is the honest headline of this run.

## 4. Performance, as a human experiences it

The pipeline was NOT driven from the laptop for the heavy steps, and the
reason is measured: **420.1 ms per query round-trip** to the Oregon database
from here. A calculation run issuing thousands of queries dies of latency, not
of logic - so the calc was run from the in-datacenter UI button, where it
completes. Anything read-only (index builds, document payloads, fingerprints)
is comfortable over the wire; anything row-by-row is not. That is a deployment
fact worth keeping: **write paths belong on the host, read paths can run from
anywhere.**

## 5. Are the two instances still the same system?

`parity_check.py` re-run at close. They are **not identical, and should not
be** - the pipeline ran on hosted only, so hosted now carries 14 batches, 28
documents, 156 approvals, a recon run and a ledger row that the build box
never had. What matters is that the things which MUST agree, do:

| | local | hosted |
|---|---|---|
| migrations applied | `0030_pay11_paid_date_required` | same |
| ACTIVE grid cell hashes | HEALTH `a7e53f97`, LIFE `01f4149a`, MOTOR(DRAFT) `0d03c4a2` | same |
| net_payable total | 140869.52 | **140869.52** |

203 further differences are the declared G-4 exemption (hosted was loaded
JULY-ONLY on purpose; the June book exists only on the build box). The
remaining 84 are the run's own output plus the approvals, which exist on
hosted because that is where the run happened - `record_status A='CALCULATED'
B='APPROVED'` on 44 policies is the approval chain, not drift.

Closing backup taken and **restore-proven**: 44 models / 4008 rows dumped,
reloaded into a throwaway database, 41 models / 3733 rows compared row-count
for row-count with no difference (the 3 excluded models are re-created by
migrate).

## 6. What this run did NOT establish

Stated plainly, because a green pipeline invites the wrong conclusion:

* **Nothing has ever been sent.** Seam (b) holds by construction. The half of
  the product beyond STAGED is untested because it does not exist yet.
* **No payment has ever settled.** The one ledger row is PENDING.
* **Reconciliation has never seen a real insurer statement.** Every recon
  figure in this run traces to a file this project invented.
* **Motor is untouched** - 94 policies, Rs 4.78 L, 23% of the book, held by
  the client's own decision (D-03), with both motor grids still DRAFT and
  `MotorBasisRule` at 0 rows.
* **The monthly intake still needs a developer**: loading a new grid book, a
  changed closure column layout, and mapping a new insurer to a grid row are
  each a code edit. All three fail loudly rather than quietly - but finance
  and ops cannot do them alone.
