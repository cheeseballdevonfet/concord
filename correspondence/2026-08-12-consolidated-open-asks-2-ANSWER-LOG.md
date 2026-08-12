# The 13 remaining asks (2026-08-12 mail) - RUNNING ANSWER LOG

**Status: OPEN / receiving.** This logs answers as they arrive against
`2026-08-12-consolidated-open-asks-2-SENT.md` (sent to Pooja, Cc Rashi and
Deepak, on 2026-08-12). Tanish expects answers shortly. Answers have
historically arrived piecemeal over WhatsApp and mail rather than as one
reply, so this file is the running record - the convention used by
`2026-08-11-consolidated-open-asks-ANSWER-LOG.md`,
`2026-07-15-domain-review-ANSWER-LOG.md` and `BLESS-signoff-ANSWER-LOG.md`.

Logging is not a code change and crosses no seam. **Recording an answer here
does NOT apply it** - every master-data correction and every grid/name
mapping is a separate, explicitly signed-off act (seam (c), real partner
data; seam (a) where a rate is involved).

---

## The tracker

Nothing received yet. Update the State column IN PLACE as answers land, and
append a dated `## Answer N` section below carrying the verbatim text and
what it settles.

| # | Ask | Blocks | State |
|---|-----|--------|-------|
| 1 | Commercial details (type / GST / TDS / slab) for 10 new partners | ~Rs 2.80L July premium | OPEN |
| 2 | SME sub-category mapping (segment -> grid row) | Rs 7,06,400.94 - largest single line | OPEN - **RE-ASKED 08-12, our original wording was WRONG** (see below) |
| 3 | HDFC ERGO health five-row split rule (call offered) | Rs 1,50,274.00 | OPEN - RE-ASKED 08-12, narrowed to 2 axes + 3 policies |
| 4 | Motor - held by Deepak's own decision | ~Rs 8.38L | OPEN (no action owed by us) |
| 5 | Zero rate on portability - pay zero, or HOLD the policy? | 3 July rows, Rs 94,409 premium | OPEN |
| 6 | Multi-year policy tenure - one number for `2800000046893900 000` | 1 policy, Rs 62,221 | OPEN |
| 7 | Customer age for the PSU health policies (SBI / New India / United) | the PSU health block | OPEN |
| 8 | National Insurance - which grid row? | National Insurance policies | OPEN |
| 9 | "Up to 10 Cr" - is exactly 10 Cr included? | boundary rows only | OPEN |
| 10 | GSTIN + registered state for Arya Chanakya and Clement Rosario; the other four unconfirmed | document presentation, not amounts | OPEN |
| 11 | `Kalparuksha (GM Finance)` = `Kalpavruksh Financial Services`? | 1 partner spelling | OPEN |
| 12 | Policy B6894857 carries two customer names - one policy or two? | AUD-C3-002 | OPEN |
| 13 | `Flexasst` - still unidentified | none (no July business) | OPEN |
| 14 | Our own: HSN/SAC + payment terms + which entity name to print | **blocks generating any July payout document** | OPEN - NARROWED + CHASED (see below) |

### 2026-08-12 - Pooja pushed back on items 2 and 3, and on item 2 she was right

Verbatim (WhatsApp, 12:22 + 12:26): *"from this 'Could you send the mapping -
which segment value corresponds to which SME grid row? ...' what do you
actually want"* and *"The grid splits HDFC ERGO across five rows ... Let me
know what info you wnat from me so that we can close this asap"*.

**Item 2 as sent was unanswerable.** It asked which *segment value* maps to
which SME row. Verified first-hand against the loaded July cycle this
session: `Policy.segment` is the EMPTY STRING on all 9 SME rows, so there
were no segment values to map. She looked at her own file and could not see
what we meant. The re-ask is per-policy (which SME line is each of the 9)
plus one forward-looking question (which column will carry it next month).

