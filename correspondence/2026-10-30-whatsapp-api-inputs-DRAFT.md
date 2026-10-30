# WhatsApp to Srinivas and Pooja - what the live API needs - DRAFT

> **STATUS: DRAFT, NOT SENT.** Tanish sends it himself (seam (b)). Answers
> her "Let us know the technical requirements or inputs needed from our
> end" (`2026-10-29-pooja-mail-live-api-proposal-RAW.md`) and takes up the
> remainders of her 2026-10-30 reply
> (`2026-10-30-pooja-reply-5-8-ANSWER-LOG.md`, with the column check).
>
> **ask_check, run 2026-10-30: 6 asks vs 491 recorded answers, 1 flagged
> (ask 1), exit 1. Read and kept.** Both matches
> (12jul2026__pooja_mail.md:31 and its answer log) are her August line
> that the age column would be added to the closure FILE. This asks about
> the policy API, whose sample has no age. The other five matched nothing.
> Ask 2 is new; 5 and 6 are the remainders of her 2026-10-30 answers 4
> and 1, not re-asks: she gave no meaning for "blocked" and no earliest
> month.
>
> **The FINPICK line rests on a read of hosted, 2026-10-30 (Tanish's go):**
> Type 2, GST registered, no slab, 0 policies, 0 records, 0 payouts, 0
> ledger entries; one VALID row waiting in September batch 30 (premium Rs
> 17,147). Without a slab that row holds once consolidated.

## The message (copy from the next line to the end)

Hi Srinivas, Pooja, thanks. For the live API, Concord needs this:

**1. Extra fields:** the sample has no OD and TP amounts, PPT or customer age. Can the API carry them? Without them, private car package, life and some health policies cannot be estimated.

**2. Date:** is Policy Inception Date the same as Policy Issue Date in the closure file?

**3. Connection:** the API link, how we log in, and can we pull by date?

**4. Changes:** can a policy change after it is booked, and how does a cancellation show? Which Policy Status values are there?

Pooja, two more:

**5. BS Finance:** it is blocked. Should Concord stop its payouts until it is unblocked?

**6. Old policies:** are any older than April 2026? Concord has no grid before that, so those would hold.

Also, FINPICK: please set it to Non-GST on Partners > Edit payout details, and assign its slab. Nothing is calculated on it yet, so nothing else changes.
