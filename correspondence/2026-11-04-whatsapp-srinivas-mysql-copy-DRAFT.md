# WhatsApp to Srinivas (group) - the MySQL copy - DRAFT

> **STATUS: DRAFT, NOT SENT.** Tanish sends it in the group, with a Drive
> link to `client_data/outbox/Concord MySQL source copy 2026-11-04.zip`
> (9.1 MB; it holds .js files, which mail services block inside a zip). The
> collation correction already went separately
> (`2026-11-04-whatsapp-srinivas-collation-SENT.md`). The platform sends
> nothing (seam (b)).
>
> **What each line rests on:** the zip is built from branch `mysql-copy`
> (7014d81); from a fresh unzip, 3,176 tests pass on MySQL 8.1.0 and on
> SQLite; the sample cycle on SQLite and MySQL stores the same figures in all
> 46 tables (clock times aside).
>
> It asks nothing, so no ask_check.

## The message (copy from the next line to the end)

Hi Srinivas, the MySQL version of Concord is ready: [Drive link]

- Setup is in docs/handover/MYSQL_AND_AWS.md inside the zip: the database, the EC2 server, the settings, and how to move the live data. The README has the two commands to put it on your GitHub (the repository must be empty).
- Tested on MySQL 8.1: all tests pass, and the same sample run gives the same figures on MySQL as on the current database.

The live app keeps running as it is until we move the data together.
