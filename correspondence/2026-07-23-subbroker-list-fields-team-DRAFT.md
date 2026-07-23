# Sub-broker list - 3 things we need before we can pay from it

**To:** Finance / Ops team
**From:** Tanish
**Re:** `Sub_Brokers_List_23-07-2026` - the 72 sub-brokers
**Date:** 2026-07-23
**Status:** SENT by Tanish, 2026-07-23 (human email to Finance / Ops; Concord sent nothing - the human-sends rule held). Answers, when they arrive, go into a dated ANSWER-LOG file alongside this one, per the correspondence convention.

---

Thanks for the sub-broker list - it's the full 72 and richer than the API
(names, org, short code, PAN, GSTIN, bank, agreement date, business category).

We can load their **identity** straight away. But three fields that decide
**money** aren't clean in the sheet yet. We deliberately do NOT guess these -
a wrong value silently corrupts a payout (wrong GST split, wrong TDS), which is
the one thing the platform is built to never do. So a partner from this sheet
stays **blocked from payout** until we hear back on the three below.

---

## 1. GST registration - is a blank GSTIN "not registered"?

The sheet has a **GSTIN** column, filled for **51 of 72**; **21 are blank**.

> **Decision needed:** Does a **blank GSTIN mean the partner is NOT
> GST-registered**? Or could it just be "not captured yet"?

- If **blank = not registered**, we can set GST status automatically for all 72.
- If it's just "not captured", we'll hold those 21 until the number arrives.

*(Why it matters: GST-registered vs not decides whether GST is added back on the
payout and whether the advice shows CGST+SGST vs IGST.)*

---

## 2. "Business Category" - is it the tier, or the partner type?

The sheet has a **Business Category** column: **General / Silver / Gold /
Platinum**.

Our system separately needs a **partner type** which today is
**"current" vs "SaaS"** (how the partner is billed) - a different thing from a
Gold/Silver/Platinum tier.

> **Decision needed:** Is "Business Category" (a) the **commission tier/slab**,
> (b) our **partner type** (current vs SaaS), or (c) something else? And where
> does the **partner type** for each of the 72 come from?

*(Why it matters: partner type is one of the three fields required to create a
payable partner. Business Category looks like a tier, not the type - so we may
still be missing the type.)*

---

## 3. TDS basis - Organisation vs Individual - what's the source?

TDS is **2% for organisations, 1% for individuals** (your rule, 2026-07-13).
The sheet has **no TDS/entity-type column**. It does have **Company PAN**
(filled 51/72) and First/Last name.

> **Decision needed:** How do we determine **Organisation vs Individual** per
> partner? Is there a column/source we should use, or is
> **"has a Company PAN / GSTIN => Organisation"** a rule you're comfortable
> with?

*(Why it matters: this sets the TDS rate. We won't infer it from name shape
without your sign-off.)*

---

## One more, to confirm the plan

> **Confirm:** Is **this spreadsheet** the source of record we should **load the
> 72 partners from** (identity now, money fields once 1-3 are answered)? Or does
> the earlier partner API stay the source and this is a one-off reference?

Once we have 1-3, loading the 72 is a quick, controlled step - identity fills
immediately, and any partner still missing a money field simply stays on hold
(surfaced, never guessed) rather than blocking the rest.

Thanks,
TANISH
