# "The 15th" ANSWERED: first payout, then rest of work - 2026-08-04

**Status: RECEIVED + LOGGED 2026-08-04.** A CHAT answer (not a mail):
Tanish asked Deepak on chat tonight - *"for the 15th, what should be ready
from our side? The July numbers for your review, or the first payout run?"*
- and Deepak replied at 10:06 pm, verbatim:

> First payout
> Then restwork

Read as: **15 August 2026 = the FIRST REAL PARTNER PAYOUT for the July
cycle; the rest of the work follows after.** This closes the question first
raised by Deepak's own 2026-07-29 mail ("stay on track for the 15th") and
asked by us on 2026-07-29 and 2026-08-03 without an answer.

## What this changes

The target is no longer "show finance the July numbers" - it is finance
PAYING partners off those numbers, dated. Consequences, in priority order:

1. **The 50/50 health renewal hold (E7) is now a MUST before the 15th.**
   Without it every health renewal computes at the full displayed rate;
   in a review that is a discrepancy to explain, in a PAYOUT it is real
   money overpaid. Either E7 lands first (seam (a) - needs its own brief +
   session sign-off; the rule itself is already answered in writing:
   HEALTH-only, 50% held, released on ANY fresh policy, GAP-S1j-trig), or
   finance explicitly instructs that July renewals pay full - their call,
   in writing, not a silent default.
2. **"First payout" does NOT mean the platform sends anything.** No
   dispatch path exists (seam (b), by construction). The workable shape:
   the platform computes, routes approvals, and generates the payout
   advice + partner MIS; finance executes the actual bank payment exactly
   as they do today. That expectation should be confirmed with finance in
   the next outbound so nobody expects files/NEFT out of the platform on
   the 15th.
3. **A WHERE decision is now needed: where does finance click Approve?**
   The approval chain (Pooja -> Rashi -> Deepak -> Finance, with the
   same-actor guard requiring distinct people) means THEY log in and sign.
   Real data currently lives ONLY in the local dev DB; the hosted Render
   instance is synthetic-only by design (its start command re-seeds
   synthetic data - the render.yaml pin), so "finance uses the platform"
   requires either (a) the deferred hosted seam-(c) acts re-planned for
   real data (incl. archiving the hosted synthetic grids first - the
   KEY-COLLISION HAZARD - and the free-tier Postgres caveats), or (b) a
   first cycle run supervised on the local instance. Tanish's call,
   flagged same night.
4. **The inbound critical path is unchanged but now dated:** the July
   closure book + Pooja's four mapping answers + her countersign all have
   to land in time to ingest -> map -> re-load (gated act 1) -> calculate
   -> approve -> generate before the 15th.

## Critical path to the 15th (11 days), as of tonight

- THEIRS: closure book (asked on chat tonight), four mapping answers +
  countersign (mail out tomorrow morning), and - new - written word on
  point 1 if E7 cannot land in time.
- OURS: ADVICE FOOT (small, unblocked, documents must foot before anyone
  pays off them), then the E7 brief + build under seam-(a) sign-off, then
  the gated acts as the inputs arrive, then the WHERE decision's acts.

Logged alongside: the engine-lock sign-offs received earlier today
(`2026-08-04-engine-lock-signoffs-RECEIVED.md`); Pooja's countersign still
open.
