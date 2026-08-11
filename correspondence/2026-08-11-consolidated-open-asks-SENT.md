# MAIL - the ONE consolidated list of everything still needed (post-audit)

- STATUS: SENT 2026-08-11 by Tanish from his own mail - confirmed
  in-session, verbatim: "mail sent.." (WORKLOG s86 second follow-on).
  Filename, header, outbound record and ledger updated together in one
  commit (AUD-G4-001: the signals must never disagree).
- To: Pooja Shedge; Cc: Rashi (item 27 is addressed to Rashi)
- WHY THIS MAIL: written 2026-08-11 right after the system audit finished
  (log final at 108 records; `python scripts/audit_log.py --report`).
  Tanish asked for ONE complete mail carrying every question we still need
  answered - the still-open items from the earlier mails plus everything
  the audit surfaced - so nothing arrives later as "one more question".
- RELATION TO EARLIER MAILS: consolidates and stands on top of
  `2026-08-10-remaining-asks-mail-SENT.md` and
  `2026-08-10-name-followup-mail-SENT.md` (both recorded SENT on the
  evening of 2026-08-10; send RE-CONFIRMED by Tanish 2026-08-11 - the
  action plan's Track-0 send-check is CLOSED; no answers received as of
  this draft). This mail FOLLOWS those two and REPLACES their lists: the
  body tells Pooja to work off this one list only.
  It supersedes nothing inbound; every received answer stands.
- NEW since the 08-10 mails: the June rate-sheet question (audit
  AUD-C6-001/H1-002 - the single biggest unlock), Flexasst + MMPL + the
  partner-record differences vs the client's own 7-Aug data
  (AUD-C5-001/002), the seven twice-listed policies + the two-customer
  policy (AUD-C3-001/002 + AUD-H2-002), the zero-rate rule
  (AUD-B4-001), the SME size-split boundaries (the 08-07 answer log's
  own carry-forward, never asked), and the statement-matching tolerance
  (D-4 - open since 20-Jul, never answered).
- CHANGED since the 08-10 mail: the GSTIN ask (old item 6c) is REVISED -
  the client's own 7-Aug data shows six of those eight partners as
  Non-GST, so item 6 now asks which side is right instead of asking for
  GSTINs; "Bright Referrals" is DROPPED from it (a dev-fixture row with
  zero business - on no client list; probe re-run this session).
- DELIBERATELY DEFERRED, NOT FORGOTTEN (stated as a heads-up inside the
  mail so it surprises nobody later): the per-policy SME segment-to-row
  list and the HDFC preferred/deductible real held cases go to Pooja
  only AFTER the July closure file arrives - the 08-07 answer log's own
  recorded plan ("real cases beat hypotheticals"). The Top-up/E7
  interaction flags are for OUR applying-sprint sign-off, not a client
  question. The product-layer scope from the 07-14 demo (partner
  billing / portal / KYC / clawback) is a separate future discussion,
  not a July-run ask.
- DELIBERATELY NOT ASKED (already answered - the open-questions register
  `docs/audit-2026-08/OPEN_QUESTIONS.md` is the source; re-asking settled
  answers is the recorded failure this discipline exists to stop):
  rounding (07-24), Top-up handling (08-07), TDS basis rule (07-11 +
  08-03 sheet), ICICI Elevate (08-10), Life PPT 1-4 (08-07), the June
  rate chart file (with us since 07-11), home state (19, certificate,
  08-06), Zurich Kotak = Kotak Mahindra (answered by Pooja's 08-10 16:40
  sheet fill), the Saturday-handover question (overtaken by the 08-13
  plan). The paid-database step is an internal act, not a client ask.
- Money figures quoted are from the client's own June working; nothing
  here states a figure we computed.

---

**Subject: Re: Partner and Insurance Mapping - one consolidated list of everything pending for the July run**

Hi Pooja,

