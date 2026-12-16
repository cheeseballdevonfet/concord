# WhatsApp to Srinivas - pull the volume rules update (DRAFT)

Status: DRAFT, NOT SENT. Drafted by Claude 2026-12-16 on Tanish's "Yes,
draft it". Sending is Tanish's own act. The push it describes is done
(their repository 6957fae, MySQL test run passed). No new question in
it; the XLNC line repeats the three items of the 14 Dec mail, which
Pooja also tagged him on today.

Subject: WhatsApp

Srinivas, new code is on the repository (main). To take it:

1. git pull
2. python manage.py migrate
3. rebuild the front end
4. restart the server

If you already took yesterday's update, only 1 and 4 are needed. No new packages.

It brings the volume grid rules Pooja confirmed today: a partner under the 20% share is paid the No Commitment rate, the 30:70 mix is checked on the partner's whole health business, and Life, SME and Travel stay on the 85% grid.

For XLNC we still need the team list Excel (member code, name, reports-to code), the policy file column with the seller code, and one worked sheet of about 10 policies.

## Notes (not part of the message)

- Their head 6957fae = one commit on c177805: five backend files and the
  README date. No migration, no front end change, no new package. So if
  c177805 is already on their server, pull and restart are enough; if
  not, migrate (one table) and the front end rebuild come from
  c177805. Whether he pulled c177805 is not on file.
- 3,593 tests passed from that exact tree on SQLite; their own MySQL run
  on 6957fae completed with success (05:14-05:19 UTC).
- The XLNC line is a reminder of
  `2026-12-14-mail-srinivas-xlnc-team-list-SENT.md`, not a new ask.
- Plain numbered steps, not bold asks: there is no question in it.

ask_check stamp: run 2026-12-16 - no numbered asks (exit 2, "found no numbered asks"). Correct: the note asks nothing new; the XLNC line repeats asks already sent on 14 Dec.
