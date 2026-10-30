# Mail to Pooja (reply all) - feature requests 5 to 8 - DRAFT

> **STATUS: DRAFT, NOT SENT - ready to send: UNMATCHED-STMT-REPORT-1 is live
> (hosted build 8213849, 2026-10-30 12:20 IST).** Tanish sends it, reply-all to her mail of
> 2026-10-30 11:03 (Srinivas, Deepak, Kunal, Rashi)
> (`2026-10-30-pooja-mail-feature-requests-5-8-RAW.md`). The platform sends
> nothing (seam (b)).
>
> **What each line rests on (checked in the code, 2026-10-30):**
> - 5: an upload holds only rows issued AFTER the chosen month
>   (ingestion.issued_after_month); earlier-dated rows load; each policy
>   prices on the grid version in force at its own issue date (rate
>   grids); a policy already in Concord is a Duplicate or held "listed
>   again" (RELIST-GUARD). No build needed.
> - 6: today the unmatched statement rows are listed per upload on screen
>   (Reconciliation, Statement uploads - "No record matched"); there is no
>   Excel download of them anywhere (no export on that screen; the seven
>   report tabs do not include it). Our records missing from a statement
>   are already in Reports - Pending. A build: UNMATCHED-STMT-REPORT-1.
> - 7-8: outside the Phase 1 proposal (PROPOSAL "Future scope"; OQ-3 left
>   portal data access open and the offline Excel path was built). Feasible
>   on the same checks and engine; waits on the API details.
>
> **ask_check, run 2026-10-30: 3 asks vs 483 recorded answers, 1 flagged
> (ask 2), exit 1. Read and kept.** The flag
> (2026-08-07-engine-lock-pooja-approved-RECEIVED.md:65, "for status i have
> already took followup from IT") is about the PARTNER-list API's fields in
> August, not a policy-data API, which nothing on record describes. Asks 1
> and 3 matched nothing.

## Subject

Re: Concord feature requests 5-8

## Body

Hi Pooja,

Thanks - here is where each one stands.

5. Old policies - already possible, no build needed. Upload the file on Business Closure in the usual format, under the month you want them paid in. Older-dated policies load (only policies dated after the chosen month are held). Then Consolidate and Run calculation: each policy is priced on the grid in force on its issue date and appears in that month's Master Payout. A policy already in Concord is caught as a duplicate, so nothing is paid twice. If Concord has no grid for a policy's month, that policy holds until the grid is loaded.

6. Unmatched statement report - done. Reports, Unmatched tab: every statement row of the month that matched no policy in Concord, with the insurer's details (file, row, policy number, premium, commission), the reason, and where that policy number is in Concord (another month, or a policy file not loaded yet). Export Excel downloads it. Our policies missing from a statement are already in Reports, Pending.

7-8. Live policy data through an API - feasible. Concord would pull new policies from the booking system on a schedule, run the same checks as an upload, and calculate commission on each partner's grid, so each partner's commission builds up through the month. These figures stay marked as estimated until the insurer statement and the four sign-offs - nothing is paid on them. The month-end steps stay as they are.

To take these forward:

**1. Old policies:** how far back do they go - which months?

**2. API:** Srinivas, could you share the API details - a sample response for a few policies, how we connect, and whether a policy can change after it is booked?

**3. Partner view:** should partners see the estimated commission on their portal, or only your team?

Regards,
Tanish
