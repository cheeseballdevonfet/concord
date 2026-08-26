# Pooja's answers, 2026-08-25 15:10 - what they close, what they open, what they contradict

> **RECEIVED 2026-08-25 15:10** from Pooja Shedge to Tanish, cc Rashi, Deepak,
> Srinivas, Kunal, replying item-by-item to
> `2026-08-19-consolidated-queries-SENT.md`. Raw mail:
> `pooja_reply_mail_recieved_25aug2026.md`. Same day, WhatsApp:
> `pooja whatsapp text25aug2026.md` (the multi-year policy). Attachment:
> `client_data/Master payout July __to be shared for Tanish.xlsx`
> (md5 `912e9f60b681cdf8aaeb9e887c2dacfd`, 86,008 bytes).
>
> **NOTHING HAS BEEN APPLIED.** Every figure below was measured on the LOCAL
> July book (batch 8, 143 policies) and on the attachment itself, 2026-08-25.
> Hosted carries the same book less one policy (`D260866247`) and must be
> re-measured before any act runs there.
>
> **THE ATTACHMENT IS NOT THE FILE WE RAN JULY FROM, AND IT CARRIES HER OWN
> WORKING.** One sheet, 280 rows, 276 distinct policy numbers,
> Rs 51,98,490.22 net premium. We ran July from `Master Final Sheet` (252
> rows, Rs 46,25,214.34). **24 policies in this file have never been loaded**
> (Rs 5,34,450.89 of premium). And columns 39-45 are her computed rate, gross,
> GST, TDS and net payable, filled on 241 rows - the July working ask 14
> asked for, delivered as the attachment.

## The oracle result - her working against ours, before anything else

