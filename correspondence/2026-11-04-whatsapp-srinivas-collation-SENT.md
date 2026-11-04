# WhatsApp to Srinivas (group) - the collation, corrected - SENT

> **STATUS: SENT by Tanish in the group, on his word ("ive sent that
> already.. the fix message"), 2026-11-04; time not on record, the sent
> message not seen.** The text below is the draft as it stood before it was
> briefly merged with the MySQL-copy hand-off, which is now its own draft
> (`2026-11-04-whatsapp-srinivas-mysql-copy-DRAFT.md`). The platform sent
> nothing.
>
> **Why:** the message of 4:13 pm said `utf8mb4_bin`. That collation ignores
> trailing spaces (PAD SPACE), so 'ABC' and 'ABC ' compare equal. The right
> one is `utf8mb4_0900_bin`: exact, NO PAD. Measured on MySQL 8.1.0; the MySQL
> copy's start-up check refuses any other collation.
>
> It asked nothing, so no ask_check.

## The message

Hi Srinivas, one correction to my last note: please create the database with utf8mb4_0900_bin, not utf8mb4_bin. The older one ignores trailing spaces, so two different policy numbers could count as one. The full setup comes in a guide with the MySQL version of Concord.
