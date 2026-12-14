# Mail to Srinivas - XLNC team list and seller code column (DRAFT)

Status: DRAFT, NOT SENT. Drafted by Claude 2026-12-14. Sending is
Tanish's own act. Pooja asked for it as a mail, 2026-12-14 1:23 pm: "give
a mail to srinivas, keeping me in cc" / "add this too in the same mail"
(`2026-12-14-pooja-whatsapp-xlnc-split-reply-RAW.md`, D-99).

To: Srinivas. Cc: Pooja.

**Subject:** XLNC team split - team list and seller code column

Hello Srinivas,

The XLNC team split is built in Concord and tested on sample data. To run
it on real data we need two things from you. Pooja asked me to write to
you for both.

**1. Team list.** Please send XLNC's team as an Excel. Three columns are enough: member code, member name, and the code of the person they report to (blank for the person at the top).

**2. Seller code column.** Which column in the policy file carries the member code of the person who sold the policy? Please send the exact column name.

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
- ask_check matched both asks; each match was opened and read:
  - Asks 1 and 2 against her 2026-12-14 reply
    (`2026-12-14-pooja-whatsapp-xlnc-split-reply-RAW.md:19`): that is her
    instruction to ask Srinivas, not an answer. This mail is that act.
  - Ask 2 against her "yes" of 2026-12-10
    (`2026-12-10-pooja-whatsapp-xlnc-answers-RAW.md:19`): it says every
    policy row will carry the seller's code. The column NAME is not said
    anywhere. The ask stands.

ask_check stamp: run 2026-12-14 - 2 asks; both matched her routing instruction (not an answer), ask 2 also matched the 2026-12-10 "yes" (no column name in it); both stand (exit 0).