| | count |
|---|---|
| our July commission records | 143 |
| priced by us AND her rate is identical | **38** |
| of those, net payable identical to the paise | **31** (the other 7 she left uncomputed - blank gross) |
| priced by us AND her rate DIFFERS | **2** - see R-6, R-7 |
| held by us, priced by her | 77 - **74 are motor** (D-03, Deepak's hold), 3 are the D-23 / HDFC / portability rows below |
| our policy absent from her file | 0 |

31 records agreeing to the paise proves her sheet uses the same formula the
engine is frozen on (D-05): payable = premium x rate, gross = payable / 1.18,
TDS on gross, net = payable - TDS. That is independent confirmation of the
blessed formula, from her own spreadsheet.

## The seventeen asks

| # | Ask | Her answer, verbatim | Verdict | What it does |
|---|-----|----------------------|---------|--------------|
| 1 | Motor (94 policies, Rs 4.78L) | *"We will discuss this more"* | **DEFERRED** | D-03 stands. NOTE: her sheet prices **135 motor rows at 15/18/22/27/30%, Rs 1,17,611.31 net** (21 left uncomputed). When Deepak lifts the hold, this sheet is the oracle for the motor grid. |
| 2 | The latest July file + commercial details for 11 partners | (the attachment) | **ANSWERED by the file, PARTIALLY** | Every row carries `Partner Type` (SAAS / Regular / T), `GST Non GST Status`, `TDS %.`. Verified on the 24 partners our master already resolves: **SAAS = TYPE_2 and Regular = TYPE_1 on every one, 0 mismatches**, so type IS slab. For the eleven: Leaz9 / LKP / Vishal Jain / Law Accumen = Regular, GST; Mona Aswin Jain / Vishal Arora / SOUTH POINT / Finoglobin / Amar Goenka / Rajesh Thadani / Kalparuksha = Regular, **Non-GST**; TDS 2% on all. **NOT in the file:** a GSTIN or state for the four GST-registered ones; no `Partner naming` sheet; no Description / Remark column. **New unknown:** `SERNET Financial Services` (SAAS, GST, Star Health renewal Rs 38,825 at 13%) - **with no policy number**, and Star Health is not in our insurer master. |
| 3 | Which sheet - the four `final Sheet` policies | *"Deliberately out"* | **CLOSED - R-1 closed** | Verified: all 14 `final Sheet`-only policies (the 4 payable + 10 Tirupati) are ABSENT from the new file too. But the new file supersedes `Master Final Sheet` - see the re-ingest section. |
| 4 | Three portability policies (Rs 94,409) | *"we have been giving 5% to the SAAS partners for portcases. going forward we will do the same. But there should be a review of these cases before we create a final payout on Concord."* | **ANSWERED - amends D-26** | Her sheet agrees with her words: XLNC (SAAS) `37617957202600` and `B9410060` at **5%**; Abchlor (Regular) `100077229600` at **0**. Rule: portability pays 0 for Regular, **5% for SAAS**, and a SAAS portability case is REVIEWED before the final payout. Our health grid carries 0 on every PORTABILITY cell of both books, so this is a rule the grid does not express - see the act list. |
| 5 | Two HDFC ERGO health policies (Rs 88,053) | **no reply text against item 5** | **UNANSWERED in words, ANSWERED by the sheet** | Sheet: renewal `2856 2055 1857 5703 000` (25L, blank plan) at **2.8%**, net 1,623.81; portability `2856 2087 9206 0300 000` (Optima Secure, 15L) at **0**. Measured on our TYPE_1 book: **every one of the five HDFC variant rows carries RENEWAL 2.8% and PORTABILITY 0** - the variant does not change either answer. They hold today because `health_rate_row` has **no HDFC ERGO entry at all** (the five variant rows were loaded as cells and never mapped). |
| 6 | Multi-year `2800000046893900 000` (Rs 62,221) - the tenure | *"we have received the commission on the entire net premium, so we are giving it 17.5 as per the fresh grid rate."* WhatsApp: *"for 2800000046893900 000 policy we have given 17.5% for july, do the same in your sheet, as we have received the fresh rate for this policy on netpremium"* | **ANSWERED for July; CONTRADICTS D-25 as a rule** | 17.5% = our TYPE_1 cell `FRESH / SA_GTE_10L / ROW_HDFC_OPTIMA_SECURE` exactly. Her net 10,704.12 = 62,221 x 17.5% / 1.18 less 2% TDS - our formula, no division by tenure. D-25 (2026-08-11, "net premium will be divided by the tenure") is now CONTESTED for the general rule; for THIS policy the answer is full premium. **AND: our 19-Aug mail told her "We have applied that" about the tenure division. That was false - see the section below.** |
| 7 | The `15-072026` date (Rs 60,618) | *"15-07-2026"* | **CLOSED** | The cell in the new file still reads `'15-072026'` (string), so ingestion will still reject it; the correction is on record and must be applied as an audited pre-ingest fix. Her sheet prices it at 8% (Bajaj renewal <10L TYPE_1 - our cell agrees), net 4,767.25. |
| 8a | Seven health renewals - anyone 60+? | *"All price them at the normal rate."* | **CLOSED - R-2 closed for July** | Verified all seven: her rate equals ours on each (10 / 10.5 / 8 / 10 / 8 / 8 / 8). |
| 8b | The scope of the "60+ = 6%" note | *"Let's connect for this; I did not get your question"* | **DEFERRED - needs a call** | No July money rides on it now. |
| 9 | GNC Online - GST registered? | *"The partner has confirmed that they are GST registered and their GST is under process. Once it's complete, they will share the same with US."* | **CLOSED - R-3 closed** | Keep `gst_registered=True`, keep adding GST. GSTIN still pending from the partner. Her sheet: GNC ONLINE, SAAS, GST. |
| 10 | TDS 1% for the six | *"No, keep it as is. once the API has the updated TDS %, we will all follow the same going forward."* | **CLOSED - R-4 closed** | 2% stands. Her sheet: Clement Rosario at 0.02. |
| 11 | Kolkata or Mumbai GST | *"Kolkatta"* | **CLOSED - C-01 SETTLED** | Local `HOME_STATE_CODE` = 19 (id 2, active; 27 archived). D-14 recorded both instances at 19 on 2026-08-13. Nothing to change; re-read hosted before the next document run. |
| 12 | Payment terms | *"yes payable within the 30 days."* | **CLOSED - U-01 answered** | Her yes is to our example wording. Act: `PAYMENT_TERMS` = "Payable within 30 days of receipt", both instances. |
| 13 | Insurer statements | *"@Rashi Choudhary ma'am please share the commission statements..."* | **PENDING on Rashi** | |
| 14 | A July working to check against | *"I will share the file with you sometime"* | **DELIVERED by the attachment** | 241 of 280 rows computed. The oracle table above is that check. |
| 15 | `B6894857` two customer names | *"The policy number was different, but by mistake the operations team put it under the same policy number. They are different policies."* | **CLOSED - D-27 resolved** | Both rows are Tirupati, Rs 762, HELD in staging (batches 6 and 7), never became a Policy, and are absent from the new file. D-04: no payout either way. Nothing to do. |
| 16 | Cancellation and recovery | *"Recovery is done in the next cycle. If a partner has no business for 2 consecutive months, it will be recovered by a partner directly with the mutual discussion"* | **PARTIAL** | Answered: which cycle (the next), and the no-business case (direct, after two months). Not answered: the RATE / amount recovered (the whole payout, or re-priced?) and what STARTS it (a cancellation in the insurer statement? the closure sheet?). |
| 17 | 50% release for renewal-only partners | *"a) fresh policy must be of health to qualify as we are holding only health payout. b) Yes port case business can be considered under fresh in this case c) No we settle quarter to quarter so if at the end of the quarter the partner is not qualified to release the payout, we will not carry forward it next quarter."* | **PARTIAL** | Answered: health only; portability counts as fresh; no carry-forward across quarters. Not answered: the threshold (any one fresh policy, or 7.5% of quarterly business), premium vs count, and the 5 lakh sum insured. |

## What the file says that nobody asked - three live money conflicts

Each is her sheet disagreeing with either her own earlier answer or our
priced figure. None is applied. Each needs ONE confirming line.

**R-5 - the Personal Accident policy `0239922493` (Money2me, SAAS,
Rs 30,508.47).** Her sheet: rate **0.05**, gross left blank. 5% is the SME
`GMC/GPA/GTLI` combined row on the TYPE_2 book - NOT the health grid's PA row
(15%) that her 2026-08-19 WhatsApp named ("PA policy will take health Grid
PA section in the end of the Grid"). D-23 and the prepared
`scripts/s99_pa_reclassify.py` would pay **Rs 4,498.71**; her sheet implies
about **Rs 1,499.57**. **THE s99 ACT MUST NOT RUN until she picks one.**

**R-6 - Nuarch's Group Mediclaim `0239921479` (Tata AIG, Regular,
Rs 1,63,668.64).** Ours 5% (`TATA_AIG_GMC` TYPE_1, per D-16 "Tata AIG line"),
net 8,044.73 - priced and in the payable set. Hers **4%** (= `GMC_GPA_GTLI`
TYPE_1), net 6,435.78. Her sheet is internally inconsistent: Money2me's GMC
`0239922157` she prices at 6% = `TATA_AIG_GMC` TYPE_2, which IS the D-16 row.
Rs 1,608.95 rides on it.

**R-7 - Bluegrid's Professional Indemnity `4011/E/448187453/00/000` (ICICI,
Regular, Rs 30,000).** Ours 12% (`LIABILITY_ALL` CAT_A TYPE_1), net 3,538.98
- priced and in the payable set. Hers **15%**, net 4,423.73. 15% is the
TYPE_2 rate for that row, and her own sheet types Bluegrid as Regular.
Rs 884.75 rides on it.

