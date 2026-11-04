# WhatsApp to Srinivas (group) - the MySQL copy, and the collation corrected - DRAFT

> **STATUS: DRAFT, NOT SENT.** Tanish sends it in the group, with a Drive
> link to `client_data/outbox/Concord MySQL source copy 2026-11-04.zip`
> (9.1 MB; it holds .js files, which mail services block inside a zip). The
> platform sends nothing (seam (b)).
>
> **What each line rests on:** the zip is built from branch `mysql-copy`
> (7014d81); from a fresh unzip, 3,176 tests pass on MySQL 8.1.0 and on
> SQLite; the sample cycle on SQLite and MySQL stores the same figures in all
> 46 tables (clock times aside). The message of 4:13 pm said `utf8mb4_bin`;
> that collation ignores trailing spaces (PAD SPACE), so 'ABC' and 'ABC '
> compare equal. The right one is `utf8mb4_0900_bin`, and the copy's start-up
> check refuses any other.
>
> It asks nothing, so no ask_check.

## The message (copy from the next line to the end)

Hi Srinivas, the MySQL version of Concord is ready: [Drive link]

- Setup is in docs/handover/MYSQL_AND_AWS.md inside the zip: the database, the EC2 server, the settings, and how to move the live data. The README has the two commands to put it on your GitHub (the repository must be empty).
- Tested on MySQL 8.1: all tests pass, and the same sample run gives the same figures on MySQL as on the current database.
- One correction to my last note: please create the database with utf8mb4_0900_bin, not utf8mb4_bin. The older one ignores trailing spaces, so two different policy numbers could count as one.

The live app keeps running as it is until we move the data together.
