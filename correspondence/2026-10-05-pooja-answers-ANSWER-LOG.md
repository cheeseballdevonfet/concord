# ANSWER LOG - Pooja's two reply mails of 2026-10-05

Raw text: `2026-10-05-pooja-answers-RAW.md` (line numbers below point into
it). Mail A answers the 16-Sep mail; mail B answers the 12-Sep six.
NOTHING below is applied yet - each apply is Tanish's go (seams a / c).

| # | Ask | Her words (verbatim) | Verdict | What it means / what we do |
|---|-----|----------------------|---------|-----------------------------|
| A1 | IFFCO Tokio / Future Generali motor - Cat A (sheet) or B (book)? | "Go by the rules we have created earlier.No changes needed." (RAW:14) | ANSWERED, but not with A or B | READ AS: the grid book governs -> both stay Cat B, which is what Concord prices today; the July sheet's Cat A rate on five policies (Rs 1,506.48 more) is not followed. Nothing to apply. The reading is stated back in the reply so one line corrects it if wrong. |
| A2 | Tata AIG's two commission lines - count both? | "Consider it received. ( Lets discuss this in one one call again)" (RAW:16) | PARTIAL - yes, with a call offered | Count both lines as incoming for the policy. Needs a small recon build (today two rows for one policy hold as ambiguous - TATA-POSTINGS-1), then a re-run. It RELEASES holds, so it waits for Tanish's go. |
| A3 | Premium match - exact or allow Rs 1? | "allow upto 1 rupee." (RAW:18) | FULL | Premium tolerance 1.00 in the reconciliation config (audited append), then re-run. Supersedes the 22-Jul "match exactly". Answered in Pooja's mail, Deepak on cc. |
| A4 | Insurers with no July statement | "Keep it for review in the system. We usually hold such payouts. But if the partner is SAAS and provides us good business we release the payout for them and then reconcile the data when we receive the statement. ... Keep the Policies for review and we can give approval per partner  for hold or release (I believe we already have this feature in place)." (RAW:20) | FULL | Exactly D-70 as built: record "no statement received" -> the records HOLD -> Finance releases. The release is THEIR per-partner call, not a blanket one. The hold list gained a partner filter + select-all the same day (HOLD-PARTNER-1) so "per partner" is one act. Still to do: record no-statement for Bajaj Allianz, Zuno, Universal Sompo, Future Generali (a screen act). |
| B1 | Workman 5190094589 at 12% | "correct" (RAW:29) | FULL | Map (Tata AIG, Workman Insurance) -> Liability (All); re-price. |
| B2 | ICICI Group Mediclaim at 4%; other insurers' GMC takes the GMC/GPA/GTLI line | "yes Tata AIG and HDFC were exceptions." (RAW:31) | FULL | Map Group Mediclaim for insurers other than Tata AIG and HDFC -> the GMC / GPA / GTLI line; re-price 4016/x/100076671600. |
| B3 | Three OD policies - Net or Sheet? | "We pay on the OD amount as per policy types." (RAW:33) | ANSWERED, not with Net or Sheet | READ AS: Sheet - the OD amount, as she said on 09-Sep (C-07). She does not address the GST-inclusive evidence. Consequence, measured: Rs 742.46 more net payout across the three than on net premium (420.96 + 216.39 + 105.11). Stated back to her in the reply. Applying needs a recorded finance confirmation that lets these three past the OD-above-net guard - a small build, and it PAYS more, so it waits for the reply to land and Tanish's go. |
| B4 | 50% release - A, B or C? | "follow one rule if partner makes 30% fresh in Quarter/ Year release it  @rashi ma'am confirm it if the fresh business rule needs to be changed." (RAW:35) | NEW RULE, PENDING RASHI | None of A / B / C: one rule, 30% fresh. Conflicts with D-41 (note 9, 7.5% of the quarter, her 26-Aug "go by the grid rule"). "Quarter/ Year" is undecided. NOT applied; the build stays on D-41 until Rashi confirms. Reply asks the one remainder: quarter or year. |
| B5 | 5 lakh - (1) the FRESH policy's sum insured? (2) exactly 5,00,000 counts? | "1. elaborate on this question a little bit. 2. Yes" (RAW:37; WhatsApp 9:58 am repeats 1) | (1) ASKED BACK, (2) FULL | (2) settled: the floor is inclusive (>= 5,00,000). (1) explained in the reply as one yes/no. |
| B6 | Margin check - base or base + reward? | "Based on Rashi ma'am's statement that it differs by insurer. So please share for which insurer you are facing the challenge. Ma'am will inform us which amount to use for that insurer." (RAW:39) | ASKED BACK | It is per insurer. The list, read off the July statement files on 2026-10-05: Care (Commission + Reward + Additional Reward), Go Digit (IRDA_AMT + REWARD_AMT), Aditya Birla Health (Base + Incentive Commission Amt), IFFCO Tokio (Base + Variable Commission), Magma HDI (IRDA + Additional Commission), Raheja QBE (COMMISSION vs Paid Reward). Concord reads the TOTAL for all six today. HDFC ERGO, ICICI Lombard, Niva Bupa, Manipal Cigna, Zurich Kotak, Royal Sundaram, IndusInd and Tata AIG show no separate reward column in July. |

## Not yet answered

The 29-Sep mail (gap analysis view + the HDFC 2.8% confirm) - no reply in
this batch.

## Ready to apply on Tanish's go

1. A3 - premium tolerance Rs 1 + reconciliation re-run (local, then hosted).
2. B1 + B2 - the two SME lines + re-price those two policies.
3. A4 - record "no statement received" for the four insurers.
4. A2 - Tata both lines (small build first).
5. B3 - the three OD policies, after the reply has gone and she has not
   objected to the Rs 742 consequence.
