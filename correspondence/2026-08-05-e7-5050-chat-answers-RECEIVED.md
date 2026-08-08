# E7 50/50 renewal hold - chat answers RECEIVED (2026-08-05)

> Channel: WhatsApp group, morning of 2026-08-05 (screenshot supplied by
> Tanish in-session, session 65). Answers to the FOUR finance asks in
> `docs/SPRINT_E7_5050_PLAN.md` section 5, which Tanish sent chat-sized.
> Transcribed verbatim below (spellings as typed). GAP-S1j-trig is SEAM-A:
> these answers are rule PARAMETERS from finance; the first real
> application stays a gated act.

## Verbatim transcript

Tanish (11:04 am):

> Hi @all , quick questions on the 50% renewal hold for health, so we
> build it exactly your way:
>
> Does the 50% hold apply to every health renewal policy, or only to
> partners whose health business is all renewals?
>
> To release the held 50% - does the fresh policy have to be a health
> policy? And does portability count as fresh?
>
> When we hold 50%, we hold half of the net payout only - TDS and GST
> stay calculated on the full amount. Is that right?
>
> Should this apply from the July payout itself, or start from August?
>
> Till you confirm, I won't guess - affected payouts will simply show as
> held.

Pooja Shedge (11:12 am):

> Q1. ans --partner whose business is only renewals. Q2. ans-- Policy has
> to be fresh to be considered for the release of hold payout. @Rashhi
> Choudhary Insurance4life let me know your input on this point.

Pooja Shedge (11:16 am):

> Q3. -- We hold half of the Gross Referral fee amt before TDS and GST .
> Then GST, TDS will be applicable on half the amount. otherwise it will
> create a mismatch during filing.

Pooja Shedge (11:17 am):

> Q4. From July will be fine

## What this SETTLES

- Q1 SCOPE - SETTLED: the hold applies to a PARTNER whose business is
  only renewals (the original grid note 9 composition test), NOT
  per-policy across every health renewal. The brief's derivation
  predicate is the partner-composition test.
- Q3 STATUTORY - SETTLED, and it CORRECTS the brief's working
  assumption: the hold is HALF OF THE GROSS REFERRAL FEE, taken BEFORE
  TDS and GST; GST and TDS are then computed ON THE HALF actually paid
  (Pooja's reason: anything else creates a mismatch during filing). The
  brief line "the hold is on the NET only pending section-5 Q3" is
  hereby superseded - the E7 build derives the hold on GROSS and the
  paid half carries its own GST/TDS. (Engine records still store the
  full engine figures - the split is a PAYOUT-LAYER computation; exact
  mechanics are the E7 build sprint's job, seam posture unchanged.)
- Q4 START - SETTLED: from the July payout itself.

## What stays OPEN (with Rashi)

> UPDATE 2026-08-08: Rashi DID reply on the same thread at 11:59 am /
> 12:00 pm the same day - it was missed at the time and is now recorded in
> `2026-08-05-e7-release-rashi-input-RECEIVED.md`. He re-confirmed the
> fresh-policy trigger and ADDED a new condition (minimum sum insured of 5
> lakhs), but his bare "Yes" cannot resolve the two-part (a)/(b) question
> below, so the release trigger is STILL not parameterized. The section
> below stands, with the threshold added to what must be pinned.

- Q2 RELEASE - PARTIAL: "policy has to be fresh" is confirmed, but Pooja
  explicitly tagged Rashi for input on this point, and neither chat
  sub-question is answered yet:
  (a) must the fresh policy be a HEALTH policy?
  (b) does a PORTABILITY case count as fresh?
  Additionally the brief's third release sub-question - is the release
  QUARTER-BOUND or does a later fresh policy release an old hold - was
  not asked on chat at all and remains open.
- Until (a)/(b)/(c) land in writing, the release trigger is NOT
  parameterized: a release act cannot be built to a guess (NO SILENT
  WRONG PAYOUT). The hold side (Q1/Q3/Q4) is now fully specified.
