# Your test upload - what happened, what I've fixed, and the 4 things I need

**To:** Pooja
**Cc:** Rashi, Deepak, Kunal, Srinivas
**From:** Tanish
**Re:** "concord testing data" - your test upload, and the updated demo
**Date:** 2026-08-03
**Status:** SENT by Tanish 2026-08-03 (human send; confirmed by Pooja's
same-day 2:38 PM reply) + ANSWERED - see
`2026-08-03-monday-mail-answers-RECEIVED.md` (asks 1-3 answered, the grid
carry-over closed by re-attach, the footing question decided; ask 4 + the
master-ledger note still open). The platform sent nothing (seam (b)
untouched).

**Supersedes:** `2026-07-30-upload-test-result-DRAFT.md` (same four asks +
the grid carry-over + the payout-advice preference question, all kept
verbatim in substance; NEW section "What I've changed since your test" -
every claim in it verified against the live demo 2026-08-03: her
30 July file is still loaded there as batch #6, 384 rows / 344 waiting on
names, and the resolve-and-recheck UI is in the live bundle).

---

Hi Pooja,

Thanks for testing it and for sending the file across - that was the most
useful thing anyone could have done.

**First, the good news: there is nothing wrong with your file, and there is
no format for you to follow.** Your workbook reads correctly as it comes
out of your system. **343 of the 384 rows go straight through** the moment
the platform recognises the names in them.

What stopped them was at my end: the demo is loaded with **made-up sample
partners and insurers** rather than anyone's live book. Your file arrived
carrying your actual partner and insurer names, the platform recognised
none of them, and it holds anything it doesn't recognise rather than
guessing. And the screen then said it badly - a green tick over what was
actually a complete stop.

---

## What I've changed since your test

The demo link is the same, but three things now work differently - your
test drove all three:

**1. No more misleading green tick.** An upload where nothing can proceed
now says exactly that, in amber, with the counts - not "Validated" with a
tick.

**2. The screen now tells you *which* names it doesn't know.** Instead of
hundreds of near-identical error lines, you get one short list: these
insurer names and these partner names aren't recognised yet, and this many
rows are waiting on each one.

**3. You can fix the names right there on the screen.** Next to each
unrecognised name there are now buttons to say "this is really that company,
just spelt differently" or "this one is genuinely new - add it". Then one
**Re-check** button re-runs the stuck rows - no re-uploading, no developer
involved.

**I've kept your file from the 30th loaded on the demo on purpose**,
sitting exactly as it stopped, with the same rows waiting on names. So once
I have your answers below, those rows get freed on screen the same day -
you can watch it happen, or do it yourself. It sits behind the demo login;
say the word if you'd rather I clear it out instead.

The one thing the screen will not do is invent the money side: to add a new
partner it insists on the partner's type, GST status and TDS basis. That's
deliberate - a guessed value there becomes a wrong payout later. Which is
exactly why item 1 below matters.

---

## What I need from you

**1. The partner list with the three money fields.** This is the one thing
blocking your real book. I asked for these on 23 July and they're still
open - happy to go through them on the call:

- Does a **blank GSTIN** mean the partner is not GST-registered, or just not
  captured yet? (21 of the 72 are blank.)
- Is **"Business Category"** (General / Silver / Gold / Platinum) the
  commission tier, or something else - and where does each partner's
  **type** come from?
- The **TDS basis** per partner.

Without these three I can load partner names, but I can't pay from them -
and I'd rather hold than put a wrong number in front of you.

**2. Can I use the two "cleaned" columns in your file as the master list?**
Your workbook already carries `Partner Name Cleaned` and `Company Clean`,
which map the 49 partner spellings down to 41, and the 48 insurer spellings
down to 28. That's exactly the mapping I need. Two things I want you to
confirm rather than assume, because they change which rate applies:

- Your sheet maps `Tata Aig Health`, `Zuno Health`, `Go Digit Health` and
  `Liberty Health` to the **General** company in each case. Is that right
  for commission purposes?
- `Care Health` and `Care Health Insurance Ltd` come out as two different
  names, and the same for the two HDFC ERGO spellings. Which one is the one
  you want?

**3. Three segment names I don't have a rule for.** 30 rows use these and I
don't want to guess which grid they take:

| Segment in your file | Rows |
|---|---|
| `Health-Travel` | 21 |
| `Health - Travel` | 8 |
| `Health-PA` | 1 |

Do these take the **Travel grid**, or the **Health grid** with a different
row?

**4. A few rows in the file itself** - flagging so you know they're not
lost:

- **8 rows have no policy number** (rows 5, 43, 46, 71, 118, 283, 299, 301).
- **1 policy number** came through as `28000000410490998784`. Excel stores
  long numbers like this as figures and drops the last digits, so what
  reached me isn't the real number. If that column is exported as text it
  comes through intact.
- **Row 312** repeats the column headings as data.
- **One row is a duplicate** of row 222.

---

## The second file

`concord testing data (1).xlsx` is the same data as the first - same 383
policies, identical figures, just with some columns renamed and removed. You
don't need to prepare a file that way. One note in case it was deliberate:
in that version the column headed `insurer` holds the customer's name, and
the insurer sits under `Company Names`.

Either file works. **Send them exactly as they come out of your system** -
the platform reads the original layout as-is.

---

## One still open from last week

Separately: I'm still waiting on **which grid file to load** - I asked on
Wednesday the 29th. If you can name the exact file, or just re-attach the
current ones, that plus item 1 above is everything standing between the
platform and real commission figures instead of sample ones. Flagging it
here because of the 15th.

---

And one small preference question while I have you: on the payout advice
each partner receives, every amount is rounded to the paisa on its own, so
the columns can sit a paisa or two off the printed total - the final net
paid is exact either way. Would you rather the columns add up to the total
exactly, or each figure stay exactly as computed? Either works at my end -
whichever reads right to you and your partners.

Once I have item 1, I can load your partners properly and you'll be testing
against your own book rather than my sample data. Items 2 and 3 we can
settle on the call if that's easier.

Happy to call whenever suits. And on the master ledger we spoke about -
when you get a minute, a one-line note of what you'd want in that download
(which columns, which period) would make sure I build exactly what you
meant.

Thanks,
TANISH
