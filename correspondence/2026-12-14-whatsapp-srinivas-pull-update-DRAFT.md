# WhatsApp to Srinivas - pull the update (DRAFT)

SUPERSEDED 2026-12-15: folded into the one mail `2026-12-15-mail-all-volume-grids-consolidated-DRAFT.md` (Tanish: one consolidated mail, not several messages). Do not send this one on its own.

Status: DRAFT, NOT SENT. Drafted by Claude 2026-12-14. Sending is
Tanish's own act, and only AFTER the push to their repository. No ask in
it, so no ask_check.

Subject: WhatsApp

Srinivas, new code is on the repository (main). To take it:

1. git pull
2. python manage.py migrate (nine new tables, nothing existing changes)
3. rebuild the front end
4. restart the server

No new packages. It brings: Grid Loads now says the next step in plain words, grid files with values on hidden rows or columns are refused, and two new screens (Team Split, Volume Slabs) that do nothing until they are set up.

## Notes (not part of the message)

- The copy is one commit on their head ac30e6d, built from `mysql-copy`
  34fc5f2. PUSHED by Tanish 2026-12-15 (be7628a); their MySQL test run on
  it completed with success. This note can go now.
