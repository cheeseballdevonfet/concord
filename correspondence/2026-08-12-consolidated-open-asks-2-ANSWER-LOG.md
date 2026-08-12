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
| 2 | SME sub-category mapping (segment -> grid row) | ~Rs 7.06L - largest single line | OPEN |
| 3 | HDFC ERGO health five-row split rule (call offered) | ~Rs 1.50L | OPEN |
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
| 14 | Our own: BeyondSure GST state + entity name/GSTIN + HSN/SAC + payment terms | **blocks generating any July payout document** | OPEN |

### Reading the tracker

- **Item 14 is the one that blocks US**, not the client's figures: without
  the home state the payout advice cannot decide CGST+SGST vs IGST. The
  amount payable is identical either way (AUD-D3-001) - it is presentation -
  but no document should print an unverified split. Hosted already carries
  the certificate-verified `HOME_STATE_CODE=19`; local carries a marked dev
  fixture `27`, which is wrong (AUD-G1-010).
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
