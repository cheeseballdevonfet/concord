# Mail to Pooja (reply all) - feature requests 5 to 8 - DRAFT

> **STATUS: DRAFT, NOT SENT - ready to send: UNMATCHED-STMT-REPORT-1 is live
> (hosted build 8213849, 2026-10-30 12:20 IST).** Tanish sends it, reply-all to her mail of
> 2026-10-30 11:03 (Srinivas, Deepak, Kunal, Rashi)
> (`2026-10-30-pooja-mail-feature-requests-5-8-RAW.md`). The platform sends
> nothing (seam (b)).
>
> **SHORTENED 2026-10-30 (Tanish: "too big" - what is done first, then the
> questions, short and simple).**
>
> **ATTACH:** `client_data/guides/package/Concord Onboarding 2026-10-26.zip`
> (24.3 MB; rebuilt 2026-10-30 12:00, after the guide gained the Unmatched
> tab and the long policy number wording). Gmail may turn it into a Drive
> link - that is fine.
>
> **WHAT THIS MAIL CARRIES from drafts never sent:**
> - `2026-10-26-whatsapp-pooja-next-steps-DRAFT.md` - its ask 1 (type and
>   GST) only, as ask 4. Its partner-fix steps are NOT in this mail.
> - `2026-10-26-whatsapp-rashi-statements-invoice-DRAFT.md` - both asks, as
>   asks 5 and 6.
> - `2026-10-26-mail-onboarding-package-DRAFT.md` - the attachment line.
> - `2026-10-15-whatsapp-partner-invoice-details-DRAFT.md` - asks 1 and 2,
>   as ask 7 (its ask 3, "same partner?", dropped to keep the mail short).
>   RE-CHECKED 2026-10-30 on Tanish's go, local AND hosted (hosted read
>   through `hosted_read.ps1`, a presence-only query - no values printed;
>   hosted's last write 2026-10-28): all 16 unchanged since 2026-10-15 -
>   the 11 have no PAN, address or state (Leaz9, LKP, Vishal Jain and Law
>   Accumen are GST-registered and have no GSTIN); the 5 have an address
>   and no PAN; GNC also no GSTIN or state.
> NOT carried: `2026-10-29-whatsapp-policy-15-digits-DRAFT.md` (a WhatsApp
> answer). Every older draft still marked DRAFT is answered or replaced:
> motor categories (D-56), the April book (D-64), Top Up (D-78), the 30%
> period (D-81, D-83), the HDFC row (D-82), the insurer invoice ask
> (replaced by ask 6 here).
>
> **What each line rests on (checked 2026-10-30):**
> - 5: an upload holds only rows issued AFTER the chosen month
>   (ingestion.issued_after_month); earlier-dated rows load; each policy
>   prices on the grid version in force at its own issue date AND the
>   partner's slab on that date (partner_slabs.slab_for); with neither it
>   HOLDS, never borrows; a policy already in Concord is a Duplicate or
>   held "listed again" (RELIST-GUARD). Proved end to end by
>   `backend/core/tests_old_policies.py` (5 tests). No build needed.
> - 6: built and live - Reports, Unmatched tab, Export Excel
>   (`tests_unmatched_report.py`, 7 tests; browser-checked on a sandbox
>   copy).
> - 7-8: NOT built - outside the Phase 1 proposal (PROPOSAL "Future
>   scope"; OQ-3). Feasible on the same checks and engine; waits on the
>   API details. The mail says so; it does not call them done.
>
> **ask_check, re-run 2026-10-30 on the shortened text: 7 asks vs 483
> recorded answers, 4 flagged (2, 5, 6, 7), exit 1. Every cited line
> read; all kept.**
> - Ask 2: 2026-08-07-engine-lock-pooja-approved-RECEIVED.md:65 is about
>   the PARTNER-list API's fields in August, not a policy-data API.
> - Ask 5: 2026-09-03-pooja-answers-RAW.md:37 is about JULY statements the
>   insurers never sent. The September files of these five exist - Rashi
>   uploaded them to hosted on 21 Oct and Concord had no layout for them.
> - Ask 6: 2026-10-07-pooja-whatsapp-answers-RAW.md:25 ("I am requesting
>   the invoice from ma'am for this") is a promise; 23 days on nothing has
>   come. A chase.
> - Ask 7: the three matches (2026-08-11 ANSWER-LOG:106 "refer to Sheet
>   'Partner Naming'", 12jul2026__pooja_mail.md:10, the 2026-08-25 July
>   file) point at sheets that carry Partner Type, GST Status and TDS -
>   read row by row for these names on 2026-10-15: no PAN, address, GSTIN
>   or state. The 08-25 index row itself lists the GSTIN / state of Leaz9,
>   LKP, Vishal Jain and Law Accumen as still open. Never asked for PAN.
> Asks 1, 3 and 4 matched nothing.

## Subject

Re: Concord feature requests 5-8

## Body

Hi Pooja,

Here is where each one stands:

5. Old policies - works today, nothing to build. Upload them on Business Closure under the month you want them paid in, then Consolidate and Run calculation. Each is priced on the grid of its own issue date, and a policy already in Concord is caught as a duplicate. If its month has no grid or slab, it holds and says why.

6. Unmatched statement report - done. Reports > Unmatched lists every statement row of the month that matched no policy, with the reason. Export Excel downloads it.

7-8. Live policy data by API - feasible, not built yet. Concord would pull new policies on a schedule and show each partner's estimated commission through the month; nothing is paid until the month-end checks and sign-offs. We need the API details to start.

Attached: the Concord onboarding package - open 00 Start Here first.

A few questions:

**1. Old policies:** which months do they go back to?

**2. API:** Srinivas, could you share the API details - a sample response, how we connect, and whether a policy can change after it is booked?

**3. Partner view:** should partners see the estimated commission on their portal, or only your team?

**4. Type and GST:** the portal has HOOG, BS Finance and Technope as Regular and FINPICK as Non-GST; Concord has them as SaaS / GST. Which is right?

**5. Statements:** Rashi, could you send the September statements of Bajaj, Chola, HDFC Life, Max Life and Universal Sompo?

**6. Insurer invoice:** Rashi, could you send one sample of the invoice we raise on insurers for commission?

**7. Partner PAN:** these partners have no PAN in Concord, so their payout advice prints "Not on record": MMPL - Naman Pansari, Leaz9, LKP, Vishal Jain, Law Accumen, Mona Aswin Jain, Vishal Arora, South Point, Finoglobin, Amar Goenka, Rajesh Thadani, Purple Finch, Sampat Investment, Sandeep Indrakant Gandhi HUF, Kalpavruksh, GNC. Could you send their PAN, and the address and GSTIN where missing, in one sheet?

Regards,
Tanish
