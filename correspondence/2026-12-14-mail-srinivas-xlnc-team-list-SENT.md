# Mail to Srinivas - XLNC team list, seller code column, worked sheet - SENT

Status: SENT 2026-12-14 by Tanish (his word: "ive sent these both"),
the three-point text below, Pooja in cc. The sent copy itself is not
on file; this is the text as drafted by Claude. Pooja asked for it as a mail, 2026-12-14 1:23 pm: "give
a mail to srinivas, keeping me in cc" / "add this too in the same mail"
/ 1:24 pm "give this request on mail in the same mail chain"
(`2026-12-14-pooja-whatsapp-xlnc-split-reply-RAW.md`, D-99).

To: Srinivas. Cc: Pooja.

**Subject:** XLNC team split - team list, seller code column, one worked sheet

Hello Srinivas,

The XLNC team split is built in Concord and tested on sample data. To run
it on real data we need three things. Pooja asked me to write to you
for these.

**1. Team list.** Please send XLNC's team as an Excel. Three columns are enough: member code, member name, and the code of the person they report to (blank for the person at the top).

**2. Seller code column.** Which column in the policy file carries the member code of the person who sold the policy? Please send the exact column name.

**3. One worked sheet.** One month of XLNC's own split for about 10 policies, worked by hand, so finance can match it with Concord's figures.

Thanks,
Tanish

## Notes (not part of the mail)

- A mail, not WhatsApp, because Pooja asked for a mail.
- Ask 1: the upload reads Code, Name and Parent Code under several
  spellings (`hier_team.HEADER_ALIASES`); extra columns are ignored.
- Ask 2: the column gets mapped once to "Seller code" in the upload
  layout on Business Closure. A policy with no seller code holds its
  split, not the partner's payout.
- Strip the asterisks when pasting.
- ask_check matched all three asks; each match was opened and read:
  - Asks 1, 2 and 3 against her 2026-12-14 replies
    (`2026-12-14-pooja-whatsapp-xlnc-split-reply-RAW.md:19` and `:23`):
    those are her instructions to ask by this mail, not answers.
  - Ask 2 against her "yes" of 2026-12-10
    (`2026-12-10-pooja-whatsapp-xlnc-answers-RAW.md:19`): it says every
    policy row will carry the seller's code. The column NAME is not said
    anywhere. The ask stands.

ask_check stamp: run 2026-12-14 - 3 asks; all matched her routing instructions (not answers), ask 2 also the 2026-12-10 "yes" (no column name in it); all stand (exit 0).
