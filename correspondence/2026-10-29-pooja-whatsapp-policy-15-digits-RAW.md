# Pooja, WhatsApp, 2026 (16:56) - "Policy no. can be more than 15 Digit"

Source: WhatsApp, relayed by Tanish as a screenshot on 2026-10-29
(transcribed from screenshot; the message date is not shown, the times
are). Logged the same session. Nothing was sent by the platform.

## The thread, verbatim

> Pooja (16:56): Policy no. can be more than 15 Digit
>
> Pooja (16:56, replying to her own line): It should not come under the
> errors
>
> Tanish (18:06): Ok

## Read

She is right that policy numbers can be longer than 15 digits, and
Concord accepts them - as text. Concord marks a row Error only when the
policy number arrived as an Excel NUMBER of more than 15 digits
(ingestion.numeric_id_precision_lost, GAP-S2d): Excel holds at most 15
significant digits in a number and turns the rest into zeros, so the
file no longer carries the real policy number. Loading it would store a
wrong number that never matches the insurer's statement. Not a defect;
the fix is in the file (the column as Text, the real number). The
September file's row 91 is the case she is seeing.

Reply drafted: `2026-10-29-whatsapp-policy-15-digits-DRAFT.md`.
