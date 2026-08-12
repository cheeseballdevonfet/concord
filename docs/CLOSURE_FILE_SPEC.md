# The closure-file format the platform reads best

> Authored session 95 (2026-08-12). **Every column, fill-rate and vocabulary
> below was measured first-hand against the real July book** (batch 8,
> `Tanish_July_test Files.xlsx`, md5 `797364752b9b07768ad4d1b08ccab81a`, 252
> rows) and against the live `RateDimension` catalog - not designed in the
> abstract.
>
> **This is NOT a demand for a new file layout.** The platform's mapping is
> deliberately flexible: a `SourceTemplate` maps whatever headers arrive onto
> the fields the engine needs, and a new layout is a config row, not a release.
> What actually costs money is not header NAMES - it is **missing values and
> inconsistent spellings inside columns that already exist**. This spec is
> ordered by what it would earn, most first.

---

## 0. The headline

Of 252 July rows, **35 priced**. The rest held. Almost none of that is the
client's file being "wrong" - it is four specific gaps:

| Gap | Rows | Whose gap |
|-----|------|-----------|
| Motor platform-held (OD/TP basis matrix) | 95 | **Ours/finance** - Deepak's own decision |
| SME sub-line not derivable | 9 | **Shared** - see section 2, this is narrower than we told them |
| Partner name not in the master | 109 staged | **Shared** - spelling, plus genuinely new partners |
| Health rate row / age | 2 + the PSU block | **Client** - the age column does not exist |

---

## 1. What we read today (the July template, verified)

Sheet `Master Final Sheet`, header row 0, 23 mapped columns:

| Field the engine wants | Column it reads | Filled (of 252) |
|---|---|---|
| product | `Segment` | 252 |
| partner | `Partner Name` | 252 |
| insurer | `Company Name` | 252 |
| policy_no | `Policy No.` | 252 |
| issue_date | `Policy Issue Date` | 252 |
| plan_type | `Plan Type` | 252 |
| type_of_policy | `Type Of Policy` | 252 |
| net_premium | `Net Premium Paid` | 251 |
| sum_insured | `Sum Assured` | **198** |
| od_amount / tp_amount | `OD` / `TP` | 66 / 45 |
| gst_amount | `GST` | **80** |
| ncb | `NCB` | 43 |
| pt / ppt | `PT` / `PPT` | **0 / 0** |
| plan_name | `Plan Name` | **40** |
| plan_sub_type | `Plan Sub Type` | **23** |
| login_date | `Login Date` | 99 |
| vehicle_* / fuel_type | `Vehicle No`, `Vehicle Make/Model`, `Vehicle Type`, `Fuel Type` | 58-126 |
| lead_status | `Lead Status` | 252 |

Present in the file but unmapped: `Partner Name raw`, `Partner Name Cleaned`,
`Customer Name`, `Final Total Premium`, `RATE TO POSP` (0 filled), `AMOUNT TO
POSP` (0 filled).

**`Partner Name` is the mapped column, deliberately - NOT `Partner Name raw`.**
Reading the raw column would resolve 8 SIBL rows onto a payable partner. Do not
"fix" this.

---

## 2. THE SME CORRECTION - we owe Pooja a narrower question

**She was right and we were wrong.** Item 2 said the closure file "gives us only
SME as the segment, so we cannot tell which grid row a policy belongs to". That
is false: `Type Of Policy` is filled on **all 252 rows** and we already ingest
it. Measured values on the 28 SME-segment rows:

```
Fire Insurance 7 | Workman Insurance 4 | Group Mediclaim 3 | Burglary Insurance 3
Group Personal Accident 2 | Europe 2 | Asia 2 | Group Term Life Insurance 1
Professional Indemnity 1 | Fire and burglary Insurance 1 | Marine Insurance 1
WW excl US/CAN- Silver 1
```

Against the grid's 19-token `sub_line` vocabulary, most of these map cleanly:

