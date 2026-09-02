# Concord status mail - where July stands, and what is open

> **STATUS: SENT 2026-08-15 by Tanish**, from his own mail - a human send, so
> seam (b) (the PLATFORM dispatching things) remains untouched. Recipients
> CORRECTED 2026-09-02 from Tanish's screenshot of the sent mail (transcribed
> from screenshot, rule 9): sent Sat 2026-08-15 16:40 IST to Pooja, Deepak,
> Rashi, Kunal, Srinivas (all on the To line). The draft's suggestion was
> Pooja, cc Rashi and Deepak - CORRECT
> THIS LINE if they differed. The send state's single home is
> `docs/WORKLOG.md` section 2; this line is a pointer, not a second source.
>
> **EVERY FIGURE WAS MEASURED ON THE LIVE HOSTED DATABASE, 2026-08-15** - not
> on local, and not recalled. The client book is hosted ingestion batch 11:
> `252 rows / Rs 46,25,214.33`. The other two July batches on that instance
> are SYNTHETIC test rows (`Unheard Insurer Ltd`, `Bluepeak Ergo Health`) and
> produced 0 commission records; **not one of their numbers is in this mail.**
> Re-measure with the hosted pass in the s98 follow-on 20 ledger entry if the
> book is re-loaded.
>
> **LOCAL AND HOSTED DISAGREE BY ONE POLICY, and hosted is the one quoted.**
> `D260866247` (Go Digit motor, Rs 9,817, MMPL - Naman Pansari) has a record
> locally and not on hosted, because that partner resolves against a
> fixture-era master row locally and is unresolved on the live instance. So
> local reads 143 records / 95 motor while hosted reads 142 / 94. The mail
> uses the LIVE numbers, which also keeps it consistent with the 94-policy /
> Rs 4,78,414.30 figure already sent on 2026-08-14. MMPL is therefore in the
> partner-names list below, correctly.
>
> **F-7 HAS LANDED AND THE BODY BELOW IS THE POST-F-7 STATE.** Verified on
> hosted 2026-08-15 10:22 UTC: `B6366274` is `product=TRAVEL`,
> `status=CALCULATED`, rate 12.0000, net Rs 98.38, hold_reason empty;
> `AuditLog` carries `POLICY_PRODUCT_RECLASSIFIED` (10:09) then
> `calc_run_executed` (10:22, `scope=142 held=102`).
>
> **FOUR numbers moved when it landed, not three.** I predicted three and
> named them; the fourth is on me, and it is written here so the next reader
> does not have to rediscover it:
>
> | line | before F-7 | now | predicted? |
> |---|---|---|---|
> | policies ready to pay | 39 | 40 | yes |
> | amount | Rs 1,40,869.52 | Rs 1,40,967.90 | yes, to the paise |
> | held | 103 | 102 | yes |
> | **partners** | 14 | **15** | **NO - missed** |
>
> Why the partner count moved: `B6366274`'s partner is Finipm One
> Technologies Pvt Ltd, which had NO other priced July policy, so pricing
> that one row added a partner to the payable set. Arithmetic confirms it -
> one policy added and the distinct-partner count rose by exactly one, which
> is only possible if that partner was not already in the set.
>
> The six numbered items are unaffected either way: `B6366274` is not in
> them.
>
> **`B6366274` IS DELIBERATELY ABSENT.** Pooja already answered it ("It's
> Travel") on 2026-08-14. It is held on OUR pending act, not on her, so
> listing it as waiting on the client would be wrong - the same error the
> 14-Aug draft caught and removed.
>
> **Already asked separately** - repeated here only as a one-line reminder, so
> do NOT also send them as fresh messages the same day: the insurer
> statements, the GST registration, the Tata AIG GPA line, and the
> zero-premium Fire row `7700057776`. Delete any that have been answered
> between drafting and sending.
>
> **Tone check:** it reports THEIR book and asks. It does not explain how the
> platform works, does not correct anyone's terminology, and does not point
> out that any earlier answer conflicted with another.
>
> **Suggested recipients:** Pooja, cc Rashi and Deepak.

---

**Subject:** Concord - July status, and the answers we are waiting on

Hi Pooja,

A short update on where Concord has reached, and the open points from our
side. Deepak and Rashi are copied for the parts that are theirs.

## Where we have reached

The system is live and running your real data. Every screen is up - dashboard,
business closure, master payout, approvals, reconciliation, invoices, payment
ledger, reports, rate grids, mappings, partners and the audit log - and July
has been through the whole chain, from your file to an approved payout advice
and a payment recorded on the ledger.

The commission calculation, the referral grids, GST and TDS, the four-step
approval, the partner MIS and the payout advice are all built and working on
your numbers.

The one part still being built is **recovery and clawback** - what happens
when a policy cancels after a payout has already gone out. Everything else in
the agreed scope is in place.

## Your July file

| | |
|---|---|
| Rows in the file | 252 |
| Premium | Rs 46,25,214.33 |
| Became policies | 142 |
| **Approved and ready to pay** | **40 policies, Rs 1,40,967.90, across 15 partners** |
| Held, pending an answer | 102 policies |

Of the rows that did not become policies, **83 are Tirupati**
(Rs 18,48,375.07) - held with no payout, as you told us on 11 August.

## What is waiting on an answer

About two-thirds of the premium that reached pricing is priced. The rest is
held on six points. Nothing is assumed, so each simply waits.

**1. Motor - 94 policies, about Rs 4.78 lakh of premium.** By far the largest
block, on hold as Deepak asked. Sir, whenever you would like to take up the
motor grid, we are ready from our side.

**2. Three health policies where the grid rate reads zero** - about Rs 94,000
of premium. Policies `100077229600` (ICICI Lombard), `37617957202600` (Niva
Bupa) and `B9410060` (Care Health), all portability at the 10 lakh and above
band. Should they pay nothing, or is there a rate we should apply?

**3. Two HDFC ERGO health policies** - about Rs 88,000 of premium. Policies
`2856 2055 1857 5703 000` and `2856 2087 9206 0300 000`. Which row of the
health grid should HDFC ERGO take?

**4. One policy marked "Fresh Multi-Year" - Rs 62,221.** Policy
`2800000046893900 000`, HDFC ERGO. Should a multi-year fresh policy be treated
as fresh, or does it work differently?

**5. Thirteen partner names in the file that we do not have in the master -
26 rows, about Rs 6.64 lakh.** `Leaz9`, `LKP`, `Mona Aswin Jain`,
`Vishal Arora`, `Vishal Jain`, `SOUTH POINT`, `BIKI BANERJEE`,
`Finoglobin Financial Services`, `Law Accumen`, `Amar Goenka`,
`Rajesh Thadani`, `Kalparuksha (GM Finance)` and `MMPL - Naman Pansari`.
Could you confirm which existing partner each one is, or that they should be
added as new?

**6. One row we cannot read - Rs 60,618.** Its issue date is written
`15-072026`. Could you confirm the correct date?

## Still open from earlier

Only so they are in one place - no reply needed here if you have already sent
one:

- The July commission statements from the insurers.
- Which GST registration the payout documents should carry.
- Whether the Tata AIG group personal accident policy takes the Tata AIG line.
- Policy `7700057776` - dated 3 July 2025, with a zero premium.

Once these come back, the held policies price and July is complete.

Thank you,
TANISH