While preparing the July run we have gone through everything end to end,
and I have put every pending point into this one numbered list - the open
items from my mails yesterday plus a few new ones our final checks
surfaced. This list replaces the earlier ones, so working off just this
mail is enough. Short answers against the numbers are perfect; most need
only a yes/no or one line.

## A. Files and setup

**1. July closure file** - whenever it is ready (as requested earlier).

**2. Rates for June-dated policies.** You confirmed policies with a June
start date are paid by the June rule. The rate sheets we hold are the two
you confirmed for July. Do the same two sheets apply to June-dated
policies, or is there a separate June version? And does the partner slab
list you shared apply to June as well?

## B. Partners

**3. Details for the new partner names.** These names from the June file
are not in the partner records yet, so their payouts cannot be computed.
For each: partner type (Regular / SAAS), GST registered or not (with GSTIN
and state if registered), TDS rate, and the payout slab that applies. If
any is an existing partner under a different name, that name works too.

| Partner |
|---|
| LKP |
| Leaz9 |
| Vishal Jain |
| Mona Aswin Jain |
| Birla Building |
| Chirag Thakker - Moneybhai |
| Law Accumen |
| Navjeet Venture |
| Sharmistha Guha |
| Vishal Arora |
| Ketki Bhagat - Janak Bhagat |
| BHARATSURE |
| INTERIORS  MORE PVT LTD |

