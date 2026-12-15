# WhatsApp to Srinivas - pull the update (DRAFT)

SUPERSEDED 2026-12-15: folded into the one mail `2026-12-15-mail-all-volume-grids-consolidated-DRAFT.md` (Tanish: one consolidated mail, not several messages). Do not send this one on its own.

Status: DRAFT, NOT SENT. Drafted by Claude 2026-12-15. Sending is
Tanish's own act, and only AFTER the push to their repository. No ask in
it, so no ask_check. It replaces the note of 2026-12-14
(`2026-12-14-whatsapp-srinivas-pull-update-DRAFT.md`) if that one did not
go: one pull takes both updates.

Subject: WhatsApp

Srinivas, new code is on the repository (main). To take it:

1. git pull
2. python manage.py migrate (new tables only, nothing existing changes)
3. rebuild the front end
4. restart the server

No new packages. It brings: the volume partner grids can now be uploaded on Grid Loads (three new layouts), and the insurer names go on by themselves when a grid is loaded as draft. Also Team Split and Volume Slabs, which do nothing until they are set up.

## Notes (not part of the message)

- The copy is one commit (c177805) on their head be7628a, built from
  `mysql-copy` cb4c13b. PUSHED by Tanish 2026-12-15 (c177805); their
  MySQL test run on it completed with success. This note can go now.
  32 files: 7 new,
  25 changed, none deleted. 3,579 tests pass from that exact tree on
  SQLite (48 skipped: no client files there). Not run on MySQL here;
  their own test run does that after the push.
- If he already pulled be7628a: migrate adds one table. If not: ten.
