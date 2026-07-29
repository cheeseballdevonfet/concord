# The three things from the demo - a few questions before we build (DRAFT)

**Status: SCHEDULED by Tanish for 2026-07-30, 08:00.** Not yet sent as of
2026-07-29. Tanish sends this; the platform sends nothing (seam (b) untouched).
Covers the three remarks from the demo (quarterly Form 16 / invoice upload /
downloadable master ledger). Deliberately written as OPEN QUESTIONS - they define
the requirement, we build to it. No explaining their own domain back to them, and
no options-menu where a description is what we actually need. Answers go into a
dated ANSWER-LOG file alongside this one, per the correspondence convention.

**Before it goes:** the `To:` line below is still a placeholder here - the real
recipient list lives in Tanish's mail client. Worth a glance that the demo
attendees are on it.

---

**To:** *(demo attendees - adjust before sending)*
**Cc:** Pooja, Deepak, Rashi
**Subject:** The three things you asked for - a few questions so we build them your way

---

Hi all,

Thank you for the feedback at the demo. We've noted the three asks:

1. **Quarter-wise Form 16** (Q1, Q2, Q3, Q4)
2. **An upload facility for invoices**
3. **A downloadable master ledger with all partner details**

All three are things we can build. Before we start, we write each one up as a
short spec for you to sign off - so what gets built matches how you actually
work, rather than our reading of it. A few questions on each, below.

---

## 1. Quarter-wise Form 16

- **What should it look like?** If there's a format you already use or receive,
  could you share a sample - even a filled-in one with the numbers blanked? We'd
  far rather match your existing format than design one.
- **What should be on it?** Per partner, per quarter - which figures do you want
  shown, and at what level of detail (a total for the quarter, or every payout
  listed out)?
- **Where should it come from?** Should the platform **produce** this from the
  payout and TDS data it already holds, or should it **hold the documents your
  team issues** and keep them in one place? Or both, if they serve different
  purposes?
- **Who is it for** - the partner, your accounts team, or both?
- **Is there anything we should be capturing that we aren't?** Today we hold each
  partner's GSTIN but not PAN. If PAN or anything else needs to appear on this,
  tell us what to collect and we'll add it.

---

## 2. Upload facility for invoices

You walked us through this at the demo. Before we build it, we'd like your
description of the flow **in writing**, so the spec is yours rather than our
notes of it - this is the part where a wrong detail is expensive to unpick later.

Could you set out how you see it working, end to end?

- **Who uploads, and when** - your team, or the partner directly? At what point
  in the month?
- **What's being uploaded**, and how many - one per partner per month, or can
  there be several against the same month?
- **What should the platform do with it once it's in?** File it against the
  right partner and month, or also check it against the amount we've calculated?
- **If the two don't agree** - say the invoice reads higher than our figure -
  what should happen? Should that stop the payment until someone looks at it, or
  is that sorted outside the system?
- **Which format should the partner's invoice follow?** Is the template you
  shared on 18 July the one to use, or is there a different format for this? A
  sample would settle it.
- **Anything the platform should refuse or flag** - a missing GST number, the
  wrong period, a duplicate?

---

## 3. Downloadable master ledger

This one we can start on quickly - we just need you to confirm what goes in it.

Here's what we'd propose. Please strike out anything you don't want, and add
anything missing:

| Group | Columns |
|---|---|
| **Partner details** | Partner name, partner code, partner type, commission slab, GST registered (yes/no), GSTIN, state, relationship manager, email |
| **The payout** | Month, number of policies, gross commission, GST, TDS, net payable |
| **Payment** | Status (paid / part-paid / pending), amount paid, date paid, payment reference |
| **TDS** | Deposited or pending, date, challan reference |
| **GST** | Deposited by partner or pending, period |

And three quick ones:

- **How detailed should each row be** - one row per partner per month, one row
  per policy, or both as separate sheets?
- **How much should one download cover** - the month on screen, a range or
  quarter you pick, or everything?
- **Should bank details be in it** (account number, IFSC)? We don't hold those
  today, so tell us if they belong here and we'll add them.

---

## Two last things

**Which of the three do you want first?** If any of them is needed for a
particular date or filing, say so and we'll sequence around it.

**And on sending:** when these documents eventually go out to a partner, should
that always be a manual send by your team, or would you want the platform to
send them directly at some point?

Happy to jump on a call if that's quicker than writing it out - whatever's
easier for you.

Thanks & regards,
TANISH
