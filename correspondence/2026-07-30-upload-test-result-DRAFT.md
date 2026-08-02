# Your test upload - what happened, and the 4 things I need

**To:** Pooja
**Cc:** Rashi, Deepak, Kunal, Srinivas
**From:** Tanish
**Re:** "concord testing data" - the test upload on the demo link
**Date:** 2026-07-30
**Status:** SUPERSEDED 2026-08-03 by
`2026-08-03-upload-test-result-and-demo-update-DRAFT.md` (same asks + the
demo-update section Tanish requested). Do NOT send this version. Kept as the
record of the approved 07-30 wording.

**2026-08-02 amendment:** the OQ-10 grid-file question (chased separately
2026-07-29, quiet 4 days) is folded in as a closing carry-over note - NOT as a
fifth numbered ask, so the four upload asks stay undiluted. Rationale: same
recipients, and this is a mail they will certainly open because it is about
their own failed test. Tanish cancels + reschedules to pick this up.

**2026-08-03 amendment:** one short preference question added at the end (do
the payout-advice columns need to add up exactly, or is each figure
individually exact) - the s57 document-footing call, which Tanish expected to
be in this mail. Kept OUT of the numbered asks, same rationale as above.

---

Hi Pooja,

Thanks for testing it and for sending the file across - that was the most
useful thing anyone could have done this week.

**Good news first: there is nothing wrong with your file, and there is no
format for you to follow.** I ran your workbook through the platform here. The
columns all read correctly. **343 of the 384 rows go straight through** once
the platform recognises the names in them.

The problem is at my end. The demo link is loaded with **made-up sample
partners and insurers** - I set it up that way deliberately so no real
commission data sits on a shared test server. So when your file arrived with
your actual partner and insurer names, the platform didn't recognise a single
one, and it holds anything it doesn't recognise rather than guessing. Every row
stopped for that reason. And the screen said it badly - it showed a green tick
and the word "Validated" over what was actually a complete stop. I'm fixing
that.

---

## What I need from you

**1. The partner list with the three money fields.** This is the one thing
blocking your real book. I asked for these on 23 July and they're still open -
happy to go through them on the call:

- Does a **blank GSTIN** mean the partner is not GST-registered, or just not
  captured yet? (21 of the 72 are blank.)
- Is **"Business Category"** (General / Silver / Gold / Platinum) the
  commission tier, or something else - and where does each partner's **type**
  come from?
- The **TDS basis** per partner.

Without these three I can load partner names, but I can't pay from them - and
I'd rather hold than put a wrong number in front of you.

**2. Can I use the two "cleaned" columns in your file as the master list?**
Your workbook already carries `Partner Name Cleaned` and `Company Clean`, which
map the 49 partner spellings down to 41, and the 48 insurer spellings down to
28. That's exactly the mapping I need. Two things I want you to confirm rather
than assume, because they change which rate applies:

- Your sheet maps `Tata Aig Health`, `Zuno Health`, `Go Digit Health` and
  `Liberty Health` to the **General** company in each case. Is that right for
  commission purposes?
- `Care Health` and `Care Health Insurance Ltd` come out as two different
  names, and the same for the two HDFC ERGO spellings. Which one is the one you
  want?

**3. Three segment names I don't have a rule for.** 30 rows use these and I
don't want to guess which grid they take:

| Segment in your file | Rows |
|---|---|
| `Health-Travel` | 21 |
| `Health - Travel` | 8 |
| `Health-PA` | 1 |

Do these take the **Travel grid**, or the **Health grid** with a different row?

**4. A few rows in the file itself** - flagging so you know they're not lost:

- **8 rows have no policy number** (rows 5, 43, 46, 71, 118, 283, 299, 301).
- **1 policy number** came through as `28000000410490998784`. Excel stores long
  numbers like this as figures and drops the last digits, so what reached me
  isn't the real number. If that column is exported as text it comes through
  intact.
- **Row 312** repeats the column headings as data.
- **One row is a duplicate** of row 222.

---

## The second file

`concord testing data (1).xlsx` is the same data as the first - same 383
policies, identical figures, just with some columns renamed and removed. You
don't need to prepare a file that way. One note in case it was deliberate: in
that version the column headed `insurer` holds the customer's name, and the
insurer sits under `Company Names`.

Either file works. **Send them exactly as they come out of your system** - the
platform reads the original layout as-is.

---

## One still open from last week

Separately: I'm still waiting on **which grid file to load** - I asked on
Wednesday. If you can name the exact file, or just re-attach the current ones,
that plus item 1 above is everything standing between the platform and real
commission figures instead of sample ones. Flagging it here because of the 15th.

---

And one small preference question while I have you: on the payout advice each
partner receives, every amount is rounded to the paisa on its own, so the
columns can sit a paisa or two off the printed total - the final net paid is
exact either way. Would you rather the columns add up to the total exactly, or
each figure stay exactly as computed? Either works at my end - whichever reads
right to you and your partners.

Once I have item 1, I can load your partners properly and you'll be testing
against your own book rather than my sample data. Items 2 and 3 we can settle
on the call if that's easier.

Happy to call whenever suits - I owe you one on the master ledger anyway.

Thanks,
TANISH
