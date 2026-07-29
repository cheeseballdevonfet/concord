# Draft email — final confirmations to switch Concord onto real numbers

**To:** Pooja; Deepak (cc as appropriate)
**From:** Tanish
**Subject:** Concord — the last 3 confirmations before we go live on real commission

---

Hi Pooja, Hi Deepak,

Thank you for the rounding decision — that closes the last open question on the
calculation logic itself. The engine is built, tested, and proven against your
worked examples.

We are now one short step from switching Concord off sample data and onto **real
commission numbers**. To do that safely — every figure explainable to the paise,
nothing guessed — I need a few things confirmed **in writing**. They are small,
but each one moves real money, so I would rather have your word on paper than
assume.

## What I need from you (3 items)

**1. How to store a few "long-decimal" rates.**
You confirmed earlier we should use the *exact* referral rate, not the rounded
percentage shown on the sheet — good. One wrinkle came up when we loaded the real
grids: a handful of Health rates work out to long decimals (for example
**29.1429%**), longer than the system currently stores. For those few, please
confirm **one** of:

- **(a)** round the rate itself to 4 decimal places (a tiny, one-time rounding of
  the *rate*), **or**
- **(b)** keep the full exact figure (we widen the system to hold it).

Either is fine on our side — I just need your call so the stored rate is exactly
what you intend.

**2. Which grid is currently in force.**
We have your May and June rate-grid Excel files. Before real payouts run, please
confirm in one line **which grid (which month / version) is the live one for each
product**. We have mapped what is in each file — we simply will not guess which
is the one in force.

**3. Motor rates — in this first go-live, or later?**
A few motor (OD/TP) rates differed across the grids — the ones marked
"discuss in the meeting." If you want **motor included in this first go-live**,
those need confirming. If you would rather we go live on the other products
first and fold motor in once those are settled, that is completely fine — just
let me know which you prefer.

## One more, running in parallel

To bill the **real** partners (not our test ones), we still need each partner's
**GST-registration status, partner type (Regular / SAAS), and TDS basis**. The
partner-list API you shared has names, codes and states, but not these three.
This is the same gap as the sub-broker fields I mailed about earlier, so it may
already be in motion — flagging it here so it does not get lost. It is **not** a
blocker for items 1–3; it is what lets us then run real partners through.

## What happens once you reply

The moment I have 1–3 in writing, I will:

1. Load your real rate grids into Concord,
2. Prove every computed figure **cell-by-cell to the paise** against your source
   sheets, and
3. Switch the platform onto real numbers **under your sign-off** — locked so it
   cannot silently change afterwards.

Item 4 (partner tax details) then lets us bill real partners directly.

Happy to hop on a quick call if that is faster for any of these.

Thanks again,
**Tanish**
