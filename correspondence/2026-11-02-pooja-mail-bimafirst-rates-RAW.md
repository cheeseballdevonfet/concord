# Pooja, mail, 2026-11-02 13:27 - Bimafirst rate comparison

Source: Gmail screenshot, transcribed by Claude on 2026-11-02, shared by Tanish.
Subject: "Comparison for the Partners' Commission Rates."
From: Pooja Shedge. To: Tanish, Rashi, Deepak. Attachments, in
`client_data/comparisonforthepartnerscommissionrates_/`: "Commercial Health
Payout & Profit_Loss Analysis.pdf" (md5 9209fd45), "Commercial Payout &
Profit_Loss Analysis.pdf" (2fb1060d), "To Be shared Grids individual SAAS
29_10_26.zip" (634703a2). Nothing was sent by the platform.

## The mail, transcribed

> Hi Tanish,
>
> Please find the analysis shared by our partner, Bimafirst, wherein they have compared the rates we currently offer against those received from other insurance brokers for their preferred insurance companies.
>
> We currently offer Bimafirst 85% of the commission received by us. We need to analyse the following:
>
> - Compare the rates demanded by Bimafirst against our existing incoming insurer commission grids.
> - Identify whether we can match the rates offered by other brokers for their preferred insurance companies.
> - Calculate the additional commission percentage we would be sacrificing (burning) if we match their requested rates, compared to our current 85% payout structure.
> - Highlight insurer-wise and product-wise differences wherever we are unable to match their expectations.
>
> I have shared the Partner Analysis sheet shared by the partner for the comparison, along with a ZIP file containing our existing incoming commission grids for reference.
>
> Kindly review and help us with this analysis.
>
> Regards,

## Read (checked 2026-11-02 against the files; hosted not read)

**The zip is not incoming grids.** Its four PDFs are titled "Partner ... Grid":
what BeyondSure pays out. The No Commitment column is the 85% book rounded (4W
OD 18.21 to 18.0, Manipal Cigna 29.14 to 29.0, ICICI 26.11 to 26.0), and the
Rs 2L, 5L and 10L columns are that rate times 1.15, 1.30 and 1.45. These look
like the commitment grids Kunal supplied (2026-07-22, BMS Pay), never given to
Concord. Concord has no commitment slab: it pays the 70 or 85 book.

**Implied incoming.** 85% of what we receive gives 4W OD 21.43 (15 / 0.70 = 18.21
/ 0.85). The Rs 5L column pays 23.4, 109% of that; Rs 10L pays 122%. So either
real incoming is higher than the books imply, or those slabs pay out more than
comes in. Only real incoming settles it. On disk: Shriram's July circular and
some October insurer grids, not a full set.

**Bimafirst's sheets compare against the Rs 5L column,** not what they are paid
today. That slab is measured per insurer or insurer block, per month, on Fresh,
with conditions (Health 20%, Motor 20%, Pocket 10% of the book; 30:70 Fresh mix).

**Errors in their sheets, against the same grid:**
- HDFC Non-Pref shown at 27.3%. The grid's Non-Preferred rows are single rates,
  13 to 17%. Their only health "gain" (+Rs 49,000 to 61,500) is not there.
- Care shown at 22.1 to 23.4%. Care's row at Rs 5L is 15.6%.
- Star at 7.5L SI shown at 23.4%. Below Rs 10L SI the column is 18.7%.
- Galaxy Health: not on the grid. PCV 3W ICICI / Digit: no such row; the grid has
  Shriram and Royal Sundaram only.
- Motor: all seven lines disagree between their two tables (2W TP 60.5% against
  Rs 2,50,000, which is 50%; School Bus 73% against 68%).
- Motor shows Cat A only. Cat B at Rs 5L is 14.3% OD and 2.6% TP.

**Not known:** whether their percentages include GST (ours do: note 19) and
whether they are on net or OD premium.

## Measured on hosted, 2026-11-02 (Tanish's go, read-only)

142 July records with an insurer commission read; no statement of a later month
is matched yet. Commission is ex-GST; x 1.18 gives the GST-inclusive figure our
grids quote. Reads follow D-80, so Aditya Birla and Go Digit are BASE only and
understate what those insurers pay in total.

**Share paid out, ex-GST both sides:** Type 2 (85%) 75.3% of incoming, 79
policies. Type 1 (70%) 54.4%, 63 policies. So at this mix the Rs 5L column
(x 1.30) pays about 98% of incoming, and Rs 10L (x 1.45) about 109%.

**Bimafirst's business in Concord:** July 1 policy, Rs 15,387. August 5, Rs
16,161, not consolidated. September 3, Rs 15,500, not consolidated. Rs 5L is per
insurer, per month, so no slab is near; the No Commitment column applies.

**Incoming, GST-inclusive, against their ask:**
- Care 15.0 (3 fresh), ask 26 to 28. Aditya Birla 15.0 base (2), ask 31. Niva
  Bupa 25.0 (1), ask 31 to 33.
- 4W OD and packages: Tata 21 to 32, ICICI 23, Go Digit 23 to 25, HDFC 25 to 30,
  Kotak 27 to 30, IndusInd 32, Royal 34 to 37, ask 26.5.
- 2W OD, on net: Go Digit 27, ICICI 33, HDFC and IndusInd 35, Tata 39, ask 59.5.
- 2W TP, on net: ICICI 8, Go Digit 27, Tata 56, ask 60.5.

CORRECTED the same day. The first cut, told to Tanish, had ICICI 2W OD at 61: OD
amounts are blank on some of those policies, which inflated it. The sheet's
second read uses net premium for OD-only policies, OD only where it is on file,
and drops any policy whose premium differs from the statement. The per-line
figures are in `client_data/outbox/Bimafirst rate comparison 2026-11-02.xlsx`.

**No statement data:** Star, Galaxy, health for Magma, Royal, Future; 4W TP,
School Bus, 3-wheelers. HDFC health is one policy and not usable.
