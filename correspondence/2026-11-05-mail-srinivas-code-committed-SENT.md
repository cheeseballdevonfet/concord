# Mail to Srinivas (reply all) - the code is committed - SENT

> **STATUS: SENT by Tanish, 2026-11-05, on his word ("mail sent"); the sent
> mail itself was not seen.** Reply-all to Srinivas's mail
> of 2026-11-05 10:26 (Pooja, Rashi, Kunal, Deepak). It replaces the earlier
> WhatsApp hand-off draft (a Drive link), which the push made unnecessary.
> The platform sends nothing (seam (b)).
>
> **What each line rests on:** pushed 2026-11-05 on Tanish's word; GitHub's
> `main` is b02d926, and a fresh clone has tree 64e377f9 - the same tree as
> the zip verified on 2026-11-04 (from branch `mysql-copy` 7014d81): 563
> files, one commit. From that zip, 3,176 tests pass on MySQL 8.1.0 and on
> SQLite; the sample cycle stores the same figures on both. The CI file has
> not yet been seen to run on their GitHub.
>
> It asks nothing, so no ask_check.

## Subject

Reply on Srinivas's mail of 5 Nov.

## Body

Hi Srinivas,

The code is committed to insurance4life/beyondsure-concod, on main. It is the MySQL version.

- Setup is in docs/handover/MYSQL_AND_AWS.md: the database, the EC2 server, the settings, and how to move the live data.
- Tested on MySQL 8.1: all tests pass, and the same sample run gives the same figures on MySQL as on the current database.
- The GitHub workflow runs the tests on MySQL on every push.

The live app keeps running as it is until we move the data together.

Regards,
Tanish
