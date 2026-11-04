# WhatsApp group - Srinivas: use MySQL

Source: WhatsApp screenshot, transcribed by Claude on 2026-11-04, shared by
Tanish. The screenshot shows times but no date. Nothing was sent by the platform.

## The chat, verbatim

> **Pooja Shedge**, 12:36 pm: Hi @TANISH, as discussed, Srinivas had Queries regarding PostgreSQL.
>
> **Srinivas Mahindrakar**, 12:38 pm: Use MySQL
>
> **Tanish**, 12:38 pm: Noted, will amend soon

## Read (checked against the code, 2026-11-04)

Django 5.2 supports MySQL, and the driver comes from `DATABASE_URL`, so most of
Concord moves without code changes. Three things do not:

1. 14 of the 16 unique rules in `backend/core/models.py` carry a condition (one
   active grid version per key, one active hold per record, one payout batch
   per month, partner and run, and so on). MySQL has no conditional unique
   index: Django skips these rules with a warning (models.W036), so nothing in
   the database would stop a duplicate active grid version.
2. MySQL compares text case- and accent-insensitively by default. Postgres and
   SQLite compare exactly. Name and code matching would change unless the
   database is created with a case-sensitive collation.
3. Render offers no managed MySQL, so the database would live somewhere else.

Not affected: 45 check constraints (enforced from MySQL 8.0.16), 26 JSON fields,
29 row locks, no raw SQL outside one migration, no Postgres-only features.
Not known: the MySQL version, who hosts it, and whether the app moves with it.
