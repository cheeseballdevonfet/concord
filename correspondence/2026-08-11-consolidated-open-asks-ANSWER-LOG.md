# Consolidated open-asks - RUNNING ANSWER LOG

**Status: OPEN / receiving.** This logs answers as they arrive against
`2026-08-11-consolidated-open-asks-SENT.md` (the 31-item list sent to Pooja,
Cc Rashi, on 2026-08-11). Answers are arriving piecemeal over WhatsApp and
mail rather than as one reply, so this file is the running record - the
convention used by `2026-07-15-domain-review-ANSWER-LOG.md` and
`BLESS-signoff-ANSWER-LOG.md`.

Logging is not a code change and crosses no seam. **Recording an answer here
does NOT apply it** - every master-data correction is a separate, explicitly
signed-off act (seam (c), real partner data).

---

## Answer 1 - item 5 (MMPL GST status), 2026-08-11 ~15:22, WhatsApp

**Channel:** WhatsApp, Pooja Shedge to Tanish. She opened the mail
("sent another mail please take a look" -> "Sure", 12:54), then asked a
clarifying question at 12:57 and answered at 15:22.

**Her question, verbatim:**
> Is MMPL marked as GST-registered in which data source, my sheet or the
> API data?

**Our answer, verbatim (sent 13:02):**
> Neither - your sheet shows MMPL as Non-GST, and MMPL doesn't appear in
> the API data at all. The 'GST-registered' marking is in our own system,
> from a manual entry made before your data came across. That's why it's
> on the questions list: your sheet's Non-GST is the only value from your
> side, so if you confirm that's current, we'll correct our record to
> match.

**Her answer, verbatim:**
> yes MMPL in non GST

### What this settles

Item 5 asked THREE things. Exactly ONE is now answered:

| Item 5 sub-ask | State |
|---|---|
| What is its GST status? | **ANSWERED: Non-GST.** |
| Is it a current partner? | STILL OPEN |
| Which payout slab applies? | STILL OPEN |

**The correction owed:** partner `MMPL - Naman Pansari` (local id 7) holds
`gst_registered=True`; the client's confirmed value is False. Recorded in
the audit log as AUD-C5-002. NOT yet applied - see the blocker below.

**Money impact today: none.** MMPL cannot price regardless - it has no slab
assignment (resolver STEP 0 holds) and its two real June policies are both
Go Digit MOTOR, which is platform-held under the client's motor deferral.
The GST flag affects document PRESENTATION (whether GST lines print), not
the payout amount.

**The still-open half is the one that matters more.** The slab question is
one of the two things actually blocking MMPL from pricing; the GST flag is
not. Worth carrying into the next nudge rather than treating item 5 as
closed.

### BLOCKER this answer exposed (ours, not the client's) - NOW CLOSED

