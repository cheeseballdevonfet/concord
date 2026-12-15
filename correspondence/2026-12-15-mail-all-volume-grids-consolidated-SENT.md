# Mail to Pooja, Rashi, Srinivas - everything open, in one mail - SENT

Status: SENT 2026-12-15 by Tanish (his word: "the mail is sent"). The
sent copy itself is not on file; this is the text as drafted by Claude,
with the XLNC priority block on top. Drafted by Claude 2026-12-15 on Tanish's ask
("a single consolidated mail ... make sure that I don't have to send
multiple emails"). Sending is Tanish's own act. Reply-all on Pooja's mail
of 2026-12-14 7:06 pm ("haven't been able to add grids"): it already has
Pooja, Rashi and Srinivas on it. No WhatsApp is needed with it.

It REPLACES these drafts, none of which is to be sent on its own:
`2026-12-14-whatsapp-pooja-grid-upload-reply-DRAFT.md`,
`2026-12-14-whatsapp-pooja-volume-grids-round3-DRAFT.md`,
`2026-12-14-whatsapp-srinivas-pull-update-DRAFT.md`,
`2026-12-15-whatsapp-srinivas-pull-volume-grids-DRAFT.md`,
`2026-12-15-whatsapp-pooja-volume-grids-how-to-load-DRAFT.md`,
`2026-12-15-whatsapp-pooja-bimafirst-grid-asks-DRAFT.md`.

Subject: Re: (her subject, unchanged). The first block is the XLNC team
split, marked needed today (Tanish 2026-12-15: "add that so they
prioritize cause i gotta delive that today").

Hello all,

PRIORITY - XLNC TEAM SPLIT, NEEDED TODAY
The XLNC team split is built and the code is on the repository (main). Please take this first; we need it running today.
- Srinivas: git pull, python manage.py migrate, rebuild the front end, restart the server. New tables only, no new packages.
- Srinivas: the three items from my 14 Dec mail. XLNC's team list as an Excel (member code, member name, reports-to code), the policy file column that carries the seller code, and one hand-worked sheet of about 10 policies.
- Pooja: once the team list is in, on the Team Split screen: Upload team list, enter XLNC's rule, and a second Admin approves it. Then Work out the split for the month.

The same update also lets the volume partner grids be uploaded on Grid Loads. Steps and open points for that are below, by name.

RASHI

**1. Approval.** Please confirm the volume grids and the BimaFirst / Pay Maaster grid Pooja mailed on 10 Dec are approved.

POOJA - to load, after Srinivas's update and Rashi's approval
- Your upload of 12 Dec worked; the last step was Activate. But it is the old May-June 85% file set for August, so please press Abandon, not Activate.
- Grid Loads, month November 2026, three uploads. For each: Lint, Load as DRAFT, Activate.
  a. "Volume partners (85%), health". Two boxes: the Health Commitment Slab Grid file, and the volume partner Health port renewal file.
  b. "Volume partners (85%), motor". The Motor Commitment Slab Grid file. On Activate, tick Include MOTOR.
  c. "Volume partners (85%), life". The volume partner all-lines file (Health Motor Life SME Travel Pocket).
- Partners screen: set each volume partner's grid type to "Volume partners (85%)" from November 2026.
- Volume Slabs screen: set the slab amounts and the percentages. Until then, fresh health and motor policies of these partners stay on hold.

POOJA - volume grids, 3 points

**2. Share not met.** If a partner's health or motor is below 20% of its business in the month, what do we pay: the No Commitment rate, or nothing?

**3. 30:70 fresh mix.** Is it checked on the partner's total health business in the month, or separately for each insurer?

**4. SME and Travel.** In the volume file only the Life sheet is shown; SME and Travel are hidden. Do volume partners stay on the normal 85% SME and Travel rates?

POOJA - BimaFirst / Pay Maaster grid, 6 points (it is not built yet; it needs these)

**5. Minimum not met.** The grid needs Rs 2 lakh fresh business per segment, per insurer, per month. If it is not met, what do we pay: the normal 85% rate, or nothing?

**6. Segment.** Is a segment each table on the sheet (two-wheeler, car comprehensive, car TP, school bus, three-wheeler, health), each counted alone?

**7. Not on the grid.** A BimaFirst policy the grid has no rate for, like Care health or life: the normal 85% rate, or nothing?

**8. Vehicle age and fuel.** The car rates need vehicle age and the three-wheeler rates need fuel type. The policy file has neither. Can two columns be added to the file?

**9. General Central.** In the car table, is "General Central" Generali Central, the company that was Future Generali?

**10. Niva Bupa 3.0 and 2.0.** Which plan names are 3.0 and which are 2.0?

Thanks,
Tanish

## Notes (not part of the message)

- Every line was already checked in the draft it came from; the notes
  and first-hand file reads are in those drafts (list above). Nothing
  new is claimed here.
- Dropped from the 14 Dec reply: the ask "which grid were you trying to
  add, and did any error show". The volume layouts are on the screen now
  and the steps are given, so it is no longer a blocker.
- Dropped from the 14 Dec reply: "the new layout cannot be uploaded
  yet". No longer true for the volume grids (D-103). It is still true
  for the BimaFirst grid, which the mail says is not built.
- The line to Srinivas about XLNC is a reminder of the mail sent
  2026-12-14 (`2026-12-14-mail-srinivas-xlnc-team-list-SENT.md`), not a
  new ask.
- Their repository is at c177805 and its MySQL test run passed
  (2026-12-15), so the pull steps are safe to send.
- Activate is Finance or Admin only; that is where Rashi's approval
  sits (D-103).
- Personal Accident fresh is not asked (rate settled, 15%, her
  2026-07-10 answer). It holds for a volume partner until ask 4 is
  answered: the same fallback would carry it.
- Strip the asterisks when pasting.

ask_check stamp: run 2026-12-15 - 10 asks vs 532 recorded client answers; 3 flagged (1, 2, 4), each opened and read, none is an answer (exit 0):
- Ask 1 (Rashi's approval) matched Deepak 2026-07-22 (`2026-07-22-finance-asks-ANSWER-LOG.md:70`, rates supplied in July) and Pooja's answers 1 and 2 of 2026-12-14 (`2026-12-14-pooja-whatsapp-volume-grids-answers-RAW.md:15-16`, slab basis and start month). None is an approval. Pooja's own mail of 2026-12-10 asks Rashi to approve (`2026-12-10-pooja-mail-volume-grids-RAW.md:39`); no reply from Rashi is on file.
- Ask 2 (share not met) matched the same Deepak line. It says nothing about a partner below a share.
- Ask 4 (SME and Travel) matched Pooja's answer 3 (`...answers-RAW.md:17`, one grid for BimaFirst and Pay Maaster). Not about SME or Travel.
- Re-run 2026-12-15 after the XLNC priority block was added: the ten asks are unchanged, the same three flagged, read as above.
