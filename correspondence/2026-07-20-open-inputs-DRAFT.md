# The last inputs before we lock the engine: three one-line answers + two files

**DRAFT, NOT SENT.** Concord never sends anything itself (external sends are a
locked sign-off seam); a human sends. Prepared for Tanish, 2026-07-20.

This is the DELTA letter: everything else from our 10 July mail was answered in
the 15 July review (thank you - the formula core is confirmed and built). Only
the items below are still open, and they are now the only things standing
between us and locking the calculation engine against your real grids.

---

**To:** Pooja (BeyondSure Finance)
**Cc:** Rashi, Deepak
**Subject:** Locking the engine - 3 one-line decisions + 2 files, and nothing else

---

Hi Pooja,

Short one. Your 15 July answers closed almost everything - the engine now
reproduces your Master Payout formula exactly, and all the review points are
built. Five items remain. Three are one-line answers, two are files. Once
these are in, we load your real grids, prove every cell to the paisa against
your own sheets, and lock.

## 1. Rounding - the one decision that blocks the lock

We have two answers on record that point in opposite directions:

- **13 July (you):** round each figure to paise - this is what is built today.
- **15 July (the review):** round only at the end - which is what your own
  Master Payout sheet actually does.

On your real rows these differ by one paisa per row, and the sign flips, so it
never washes out. We genuinely have no preference; we need ONE final answer in
writing, and we will implement it with a before/after proof against your sheet.

> **Decision 1** - Final rounding rule:
> [ (a) round only at the end - matches your sheet exactly /
>   (b) round each figure to paise - every row a partner sees foots exactly ]

## 2. Motor grid - which book is "the latest approved version"?

You told us motor rates change frequently and *"the latest approved version
will be treated as the source of truth"* - agreed, that is exactly how we have
built it. What we still need is the anchor: **which book is the latest approved
version right now?** The two May-June books we hold disagree on four motor
cells, and a few rows exist only in the 85 book.

> **Decision 2** - Name the currently-approved motor grid (book + date), or
> put the four diverging cells on the meeting agenda. Motor stays safely on
> hold until then - nothing is paid on a guess.

## 3. Reconciliation tolerance - how close is "the same premium"?

When we match your premium figure against the insurer's statement, what
difference still counts as a match? Today we require an exact match (0.00).
If you want a tolerance (say, Rs. 1, or 50 paise), give us the number and it
becomes a setting your team can see and change - never a hidden default.

> **Decision 3** - Premium match tolerance: [ exact / Rs. ____ ]

## 4. The Partner Data sheet (re-request from 10 July)

Still outstanding: the partner name -> type / slab / GST / TDS mapping (the
`Partner Data` sheet, or any export of it). We load partners from your record,
never from a guess - real partner payouts cannot start without it.

## 5. One item for whoever owns the vendor system

We have built the safe intake for your vendor system's partner list: it stages
a payload, shows a human exactly what is new / matched / conflicting, and only
Finance or Admin can commit - conflicts are never applied automatically. To
finalise the field mapping we need **one real sample export** of the vendor
list (the `/api/vendors/list` response saved as a JSON file - any size, even a
handful of records). Feel free to forward this paragraph as-is.

---

## The short version - reply straight into this block

```
1. Rounding:            [ (a) round only at the end / (b) round each figure ]
2. Latest approved motor grid is:  [ book/date: ____ / discuss in meeting ]
3. Premium match tolerance:        [ exact / Rs. ____ ]
4. Partner Data sheet:             [ attached / to follow on ____ ]
5. Vendor list sample (JSON):      [ attached / forwarded to ____ ]
```

Two small leftovers from the review - whether a dash in a grid cell means 0%
or "no rate" (we currently treat it as no rate, which holds the policy rather
than paying zero), and the per-product list of hard-required fields - can ride
the same meeting; neither blocks the lock.

Thanks & regards,
TANISH
