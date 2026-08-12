# MAIL to Pooja (for Srinivas): the paid database instance

> STATUS: SENT 2026-08-08 by Tanish (WORKLOG s69 follow-on, same turn as the
> Tirupati chat reply; the file was renamed -DRAFT -> -SENT in commit
> 673acca). Header corrected s93: the rename landed but this stamp did not
> follow it, so the filename said SENT while the header still said DRAFT -
> the AUD-G4-001 disagreement, recorded in
> `docs/audit-2026-08/OUTBOUND_RECORD.md` section B and now closed. The
> outcome is on the record: the paid Basic-256mb database came through on
> 2026-08-11.
>
> The original drafting note follows, unchanged.
>
> Pooja asked for it in writing at 5:02 pm
> ("Give a mail for this and I will talk to Srinivas for this aswell") so
> she can take it to IT. Deepak already approved the spend on 2026-08-06
> ("Please proceed / Take me on any desk I will pay").
>
> TONE: factual, no pressure. It is their infrastructure decision; our job
> is to state the deadline and the consequence plainly and once.
>
> ACCURACY NOTES: the expiry date 2026-08-19 is dashboard-confirmed (s68).
> The ~USD 7/month figure is the s68 recorded estimate - it is described
> as approximate on purpose. Do NOT state a plan name or exact price we
> have not re-read off the dashboard today.

**Subject:** Concord - database needs upgrading before 19 August

---

Hi Pooja,

As discussed, putting this in writing so you can take it to Srinivas.

The database behind the Concord portal is currently on the free tier, and
free databases are deleted automatically after a fixed period. Ours is due
to be removed on **19 August**. This is a time limit, not a size limit -
it applies regardless of how much data is in it, so cleaning or reducing
the data does not extend it.

Why it matters for this month: the July commission run will be calculated
and stored in that database, and 19 August falls four days after the 15th.
If the database is removed, the calculated figures, the uploaded closure
data and the partner records all go with it.

What is needed: upgrading the database instance ("concord-db") to a paid
plan. It is in the region of USD 7 a month. The upgrade happens in place -
no data is lost and nothing needs reconfiguring at your end. Deepak
approved the spend on 6 August.

If it is easier for your team to own the account and billing directly,
that works too - just let us know which way you would prefer and we will
follow it.

Thanks,
Tanish

---

## Not in this mail on purpose

- The web service is ALSO on the free tier (it sleeps when idle, hence the
  slow first page load). Worth fixing but it is a comfort issue, not a
  data-loss one - raising both at once muddies a simple ask.
- The Render account credentials Tanish shared on WhatsApp: a rotation +
  2FA is recommended AFTER the upgrade is done. That is our hygiene, not
  something to put to the client.
