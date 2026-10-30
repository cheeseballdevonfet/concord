# Mail to Pooja (reply all) - feature requests 5 to 8 - DRAFT

> **STATUS: DRAFT, NOT SENT - ready to send: UNMATCHED-STMT-REPORT-1 is live
> (hosted build 8213849, 2026-10-30 12:20 IST).** Tanish sends it, reply-all to her mail of
> 2026-10-30 11:03 (Srinivas, Deepak, Kunal, Rashi)
> (`2026-10-30-pooja-mail-feature-requests-5-8-RAW.md`). The platform sends
> nothing (seam (b)).
>
> **ATTACH:** `client_data/guides/package/Concord Onboarding 2026-10-26.zip`
> (24.3 MB; rebuilt 2026-10-30 12:00, after the guide gained the Unmatched
> tab and the long policy number wording). Gmail may turn it into a Drive
> link - that is fine.
>
> **FOLDED IN (2026-10-30, Tanish: attach what was still to be sent).**
> Four drafts were never sent; this mail carries them, so send this one and
> not those:
> - `2026-10-26-whatsapp-pooja-next-steps-DRAFT.md` - the partner fixes
>   (now "if not done yet": whether she did them on hosted is not checked -
>   that is a read of real data, seam (c)) and its ask 1 (type and GST) as
>   ask 4;
> - `2026-10-26-whatsapp-rashi-statements-invoice-DRAFT.md` - asks 1 and 2
>   as asks 5 and 6;
> - `2026-10-26-mail-onboarding-package-DRAFT.md` - the attachment line;
> - `2026-10-29-whatsapp-policy-15-digits-DRAFT.md` - the long policy
>   number line.
> NOT folded: `2026-10-15-whatsapp-partner-invoice-details-DRAFT.md` (PAN /
> address for 16 partners). Its list was measured 2026-10-15, before the
> 2026-10-26 partner API pull; it needs a fresh check of the partner master
> before it goes.
> Every older draft still marked DRAFT is answered or replaced: motor
> categories (D-56), the April book (D-64), Top Up (D-78), the 30% period
> (D-81, D-83), the HDFC row (D-82), the insurer invoice ask (replaced by
> ask 6 here).
>
> **What each line rests on (checked in the code, 2026-10-30):**
> - 5: an upload holds only rows issued AFTER the chosen month
>   (ingestion.issued_after_month); earlier-dated rows load; each policy
>   prices on the grid version in force at its own issue date AND the
>   partner's slab on that date (partner_slabs.slab_for); with neither it
>   HOLDS, never borrows; a policy already in Concord is a Duplicate or
>   held "listed again" (RELIST-GUARD). Finance assigns a slab from any
>   month on Partners. Proved end to end 2026-10-30 by
>   `backend/core/tests_old_policies.py` (5 tests: upload, consolidate,
>   run, the month it lands in). No build needed.
> - 6: built and live - Reports, Unmatched tab, Export Excel
>   (`tests_unmatched_report.py`, 7 tests; browser-checked on a sandbox
>   copy). Our records missing from a statement are in Reports - Pending.
> - 7-8: outside the Phase 1 proposal (PROPOSAL "Future scope"; OQ-3 left
>   portal data access open and the offline Excel path was built). Feasible
>   on the same checks and engine; waits on the API details.
>
> **ask_check, re-run 2026-10-30 on the folded text: 6 asks vs 483
> recorded answers, 4 flagged (2, 4, 5, 6), exit 1. Every cited line
> opened and read; all kept.**
> - Ask 2: 2026-08-07-engine-lock-pooja-approved-RECEIVED.md:65 is about
>   the PARTNER-list API's fields in August, not a policy-data API, which
>   nothing on record describes.
> - Ask 4: 2026-08-11-consolidated-open-asks-ANSWER-LOG.md:106 ("refer to
>   Sheet 'Partner Naming'") is about August spellings; the portal-vs-
>   Concord type / GST difference for these four was found in the
>   2026-10-26 API pull and never asked (the 10-26 draft scored clean).
> - Ask 5: 2026-09-03-pooja-answers-RAW.md:37 is about JULY statements the
>   insurers never sent. The September files of these five exist - Rashi
>   uploaded them to hosted on 21 Oct and Concord had no layout for them.
> - Ask 6: 2026-10-07-pooja-whatsapp-answers-RAW.md:25 ("I am requesting
>   the invoice from ma'am for this") is a promise; 23 days on nothing has
>   come. A chase.
> Asks 1 and 3 matched nothing.

## Subject

Re: Concord feature requests 5-8

## Body

Hi Pooja,

Thanks - here is where each one stands.

5. Old policies - already possible, no build needed. Upload the file on Business Closure in the usual format, under the month you want them paid in. Older-dated policies load (only policies dated after the chosen month are held). Then Consolidate and Run calculation: each policy is priced on the grid in force on its issue date and appears in that month's Master Payout. A policy already in Concord is caught as a duplicate, so nothing is paid twice. A policy holds, with the reason shown, if Concord has no grid for its month or the partner had no slab on that date; Finance can assign the slab from that month on Partners.

6. Unmatched statement report - done. Reports, Unmatched tab: every statement row of the month that matched no policy in Concord, with the insurer's details (file, row, policy number, premium, commission), the reason, and where that policy number is in Concord (another month, or a policy file not loaded yet). Export Excel downloads it. Our policies missing from a statement are already in Reports, Pending.

7-8. Live policy data through an API - feasible. Concord would pull new policies from the booking system on a schedule, run the same checks as an upload, and calculate commission on each partner's grid, so each partner's commission builds up through the month. These figures stay marked as estimated until the insurer statement and the four sign-offs - nothing is paid on them. The month-end steps stay as they are.

Also from last week:
- Partners: if not done yet, on Partners use Edit name and code to type the codes without brackets (HOOG, Shubham, BSFIN), and Merge into another partner for the duplicates - "Hoog Software Private Limited (HOOG)" into "Hoog Software Private Limited", "Ezymoneydeals Capital Pvt Ltd" into "Ezymoneydeals Capital Private Limited", and "Subham Investments" into "Shubham Investments" if they are the same. Then Re-check batch and Consolidate, August too. No re-upload needed. Tirupati rows now show as In-house.
- Long policy numbers (row 91 of the September file): fine in Concord when Excel keeps them as text. Excel keeps only 15 digits of a number and turns the rest into zeros. Set that column to Text, put in the real number, and upload the row again.
- Attached: the Concord onboarding package. Open 00 Start Here first - it lists the short videos for each role.

To take these forward:

**1. Old policies:** how far back do they go - which months?

**2. API:** Srinivas, could you share the API details - a sample response for a few policies, how we connect, and whether a policy can change after it is booked?

**3. Partner view:** should partners see the estimated commission on their portal, or only your team?

**4. Type and GST:** the portal has HOOG, BS Finance and Technope as Regular, and FINPICK as Non-GST; Concord has them as SaaS / GST. Which is right? Edit payout details on Partners changes them.

**5. Statements:** Rashi, could you send the September statements of Bajaj, Chola, HDFC Life, Max Life and Universal Sompo? Concord has no layout for these yet - I will set them up.

**6. Insurer invoice:** Rashi, could you send one sample of the invoice we raise on insurers for commission, so I can build it in Concord?

Regards,
Tanish
