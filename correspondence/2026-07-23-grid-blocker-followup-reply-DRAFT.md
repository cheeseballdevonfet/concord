# Reply to Deepak - grid + blocker follow-up (2026-07-23)

**SENT by Tanish, 2026-07-23.** (Prepared the same day. Concord itself sent
nothing - the human-sends rule held.) Any reply is logged in a dated
ANSWER-LOG alongside this file, per the correspondence convention.

---

**To:** Deepak
**Cc:** Pooja, Rashi
**Subject:** Re: Referral grids + engine blockers - where we stand

---

Hi Deepak,

Thanks for the follow-up. Quick answers to your three points:

**1. Excel grids.** We have both May-June books and they parse cleanly,
cell-by-cell, cross-checked by an independent calculation - no re-send needed.
Two things are still open on grids: Kunal's updated **BMS Pay** Health + Motor
rates, and confirmation of **which motor book is the currently approved
version** (the two we hold disagree on four motor cells). Motor stays safely on
hold until that is named - nothing is paid on a guess.

**2. Section-1 blockers.** Pooja's answers cleared these - partner types, motor
basis and SME are all handled. **One item remains: the rounding rule.** We hold
two instructions pointing opposite ways - round each figure to paise (Pooja,
13 July) vs round only at the end (your 22 July note). They differ by a paisa
per row and the sign flips, so it never washes out. We have no preference; we
just need one final answer you and Pooja agree on, and we will lock it with a
before/after proof against the Master Payout sheet.

**3. Life Annuity (2.2).** Understood - we will wait for management's
confirmation; that rate stays on hold until it lands.

Separately, thanks for the **Partner Details API** - we have pulled it and will
use Partner Code as the primary key (already how the platform is built). One
gap to close: the `/api/vendors/list` response carries partner identity (code,
name, state, contact) but not the fields we need to actually compute a payout -
**GST status, partner type / slab, and TDS**. Could you tell us where those
live: a **per-partner detail endpoint** (if so, one sample response is enough),
or do they come with the **Partner Data sheet**? Either works - we just need to
know which, so we join them correctly.

**Progress in one line:** every screen and module in the proposal is built,
tested and live on the team-test site; once the rounding rule and the approved
motor grid are confirmed, we load the real grids, prove every cell to the paisa
against your sheets, and lock the engine.

Happy to jump on a quick call if that is faster.

Thanks & regards,
TANISH
