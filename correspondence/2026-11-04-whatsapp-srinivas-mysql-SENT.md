# WhatsApp to Srinivas (group) - MySQL details - SENT

> **STATUS: SENT by Tanish in the group, 4:13 pm (his screenshot; the date is
> not shown). He sent the FIRST version: its opening line read "Concord can
> move to it. Before I change it:", not the reworded line below. The asks and
> the closing note went as written. Answered at 6:29 pm:
> `2026-11-04-whatsapp-srinivas-mysql-answers-RAW.md`. The platform sent
> nothing.**
>
> **What each line rests on:** `2026-11-04-whatsapp-srinivas-mysql-RAW.md` and
> the code: 11 conditional unique rules (first written as 14; corrected
> 2026-11-04, see the RAW) need MySQL-safe replacements; check
> constraints need MySQL 8.0.16 or later; MySQL's default collation ignores case
> and accents.
>
> **ask_check, run 2026-11-04: 3 asks vs 495 recorded answers - no ask
> matched a recorded answer (exit 0).**

## The message (copy from the next line to the end)

Hi Srinivas, noted on MySQL. I will prepare a MySQL version of Concord and test it against the current one, which keeps running as it is. To set it up:

**1. Version:** which MySQL version will it run on? Concord needs 8.0.16 or later.

**2. Hosting:** who hosts the MySQL server, and where?

**3. The app:** does the app move to your servers too, or only the database?

The database also needs to be created case-sensitive (utf8mb4_bin), so names and policy numbers match exactly as they do today.
