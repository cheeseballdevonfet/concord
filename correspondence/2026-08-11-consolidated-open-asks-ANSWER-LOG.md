# Consolidated open-asks - RUNNING ANSWER LOG

**Status: OPEN / receiving.** This logs answers as they arrive against
`2026-08-11-consolidated-open-asks-SENT.md` (the 31-item list sent to Pooja,
Cc Rashi, on 2026-08-11). Answers are arriving piecemeal over WhatsApp and
mail rather than as one reply, so this file is the running record - the
convention used by `2026-07-15-domain-review-ANSWER-LOG.md` and
`BLESS-signoff-ANSWER-LOG.md`.

Logging is not a code change and crosses no seam. **Recording an answer here
does NOT apply it** - every master-data correction is a separate, explicitly
signed-off act (seam (c), real partner data).

---

## Answer 1 - item 5 (MMPL GST status), 2026-08-11 ~15:22, WhatsApp

**Channel:** WhatsApp, Pooja Shedge to Tanish. She opened the mail
("sent another mail please take a look" -> "Sure", 12:54), then asked a
clarifying question at 12:57 and answered at 15:22.

**Her question, verbatim:**
> Is MMPL marked as GST-registered in which data source, my sheet or the
> API data?

**Our answer, verbatim (sent 13:02):**
> Neither - your sheet shows MMPL as Non-GST, and MMPL doesn't appear in
> the API data at all. The 'GST-registered' marking is in our own system,
> from a manual entry made before your data came across. That's why it's
> on the questions list: your sheet's Non-GST is the only value from your
> side, so if you confirm that's current, we'll correct our record to
> match.

**Her answer, verbatim:**
> yes MMPL in non GST

### What this settles

Item 5 asked THREE things. Exactly ONE is now answered:

| Item 5 sub-ask | State |
|---|---|
| What is its GST status? | **ANSWERED: Non-GST.** |
| Is it a current partner? | STILL OPEN |
| Which payout slab applies? | STILL OPEN |

**The correction owed:** partner `MMPL - Naman Pansari` (local id 7) holds
`gst_registered=True`; the client's confirmed value is False. Recorded in
the audit log as AUD-C5-002. NOT yet applied - see the blocker below.

**Money impact today: none.** MMPL cannot price regardless - it has no slab
assignment (resolver STEP 0 holds) and its two real June policies are both
Go Digit MOTOR, which is platform-held under the client's motor deferral.
The GST flag affects document PRESENTATION (whether GST lines print), not
the payout amount.

**The still-open half is the one that matters more.** The slab question is
one of the two things actually blocking MMPL from pricing; the GST flag is
not. Worth carrying into the next nudge rather than treating item 5 as
closed.

### BLOCKER this answer exposed (ours, not the client's)

There is currently **no sanctioned route to apply this correction.** Verified
2026-08-11 first-hand:

- No API route updates an existing partner's `gst_registered` - the partner
  routes are list / create / detail-GET / aliases / slab only
  (`backend/core/urls.py:123-132`).
- `partners.create_partner` only creates; there is no update service.
- `vendor_sync.commit_batch` is additive-only BY DESIGN - a changed GST flag
  classifies as CONFLICT and is deliberately never applied.
- No management command edits it.
- The Django admin WAS the only edit-in-place route (AUD-B7-001) - and the
  s87 slice-4 lockdown made Partner view-only there.

So closing the audited back door left no front door. This is a gap the s87
sprint introduced and did not notice: AUD-B7-001 was treated as "lock the
admin" when it was really "there is exactly one route and it is the wrong
one".

**This is about to matter at scale, not just for MMPL.** Items 6 and 7 of the
same mail ask the client to adjudicate GST status for six partners and TDS
rate for six more. When those answers land, they are ~12 more corrections of
exactly this shape, with no route to apply any of them.

**Proposed fix (buildable now, no client dependency):** a small audited
partner-correction service + role-gated endpoint (the `partners.py` /
`insurers.py` pattern already in the codebase - LOUD-at-entry validation,
`PARTNER_EDIT_ROLES`, one AuditLog row per field change with before/after).
That closes AUD-B7-001 properly - the point was never to have no route, but
to have an audited one.

---

## Still awaiting (30 of 31 items)

Nothing else has been answered yet. The recorded cadence stands: if the rest
is quiet by the morning of 2026-08-13, one short WhatsApp nudge. Given she is
clearly working through the list, the nudge should ask for the REST of item 5
(partner status + slab) by name rather than re-asking the whole mail.