## Also in the file, no ask attached

- **Three "Adjustment" rows (279-281)** with no policy: XLNC +719.12, Nuarch
  +1,145.00, Prithvi Money blank. Manual adjustments of some kind; nothing on
  record explains them.
- **24 policies never loaded** (see the re-ingest section): 8 motor (held by
  D-03), 1 Tirupati, and 15 payable non-motor rows - the largest being
  Bluegrid SME ICICI `4016/X/100076...` Rs 2,83,064.41 at 4% (her net
  11,130.67). Her net on the 24 sums to about Rs 31,162, of which
  Rs 12,914 is motor.
- Segments `Health-Travel` (4 rows) and `Health-PA` (1 row) are already
  mapped by `ingestion.SEGMENT_PRODUCT_OVERRIDES`; `Sme` (4 rows, all zero
  net) case-folds to SME.

## THE FALSE CLAIM IN OUR OWN 19-AUG MAIL

Ask 6 told her: *"You told us a multi-year policy counts as Fresh and the
net premium is divided by the tenure. We have applied that; what we cannot
find is the tenure itself."* Measured 2026-08-25: **nothing in
`backend/core/` handles tenure or multi-year** (0 hits for tenure /
multi-year across all non-test source), and `'Fresh Multi-Year'` is not in
`normalize._TRANSACTION_MAP`, which is exactly why the policy holds as
"Unrecognised transaction/plan type". "We have applied that" was untrue when
it was sent. It changed nothing she answered - she overrode the tenure rule
anyway - but it is on the record as a claim to the client that was not
checked against the code, and it is the class of thing `fix_proof.py` and
the dossier now exist to stop.

