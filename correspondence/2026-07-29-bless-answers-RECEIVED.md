# Bless answers - RECEIVED (OQ-15(d) CLOSED, D-2 CLOSED, OQ-10 PARTIAL)

**Status: RECEIVED.** Two inbound mails - Pooja (2026-07-28, 20:29) and Deepak
(2026-07-29, 12:18), same thread (Kunal, Rashi, Srinivas copied). These answer
the `2026-07-24-bless-rate-and-grid-chase-up-DRAFT.md` chase-up. Logged as the
written finance authority for the bless sprint; logging is NOT itself a code
change and crosses no seam.

**Net effect: the engine + grid bless has ONE gate left - OQ-10, and only its
"which exact file" half.**

---

## Gate-by-gate resolution

| Gate | Was | Now |
|------|-----|-----|
| D-1 rounding | RESOLVED 2026-07-24, APPLIED s55 | unchanged - Deepak re-confirms ("the round-off option guided by Pooja") |
| **OQ-15(d)** rate representation | OPEN | **CLOSED -> DISPLAYED whole-number percent, used as-is** |
| **D-2** motor rates | OPEN | **CLOSED -> motor stays ON HOLD; all other products proceed** |
| **OQ-10** grid in force | OPEN | **PARTIAL - "latest June" given, but the exact FILE is not identified. Still blocks the ACTIVATE step.** |
| seam-c real partner data | OWED | unchanged |

---

## 1. OQ-15(d) RATE REPRESENTATION - CLOSED

**Decision: use the percent as it is DISPLAYED / printed (e.g. 29%), not the
full-precision workbook fraction (29.1429%).**

Pooja, verbatim:

> ans - % which appears. e.g 29% not 29.4%

Deepak, verbatim:

> 1. Please use the [round-off option guided by Pooja] for the referral rate.

**Corroboration - this is the THIRD consistent statement of the same rule.** The
2026-07-15 domain review already answered OQ-15(d): *"use the exact rate in the
approved grid; currently whole-number percents (e.g. 29%), used directly"*
(see WORKLOG OQ-15, the ANSWERED-2026-07-15 bracket). Pooja's 28 July prose and
Deepak's 29 July concurrence agree with it.

### Inconsistency observed, and why it is resolved anyway

Pooja's reply carries, immediately BELOW her written answer, one of the two
option-lines copied out of the outbound mail:

>  The exact workbook fraction (we keep full precision, e.g. 29.1429%)

That line is the OPPOSITE option and it is **unticked**. Read as a selection it
would contradict her own sentence directly above it. Resolution: treated as
quoted residue from the original mail, NOT a selection - because her prose is
explicit and carries a worked example, Deepak independently defers to "the
round-off option guided by Pooja", and the 15 July domain review already said
the same thing in writing. Three concordant statements against one unticked
pasted bullet.

**Action taken:** a one-line read-back confirmation is folded into the outbound
`2026-07-29-grid-version-confirm-DRAFT.md` so the record is unambiguous on their
side too. Not treated as blocking.

### What this pins for the load

- Load the DISPLAYED percent -> `RateGridCell.rate` needs **no widening past
  4dp**; the 233 `rate_exceeds_4dp` dry-run WARNs are the derived 85% fractions,
  not the blessed value.
- The 85% book's PA cells (14.571 / 12.143) load as their displayed **15 / 12**.
- The oracle + loader already switch on this (`RATE_REPR_*`) - it is a switch
  setting, not rework.

---

## 2. D-2 MOTOR - CLOSED (hold confirmed)

Deepak, verbatim:

> Let's keep Motor on hold for now until we discuss the final grid. Please
> proceed with the other products so we can stay on track for the 15th.

Pooja, verbatim:

> Grids differ as we have added the rates as we have discussed earlier grids
> change time to time.

**Reading:** motor is NOT settled and is explicitly deferred; the four diverging
Cat-A cells and the 85-only rows stay unresolved. Non-motor products proceed.

