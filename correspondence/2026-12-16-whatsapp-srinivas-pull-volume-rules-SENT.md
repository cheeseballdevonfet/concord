# WhatsApp to Srinivas - pull the volume rules update (SENT)

Status: SENT 2026-12-16 by Tanish (his word: "sent both"), the e498cde version. Drafted by Claude 2026-12-16 on Tanish's "Yes,
draft it". UPDATED the same day for the second push (e498cde, the
payout drawer change). Sending is Tanish's own act. Both pushes are done
(their repository 6957fae then e498cde, MySQL test runs passed). No new question in
it; the XLNC line repeats the three items of the 14 Dec mail, which
Pooja also tagged him on today.

Subject: WhatsApp

Srinivas, new code is on the repository (main). To take it:

1. git pull
2. python manage.py migrate
3. rebuild the front end
4. restart the server

If you already took yesterday's update, skip step 2 but still do 1, 3 and 4 (today's update changes the front end). No new packages.

It brings two things:
- The volume grid rules Pooja confirmed today: a partner under the 20% share is paid the No Commitment rate, the 30:70 mix is checked on the partner's whole health business, and Life, SME and Travel stay on the 85% grid.
- On Master Payout, a policy held at reconciliation now has Release hold and Send for approval on the policy itself (what Pooja could not find today).

For XLNC we still need the team list Excel (member code, name, reports-to code), the policy file column with the seller code, and one worked sheet of about 10 policies.

## Notes (not part of the message)

- e498cde = one commit on 6957fae: views.py, its test file and four
  front end files (one new). No migration, no new package. Front end
  rebuild needed. 3,598 tests passed from that exact tree on SQLite;
  their MySQL run on e498cde: success (10:13-10:18 UTC).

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