## THE RE-INGEST HAZARD - found while checking, not while asked

The new file is the July book. Loading it is not a simple upload:

1. **Every one of the 143 loaded policies has `customer_name = ''`.**
   Batch 8's template (`Client closure export (July 2026 headers)`, id 7)
   does not map `Customer Name`, so the staged rows and the policies carry
   none. The de-dup identity (`policy_dedup_key`) INCLUDES the customer
   name. A template that maps it would give all 252 known rows a DIFFERENT
   identity, and the front door would create **a second Policy for every
   one of them** - July doubled, silently, all of it "VALID".
2. The safe route is the SAME column map (customer name unmapped) on a
   template variant whose `sheet_name` is `Sheet1`: then the 252 known rows
   form the same key and the same content signature (partner raw spelling
   is NOT in the signature; the resolved partner id is) and stage as
   DUPLICATE, while the 24 new rows become policies. **That is a claim until
   a dry run on a sandbox copy proves it** - it is the first thing the act
   script must print.
3. Before that: the 11 unknown partners need master rows (type + GST status
   from this file; GSTIN still missing for four), or their rows stay held;
   Star Health needs an insurer row; the `15-072026` cell needs its audited
   correction; `SERNET` needs a policy number from her.

## What is needed to act, in order

1. **Nothing on the s99 PA act** until R-5 is answered. It stays prepared.
   [SUPERSEDED 2026-08-26: R-5 answered - group PA takes the SME grid
   (D-37); the s99 act is retired and refuses to run;
   `scripts/s102_gpa_sme.py` is the act.]
2. `PAYMENT_TERMS` on both instances (ask 12) - a config write, dry-run
   script, Tanish's go.
3. The one-line asks: R-5, R-6, R-7, the multi-year RULE (D-25 vs today),
   the SERNET policy number, the three adjustment rows, the HDFC variant
   definitions (or the call), the four GSTINs, and the recovery rate /
   trigger + the 50% threshold. Drafted in
   `2026-08-25-followup-asks-SENT.md`, `ask_check` run.
4. Portability-for-SAAS = 5% with review (ask 4): a rule the grid cannot
   express. The shape (a RateRule cannot see the slab; a per-book cell
   change is a grid edit; a membership refinement cannot carry a rate) is a
   design decision with a dossier, not a quick patch. Held for a plan.
5. HDFC: either the variant mapping (needs her definitions) or a resolver
   rule that resolves when every candidate cell agrees - seam (a), dossier,
   Tanish's go. Not started.
6. `Fresh Multi-Year` -> FRESH at the front door (seam (a)), which prices
   the policy at 17.5% x full premium ONLY once the HDFC row is mappable.
   Not started.
7. The re-ingest: partner masters -> insurer row -> date correction ->
   template variant -> sandbox dry run proving "252 DUPLICATE / 24 new / N
   held" -> Tanish's go -> local -> hosted, ending with export + backup.

---

## RECHECK 2026-08-25 (Tanish: "u sure on all of this?? id recheck") - what changed

Nine independent refuters re-derived all 44 numbered claims of this log
from the raw files and the read-only DB (md5 `10c35e1a06592117345342560d65bece`
before and after every one), and a tenth hunted for what the sweep never
looked at. Every figure above survived. What did NOT survive, and is
corrected here rather than silently re-worded:

