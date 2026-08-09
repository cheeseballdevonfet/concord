# DRAFT - Pooja: the name on the payout documents + a Monday nudge

> **SUPERSEDED 2026-08-10, NOT SENT.** Folded whole into
> `correspondence/2026-08-10-run-week-asks-DRAFT.md` (items 6 and 2), which
> carries every remaining client-side item as ONE Monday message per the
> readiness brief's R-6. Two pings on the same morning would split the
> chase. The reasoning below - especially the tone note and the
> deliberately-omitted list - still governs and is why the successor does
> not quote an inflated blocked-rows number. Keep as the record; do not
> send this version.

> STATUS: DRAFT. Tanish sends, Monday morning 2026-08-10 (NOT tonight -
> the four questions went by mail on 2026-08-08 and the name-mapping
> sheet went on WhatsApp the same day; a same-weekend chase would just
> repeat them).
>
> THIS IS NOT A RE-ASK. The four June questions (TDS / portability /
> ICICI Elevate / pre-July dates) are already with her on mail
> (`2026-08-08-june-test-questions-SENT.md`). The ONLY new question here
> is the company name on the outbound documents - surfaced by the
> 2026-08-08 launch-readiness audit and, on checking the record, never
> asked in any form.
>
> WHY IT MATTERS ENOUGH TO ASK SEPARATELY: the payout advice and partner
> MIS print "BeyondSure Insurance Brokers", while the GST registration
> certificate she sent on 2026-08-05 names the registered entity as
> SHRIGODA INSURANCE BROKERS LIMITED (GSTIN 19ABHCS7367M1ZF, verified
> first-hand from the certificate's text layer, WORKLOG s68). Every
> partner receives that document. It is their decision, not ours, and
> changing it is a code change - so it cannot wait until the 12th.
>
> TONE NOTE (house rule): ASK, never teach. Do not tell them their
> certificate and their branding disagree; ask which name they want
> printed and let them resolve it their side.
>
> DELIBERATELY NOT IN THIS MESSAGE:
> - The four questions above (already sent - nudged, not restated).
> - A rupee figure for the blocked rows. The honest number is NOT the
>   June 277: the 2026-08-08 Tirupati finding removes 123 of those (their
>   own in-house business, correctly never paid), leaving roughly 154
>   rows across 23 partner spellings. Quoting an inflated number to
>   create urgency would be a lie, and quoting the real one needs the
>   JULY file, not June's. Ask for the sheet on its own merits.
> - Motor, the GST/TDS master discrepancies, the plan-names-in-the-
>   company-column pair - all already with her or with IT.

---

## Message 1 - WhatsApp (Monday morning, short)

> Morning Pooja. Two quick things before the July file -
>
> 1. On the payout documents that go out to partners - which company name
> and GST number should be printed on them? Want to make sure we set that
> correctly before we generate anything.
>
> 2. Whenever you get a chance on the name-mapping sheet I sent, and on
> the mail (mainly the TDS rate and the policies issued before 1 July) -
> those two decide the actual payout amounts, so we would rather have
> them before we run the file than after.
>
> No rush on the rest.

---

## Message 2 - only if she asks what we currently have

> Right now the document header says BeyondSure Insurance Brokers. Just
> tell us the exact name and GST number you want on it and we will set it.

---

## If she asks "why does it matter"

Answer plainly and briefly: it is the document their partners keep for
their own records, so the name on it should be the one they want on
record. Do not elaborate further, and do not raise the certificate.

## What to do with the answer

The name is a code change (invoices.py document constants) plus a
DocumentConfig entry for the GST number if they give one - both small,
both before the first real generate. Log her answer as a RECEIVED file
the same day.