**Part of item 2 was never hers.** The `sme_insurer_category` membership
table (16 entries) is keyed on the rate book's SHORT spellings ('Tata Aig',
'ICICI', 'Hdfc') while policies carry the master's canonical long names - a
name-spelling gap we close ourselves via `grid_membership.add_alias` /
`map_grid_names`, exactly the s64/s90 class. Only **IndusInd** and **Care
Health** are genuinely absent from that table; those two are the only
category question put to her.

**Item 3 narrowed.** The five HDFC ERGO rows split on three axes; `plan_name`
in the closure file already gives us Optima-Secure-or-not. Only *preferred*
and *deductible* are unknown. Re-asked as those two axes, with the option of
just naming the row for the 3 July policies. Rate spread 8-21 percent, so it
stays HELD until answered - never guessed.

Re-ask sent to Pooja 2026-08-12:
`correspondence/2026-08-12-sme-hdfc-clarification-SENT.md`.

### ATTRIBUTION - UNRESOLVED, do not harden

Item 14's answers (SAC 9983; *"Insurance payout will be from shrigoda
insurance brokers limited mumbai gst 27ABHCS7367M1ZI"*) came back on
WhatsApp the same morning. The item-14 NUDGE is recorded as sent to **Deepak**
(WORKLOG s93 follow-on 6, Tanish verbatim "to deepak"), but Tanish has since
said of the SME/HDFC messages "it was answered by pooja". Whether item 14 was
answered by Deepak or by Pooja is **NOT established** and is deliberately not
recorded either way here. It matters because:

- the answer is a finance answer whose provenance rides an audited outbound
  record (AUD-G4-001), and
- if it was Pooja, then the SAME person gave two contradictory GST answers
  five days apart: `19ABHCS7367M1ZF` Kolkata (2026-08-05 21:25, with the
  certificate) and `27ABHCS7367M1ZI` Mumbai (2026-08-12). Same PAN
  `ABHCS7367M`, two live registrations.

Either way the config is NOT changed on this yet - see item 14 below.

### Reading the tracker

- **Item 14 is the one that blocks US**, not the client's figures - and it
  was NARROWED on 2026-08-12, because as sent it re-asked a settled answer.

  **The GST STATE was already answered** (Pooja, WhatsApp 2026-08-05 21:25
  "kolkatta GST" + the certificate the same minute; GSTIN
  `19ABHCS7367M1ZF`, prefix 19 = West Bengal). It should never have been in
  the mail. Do NOT ask it again - and note the nudge below says so
  explicitly, so nobody hunts for an answer they already gave.
  Hosted has carried `HOME_STATE_CODE=19` since runbook act 5; **local was
  corrected from the dev-fixture `27` on 2026-08-12** (s93 follow-on 5,
  audited id=1947), so both instances now agree.

  **What is genuinely still owed** - unset on BOTH instances since
  2026-07-22 (AUD-D3-001):
  1. `HSN_SAC_CODE`
  2. `PAYMENT_TERMS`
  3. Which entity name the documents print. The certificate's legal name is
     **SHRIGODA INSURANCE BROKERS LIMITED**, not BeyondSure - a question
     never put to them until now, and one worth settling before 72 partners
     receive a document carrying the wrong entity.

  **CHASED 2026-08-12** by WhatsApp direct to Deepak Sir:
  `correspondence/2026-08-12-document-fields-whatsapp-SENT.md`.
- **Item 5 is the one that changes platform behaviour.** The zero rows
  compute and display correctly today and are now flagged loudly on the
  payout sheet and the approval screen (s92, AUD-B4-001). What is open is
  the RULE: whether such a row should pay zero or route to HOLD. Until she
  answers, the platform informs and does not decide.
- **Items 2 and 3 are the two worth a call** - both were offered as calls in
  the mail.

---

## Answers

*(none yet - append `## Answer 1 - item N, <date>, <channel>` sections here
as they arrive, carrying the verbatim text both ways)*