(And one double-check from my last mail: "Ashika Stock Services Limited
(ASSL)" is taken as Ashika Stock Services Limited - please flag if wrong.)

**4. "Flexasst"** appears in your partner data but with no type or TDS
rate filled in, and it is not in our records. Is it an active partner? If
yes, the same details as point 3 please.

**5. MMPL - Naman Pansari.** The June working has business under this
name, but it is not on your partner list, and one of your sheets shows it
as Non-GST while we hold it as GST-registered. Please confirm: is it a
current partner, what is its GST status, and which payout slab applies?

**Differences between our partner records and your partner data (7-Aug).**
While cross-checking we found the two disagree for some partners - please
confirm which side is right:

**6. GST status.** We hold these six as GST-registered; your 7-Aug data
shows them as Non-GST. Which is right? For any that ARE registered, GSTIN
and state please (needed for the payout documents):
Arya Chanakya Securities And Commodities, Cap2H Technology Ltd, Clement
Rosario, Dhan Ensure IMF Private Limited, GNC Online Services Private
Limited, Insurance Mantri.

**7. TDS rate.** We hold these six at 2%; your 7-Aug data shows 1%.
Which applies?
Clement Rosario, Dakshata Chirag Thakkar, GAURANG CONSULTANTS, Insurance
JITO, Silicon One, Vivek Sunil Lala.

**8. TDS rate blank in your data.** For these twenty, your 7-Aug data has
no TDS rate but your July sheet gave us one. We will keep the sheet's rate
unless you say otherwise:
Amit Kumar Khetan, Arya Chanakya Securities And Commodities, Cap2H
Technology Ltd, Dhan Ensure IMF Private Limited, GNC Online Services
Private Limited, Insurance Mantri, Kalpavruksh Financial Services,
Marfatia Investments, Meghna Devang Visaria, Mohanlal Jagdishprasad
Jangir HUF, Money Mantra, Nilesh Anant Karkare HUF, Phoenix Insurance &
Financial Services, Purple Finch, R B Enterprises, Ritesh Sheshrao Kale
HUF, Sampat Investment, Sandeep Indrakant Gandhi Huf, Swapnil Pradeep
Shah HUF, Yashwant Amarsingh Rathore HUF.

**9. States.** Your 7-Aug data carries the state for about twenty partners
where we have none. We will take those states from your data - tell us if
anything there is out of date.

**10. Nuarch Fintech Private Limited** - we hold Karnataka, your data says
Maharashtra. Which is it?

**11. Hansol Fintech Private Limited** appears as "Bima First" in your
data. Has it been renamed, and which name should appear on its documents?

## C. Policies appearing twice in the June file

**12. Seven policies appear twice**, each time under two different
partners - and in four of them the premium also differs slightly between
the two entries. For each row below, which entry should we go by (partner
and premium)? If any of these should genuinely be paid on both entries,
tell us that instead.

| Policy no | Entry 1 | Premium 1 | Entry 2 | Premium 2 |
|---|---|---|---|---|
| B4002618 | SIBL | 28,941.00 | XLNC | 28,941.00 |
| B4609824 | SIBL | 47,036.00 | Panam Capital | 47,036.00 |
| D272484275 | SIBL | 20,531.32 | Prithvi Money | 20,531.00 |
| D272159039 | SIBL | 12,446.44 | PIPL | 12,760.00 |
| D272168424 | SIBL | 9,074.16 | XLNC | 9,074.00 |
| 132/02/11/0627/MTP/2410222354 | SIBL | 12,138.00 | XLNC | 12,138.00 |
| D275057614 | SIBL | 1,250.81 | XLNC | 1,251.00 |

**13. Policy B6894857** appears twice with the same details but two
different customer names (Saroj Gupta / Balmukund Agarwal). Is that one
policy or two?

**14. BeyondSure Private Limited (SIBL)** appears as a partner with
policies - should it receive a partner payout, or is it in-house (no
payout)?

**15. Tirupati** (and the Biki Banerjee employee business mapped into
it) - these rows carry no partner payout since they are your own book.
Correct?

**16. Mega Financial Services** - we have "Sandeep Indrakant Gandhi Huf"
on record from your partner data. Same partner?

## D. Rates

**17. Portability.** The June working paid portability at 5% / 10%, while
the July grid shows 0 for portability. What rule should we apply - for the
June-dated policies and for July onward?

**18. When a grid cell shows 0** for a case: should we pay Rs 0, or put
the row on hold for your review? (This decides how the system treats every
zero cell, portability included.)

**19. Manipal Cigna (Regular, renewal)** - June was paid at 10.5%; the
grid shows 10%. Which applies?

**20. HDFC ERGO health** - which grid row applies per policy? (the earlier
question on the preferred / deductible variants.)

**21. "Fresh Multi Year"** (1 health policy) - which category should this
be treated under?

**22. "Rollover" on SME** (6 policies) - which category should this be
treated under?

**23. IndusInd and Shriram on SME** - we do not see rates for these in the
grid; what rate applies?

**24. The SME size splits** - two boundary cases: a policy at exactly
500 Cr sum insured (the sheet reads "SA < 500Cr" and "SA > 500Cr") -
which side does it fall on? And is "upto 10 Cr" inclusive of exactly
10 Cr?

**25. National Insurance (health renewal)** - no grid row; what rate
applies?

One heads-up for later: once the July closure file is in, we will send
one short per-policy list for the SME rows (which grid row each segment
belongs to) and the HDFC ERGO cases - real policies are easier to answer
on than descriptions, so that list waits for the file on purpose.

## E. Health renewal 50/50

**26.** Please confirm the percentage to withhold on the first payout of a
health renewal is 50%.

**27. For Rashi** - whenever convenient: the rule for releasing the second
half (when it is released, and on what confirmation), so we can build the
release step.

## F. Payout documents

**28. Entity details to print** - we have SHRIGODA INSURANCE BROKERS
LIMITED and the GSTIN from the GST certificate you shared. Please confirm
both should print on the payout documents as they appear there.

**29. HSN/SAC code and the payment-terms line** for the documents.

## G. Checking against insurer statements

**30.** When we match our figures against the insurer statements, how much
premium difference is acceptable before we mark a row for review? Right
now we mark any difference at all - if you would rather allow a small
difference, tell us the amount.

## H. Housekeeping

**31. The test upload dated 30 July** - fine for us to clear it from the
July cycle before the July run?

**Motor** stays on hold as per Deepak's note until the final grid
discussion - whenever you would like to take that up, we are ready. Until
then motor policies show as on-hold in the system.

With these answered and the July file in, the July cycle runs end to end.

Thanks & Regards,
TANISH
