# WhatsApp to Srinivas (group) - MySQL details - DRAFT

> **STATUS: DRAFT, NOT SENT.** Tanish sends it in the group, after his "Noted,
> will amend soon". The platform sends nothing (seam (b)).
>
> **What each line rests on:** `2026-11-04-whatsapp-srinivas-mysql-RAW.md` and
> the code: 14 conditional unique rules need MySQL-safe replacements; check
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
