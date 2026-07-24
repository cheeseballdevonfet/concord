# Rounding rule - RECEIVED + RESOLVED (D-1 closed, seam (a) input)

**Status: RECEIVED 2026-07-24. This CLOSES decision D-1.** Inbound mail from
Pooja, confirming Deepak's concurrence. This is a written finance instruction
logged as the seam-(a) authority for the rounding basis; it is NOT itself a
code change (the engine edit lands in the finance-gated BLESS sprint,
red-green, per `docs/SPRINT_BLESS_PLAN.md` step 2). No seam crossed by logging.

## The decision

**Round only at the END of the calculation. Round Half Up to 2 decimal places
(paise) on the finalized / stored / displayed value only. Intermediate values
carry full precision (are never rounded).**

This is option (a) round-at-END. It agrees with Deepak's 22 July note and the
domain reviewer, and it SUPERSEDES Pooja's 13 July approval of round-each-figure
(option (b)). Pooja + Deepak are now in agreement; this is the authority.

Two things this pins that were previously loose:
1. WHERE we round: only at the final/stored/displayed figure (not per step).
2. HOW we round: Round Half Up, to 2 dp (paise).

## Source (as cited in the mail)

- Document: "Concord Logic Validation and Spec - Domain Review" (Pooja's
  doc, shared 2026-07-17 for query resolution).
- Location: **Section 15, Point B** ("rounding.png" screenshot in the mail),
  best-practice statement, verbatim:
  1. Perform all calculations with full precision (don't round intermediate
     values).
  2. Round only when a monetary amount is finalized or stored/displayed.
  3. Use Round Half Up to 2 decimal places (paise) for all final monetary
     values.
- Explicit conclusion in the mail: "Deepak Sir and I are in agreement that
  rounding should be performed only at the end of the calculation. You can
  proceed with this approach."
- Offer: Pooja is available on call for implementation-alongside-doc queries.

## Inbound mail (verbatim)

> Hi Tanish,
>
> The rounding point has already been updated in the document you shared,
> titled "Concord Logic Validation and Spec - Domain Review", which I had
> reviewed and shared with you on 17th July for query resolution.
>
> For best practices, please refer to Section 15, Point B, where I have
> mentioned that best practise will be rounding to be applied only at the end
> of the calculation. This approach is aligned with Deepak Sir's instructions.
>
> Reference: Section 15(B) - Screenshot. rounding.png
>
> Final Conclusion:
> Deepak Sir and I are in agreement that rounding should be performed only at
> the end of the calculation. You can proceed with this approach.
>
> Also, if you have any further queries, I'm happy to help. I'm available over
> calls as well, so if you need quick clarification on any document or file,
> feel free to call me. For any implementation-related queries, it's always
> better to discuss them alongside the documentation so that any issues can be
> resolved promptly and you don't face challenges during development.
>
> Thanks & Regards,

## Consequence for the build (recorded, not yet applied)

- The engine (`engine.py` `compute_amounts` / `compute_from_gross`) and the
  independent oracle (`grid_proof.py`) currently implement option (b)
  round-each-figure (they `_q` the gross to paise first). Under this decision
  they MUST be moved to option (a): carry full precision through
  gross -> GST/TDS -> net, and quantize (ROUND_HALF_UP, 2dp) only the
  stored/displayed figures. This IS a real code change, so it is gated to the
  BLESS sprint and lands red-green against re-derived golden fixtures in ONE
  commit (SPRINT_BLESS_PLAN step 2, path (a)).
- The engine is byte-identical today; nothing was edited on receipt of this
  mail. The change waits for the seam-(a) go-ahead alongside the remaining
  BLESS gates.

## What this UN-blocks vs what still blocks BLESS

- CLOSED by this mail: **D-1 rounding** (basis + mode).
- STILL OPEN before the engine/grid bless: **OQ-15(d)** rate representation
  (exact fraction vs displayed percent) and **OQ-10** source-sheet in-force
  confirmation.
- STILL OPEN before MOTOR bless: **D-2** (the diverging motor rates - the
  meeting).
- STILL OWED before rating REAL partners: the seam-(c) partner data
  (GST-reg / type / TDS source).

Tanish's `correspondence/2026-07-23-rounding-concurrence-pooja-DRAFT.md` (the
direct nudge to Pooja) is now MOOT - the concurrence arrived; no need to send.
