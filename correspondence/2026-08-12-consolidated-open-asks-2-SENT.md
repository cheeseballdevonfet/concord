# MAIL - the 13 remaining asks for the July payout run (follow-up)

- STATUS: SENT 2026-08-12 by Tanish from his own mail - confirmed
  in-session, verbatim: "May is sent right now" (voice transcription of
  "mail is sent right now"; WORKLOG s93). Filename, header, outbound
  record and ledger updated together in one commit (AUD-G4-001: the
  signals must never disagree).
- To: Pooja Shedge; Cc: Rashi, Deepak (item 4 is Deepak's, item 14 rides
  to Sir)
- Authored s92 (2026-08-12) from the banked list in
  `correspondence/2026-08-11-consolidated-open-asks-ANSWER-LOG.md`.
- ANSWERS EXPECTED SHORTLY (Tanish, same message). The receiving file is
  `correspondence/2026-08-12-consolidated-open-asks-2-ANSWER-LOG.md` -
  log each answer THERE as it lands; this file records what was ASKED and
  is not edited again.
- WHY THIS MAIL, in three facts:
  1. Items 1-10 were already sent on 2026-08-11 and were still unanswered
     at send time. Pooja's reply covered items 1-27 of that list; these
     are the remainders she did not reach, plus 3 new ones (11, 12, 13).
     So this is a FOLLOW-UP, not a fresh ask - and it is worded that way.
  2. Items are ordered by MONEY, not by topic. The first four are worth
     Rs 19.9 lakh of July premium between them; the rest are small.
  3. Nothing here re-asks a settled answer. Every question she has
     already answered is deliberately absent (the register in
     `docs/audit-2026-08/OPEN_QUESTIONS.md` is the source).
- SEAM (b): the send was Tanish's own act from his own mail client. The
  platform dispatched nothing - no send path exists.

---

**To:** Pooja Shedge
**Cc:** Rashi, Deepak
**Subject:** Follow-up - the remaining items for the July payout run

---

Hi Pooja,

Thank you for the detailed reply and the three files - that closed most of
what was pending, and we have loaded the July book and run the calculation on
our side.

A short status so the questions below have context: of the July book, we can
currently price **35 policies**. The rest are waiting on the points below,
plus Motor, which is on hold by Deepak's own decision.

Listed biggest-impact first. Items 1-10 are the ones from my 11 August list
that your reply did not reach; 11-13 are new.

---

## The four that hold up the most money

**1. Commercial details for the new partners** *(approx. Rs 2.8 lakh of July
premium)*

Ten partner names in the July book are not in our system yet:
LKP, Leaz9, Mona Aswin Jain, Vishal Arora, Vishal Jain, SOUTH POINT,
Law Accumen, Amar Goenka, Rajesh Thadani, Finoglobin Financial Services.

For each we need four things before we can pay them:

| | |
|---|---|
| Partner type | Regular or SAAS |
| GST registered | Yes / No |
| TDS rate | 1% or 2% |
| Payout slab | which slab applies |

We have their **spellings** from your file - it is only these four commercial
values that are missing, and they do not appear in the file, the mapping
workbook, or the API. Their policies stay on hold until we have them.

**2. SME - which sub-category does each policy belong to?** *(approx. Rs 7.06
lakh - the single largest line)*

The SME grid prices by sub-category (Fire, Marine, Jewellers Block, CAR/EAR,
CPM and so on), but the closure file gives us only "SME" as the segment. We
cannot tell which grid row a policy belongs to, so every SME policy is
currently held.

Could you send the mapping - which segment value corresponds to which SME
grid row? If a single segment can map to more than one row, please tell us
what decides it.

**3. HDFC ERGO health - the row rule** *(approx. Rs 1.5 lakh)*

You offered a call on this one, which is probably the fastest way to close
it. The grid splits HDFC ERGO across five rows (Optima Secure or not,
preferred or not, deductible or not), and we can only currently identify the
first of those three from the file. Happy to take that call whenever suits
you.

**4. Motor** *(approx. Rs 8.38 lakh, for Deepak)*

Understood that this is on hold by your side. Flagging only so the number is
visible - it is the largest single block in the July book. No action needed
from us until you say so.

---

## Two that affect the figures we produce

**5. A zero rate on portability - pay zero, or hold the policy?**

Three July policies land on a grid cell whose rate is **0%**, so they compute
a payout of exactly nothing on Rs 94,409 of premium.

Your earlier answer said portability pays 0 by rule, which we have applied.
The remaining question is what the system should DO with such a row: pay it
as a zero, or hold it for someone to look at? The two produce different
outcomes, so we would rather have it in writing than assume.

**6. The multi-year policy - what is its tenure?**

You said a multi-year policy counts as Fresh and the premium is divided by
the tenure. We have applied the first half, but the tenure itself is not in
the file - the PT and PPT columns are empty on all 252 rows, and there is no
remark column.

It is **one number for one policy**: `2800000046893900 000`, HDFC ERGO Optima
Secure Plus, Rs 62,221.

Until we have it we are holding the policy rather than paying it at a
one-year rate, which would overpay.

---

## Five smaller confirmations

**7. Customer age for the PSU health policies.** SBI, New India and United
price health by the customer's age band, and no closure file has ever carried
an age. Either the file starts including it, or we would need a flat rate for
those policies that does not depend on age.

**8. National Insurance - which grid row?** You mentioned it was added to the
PSU companies. In the grid we load, that row is labelled "SBI, New India,
United" and does not include National. Should National be paid at that row's
rate?

**9. "Up to 10 Cr" - is exactly 10 Cr included?** You confirmed the 500 Cr
boundary; this is the same question for the 10 Cr one.

**10. GST details for the two confirmed partners.** You confirmed Arya
Chanakya Securities and Clement Rosario are GST-registered. To print their
payout documents we also need their **GSTIN and registered state**. And the
other four from that list are still unconfirmed.

**11. `Kalparuksha (GM Finance)` - is this `Kalpavruksh Financial Services`?**
The spelling differs (Kalpa-**ruksha** in the July file, Kalpa-**vruksh** in
our records). We have deliberately not linked them without your confirmation.

**12. Policy B6894857 carries two customer names.** Is that one policy or two?

**13. `Flexasst`** - still unidentified from the earlier list. No July
business, so it is not urgent.

---

## And one from our side

**14. Which state is BeyondSure registered in for GST?**

This is for us, not a partner. It decides whether the payout documents show
CGST + SGST or IGST. The amount payable is identical either way - it only
affects how the tax is presented on the document.

Along with this, whenever Sir has a moment: the **entity name and GSTIN** to
print, and the **HSN/SAC code and payment terms** line.

---

Happy to jump on a call for any of these - particularly the SME mapping and
HDFC, which are the two biggest.

Thanks,

**TANISH**
