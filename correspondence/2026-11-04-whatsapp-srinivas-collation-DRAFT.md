# WhatsApp to Srinivas (group) - the collation, corrected - DRAFT

> **STATUS: DRAFT, NOT SENT.** Tanish sends it in the group. The platform
> sends nothing (seam (b)).
>
> **Why:** the message of 4:13 pm said `utf8mb4_bin`. That collation ignores
> trailing spaces (PAD SPACE), so 'ABC' and 'ABC ' compare equal. The right
> one is `utf8mb4_0900_bin`: exact, NO PAD. Measured on MySQL 8.1.0; the MySQL
> copy's start-up check refuses any other collation.
>
> It asks nothing, so no ask_check.

## The message (copy from the next line to the end)

Hi Srinivas, one correction to my last note: please create the database with utf8mb4_0900_bin, not utf8mb4_bin. The older one ignores trailing spaces, so two different policy numbers could count as one. The full setup comes in a guide with the MySQL version of Concord.