**1. "24 policies never loaded" is 23 + a row whose policy number is the
literal `NA`** (row 276, XLNC motor, Rs 714, rate 0). And ALL 28 rows from
254 to 281 carry a label in the unnamed last column: **"Added in the July
file as pending/adjustments"**. Their issue dates run from 23-04-2026 to
26-06-2026 (one cell is the string `June`), with only two in July. These
are April-June policies being paid in the July cycle - the sweep called
them "never loaded" and did not say what they are. Consequences the sweep
missed: (a) nine of them already exist as Policy rows in the JUNE batches
(6/7, the `concord testing data june.xlsx` load, 210 policies, **0**
commission records ever computed), and three more sit HELD in June
staging, so a July re-ingest collides with them at the de-dup step; (b)
every grid version on the platform is effective 2026-07-01 and nothing
earlier, so a policy dated June resolved as of its own date finds **no
active version and HOLDs** - the platform cannot price a pending
earlier-month policy today under any rule; which grid month such a policy
takes is unasked (the 2026-07-11 "carry the previous month's grid forward"
answer is the MISSING-month case, not this). Logged as **U-09**; one line
added to the follow-up. Also in this block: row 272 `Top Up` (Panam,
Rs 2,317 at 10%) is a plan type the front door does not recognise.

**2. The formula claim needed a sharper statement.** Her sheet's seven
computed relations hold on 192 of 241 rows exactly as written. The other
49: **29 are motor rows priced on OD, not net premium** (Deepak's basis
matrix, D-03, held anyway), and **19 are Non-GST partners, where her
payable is premium x rate / 1.18 with no GST added back** - and that is
exactly what the frozen engine does (D-05's divisor applies to everyone;
GST is added back only for registered partners). Proof: Sampat Investment
(Non-GST) `NI5130007328`, hers 8,521.02, ours 8,521.02. So the agreement
is on every non-motor row she finished, GST and Non-GST alike; the 29 OD
rows are evidence for the motor basis, not a disagreement.

**3. The re-ingest column map in U-08 was wrong.** In the 25-Aug file the
`Partner Name` column (col 2) is the RAW spelling (`XLNC`, `LKP SECURITY
PVT LTD (PAN INDIA)`, `PIPL`), not the cleaned name `Master Final Sheet`
carried under that header. Template 7's `partner <- 'Partner Name'` would
therefore leave 15 rows of ALREADY-KNOWN partners UNRESOLVED (11 of them
XLNC, including both SAAS portability policies). The variant must map
`partner <- 'Partner Name Cleaned'` (col 1) and still needs aliases for
`XLNC` (3 rows) and `Tirupati`. The dry run decides; U-08 corrected.

**4. D-29 over-claimed.** "0 mismatches" compared SLAB only. Comparing GST
status too: **one mismatch - MMPL - Naman Pansari is `gst_registered=True`
in our master (no GSTIN) and `Non-GST` on both her rows** (motor, held).
Logged as R-8. Also the count: 26 distinct cleaned names resolve to 21
partner ids, not "24 partners".

**5. BIKI BANERJEE is CONTESTED, not settled.** The 19-Aug draft dropped it
because her 2026-08-11 reply said "correct" to "Tirupati and the Biki
Banerjee employee business carry no partner payout". Her 25-Aug sheet
types BIKI BANERJEE `Regular / Non-GST` and prices two motor policies at
15% (`D267747964` net 893.83, `6206567651 00 00` net 844.13 - Rs 1,737.96).
Both are HELD locally as an unresolved partner. Logged as **C-05**, asked
in the follow-up as one line.

**6. Column 28 `Partner Name.` is the payee-naming column** - it differs
from the cleaned name on 19 rows and carries the LEGAL payee: `Swapnil
Pradeep Shah HUF - Finoglobin Financial Services`, `Sandeep Indrakant
Gandhi HUF - Mega Financial Services`, `Kalpavruksh Financial Services(GM
finance)`, `Leaz9 - Examinous`, `Amar Goenka - Komal Goenka`. "No Partner
naming sheet" was true; "the naming is not in the file" was not. The payee
name on a payout advice and the TDS deductee identity (HUF vs individual)
come from this column.

**7. Smaller corrections.** Item 14 also states a process fact the sweep
dropped: *"the workings for commission are done by the 22nd of the
month"* - the client's cut-off. Ask 14 is "carried by the attachment on
241 rows", not "delivered" - her sentence still promises a working. The
plain spelling `Leaz9` does not occur (`LEAZ9` and `Leaz9 - Examinous`
do). SERNET's TDS cell is blank; one of Clement Rosario's two rows has a
blank TDS cell. The answer-index line numbers for the 25-Aug mail were
off by one to two lines and are corrected. 4,498.71 is the s99 dry-run
prediction, not a stored figure - the local record is HOLD / None.

Nothing above changes a verdict on the seventeen asks or the three
contested figures R-5/R-6/R-7.
