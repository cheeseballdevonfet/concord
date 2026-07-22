# Finance replies - 2026-07-22 (ANSWER LOG)

Two mails from Deepak Choudhary, received 2026-07-22.

* **Mail A** - the reply block to the 2026-07-21 progress update
  (`2026-07-21-project-progress-update-DRAFT.md`, SENT 21 July): all 8 asks
  answered.
* **Mail B** - a referral-grid / engine-configuration follow-up.

This file is the durable record of what was ANSWERED, what each answer
changes, and what is still owed. It is a log, not an instruction: anything
touching the engine still needs a seam-(a) sign-off from Tanish.

---

## 1. Mail A - the eight asks

| # | Ask | Answer | Disposition |
|---|-----|--------|-------------|
| 1 | Rounding rule | **(a) round only at the end** | **CONFLICT - see 3.1.** Not acted on. |
| 2 | Approved motor grid | discuss in meeting (four diverging cells) | D-2 still OPEN; motor stays held |
| 3 | Premium tolerance | **exact** | **D-4 CLOSED.** Already the shipped default (0 = exact). No code change. |
| 4 | Partner Data sheet | to follow **24 July** | Still owed |
| 5 | Vendor list sample | forwarded to Srinivas | **A-1 still owed** - no sample on disk |
| 6 | Next-phase priority | **cancellation clawback** first (unlocks Recovery) | Recorded; E6 is rule-blocked - see 3.2 |
| 7 | GST split + instrument | partner-state list "attached"; instrument = **payout advice**; logo by EOD | **BUILT this session** (session 47) |
| 8 | Invoice template role | **(c) reference only**; filled sample to follow | **CLOSED.** Nothing built on the template |

### 1.1 What ask 7 unblocked (and what was built)

Two distinct confirmations arrived in one line:

* **The instrument is a PAYOUT ADVICE** - not a tax invoice, not a credit
  note. This is a presentation + legal-character decision only; the figures
  the document carries are unchanged and the money path is untouched.
* **Inter-state partners exist**, so IGST @18% is in scope where the earlier
  document assumed intra-state CGST+SGST @9+9 for everyone.

Both landed in session 47 (WORKLOG). The second one carried a subtlety worth
recording: the platform now resolves a place of supply from BOTH states (ours
and the partner's) and has a genuine THIRD outcome - **unknown** - which
withholds the CGST/SGST-vs-IGST split loudly rather than assuming it. The GST
amount and the net payable are identical either way (18% is 18%); only the
attribution is withheld. Every partner sits in that unknown state until the
partner-state list is actually loaded.

### 1.2 Attachments referenced but NOT received

`client_data/` is unchanged since 21 July. As of this log, the following are
referenced in the mails as sent/attached but are not on disk:

1. The **partner list with registered states** (ask 7).
2. A **filled invoice sample** (ask 8).
3. The **BeyondSure logo file** ("by end of day", ask 7).
4. Kunal's **updated BMS Pay Health + Motor rates** (Mail B).

Items 1 and 3 are what stand between the payout advice and a complete,
correct document today.

---

## 2. Mail B - referral grids and engine configuration

Content, as stated in the mail:

* Pooja previously shared responses to the Section-1 blockers, including the
  Type 1 (Regular) / Type 2 (SAAS) mapping, the motor premium basis, and
  rounding. **Held already** - `2026-07-11-finance-reply-blockers-ANSWER-LOG.md`.
* Rashi approved the **85% referral grid** shared 6 July.
* For the commitment-based **BMS Pay** grids, **Kunal** supplied updated
  **Health and Motor** rates based on fresh business volume; **Life** stays on
  the original grids.
* Request: integrate these so cell-by-cell verification against the Master
  Payout figures can proceed.

### 2.1 Findings

* **"BMS Pay" is new.** The term appears nowhere in the repository or in any
  prior correspondence. So is the notion of a *commitment-based* grid keyed to
  business volume.
* **Structurally it fits.** The D2 grid model already selects a grid version by
  product + **slab**, and slab assignments are effective-dated. A commitment
  grid is therefore a slab with its own dated grid version - no model change
  implied. What we lack is the rates themselves.
* **It is a re-versioning question, not just a load.** "Updated based on fresh
  business volume" implies these rates change on a cadence. Whether a volume
  change re-dates a grid version (and who authorises that) is unanswered.
* **Mail B and Mail A disagree on motor.** Mail B reads as though the grids are
  settled and verification can start; Mail A (same sender, same day) answers
  the approved-motor-grid ask with "discuss in meeting". Mail A governs: the
  motor half of the bless sprint stays gated on D-2.

---

## 3. Open items after these mails

### 3.1 D-1 ROUNDING - now a documented contradiction (seam a)

| Source | Instruction |
|--------|-------------|
| Pooja, 2026-07-13 | round **each figure** to paise - and this is what the engine does today (GAP-S1i) |
| Deepak, 2026-07-22 (Mail A) | round **only at the end**, "consistent with the Master Payout sheet reviewed on 15 July" |

They differ by one paisa per row. Deepak's answer is the later instruction and
is grounded in the sheet itself, which argues for it - but it reverses a rule
Finance approved in writing nine days earlier, and it is a change to blessed
calculation logic. **Nothing has been changed.** This needs Pooja's explicit
concurrence and a seam-(a) sign-off before any engine edit, and the edit lands
RED->GREEN against the golden fixtures in one commit.

### 3.2 Clawback is the stated priority but is rule-blocked

Ask 6 named cancellation clawback first. E6 today has no written rule, no data
model, sits behind seam (a), and depends on E7's cross-period primitive. The
productive next step is a rules questionnaire, not code - at minimum: what
event triggers a clawback, at what rate, recovered against which cycle, and
what happens when the partner has already been paid.

### 3.3 Still owed

* **D-2** - which motor grid book is approved (meeting).
* **A-1** - one real `/api/vendors/list` sample payload.
* **Partner Data sheet** - promised 24 July.
* The four attachments listed in 1.2.
* Finance values for the three document-config keys: BeyondSure's own GST
  state, the HSN/SAC for the referral-fee line, and the payment-terms wording.
  All three are unset in code and print "Not on record" until supplied - by
  design, since none of them can be safely guessed.
