# WhatsApp group - Srinivas answers the MySQL asks

Source: WhatsApp screenshot, transcribed by Claude, shared by Tanish. The
screenshot shows times but no date; logged in the session dated 2026-11-04.
Nothing was sent by the platform.

## Tanish, 4:13 pm (as sent)

The text sent is the FIRST version of
`2026-11-04-whatsapp-srinivas-mysql-SENT.md`, before its opening line was
reworded. The three asks and the closing note are the same.

> Hi Srinivas, noted on MySQL. Concord can move to it. Before I change it:
> 1. Version: which MySQL version will it run on? Concord needs 8.0.16 or later.
> 2. Hosting: who hosts the MySQL server, and where?
> 3. The app: does the app move to your servers too, or only the database?
> The database also needs to be created case-sensitive (utf8mb4_bin), so names and policy numbers match exactly as they do today.

## Srinivas, 6:29 pm, verbatim

> 1. 8.1 version currently have
> 2. EC2 or RDS
> 3. both code and database

## Read (checked against the code)

- Version 8.1 is above the 8.0.16 Concord needs, and Django 5.2 supports it.
  8.1 was a short-lived Innovation release rather than a long-term one.
- EC2 or RDS: AWS. With answer 3, the app and the database both leave Render.
- `backend/concord/settings.py` turns on its hosted safety only when Render's
  `RENDER_EXTERNAL_HOSTNAME` is set: DEBUG forced off, HTTPS redirect, the
  proxy header and the CSRF origin. On EC2 none of that happens, and DEBUG
  defaults to on unless `CONCORD_DEBUG=0` is set. The AWS copy needs a
  host-neutral switch.
- `render.yaml` and `scripts/render_build.sh` do not apply on AWS.
