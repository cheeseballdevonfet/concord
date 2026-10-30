# WhatsApp to Pooja - long policy numbers - DRAFT

> **NOT CARRIED by `2026-10-30-mail-feature-requests-5-8-reply-DRAFT.md` after all (the mail was shortened
> 2026-10-30) - still to send on WhatsApp.**

> **STATUS: DRAFT, NOT SENT.** Tanish sends it; the platform sends nothing
> (seam (b)). Answers her WhatsApp "Policy no. can be more than 15 Digit /
> It should not come under the errors"
> (`2026-10-29-pooja-whatsapp-policy-15-digits-RAW.md`). It tells; it asks
> nothing - no ask_check needed.

## The message

Hi Pooja, yes - policy numbers longer than 15 digits are fine in Concord when Excel keeps them as text.
The error comes only when the cell is stored as a number: Excel keeps just 15 digits of a number and turns the rest into zeros, so the file no longer has the real policy number (row 91 in the September file). If Concord loaded it, it would never match the insurer's statement.
Fix: in Excel, set the policy number column to Text, put in the real number (from the insurer's copy or a fresh export), and upload that row again.
Concord's error message now says this in plain words too.