**No code change required** - motor is ALREADY platform-HOLD in the engine
(OQ-14 / GAP). This answer confirms the existing behaviour rather than changing
it. The bless sprint simply loads non-motor products and leaves motor
unactivated.

**NEW - a date appears for the first time:** *"stay on track for the 15th."*
Read as 15 August 2026. Not previously recorded anywhere. Needs confirming -
what exactly is due on the 15th (first real payout run? go-live? a
demo?) is not stated.

---

## 3. OQ-10 GRID IN FORCE - PARTIAL, still the blocker

Pooja, verbatim:

> 2. Which grid is the one currently in force?
> latest June.

Deepak, verbatim:

> 2.  For the grids, please use the versions with the [Version Update Date and
> Time].

**Why this does not yet close.** Deepak's instruction points at a version stamp
that **does not exist in the artifacts we hold** - verified first-hand:

- Repository-wide search for a "Version Update Date and Time" marker: **0
  matches**.
- WORKLOG OQ-15 fact (2), verified s23: **no cell in either workbook names the
  month it governs** - "May June" appears ONLY in the filename. File core
  properties: created 2025-07-05; last modified 2026-07-02 (70% book) /
  2026-07-03 (85% book), by pooja@insurance4life.in.

The two grid Excels on disk are exactly:

- `85%  Referral Grids May June for Health, Motor, Life, SME , Travel 2026_07 (1).xlsx`
- `Referral Grids May June for Health, Motor, Life, SME , Travel 2026_07 _ 70% (1).xlsx`

(plus two July **PDF** rate cards, which diverge from the Excels on four motor
Cat-A cells - the D-2 items.)

**So there are two live readings and they lead to different rates:**

1. Deepak means *"take the most recently saved version"* -> the two files above
   (saved 2/3 July), consistent with Pooja's "latest June".
2. Deepak means *"there is a version-stamped grid"* -> **we have never received
   it**, and loading the files we hold would load the wrong rates.

This is not ours to guess - it selects the rate every partner payout is computed
from. **NO SILENT WRONG PAYOUT.** One question goes back, asking them to name
the exact file(s) or re-attach.

**Outbound:** `2026-07-29-grid-version-confirm-DRAFT.md` - **SENT by Tanish
2026-07-29.** Awaiting the file name(s), plus confirmation of what falls due on
the 15th.

---

## Inbound mails (verbatim)

### Pooja Shedge - Tue, Jul 28, 8:29 PM - to Tanish, Kunal, Rashi, Srinivas, Deepak

```
Hi Tanish,
answers to your questions

1. How should we read the referral rate - the exact fraction or the shown percent?

ans - % which appears. e.g 29% not 29.4%

 The exact workbook fraction (we keep full precision, e.g. 29.1429%)


2. Which grid is the one currently in force?
latest June.

3. Motor - only if it's settled

Grids differ as we have added the rates as we have discussed earlier grids change time to time.

Thanks & Regards,
```

### Deepak Choudhary - Wed, Jul 29, 12:18 PM - to Pooja, Tanish, Kunal, Rashi, Srinivas

```
Hi Tanish,

Thanks for the follow-up.

Regarding the two points:

1. Please use the [round-off option guided by Pooja] for the referral rate.

2.  For the grids, please use the versions with the [Version Update Date and Time].

Let's keep Motor on hold for now until we discuss the final grid. Please proceed with the other products so we can stay on track for the 15th.

Best regards,

Deepak Choudhary
```

---

## Follow-on bookkeeping (not yet done - next session)

- [ ] WORKLOG: flip OQ-15(d) -> ANSWERED (28/29 July); D-2 -> CLOSED (motor
      held, non-motor proceeds); OQ-10 -> PARTIAL with the file question open.
- [ ] `SPRINT_BLESS_PLAN.md` section 2 preconditions table: same three flips;
      note the 15th as the working target.
- [ ] `2026-07-24-bless-rate-and-grid-chase-up-DRAFT.md` -> mark ANSWERED by
      this log (it was never sent as a second chase; these answers arrived
      against the original).
- [ ] Record "the 15th" once confirmed.