There was no sanctioned route to apply this correction (verified 2026-08-11:
no update service, no API route, vendor_sync additive-only by design, admin
locked read-only by the s87 slice-4 lockdown - AUD-B7-001 was closed as
"lock the admin" when it was really "there is exactly one route and it is
the wrong one").

**CLOSED s88 slice 4** (commit `cdf8135`): `partners.update_partner_commercials`
over `partners.COMMERCIAL_FIELDS` + `PATCH /api/partners/<pk>/`, gated by
`PARTNER_EDIT_ROLES`, validated by the same `_validate_*` functions
`create_partner` calls, one AuditLog row per correction with before->after,
and a recompute WARNING naming stale cycles when a money-steering field
moves. Items 6 and 7 below (~12 more corrections of the same shape) now have
a front door.

---

## Answer 2 - THE MAIL REPLY, items 1-27, 2026-08-11 21:29, e-mail

**Channel:** e-mail, Pooja Shedge to Tanish, Cc Rashi, Deepak, Kunal,
Srinivas. Subject line per the thread. Body archived verbatim at
`correspondence/11jul2026_mail.md` (filename is the client's own dating
convention, not the receipt date - it arrived 2026-08-11).

**Three attachments landed in `client_data/` (protected, read-only):**

| File | md5 | What it actually is |
|---|---|---|
| `Tanish_July_test Files.xlsx` | `797364752b9b07768ad4d1b08ccab81a` | the July closure book |
| `Referral Grids July ... 85% _concod Tanish_recieved_11aug2026.xlsx` | `d0fd28933c9b6f5b53fdc18eb1b7320e` | 85% grid |
| `Referral Grids July ... 70% concod Tanish_recieved_11aug2026.xlsx` | `0e6de6ee9b02de67cb9aa7b12234ab38` | 70% grid |

**Scope of the reply:** items 1-27 answered. Section F onward is explicitly
deferred - her words: *"post F. Will be answered by Sir."* So items **28-31
remain OPEN** (document entity details, HSN/SAC + payment terms, the
insurer-statement tolerance D-4, and clearing the 30-July test upload).

### Per-item record

| # | Her answer (verbatim, trimmed) | State |
|---|---|---|
| 1 | "July closure file - attached below." | **ANSWERED** - file received, see the intake findings below |
| 2 | "same applies for June. July grids attached." | **ANSWERED** - the same two sheets govern June-dated policies, and the partner slab list applies to June too. This closes AUD-C6-001/H1-002, the item the 08-11 mail called the single biggest unlock |
| 3 (B) | "refer to Sheet 'Partner Naming'" | **NOT ANSWERED IN FACT** - no such sheet exists in any attachment (see below) |
| 4 | "refer to Sheet name 'Partner Naming'" | same - **BLOCKED** |
| 5 | "refer to Sheet 'Partner Naming'" | same - **BLOCKED** (the GST half was answered on WhatsApp, Answer 1) |
| 6 | "these yet to be updated in our API. Few confirmed GST are 'Arya Chanakya Securities And Commodities', 'Clement Rosario'. Other details are yet to be received from sales" | **PARTIAL** - two of six confirmed GST-registered; the other four still unconfirmed; NO GSTIN and NO state supplied for either confirmed one |
| 7 | "I am assuming this is through API. I will connect to team and revise it. We are setting up a logic for this TDS bifurcation. Until then, we will be giving them 1%." | **ANSWERED (interim)** - 1% applies for now to the six; a revised rule is coming |
| 8 | "yes take July Sheet data." | **ANSWERED** - the July sheet's TDS rate stands for the twenty |
| 9 | "States not IMP you can discard in your data." | **ANSWERED, but see the caveat** - it is not indifferent to OUR documents (place of supply) |
| 10 | "States data can be ignored." | **ANSWERED** - same caveat |
| 11 | "'Bima First (BIMAFIRS) - HanSol Fintech'" | **ANSWERED** - that is the name to carry; the July book spells it `Bima First (BIMAFIRS)` |
| 12 | "This is under SIBL which is Tirupati. So other than Tirupati entry is considered in final payout." | **ANSWERED** - on a twice-listed policy, the NON-Tirupati entry is the payable one |
| 13 | (not addressed) | **STILL OPEN** - the two-customer policy B6894857 |
| 14 | "no payout. its under Tiupati." | **ANSWERED** - BeyondSure Private Limited (SIBL) is in-house, no partner payout |
| 15 | "correct" | **ANSWERED** - Tirupati and the Biki Banerjee employee business carry no partner payout |
| 16 | "Yes need to be mapped as per the partner mapping Excel sheet I shared earlier." | **ANSWERED** - that sheet is `client_data/name-mapping-for-pooja-2026-08-08 filled.xlsx`, already held; its fill reads `Sandeep Indrakant Gandhi HUF - Mega Financial Services` |
| 17 | "it was a special case. By rule it will be 0 only. Special case will be handled partner to partner basis." | **ANSWERED** - portability pays 0 by rule |
| 18 | "Yes works." | **AMBIGUOUS - MUST BE RE-ASKED.** The question was a binary either/or ("pay Rs 0, OR hold the row?"). "Yes works" selects neither, and the two answers produce different money |
| 19 | "go as per grid." | **ANSWERED** - Manipal Cigna Regular renewal takes the grid's 10%, not June's 10.5% |
| 20 | "this depends on the type of policy. Will discuss over a WhatsApp call if you need more explanation" | **STILL OPEN** - she has offered a call. This blocks every HDFC ERGO health policy |
| 21 | "will come under Fresh. And the net premium will be divided by the tenure of the policy... Will be provided to you under the remark" | **ANSWERED IN RULE, UNUSABLE IN FACT** - the July file's `PT` and `PPT` columns are empty on all 252 rows and there is no remark column, so the tenure is not present |
| 22 | "all comes under fresh" | **ANSWERED** - SME "Rollover" rates as Fresh |
| 23 | "Cat A. added in new grid attached." | **RULE ANSWERED; the file claim is not borne out** - IndusInd and Shriram take Cat A on SME, but the attached grids' SME sheet is unchanged (see below). The rule alone is enough - it applies as a membership mapping, no grid reload |
| 24 | "SA >= 500Cr" | **PARTIAL** - the 500 Cr boundary is settled (500 falls in the upper band); the second half of the question, whether "upto 10 Cr" includes exactly 10 Cr, was not answered |
| 25 | "added in PSU companies in both partner grids." | **NEEDS ONE MORE LINE** - see the Health PSU finding below |
| 26 | "correct" | **ANSWERED** - 50% is the health-renewal withhold |
| 27 | "for Quarter it should have 70% 30% rule. 70% minimum fresh as per the directive." | **PARTIAL** - the release condition's shape is given but not its measurement (see the questions for Rashi below) |

---

## What the attachments actually contain - verified first-hand 2026-08-12

Every statement here was produced by reading the files with `openpyxl`
against the real local database. Nothing is inferred from the mail text.

### 1. The two grid files carry no new rates

- The **70% grid is BYTE-IDENTICAL** to the copy already in `client_data/`
  from 2026-08-03 (`0e6de6ee9b02de67cb9aa7b12234ab38` both sides) - the same
  bytes the s62 BLESS load is md5-pinned to.
- The **85% grid** differs from its 2026-08-03 counterpart in **exactly one
  sheet, `Motor_ Grids`** - a deleted `CV- PCV - 3 Wheeler - Shriram` row and
  the rows below it shifting up. `Health_Regular`, `Travel_Grids`,
  `Life_Grids`, `Life_Regular` and `SME Grids` all have **zero** differing
  cells.

**Consequence:** no live rate moved. The MOTOR grid versions are DRAFT and
outside the money path, so the only changed block is one nothing reads.
**No grid reload is needed and the s62 bless is undisturbed.**

**But it also means items 23 and 25 did not arrive as file changes.** There
is no IndusInd or Shriram row anywhere in the SME sheet of either book. That
is fine - her *rule* ("Cat A") is what we needed, and it applies as a
`grid_membership.add_alias` mapping, which is versioned audited data. Worth
telling her plainly that the additions are not in the attached files, so she
is not surprised later.

### 2. The 'Partner Naming' sheet is missing

Her reply points at a sheet named **"Partner Naming" four separate times**
(section B and items 4, 5, 16). The attached workbook has four sheets and
none of them is it:

```
Master Final Sheet   252 data rows   visible
final Sheet          266 data rows   visible
Sheet1 (2)                           hidden  (working sheet)
Sheet1                               hidden  (working sheet)
```

This is the single biggest client-side blocker: it was carrying the
commercial details (type / GST / TDS / slab) for the new partner names, and
without them those partners cannot be created, so their rows cannot price.

### 3. The July book's header row moved

`backend/core/source_templates.py` HYBRID_HEADERS is JUNE's shape, and the
module says so in its own RISK note. July breaks **4 of its 23 mapped
fields**; the other 19 match byte-exact:

| field | June header | July header |
|---|---|---|
| `policy_no` | `policy_no` | `Policy No.` |
| `insurer` | `Company Names` | `Company Name` (singular) |
| `partner` | `partner` | `Partner Name` |
| `net_premium` | `net_premium` | `Net Premium Paid` |

July also adds columns June did not have: `Partner Name raw`,
`Partner Name Cleaned`, `Final Total Premium`, `RATE TO POSP`,
`AMOUNT TO POSP`.

### 4. There is no client oracle for July

`RATE TO POSP` and `AMOUNT TO POSP` exist as columns and are **empty on all
252 rows**. Unlike June - where the client's own working carried computed
figures we could check the engine against to the paise - **July gives us
nothing to check our numbers against.** Worth asking for their own July
working once they produce it, purely as a cross-check.

### 5. Which sheet is the closure book

She named `Master Final Sheet` (252 rows). `final Sheet` holds **14 more
policies** (266 rows, Rs 3,81,830 more net premium) - 9 Tirupati, plus
Panam Capital x2, Bonvista, Abchlor. `Master Final Sheet` also **lacks the
`Policy Start Date` column** that `final Sheet` carries. Item 2's answer
makes the start-date question moot for rates (same sheets for June and
July), so this is a low-stakes confirmation rather than a blocker - but the
14 rows should be confirmed as deliberately excluded.

### 6. The shape of the July book

252 rows, **Rs 46,25,214.34** net premium.

| Segment | rows |
|---|---|
| Motor | 126 |
| Health | 95 |
| SME | 23 + 5 spelled `Sme` |
| Health-Travel | 2 |
| Health-PA | 1 |

Plan Type: Fresh 141, Renewal 71, `RENEWAL` 31 (case variant),
Portability 8, Fresh Multi-Year 1.

Two date anomalies: one row reads `15-072026` (a missing hyphen) and one
policy is dated **2025**-07-03 with no login date.

### 7. What would price today, and what stops the rest

Measured against the current local master + loaded grids, taking the FIRST
blocker each row hits:

| | rows | net premium |
|---|---|---|
| **Total** | 252 | Rs 46,25,214 |
| less in-house, no payout owed (Tirupati 83 + Biki Banerjee 2 - items 14/15) | 85 | Rs 18,72,697 |
| less MOTOR, held by the client's own decision | 107 | Rs 8,37,803 |
| **= the July payout actually in play** | **60** | **Rs 19,14,714** |

Of those 60: **16 resolve a rate today.** The other 44 split into three
kinds of gap, and only one of them needs the client:

- **Partner missing from the master.** 10 spellings. Five are alias-only
  and need nothing from her - `Param Investopedia (PIPL)`,
  `Plantrich Consultancy`, `Kalparuksha (GM Finance)` -> Kalpavruksh,
  `GNC ONLINE`, and `Bima First (BIMAFIRS)` -> Hansol Fintech (item 11).
  The rest need CREATING with type/GST/TDS/slab - **that is the missing
  'Partner Naming' sheet**: LKP, Leaz9, Mona Aswin Jain, Vishal Arora,
  Vishal Jain, SOUTH POINT, Law Accumen, Amar Goenka, Rajesh Thadani,
  Finoglobin Financial Services. `Tirupati` and `BIKI BANERJEE` are
  **never created** - items 14/15 make them in-house, and creating them
  would attach a slab and mint payouts on the client's own book.
- **Insurer spelling missing from the master.** ManipalCigna (8 rows),
  Raheja QBE (4), Aditya Birla (2). All three are spelling variants of
  companies the grid already knows - alias adds, ours to do.
- **No grid mapping for a known insurer.** Tata AIG on SME (5 rows,
  Rs 6,69,508 - the single biggest line), ICICI on SME, IndusInd on SME
  (now unblocked by item 23's "Cat A"), Care on SME, Care on Travel,
  Zurich Kotak on health. All alias mappings, ours to do. The exception is
  **HDFC ERGO health (3 rows, Rs 1,50,274) which stays blocked on item 20**.

### 8. TWO HAZARDS THE ANSWERS EXPOSED IN OUR OWN SYSTEM

Both found while mapping the answers onto the code, both re-verified
first-hand against `backend/db.sqlite3` before being written here.

**(a) BeyondSure Private Limited (SIBL) is sitting in the partner master as
an ordinary payable partner.** Item 14 says it gets no payout. Today:

```
Partner SIBL: id=9  'BeyondSure Private Limited'  TYPE_1  gst_registered=True  tds_basis=ORGANISATION
  aliases : ['BeyondSure Private Limited (SIBL)']
  policies: 18 (all cycle 2026-06-01: TRAVEL 8, MOTOR 7, HEALTH 3)
  commission records: 0
inhouse_entities.is_in_house('BeyondSure Private Limited') -> False
inhouse_entities.is_in_house('BIKI BANERJEE')              -> False
inhouse_entities.is_in_house('Tirupati')                   -> True
```

Nothing has been paid (zero commission records - no calc run has been
applied). But **a June calc run today would compute referral commission on
18 of BeyondSure's own policies with nothing objecting.** The tracked
in-house list (`backend/core/inhouse_entities.py:70-74`) holds only
`Tirupati`; the module's own docstring says a non-payable marker is the
right end state and that the shape "is a finance decision that has not been
made". Items 14 and 15 are now that decision, in writing.

**(b) Which partner column we read is a one-line wrong-payout fork.** The
July sheet carries three partner columns: `Partner Name` (col B, the
client's CLEANED name), `Partner Name raw` (col C), and
`Partner Name Cleaned` (col AC). She has **already collapsed SIBL into
Tirupati in column B** - the 83 Tirupati rows have raws of Tirupati 60,
TIRUPATI 10, `BeyondSure Private Limited (SIBL)` 8, `RAGHAV SIBL(TIRUPATI)`
2, `RAGHAV SIBL` 1, and two others. So mapping the template's `partner` key
to **column B is correct** (SIBL folds into the in-house name and holds);
mapping it to column C would resolve those 8 rows to payable partner id=9.
The column choice must be deliberate and recorded, not incidental.

Note also that `BIKI BANERJEE` was **not** collapsed into Tirupati in the
July file, even though item 15 and her own June mapping sheet both say it
belongs there - so it needs handling as a second in-house spelling.

### 8b. CORRECTIONS - findings above that an adversarial re-check changed

Four independent verifiers were told to REFUTE the findings in sections 1-8,
running their own commands. Every headline survived; these details did not,
and are corrected here rather than quietly fixed, because each one would
send someone to fix the wrong thing.

**MOTOR IS NOT HELD BY THE DRAFT GRIDS.** Section 7 says the 126 Motor rows
hold because both Motor grid versions are DRAFT. That is the wrong cause.
Motor is refused at `engine.py:242` and again at `rate_resolver.py:661` -
the platform hold under Deepak's D-2 deferral - and BOTH return before the
ACTIVE-version filter at `rate_resolver.py:698` is ever reached. **Flipping
versions 14 and 19 to ACTIVE would change the count by zero.** Independently
reproduced here by resolving July rows with no grid-status change at all:
126 Motor rows come back `hold=PLATFORM`. The DRAFT statuses are real but
not load-bearing; the client's motor decision is the only lever.

**NAME MAPPING UNLOCKS MUCH LESS THAN IT LOOKS.** Section 7 frames 17
partner spellings over 117 rows as the main partner-side gap. Two
corrections. (i) 17/117 is an INDEPENDENT union count; under the real code
path the insurer is resolved first (`ingestion.py:515` before `:520`), so
the attribution is 16 spellings / 108 rows partner + 6 spellings / 22 rows
insurer, with 9 rows unknown on both. (ii) Far more important: **with a
PERFECT partner and insurer name map, only about 55 of the 252 rows would
still calculate** - the other ~197 hold on Motor (126), Health (38, mostly
HDFC plus the age band), SME (27, the dead sub-line) and a few singletons.
So the unresolved spellings are worth roughly **39 rows, not 139**. Name
onboarding is necessary and cheap, but it is not the unlock.

**THE 'PARTNER NAMING' DATA IS IN THE FILE - THE COMMERCIAL DATA IS NOT.**
Section 2 stands on the literal point (a byte-level scan of every zip member
of all three attachments finds no sheet, and no string, called 'Partner
Naming'). But the mapping itself IS there, as columns rather than a tab: the
hidden `Sheet1` carries `Partner Name Cleaned Raw` -> `Partner Name Cleaned`
(**44 pairs, 29 where they differ**) and `Company Name` -> `Company Clean`
(**48 pairs, 41 differing**), and `Master Final Sheet` carries the same
partner mapping as col C -> col B. It independently confirms items 14/15 in
data form: `BeyondSure Private Limited (SIBL)`, `RAGHAV SIBL`,
`RAGHAV SIBL(TIRUPATI)`, `POSP SURESH KR PODDAR` and `AMAN` all map to
**Tirupati**.

So the blocker is narrower and sharper than "the sheet is missing": we have
the SPELLINGS; what does not exist anywhere - not in the file, not in her
mapping workbook, not in the 7-Aug API - is the **commercial data**
(partner type / GST status / TDS basis) that `partners.create_partner`
requires with no default for the ~10 genuinely new partners. Also: the
phrase is used **three** times, not four, and item 16 points at a different
artifact we already hold and which does answer it. Of the three,
**only item 4 (Flexasst) is genuinely unanswered** - the string 'Flexasst'
appears nowhere in the July file, and it has no July business anyway.

**THE NEW 85% GRID FILE WOULD BE REFUSED BY OUR OWN LOADER.**
`grid_parse_specs.py:647` md5-pins BOOK_85 to `f21131e5...`; the 2026-08-11
file is `d0fd2893...`, so it trips the parse-time book pin as BLOCKING and
nothing parses. Re-pointing that spec is a seam (a) + (c) act. (BOOK_70 at
line 660 still matches exactly.) Say "content-identical outside
`Motor_ Grids`", never "byte-identical" - eleven zip members differ from
shared-string and style re-indexing, all proven non-substantive.

**THE ONLY SHRIRAM CHANGE IS A DELETION.** Against item 23 the file does the
opposite of what she says: the new 85% book **removed** row 28
`CV- PCV - 3 Wheeler - Shriram` (Cat A, 0.4). 'IndusInd' appears nowhere in
any of the four books, in any sheet.

**NATIONAL IS NOT MISSING - IT IS IN THE WRONG GRID.** Section 10 below is
right that the loaded PSU row excludes it, but "not in the attached files"
overstates it. `Health_Regular` N29 and W29 read
`National, SBI, New India, United, Oriental` in all four books and have
since May-June. The same split appears on SME: G4 (Large Partner) lists
National, D4 (Partner) does not. So the correct ask is **"National is on the
Large Partner grid only - please add it to the Partner grid"**, not
"National is missing".

**ITEM 21 IS HALF AS EXPENSIVE AS SECTION 6 IMPLIES.** "Fresh Multi-Year
comes under Fresh" needs **no** frozen-region change - it is one entry in
`normalize._TRANSACTION_MAP`, and `engine.py` imports normalize at line 73,
above the frozen region's start at line 75. The divide-by-tenure genuinely
does sit inside the pin at `engine.py:348` (proven by copying the file to a
scratch tree, making the edit, and watching `freeze_region.py` go PASS ->
FAIL) - **but a no-code route exists**: dividing the RATE is algebraically
identical to dividing the premium, so a `RateRule` with FORCE_RATE
conditioned on the policy number expresses it as versioned audited data.
Two caveats before anyone reaches for it: `outcome_value` is 4 decimal
places, so a rate that is not 4-dp-exact diverges in the last paise; and the
FORCE_RATE path leaves the grid-cell provenance unset. **Either way it moves
money, so seam (a) sign-off is required regardless** - only the "must edit
the frozen bytes" mechanism is refuted. The overpayment warning stands: part
1 must not ship without part 2.

**FOUR HOLD CAUSES SECTION 7 MISSED**, all singletons but all real: one row
never stages at all (the `15-072026` date is a hard ingestion ERROR, not a
hold, so no name fix can free it); one Health row holds at the transaction
gate on `Fresh Multi-Year`; one SME row holds on `No TDS % configured for
tds_basis=ORGANISATION on-or-before 2025-07-03` (the 2025-dated policy); and
two Zuno Health rows hold on an empty Sum Assured, which is a blank cell in
the source file, not a mapping gap.

### 9. TWO STRUCTURAL BLOCKERS THAT NO CLIENT ANSWER FIXES

These are ours, they predate this mail, and they make several of her answers
moot until they are dealt with. Both were found while mapping the answers
onto the resolver and then re-verified first-hand.

**(a) The SME leg cannot price ANY row today.** Every SME grid cell keys on
a `sub_line` token. The live dimension reads a policy attribute that
**nothing in the codebase ever writes**. Proven end-to-end by running the
production resolver read-only over the real consolidated policies:

```
SME 15016262125002  IndusInd General Insurance
  no cell is fully derivable: candidate cell insurer=IFFCO_TOKIO|sub_line=JEWELLERS_BLOCK
  needs underivable dimension(s) [insurer: 'IndusInd General Insurance' is not in the
  recognised vocabulary ['ICICI_LOMBARD','IFFCO_TOKIO']; sub_line: sub_line
  (sme_sub_line) is blank/absent]
```

So **items 22, 23 and 24 change nothing while this stands** - answering
"Cat A" for IndusInd/Shriram cannot pay an SME row that holds on a missing
sub-line either way. The fix was designed in s64 (read the sub-line from a
versioned segment-to-sub-line mapping table) but it only takes effect on a
grid RE-LOAD, and the mapping DATA itself is still owed by finance.

**(b) The health PSU rows are structurally unpayable.** The PSU cluster
(SBI / New India / United, and National if it is ever mapped there) prices
by **customer age**. The `age_sa_band` dimension is ACTIVE with a full
vocabulary - and there is **no band scheme loaded for it**, deliberately,
because age has never been a captured input:

```
RateDimension  HEALTH  age_sa_band  kind=BAND  active=True
               vocab=[AGE_LT45_SA_GTE_10L, AGE_45_59_SA_GTE_10L, AGE_GT60_OR_SA_LT_10L]
BandScheme rows loaded: HEALTH.sa_band (sum_insured), LIFE.ppt_band (ppt)   <- no age scheme
```

No closure file has ever carried a customer age, and the July file does not
either. So those policies hold cleanly and loudly - but they hold
**permanently**, not just this month. The same is true of the sheet's
"Renewals for Ages 60 and above = 6%" note. **This needs saying to the
client now rather than being discovered mid-run:** either the closure file
starts carrying customer age, or finance gives a flat PSU health rate that
does not depend on it.

### 10. The Health PSU cluster - item 25 needs one more line

Her answer says National Insurance was "added in PSU companies in both
partner grids". In the `Health_Regular` sheet the PSU cluster is row 29, and
the blocks disagree with each other:

- the **primary block** (column B - the one the s62 load parsed) is labelled
  `SBI, New India, United`, with **no National**;
- the non-primary blocks at N29 and W29 are labelled
  `National, SBI, New India, United, Oriental`.

So mapping National Insurance into the loaded row would apply a rate from a
row whose own label excludes it. That is a one-line confirmation from her,
not a guess we get to make.

Separately, and unprompted by any mail item: that PSU cluster is banded by
**customer age** (`AGE: LESS THAN 45`, `AGE: BETWEEN 45-59`,
`AGE: ABOVE 60`), and **the July closure file has no age column at all**.
The same is true of the "Renewals for Ages 60 and above = 6%" note. Those
rows will hold for want of an input the file does not carry.

---

## Still awaiting

**From Pooja:**
1. **The commercial details for the new partners** - type (Regular/SAAS), GST
   status, TDS basis, slab. NOT the spellings: those we now have from the
   file's own columns (section 8b). This is the real remainder of section B,
   and it exists nowhere - not in the file, not in her mapping workbook, not
   in the API. ~10 partners. (Also item 4, Flexasst - genuinely unanswered,
   but it has no July business so it does not block the run.)
2. **Item 18 disambiguated** - a zero grid cell: pay Rs 0, or hold the row?
3. **Item 20** - the HDFC ERGO health row rule. She offered a WhatsApp call;
   taking it is the fastest close.
4. **Item 21's tenure** - the multi-year policy's tenure is not in the file
   (`PT`/`PPT` empty, no remark column). One number for one policy
   (`2800000046893900 000`, HDFC ERGO OPTIMA SECURE PLUS, Rs 62,221).
5. **Item 24's second half** - is "upto 10 Cr" inclusive of exactly 10 Cr?
6. **Item 25** - National Insurance against a primary-block row labelled
   `SBI, New India, United`: confirm it belongs there.
7. **Item 6's remainder** - the four unconfirmed GST partners, and GSTIN +
   state for the two confirmed (needed to print the payout documents).
8. **Item 13** - policy B6894857 with two customer names: one policy or two?
9. **Confirmation** that `Master Final Sheet` (not `final Sheet`) is the
   closure book, and that the 14 extra rows are deliberately out.
10. **Customer age** for health PSU-cluster rows, or a rule for pricing
    without it.
11. **`Kalparuksha (GM Finance)` - is this our `Kalpavruksh Financial
    Services`?** (added s90, 2026-08-12.) The July book spells it
    Kalpa-R-U-K-S-H-A; our master holds Kalpa-V-R-U-K-S-H. That is a
    different spelling, not a punctuation/short-form variant, so it was
    deliberately NOT aliased during the July prep sprint - every other
    partner spelling in the book was. Left HELD rather than guessed. Low
    urgency: 1 row, and it is Motor, so it cannot pay this cycle either
    way - but it will block the moment Motor is released.
12. **`Flexasst`** (item 4, still genuinely unanswered) - carried forward
    rather than dropped. No July business, so it blocks nothing today.
13. **BeyondSure's own GST registration STATE - which state are we
    registered in?** (added s91d, 2026-08-12. Overlaps item 28, which asked
    "Sir" for the document entity details; this is the one field of it that
    BLOCKS, so it is listed separately rather than left inside a bundle.)
    Not a partner's state - OURS, the place of supply printed on every
    outbound payout advice. `HOME_STATE_CODE` is still the seed DEV FIXTURE
    `'27'` (Maharashtra), which is a value nobody chose: `document_config`
    deliberately ships NO safe default, because there is no defensible guess
    for where a company is registered. It decides whether each advice prints
    CGST+SGST (intra-state) or IGST (inter-state) - the AMOUNT and the net
    are identical either way, so a wrong state does not mis-pay anyone, but
    it misstates the tax treatment on a document that goes to a partner.
    Fixed via `set_document_config` the moment finance confirms it
    (HOSTED_REAL_RUNBOOK act 5). **Blocks the first real payout advice, not
    the calculation** - the July figures already exist and are unaffected.

> **NOTE ON SENDING (Tanish, 2026-08-12):** these are being BANKED, not
> sent piecemeal. More questions are expected as the July run proceeds;
> the whole list goes out in ONE mail. Add to this list, do not open a
> new thread per item.

**From "Sir" (items 28-31, explicitly deferred):** the entity details and
GSTIN to print, the HSN/SAC code and payment-terms line, the acceptable
premium difference against insurer statements (D-4, open since 20-Jul), and
whether to clear the 30-July test upload.

**From Rashi (item 27's remainder)** - the 70/30 release rule needs its
measurement pinned before it can be built:
- Is the 70/30 measured by **premium** or by **policy count**?
- Which quarter - **calendar, financial, or rolling**?
- Measured **per partner**, or across the whole book?
- If a partner misses 70% fresh, is the withheld half **forfeited, deferred
  to the next quarter, or paid anyway**?

**From Deepak:** motor stays on hold by his own decision. It is **107 rows
and Rs 8,37,803 of the July book** - the single largest lever on this cycle.