| Their value | Grid row | Verdict |
|---|---|---|
| Burglary Insurance | `BURGLARY` | clean |
| Group Personal Accident | `GMC_GPA_GTLI` | clean |
| Group Term Life Insurance | `GMC_GPA_GTLI` | clean |
| Marine Insurance | `MARINE_SPECIFIC_OPEN_STOP` | clean |
| Professional Indemnity | `LIABILITY_ALL` | likely, confirm once |
| **Fire Insurance** | `FIRE_PREFERRED_REFERRED` **or** `FIRE_DECLINE` | **AMBIGUOUS - the grid splits fire and the file cannot say which** |
| **Group Mediclaim** | `GMC_GPA_GTLI` / `TATA_AIG_GMC` / `HDFC_GMC` | **insurer-dependent - resolvable from `Company Name`, confirm the rule** |
| **Workman Insurance** | `LIABILITY_ALL`? `OTHER_MISC`? | **AMBIGUOUS - not a named grid row** |
| **Fire and burglary Insurance** | two rows in one cell | **AMBIGUOUS** |
| Europe / Asia / WW excl US/CAN | none - these are **TRAVEL** | **mis-segmented as SME** |

**So the real ask is three questions, not "send us the whole mapping":**
1. For Fire: is there a preferred/referred/decline marker, or should we ask per
   policy? (7 rows)
2. For Group Mediclaim: confirm we may pick the insurer-specific row from
   `Company Name`.
3. What grid row is `Workman Insurance`? And is `Fire and burglary` one policy
   or two?

Everything else we can map ourselves via `grid_membership.add_alias` - the same
s64/s90 class of act, no client input needed.

---

## 3. What decides a rate, per product (from the live `RateDimension` catalog)

| Product | Dimensions the engine must derive | Reads from |
|---|---|---|
| HEALTH | `business_type` **(required)**, `rate_row`, `sa_band`, `age_sa_band` | Plan Type; Company Name; Sum Assured; **customer age - NO COLUMN EXISTS** |
| SME | `category`, `insurer`, `sub_line` | Company Name; `sme_sub_line` (see section 2) |
| MOTOR | `category`, `vehicle_row` + the OD/TP basis matrix | Company Name, Vehicle Type, OD/TP - **platform-held regardless** |
| LIFE | `business_type` **(required)**, `life_plan_key`, `ppt_band` | Plan Type; Plan Name; **`PPT` - 0 of 252 filled** |
| TRAVEL | `insurer_allowed` **(required)** | Company Name against the allowlist |

---

## 4. The five changes that would earn the most, in order

**1. Add a customer AGE column (health).** `age_sa_band` splits health three
ways (`AGE_LT45_SA_GTE_10L`, `AGE_45_59_SA_GTE_10L`, `AGE_GT60_OR_SA_LT_10L`).
No closure file has ever carried an age. Pooja has already agreed this is coming
(item 7). Date of birth is equally good - we can derive the band.

**2. Fill `PT` and `PPT`.** Both are 0 of 252. `ppt_band` is a LIFE dimension
with 8 tokens, and the multi-year policy (item 6) is unresolvable without a
tenure. The columns already exist in her layout - they are simply never
populated.

**3. One spelling per partner and per insurer.** 109 staged rows held on partner
names. Her `Partner Name Cleaned` column is exactly the right instinct - if that
column is authoritative and stable, we map onto it once and it stops recurring.
Same for `Company Name`: this cycle needed 3 new insurer rows and 3 aliases.

**4. One casing, one value per segment.** Measured: `SME` 23 + `Sme` 5;
`Renewal` 71 + `RENEWAL` 31; and compound values `Health-Travel` (2),
`Health-PA` (1). We normalise case, but compound segments are a real fork - a
`Health-Travel` row prices off a different grid depending on which it is.

**5. `Sum Assured` on every row.** 198 of 252. It drives `sa_band` on health, and
the 500 Cr / 10 Cr boundaries on SME.

---

## 5. What NOT to ask her for

- **A new header layout.** The mapping layer exists precisely so she does not
  have to change her export. Asking would cost her goodwill and buy nothing.
- **`RATE TO POSP` / `AMOUNT TO POSP`.** Empty in every row, and they are OUR
  output, not her input - the platform computes them. If they ever arrive
  filled, they are a cross-check, never an input to the engine.
- **Anything about motor.** It is platform-held on Deepak's own decision; a
  perfect motor file changes nothing until the basis matrix is settled.
- **The SME mapping in full** - see section 2. Three narrow questions only.

---

## 6. Tone note for whoever drafts the mail

House rule (`correspondence/` convention): client mails **ASK, never teach**, and
never correct their terminology. Section 4 is a list of things to REQUEST, framed
as "would it be possible to include X" - not a specification handed down. And
section 2 means the next SME mail should open by withdrawing our own earlier
question, not by repeating it.
