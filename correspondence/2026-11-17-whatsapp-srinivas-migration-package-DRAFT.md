# To Srinivas - the migration package - DRAFT

> **STATUS: DRAFT, NOT SENT.** Tanish sends it, with a Drive link restricted
> to Srinivas, to `client_data/outbox/Concord migration package
> 2026-11-17.zip` (11.1 MB). The zip holds real data and password hashes, and
> .sql / .js files that mail services block, so it goes by link, not as an
> attachment and not in the group. The platform sends nothing (seam (b)).
>
> **What each line rests on:** built 2026-11-17 by
> `scripts/migration_package.py` (branch `mysql-copy`) from a read-only dump
> of live Concord taken 13:28:23 UTC (6:58 pm IST). On MySQL 8.1.0, each SQL
> file was restored into an empty database and compared row by row with the
> source: complete 50,112 rows, selective 5,540; checks pass, no migration
> pending, 11 API routes answer. The README's steps were then followed from
> the zip with the code inside it: both loads, the count check and the
> wrong-collation refusal behave as written. NOT tested: RDS, their server.
>
> It asks nothing, so no ask_check.

## The message (copy from the next line to the end)

Hi Srinivas, the migration package is ready: [Drive link]

- Two SQL files: the complete data, and the functional data only (logins, partners, insurers, layouts, grids, configuration). Use one.
- Also inside: the code, sample env / systemd / nginx files, and a README with the steps, the checks after loading, and what to do if something goes wrong.
- Both files were restored and tested on MySQL 8.1.
- The data is as of 17 Nov, 6:58 pm. Tell me the day you switch over and I will send a fresh one.
- It holds real data and password hashes, so please keep the link to yourself.
