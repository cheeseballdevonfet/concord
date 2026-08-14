# Pooja's SME answers, 2026-08-14 09:58 - what they close and what they do not

> **RECEIVED 2026-08-14 09:58**, from Pooja Shedge to Tanish, cc Rashi,
> Deepak, Kunal, Srinivas. Raw mail: `14aug2026_pooja_answers_mail.md`.
> Answers the four asks + the forward question in
> `2026-08-12-sme-nine-policies-SENT.md`.
>
> **NOTHING HAS BEEN APPLIED.** Acting on these changes which grid row prices
> a policy - that is seam (a) BLESSED CALCULATION LOGIC - on the live July
> book, which is seam (c). Both need Tanish's explicit go. This file records
> the answers and the measured state; it is not a change.
>
> Every figure below was read off the LIVE instance on 2026-08-14, and
> re-read on local. The two agree on all ten policies.

## The five answers

| # | Ask | Her answer, verbatim | Status |
|---|-----|----------------------|--------|
| 1 | Fire: preferred/referred vs decline (#3, #6, #7) | *"go for Preferred unless specifically mentioned in the remarks column."* | **CLOSED for July**, one forward question - see the column conflict below |
| 2 | Tata AIG GMC line vs the combined GMC/GPA/GTLI line (#1, #2, #4) | *"For Tata AIG, it will be the Tata AIG line."* | **CLOSED** for #1/#2; #4 is an inference - see below |
| 3 | `B6366274` (Care Health, "Asia") - SME or travel? | *"It's Travel"* | **CLOSED**, and it moves the policy OUT of SME |
| 4 | Cat A or Cat B for IndusInd and Care Health | *"It will come under Cat A. (will be added in Grid going forward)"* | **CLOSED** - exactly the two insurers `grid_name_maps.py` records as missing |
| 5 | Is `Type of Policy` the column to rely on going forward? | *"Yes it will be in every file"* | **CLOSED**, and structurally the most important of the five |

## Two things to carry, neither of them blocking

**The Fire discriminator names a different column than last time.** On
2026-08-07 (items 3/4/7) the answer was that `Fire (Decline)` appears VERBATIM
in the **Plan Type** column. Today the exception lives in the **remarks**
column. Those are two different fields.

It does not matter for July, and that is measured rather than assumed: on all
four July Fire policies `plan_type` is `'Fresh'` or `'Renewal'` and `remark`
is `''`. Both readings therefore give **Preferred** for every one of them. The
conflict only bites in a month where a Decline actually appears, so it needs
one confirming line before the next cycle, not before this one.

**#4 rides on an inference.** She wrote *"For Tata AIG, it will be the Tata
AIG line."* #1 and #2 are Group Mediclaim, so they are directly answered. #4
is Group **Personal Accident**, and the question she was replying to named GPA
explicitly ("does Group Personal Accident go on the combined line?"), so
reading her sentence as covering it is reasonable - but it IS a reading, and
**Rs 30,508.47** rides on it. Cheap to confirm; recorded rather than assumed.

## What the answers do NOT unblock - the measured blocker

The answers were necessary. They are not sufficient, for two reasons found by
reading the live data rather than the mail:

**CORRECTION 2026-08-14 (measured on hosted, after the fact).** This section
originally said the live `sub_line` dimension is `EXACT` over
`sme_sub_line`. That was measured on **LOCAL ONLY** and generalised to hosted
on the reasoning that the rate grids are byte-identical. They are - but grid
CELLS are book data while `RateDimension` rows are written by `persist_draft`
whenever the books were last loaded, and hosted's were loaded later. **Hosted
was ALREADY `MEMBERSHIP` over `sme_sub_line_map`; only local was stale.** The
act no-opped that step on hosted ("already wired - nothing to do") because it
was written to be idempotent, but the claim below was wrong for hosted.

**1. `sme_sub_line_map` does not exist.** Not empty - absent. There is no
`MembershipTable` by that name on either instance. The `sub_line` dimension is
therefore underivable for every SME policy, which is why all ten hold and why
the resolver reports the unrelated Jewellers-Block cell as its nearest
candidate. `sme_insurer_category` by contrast has **18** entries and works.

**2. `segment` is empty on all ten SME policies.** The dimension as declared
in `grid_parse_specs._SME_DIMENSIONS` sources `sub_line` from a table whose
`source_field` the notes describe as `segment` - and `segment` is `''` on
every SME row in the July book. The real classification is in
`product_attributes['type_of_policy']`: `Group Mediclaim`, `Fire Insurance`,
`Professional Indemnity`, `Group Personal Accident`, `Asia`,
`Burglary Insurance`. This is precisely what answer 5 confirms will keep
arriving.

### The shape the table has to take, and why there is only one

From `rate_resolver._membership_lookup`: `source_key` is compared against
`table.source_field`, but `match_attrs` is matched against
`policy.product_attributes` ONLY (`attrs = policy.product_attributes or {}`).
The insurer is a plain `Policy` field, NOT a product attribute.

So a table keyed on `type_of_policy` **cannot express answer 2** - it has no
way to say "Group Mediclaim, but only for Tata AIG", and mapping
`Group Mediclaim -> TATA_AIG_GMC` unconditionally would wrongly price HDFC
(row 21) and everyone else (row 19).

The shape that does work is the inverse:

```
MembershipTable(product=SME, name='sme_sub_line_map', source_field='insurer')
  source_key='Tata AIG General Insurance Company Limited'
      match_attrs={'type_of_policy': 'Group Mediclaim'}        -> TATA_AIG_GMC
      match_attrs={'type_of_policy': 'Group Personal Accident'} -> TATA_AIG_GMC   (answer 2, inferred)
      match_attrs={'type_of_policy': 'Fire Insurance'}          -> FIRE_PREFERRED_REFERRED
  source_key='ICICI Lombard General Insurance Company Limited'
      match_attrs={'type_of_policy': 'Professional Indemnity'}  -> LIABILITY_ALL
      match_attrs={'type_of_policy': 'Fire Insurance'}          -> FIRE_PREFERRED_REFERRED
  source_key='IndusInd General Insurance'
      match_attrs={'type_of_policy': 'Fire Insurance'}          -> FIRE_PREFERRED_REFERRED
      match_attrs={'type_of_policy': 'Burglary Insurance'}      -> BURGLARY
```

Verbose, but it is CONFIG DATA - versioned, audit-logged, editable without a
release - which is what the rule requires. No code change is implied.

`LIABILITY_ALL` for Professional Indemnity and `BURGLARY` for Burglary are the
two mappings the 12-Aug mail said we would take care of ourselves unless told
otherwise; she did not object.

## The tenth policy - nobody asked about it

The July book carries **10** SME policies. The mail listed 9.

| | |
|---|---|
| Policy | `7700057776` |
| Partner | Prithvi Money IMF Pvt. Ltd |
| Insurer | Tata AIG General Insurance Company Limited |
| Type of Policy | `Fire Insurance` |
| `plan_sub_type` | `MULTI- YEAR` |
| **Net premium** | **0.00** |
| Status | HOLD, same underivable `sub_line` |

The zero premium is why the mail's total still foots to the whole SME book -
Rs 7,06,400.94 either way. It needs the same Fire mapping as the others, and
its zero premium should be looked at separately: a genuine zero is fine, a
missing one is not.

## The money

All 10 SME policies are on HOLD today, on both instances.
**Rs 7,06,400.94 of net premium** - the single largest held line in the July
cycle. What the commission on it comes to is not stated here, because no rate
has resolved yet; that number exists only after the mapping lands.

## What is needed to act

1. Tanish's explicit seam (a) + (c) go.
2. Create `sme_sub_line_map` as above (config data, effective 2026-07-01).
3. Add the two `sme_insurer_category` entries from answer 4:
   `IndusInd General Insurance -> CAT_A`, `Care Health Insurance Ltd -> CAT_A`.
4. Decide `B6366274`'s route - answer 3 takes it out of SME, and a Travel
   path is a separate question from the SME grid.
5. Re-run `calc` and diff the before/after, per record, before anything is
   called done.
