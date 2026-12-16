# FIX_DOSSIER - the reasoning behind every money-path fix

Append-only. One `## ` entry per change to a module that decides what a
partner is paid (the list is `MONEY_PATH` in `scripts/fix_proof.py`).
`python scripts/fix_proof.py` REFUSES a money-path change that has no entry
here, or whose entry has an empty section - and preship runs it, so this is
a gate, not a habit.

### Why it exists

Tanish, 2026-08-20, after I shipped a change whose tests all passed and
which was wrong in two places anyway - both found only because he asked
"are you sure?":

> i cannot ALWAYS FLAG THIS SHIT... tests made to satisfy the problem
> temporarily so that u can say the test was passed n that test was just a
> funnel u made urself so that the test qualifies.

The mechanical half of that is enforced by `fix_proof.py`, which takes the
fix away and demands the tests notice. This file is the other half: the
reasoning, written down where someone else can read it, instead of asserted
in a chat message.

### The five questions, and the incident each one comes from

**1. THE GENERAL RULE.** State the rule the fix implements WITHOUT naming
the bug. If it can only be stated as "make this input work", it is a patch.
*Incident: s99 specificity was thought of as "make the PA entry win", so
ranking by `len(match_attrs)` looked right. Stated as a rule - an entry
wins when it states everything the other states and more - counting is
obviously not it.*

**2. ADJACENT INPUTS.** A MEASURED table: the input you fixed, plus its
neighbours - different casing or spelling, a missing attribute, an extra
one, another insurer/partner/slab/month - and what each does NOW.
*Incident: s99. The fixed input was right; the same token in different
casing priced at 10.0000 where 15.0000 was owed, with no hold on it.*

**3. THE SAME VALUE ELSEWHERE.** Name every other layer that reads the same
field or token and show they read it the SAME WAY.
*Incident: s99. `ingestion` read `Type of Policy` through `normalize_name`;
`rate_resolver` compared it verbatim. Each was defensible alone.*

**4. SURVIVES REGENERATION.** What happens when the data under the fix is
re-loaded, rolled to a new month, re-ingested or re-published? If the fix
evaporates, say what catches that.
*Incident: s99 / U-06. Membership refinements do not carry into a new
month's table - fail-safe until a generic entry survived beside a dropped
refinement.*

**5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY?** Assume the fix is subtly
wrong. Does the system HOLD and surface, or produce a plausible number? A
number is not shippable.
*Incident: the standing product rule. NO SILENT WRONG PAYOUT.*

---

## 2026-08-20 - membership refinement, and one reading of one token

FILES: backend/core/rate_resolver.py

RED PROOF: reverting `backend/core/rate_resolver.py` alone, with every other
change still in place, turns `test_the_condition_reads_the_token_as_the_front_door_does`,
`test_rival_conditions_are_a_TIE_even_at_different_lengths` and
`test_a_non_refining_undecidable_entry_STILL_blocks` RED. Verified by
`scripts/fix_proof.py --baseline HEAD~1` on 2026-08-20, not by hand.

1. THE GENERAL RULE
Two membership entries for the same source key are only rankable when one
is a strict REFINEMENT of the other - it states every condition the other
states, and at least one more. Then it wins, because it is a narrower
statement about the same policies rather than a rival claim about one.
Entries that are not in that relation are RIVALS at any length, and rivals
tie; a tie is the AMBIGUOUS hold that already existed. Separately: a
condition is compared in the same canonical form the layer that produced
the value used, so one token has one reading across the system.

2. ADJACENT INPUTS
Measured on the test rig against the loaded July health book (TYPE_2:
`ROW_PA` FRESH 15.0000, insurer default row 10.0000):

| input | before | now |
|---|---|---|
| `'Group Personal Accident'` exact | ROW_PA 15.0000 | ROW_PA 15.0000 |
| `'  GROUP  personal Accident '` | generic row, **10.0000, no hold** | ROW_PA 15.0000 |
| `'GPA'` | generic row 10.0000 | generic row 10.0000 (a different token, deliberately) |
| `type_of_policy` absent | UNDECIDABLE hold | UNDECIDABLE hold |
| `flagged='true'` vs `True` | generic row | generic row (bools stay type-strict) |
| rival conditions, 1 attr vs 2 | **longer silently won** | AMBIGUOUS hold |
| generic -> PA -> PA+tier chain | deepest won | deepest wins |
| insurer absent from the table | HOLD | HOLD |

Measured on the live local database the same day: 143 policies in the July
cycle, **0** with a blank `type_of_policy`; **6** live MembershipTables,
**0** source keys carrying both a generic and a conditioned entry (so no
existing lookup can move); `health_rate_row` is consumed by one MEMBERSHIP
dimension and never a SCOPE one, so no vocabulary collision is reachable;
**0 of the 90** health cells omit `rate_row`, so an undecidable row cannot
fall through to a catch-all. The whole-cycle dry run moved exactly one
record, unchanged from before the correction.

3. THE SAME VALUE ELSEWHERE
`type_of_policy` is read by three layers. `ingestion.apply_type_of_policy_product_override`
reads it through `normalize.normalize_name` (casefold + collapse).
`rate_resolver._attr_equal` now reads it the same way - it did not before,
which is the defect. `grid_membership.add_alias` WRITES the condition
verbatim, which is fine because the comparison is what normalises. Adjacent
but deliberately NOT changed: `MembershipEntry.source_key` is still
compared verbatim; its failure mode on a mismatch is no entry at all, which
is a HOLD, and widening it would change how six live tables match.

4. SURVIVES REGENERATION
Re-loading THIS month's grid is safe, verified rather than assumed:
`grid_loader.persist_draft` only ever writes entries whose signature has an
EMPTY `match_attrs`, and never deletes - so a re-load cannot overwrite or
remove a refinement. A NEW MONTH does not survive: tables are keyed
`(product, name, effective_month)` and the resolver reads only the latest
on-or-before the policy date, so the August book creates a fresh
`health_rate_row` with the generic entries only. Nothing catches that yet.
It is logged as **U-06** in `docs/DECISIONS.md`, it is not triggered by the
D-23 act, and it must be settled before the August book is loaded.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY?
It holds, everywhere except one place. A rival pair holds (AMBIGUOUS); a
missing discriminator holds (UNDECIDABLE); an insurer with no entry holds;
a member value with no cell holds. A wrong ranking cannot pay, because
winning requires containment - an entry can only beat one whose every
condition it also states, which is a strictly narrower reading of the same
row, never a different one. The single path where being wrong PAYS is U-06
above, which is why it is written down open rather than closed quietly.


## 2026-08-25 (s101) - candidate-set membership, the slab as a rule input, Fresh Multi-Year, and the multi-year base guard

FILES: backend/core/rate_resolver.py, backend/core/normalize.py, backend/core/grid_membership.py, backend/core/ingestion.py, backend/core/calc_runs.py, backend/core/payouts.py, backend/core/zero_sweep.py

RED PROOF: reverting `backend/core/rate_resolver.py` alone turns
`CandidateSetTests.test_every_reading_agreeing_prices_with_no_single_cell`,
`test_readings_that_differ_hold_naming_each_reading`,
`test_an_any_cell_on_one_row_is_a_real_reading` and
`PartnerSlabRuleInputTests.test_the_rule_fires_only_for_the_named_slab` RED;
`normalize.py` alone: `test_fresh_multi_year_is_fresh`,
`test_is_multi_year_reads_plan_type_or_sub_type`; `grid_membership.py`
alone: `CandidateSetAliasTests.test_writes_one_sorted_entry_and_notes_it`;
`ingestion.py` alone: `PlatformNoteDuplicateTests` and
`PlatformAttributeSignatureTests.test_a_confirmed_policy_still_compares_equal_to_its_own_row`;
`calc_runs.py` alone: `RunSiteMultiYearHoldTests.test_unconfirmed_multi_year_is_held_with_money_nulled`;
`payouts.py` / `zero_sweep.py` alone:
`test_engine_and_provenance_surfaces_read_an_agreed_record` and
`AgreedReadingProvenanceTests`. Verified by `scripts/fix_proof.py` on
2026-08-25 (output in the WORKLOG s101 entry), not by hand.

1. THE GENERAL RULE
Four rules, each stated without its bug. (i) When a source token maps to
MORE THAN ONE group and nothing on the policy decides between them, the
policy is priced only if every candidate reading resolves to the same rate
and basis; otherwise it holds naming each reading. A choice between rows
that price identically cannot pay the wrong number; a choice between rows
that differ is a fact nobody has given us. Readings are never ranked
against each other. (ii) A rule may condition on WHICH slab the partner
reads, resolved the way STEP 0 resolves it. (iii) A multi-year policy in
its first year is FRESH business; what the rate MULTIPLIES for a
multi-year policy is confirmed per policy until the general rule is
settled - and a figure whose base is unconfirmed is held at the run site.
(iv) A platform-authored note on a policy (a `concord:` attribute) is not
part of the client's row content, so a re-upload of the same book is a
duplicate, not a conflict against our own note.

2. ADJACENT INPUTS
Measured on the test rig (synthetic rows A/B/C/D, base fixture) and the
live July book (2026-08-25), before and after:

| input | before | now |
|---|---|---|
| set {A,B,C}, RENEWAL 2.8/2.8/2.8 | no entry -> HOLD naming another insurer's cell | priced 2.8000, rate_cell None, readings recorded |
| set {A,B,C}, FRESH 17.5/14/10.5 | same HOLD | HOLD naming `A -> 17.5; B -> 14; C -> 10.5` |
| set where C has no RENEWAL cell | HOLD | HOLD `C -> HOLD [MATCH]` (a row with no cell is not a row that agrees) |
| set {A,B} 2.8 + C a single 15 ANY cell (the HDFC deductibles shape) | HOLD | HOLD `C -> 15` - the ANY cell IS that row's reading; specificity ranks cells within one reading, never across rows |
| refinement plan_name='Plan A' -> A over the set | UNDECIDABLE/AMBIGUOUS | 17.5 on one cell; 'PLAN A' (case) same; 'Plan Z' -> the set -> holds |
| refinement to a two-row set {A,B} | n/a | RENEWAL agrees 2.8; FRESH 17.5 vs 14 holds; blank plan -> full set -> holds naming D's 15 |
| undecidable entry with a value OUTSIDE the set | UNDECIDABLE | UNDECIDABLE (unchanged - an unseen reading still blocks) |
| undecidable entry INSIDE the set | UNDECIDABLE | priced on the set (its reading is already checked) |
| two rival conditioned entries, equal cells | AMBIGUOUS hold | priced (9 = 9); cells 9 vs 11 -> AMBIGUOUS hold |
| single-value entry | one cell | one cell, no `membership_candidates` key |
| live HDFC renewal `2856 2055 1857 5703 000` (plan blank) | HOLD "candidate cell ROW_MANIPAL_CIGNA" | HOLD `2.8000 x4 vs ROW_HDFC_NONPREF_DEDUCT 15.0000` (the sandbox run in the WORKLOG entry is the measurement) |
| `partner_slab` for SLAB_B vs SLAB_A on PORTABILITY | rule unexpressible | 5 for SLAB_B, grid 0 for SLAB_A; FRESH SLAB_B untouched (10); a dated assignment moving the partner wins over the legacy FK |
| 'Fresh Multi-Year' / 'fresh multi year' / 'Fresh MultiYear' | unrecognised -> HOLD | FRESH |
| 'Multi-Year', 'Renewal Multi-Year', 'Fresh Long Term', 'Fresh Multi-Year 3' | unrecognised | unrecognised (unchanged) |
| plan_type 'Fresh' + sub type 'MULTI- YEAR ' (7700057776) | priced at full, nothing to look at (D-24's zero premium masks it) | multi-year flag -> run-site HOLD unless confirmed |
| confirmed policy (`concord:multi_year_base`=FULL_PREMIUM) | n/a | CALCULATED 17.5000 / 10,704.12 on the rig |
| a confirmation token nobody defined ('DIVIDED_BY_TENURE') | n/a | HOLD (fail safe) |
| re-upload of a confirmed policy's row | would be an identity CONFLICT (HELD) | DUPLICATE |

Measured on a migrated byte copy of the local database the same day (the
live file is still at migration 0030 and has no `alternatives` column - the
count below is of the copy after 0031, before the act): 6 live
MembershipTables, 0 entries with alternatives, 0 source keys with two plain
entries (add_alias refused that shape all along), so no existing lookup
changes until the act writes the HDFC set; 0 RateRules of any product, so no rule fires until the
act writes PORTABILITY_SAAS_5; 1 policy with 'Fresh Multi-Year' and 1 with
sub type 'MULTI- YEAR' in July; 143 of 143 July policies carry no
`concord:` attribute.

3. THE SAME VALUE ELSEWHERE
`member_values()` on MembershipEntry is the ONE reading of a set:
`_membership_lookup` (both matched and undecidable), `add_alias`'s legality
/ collision / signature checks and `list_entries` all call it. The
`source_token` a candidate set was keyed on is carried in the derivation's
provenance and read by the hold reason and `applied_rules` - never re-read
off the policy by a second path. `is_multi_year` is read by
`multi_year_guard.is_multi_year_policy` only; the transaction TYPE is still
`normalize_transaction_type` (engine, resolver, payout_holds composition)
and the multi-year spellings map to FRESH there, so a multi-year policy is
FRESH to every layer and multi-year to exactly one, the guard. The
`concord:` prefix is defined once (`ingestion.PLATFORM_ATTR_PREFIX`) and the
three signature builders share `client_attributes()`; `rate_resolver` reads
`product_attributes` for match_attrs, and no client column can produce a
`concord:` key (ATTRIBUTE_FIELDS is the only front-door source, pinned by
test). `partner_slab` for a rule is `partner_slabs.slab_for`, the same call
STEP 0 makes - never `Partner.partner_type`, never the legacy FK directly.
An agreed record's `rate_cell` is NULL and three readers were taught the
new shape: `payouts.rate_grid_ref` (version from applied_rules),
`zero_sweep._unexplained_provenance` (names the readings) and
`remark_guard.resolved_sub_lines` (every candidate is a row it was priced
on).

4. SURVIVES REGENERATION
Re-loading THIS month's grid: `grid_loader.persist_draft` writes only the
entries the health spec's `memberships` cells declare (grid_parse_specs
`_health_block`: B7, B8, B10, B11, B13, B14, B22, B24, B25, B29 - the HDFC
rows B16-B20 are NOT among them, so the loader writes NO HDFC entry at all)
and never deletes. The protection against a re-load clobbering the set is
therefore ABSENCE, not the loader's conflict check (corrected on the s101
review - the first draft of this paragraph credited the conflict check,
which compares `member_value` only and would matter only if someone added
B16-B20 to the memberships cells). The refinements carry match_attrs and
are invisible to the loader either way. A NEW
MONTH: the U-06 gap is unchanged and now covers alternatives too - the
August table starts bare, and the HDFC set, its refinements, the PA entry
and the Star Health pair all have to be re-declared (map_grid_names is
idempotent and declared data, so that is one command per month; still not
automatic, still logged as U-06). The RateRule is versioned by
effective_month and read by `_active_rules` for every later month until
superseded - it survives. The multi-year confirmation lives on the policy
row: a re-ingest that stages the row DUPLICATE leaves it; a
retire-and-re-ingest loses it and the guard HOLDS again (fail safe, and the
act is re-runnable). The template row is tracked data; ensure_source_template
recreates it.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY?
Candidate sets: it holds wherever readings differ, wherever a reading has
no cell, wherever an unseen (outside) reading exists, and wherever the set
was never declared. The single path where being wrong PAYS is a candidate
set that is INCOMPLETE - a row that should have been a candidate and was
not declared - which is the same exposure a single wrong alias has today,
and why the HDFC set names all five rows including the one that makes it
hold. The slab input: a missing slab is absent -> the rule is undecidable
-> HOLD. Multi-year: an unrecognised spelling holds upstream; a recognised
one without a confirmation holds at the run site; a confirmed one pays on
the full premium she gave for exactly that policy. The remaining exposure
is the one in the brief: if C-04 settles as divide-by-tenure, the ONE
confirmed policy is right by her own words and every other multi-year
policy is held. Platform attributes: excluding a `concord:` key from the
signature can only turn a would-be CONFLICT into a DUPLICATE for a key the
platform itself wrote; it can never make two different client rows equal.


### s101 review addendum (2026-08-25, same day) - nine refuters, one critic

Re-verified first-hand before anything changed; the WORKLOG s101 follow-on
lists all findings. The ones that changed money-path code, with their RED
proof under `scripts/fix_proof.py` (23 checks, 0 failed, on the second run):

- `normalize.is_multi_year` FAILED OPEN on an unlisted sub-type spelling
  ('Multi Year (3 Yrs)', an en-dash): FRESH priced at full premium, no hold.
  The flag now matches any `multi` in plan type or sub type - it gates a
  HOLD, so the unknown spelling must err towards holding; the transaction
  TYPE stays exact-match because it decides a rate. Pinned in
  `test_the_flag_fails_safe_on_unlisted_spellings` and
  `test_unlisted_multi_year_spellings_still_flag`.
- `zero_sweep._explained` did not know a terminal RateRule (FORCE_NIL /
  FORCE_RATE 0) - such a zero was swept as UNEXPLAINED with "predates the
  D2 resolver" as provenance, an over-hold with a false reason. It now names
  the rule (`RulePricedZeroTests`).
- `payouts.rate_grid_ref` returned nothing for a rule-priced record and a
  label for an agreed-reading HOLD; it is now gated on the record asserting
  a figure and reads the resolver's recorded version for both agreed and
  rule-priced records.
- The candidate-set rule "same rate AND basis" was only tested on rate:
  `test_readings_that_agree_on_rate_but_not_basis_hold` (NET vs OD at the
  same number HOLDs).
- `grid_membership.list_entries` compared two dicts when two refinements of
  one row differed only in match_attrs (TypeError, the operator listing went
  dark); the SCOPE collision universe and `_legal_tokens` read
  `member_value` only - all three now go through `member_values()`.
- Multi-year flag vs templates: a layout that does not map `Plan Sub Type`
  drops the flag silently; every TRACKED layout is pinned to map it
  (`MultiYearFlagReachesEveryTrackedLayoutTests`). A hand-made template
  without it remains a residual, stated here.


## 2026-08-26 (s102) - group PA is SME business; the PA-row guard

FILES: backend/core/ingestion.py, backend/core/calc_runs.py, backend/core/pa_guard.py (new)

RED PROOF: reverting `backend/core/ingestion.py` alone turns
`TypeOfPolicyProductOverrideTests.test_group_personal_accident_stays_on_the_sme_grid`
and `test_gpa_case_and_whitespace_noise_stays_on_sme_too` RED (the old table
re-points them to HEALTH); `backend/core/calc_runs.py` alone turns
`RunSitePaHoldTests.test_pa_off_the_pa_row_is_held_with_money_nulled`,
`test_ordinary_health_business_prices_as_before` and
`test_a_pa_record_already_held_is_not_double_counted` RED (the guard is
never called; the counter never exists); `backend/core/pa_guard.py` (new) reverted =
absent turns every `PaGuardPredicateTests` case RED at import. Verified by
`scripts/fix_proof.py` on 2026-08-26 (output in the WORKLOG s102 entry).

1. THE GENERAL RULE
(i) The front door re-points a product line only on a `Type of Policy`
value finance has ruled belongs to another grid; a value nobody has ruled
on keeps the file's product. A GROUP personal accident policy is SME
business on the SME grid's GMC/GPA/GTLI row (Pooja 2026-08-26), so no
re-pointing applies to it. (ii) A HEALTH record for personal-accident
business asserts a figure only when that figure came from the health grid's
own PA row; any other provenance is held at the run site. The engine is not
consulted for either.

2. ADJACENT INPUTS
Measured on the test rig and the live local database (2026-08-26), before
and after:

| input | before | now |
|---|---|---|
| 'Group Personal Accident' (any casing / whitespace), SME row | re-pointed to HEALTH | stays SME |
| 'Group Mediclaim', 'Asia' | SME / TRAVEL | unchanged |
| 'Personal Accident' (individual; spelling unobserved) on an SME row | SME, no sub-line entry -> HOLD [DIMENSION] | unchanged - HOLD |
| 'Personal Accident' on a HEALTH row | priced on the insurer's ORDINARY health row, no hold | HOLD `PERSONAL ACCIDENT ROW UNCONFIRMED (D-23, 2026-08-26)` naming the row it came off |
| HEALTH PA record whose cell IS ROW_PA | n/a (no entry existed) | CALCULATED, untouched (predicate) |
| HEALTH PA record with rate_cell None (agreed reading / rule) | priced | HOLD ("not a grid cell") |
| 'PERSONAL ACCIDENT', 'Personal Accident Cover', 'Individual PA', 'PA', 'Accident Shield' - and the same in plan_name / plan_sub_type / segment / plan_type | priced on the ordinary row | HOLD (fail-safe substring / whole-word) |
| 'Family', 'Individual', 'Sarvah Param', 'Health QuBE - Super Saver', 'Care Supreme' | priced | priced (untouched - 'Pa' inside a word is not PA) |
| a zero-rate PA policy | zero sweep | zero sweep first; one hold, one counter |
| live: policies that look like PA business | 4, all SME 'Group Personal Accident' (1 July + 3 in June test batch 7) | same; 0 HEALTH; 0 records the guard would hold |
| a code-change PA renewal (NIL by C6, rate 0, no cell) - found by the s102 silent-pay lens | CALCULATED NIL, transaction-gate provenance | unchanged: a zero-rate record is the zero sweep's business, the guard skips it (before the review fix it was re-held every run with a reason naming "a candidate reading or a rule") |
| 'Personal Protect', 'Personal Guard', 'P.A.', 'Personal Accdent' on a HEALTH row (the s102 silent-pay lens) | priced on the ordinary row | STILL priced on the ordinary row - the regex cannot see a marketing plan name; see 5 |
| live `0239922493` (July, Tata AIG, Money2me TYPE_2) | HOLD [DIMENSION] no cell derivable | with the s102 act's ONE entry: CALCULATED 5.0000 / 1,499.57 (her 0.05; the rehearsal in the WORKLOG) |
| another insurer's group PA next month | would land on HEALTH and price on its ordinary row | SME, no entry -> HOLD until named |

3. THE SAME VALUE ELSEWHERE
`type_of_policy` is read by three layers: the front-door override table
(normalize.normalize_name, exact key - now without the GPA key), membership
`match_attrs` (casefold + collapsed whitespace, s99 - the sub-line entry the
act writes matches 'Group Personal Accident' with the trailing space her
file carries, because the front door already strips it and the resolver
compares normalised), and `pa_guard` (case-insensitive regex over every
naming field). The SME sub-line map reads the same attribute unchanged through
`match_attrs`; the Fire remark guard does NOT read it (it is keyed on the
RESOLVED sub-line token in `applied_rules` - corrected on review, the first
draft said both read it). The hold reason is rendered verbatim by ChainView /
PayoutDrawer; `RunSummary.pa_row_held` joins `as_dict` beside the other
three counters and the s102 act prints it. PROPAGATION_MAP updated.

4. SURVIVES REGENERATION
A re-ingest of the 25-Aug book: the `0239922493` row now stages DUPLICATE
of the stored SME policy (before s102 it staged as an identity conflict,
because the front door re-pointed it while the stored policy was SME) -
re-rehearsed in the WORKLOG s102 entry. The sub-line entry lives on the
`sme_sub_line_map` table effective 2026-07-01, so it carries the same U-06
month-rollover exposure as every membership entry (already on record). The
guard is code and needs no data; it fires on next month's data exactly as
on this month's.

5. HOLDS OR PAYS
Wrong -> HOLDS on every path measured for the inputs the guard can SEE: an
unlisted type keeps the file's product (SME with no entry holds; HEALTH PA
holds on the guard); an agreed reading or rule on a PA policy holds. THE
RESIDUAL PAY PATH IS LIKELY, NOT THEORETICAL (the s102 silent-pay lens,
re-verified): the health file carries PLAN NAMES in `Type of Policy`
('Sarvah Uttam', 'Elevate' ...; 'ACTIV ONE MAX' sits in `plan_name` beside
a `Type of Policy` of 'Family'), so an individual PA
policy will most likely arrive under its marketing name ('Personal
Protect', 'Personal Guard', 'P.A.'), which carries neither 'accident' nor
a whole-word PA/GPA - and prices on the insurer's ordinary health row with
no hold, exactly as before s102. The regex cannot be completed from this
side; the fail-safe shape is either the client's own labelling (asked,
08-26 draft item 4) or a positive vocabulary of known health plan names
(every unknown plan name on HEALTH holds) - a product decision, not a
patch. Also on record: a `Health-PA` SEGMENT row is routed to TRAVEL by
her 08-03 answer and this guard is HEALTH-only (C-06). The act's own pay
path is her figure: 5.0000 on the GMC/GPA/GTLI row, the only cell the
entry can reach.


### s102 review addendum 2 (2026-08-26) - the approval-time belt for the run-site guards

FILES: backend/core/approvals.py (+ tests_approvals.RunSiteGuardBeltTests,
tests_calc_runs.RunSummaryShapeTests)

RED PROOF: reverting `backend/core/approvals.py` alone turns
`RunSiteGuardBeltTests.test_unconfirmed_multi_year_cannot_be_approved`,
`test_pa_off_the_pa_row_cannot_be_approved`,
`test_fire_with_unreadable_remark_cannot_be_approved` and
`test_the_belt_names_every_run_site_guard_in_run_order` RED. Verified by
`scripts/fix_proof.py` (output in the WORKLOG s102 follow-on 2 entry).

1. THE GENERAL RULE. A run-site guard's verdict is a property of the
RECORD, checked at every gate money passes - the run site AND the approval
- from ONE predicate module, never re-derived. The zero sweep had such a
belt since s97 (token-acknowledged); the Fire-remark, multi-year and PA-row
guards had none, so a record CALCULATED before a guard existed, or never
recomputed since, could collect four sign-offs with nothing to look at
(found by the s102 completeness critic; exposure today 0 records on the
live database, the class real).

2. ADJACENT INPUTS (measured, tests_approvals): an enqueued multi-year
record without the confirmed base -> APPROVE refused naming MULTI-YEAR, the
record stays at OPERATIONS; with the audited confirmation -> approves to
REVIEW; a HEALTH PA-looking record on an ordinary cell -> refused naming
PERSONAL ACCIDENT; a Fire record with an unreadable Remark on the assumed
row -> refused naming the Remark; an ordinary record -> untouched; EDIT and
REJECT on a flagged record -> never blocked (they never advance money); a
HOLD cannot reach decide() at all (pre-existing). The zero belt is
unchanged (its own token path).

3. THE SAME VALUE ELSEWHERE. `approvals.RUN_SITE_GUARDS` mirrors
`calc_runs._run_one`'s chain after the zero sweep; the order pin reads
_run_one's source and the tuple's module names, so a guard added to one and
not the other fails a test. The approval-queue serializer does not yet
expose a "guard_blocked" mirror the way it mirrors batch_locked; the
refusal is the server's ApprovalError text, which the UI shows verbatim
(the same path as the zero-token refusal). PROPAGATION_MAP, CODEBASE_MAP,
FAILURE_MODES FM-12 updated.

4. SURVIVES REGENERATION. Code, not data; fires identically next month. A
recompute that resolves the fact (base confirmed, PA entry written, Remark
read) prices the record CALCULATED and the belt then passes it.

5. HOLDS OR PAYS. Hold-side only: the belt can refuse, never price. Its
failure mode is an over-refusal on a record the run site would also hold -
the same fact, surfaced one step later.

ALSO IN approvals.py / payouts.py THIS ROUND (the UI lens; no money
decision changes): `approvals.money_edit_for` - the one verdict that a
record's figure is an audited EDIT and not the grid's, exposed as
`money_edited` and rendered on every surface that shows the figure (pinned
by `MoneyEditFlagTests`: none without an edit, the latest money edit wins,
a note-only edit is not one); `payouts.audit_timeline` emits `when` in local
time so the lifecycle and the decision history read the same minute
(`test_timeline_and_history_share_one_clock`). Both are presentation of
recorded facts; neither reclassifies or reprices anything.

### s102 review addendum 3 (2026-08-26, follow-on 3 - the export lens)

FILES: backend/core/reports_export.py (+ tests_reports.ExportTests)

The round-2 fix put the EDIT / rule verdict on every SCREEN and missed the
one surface finance actually files: the Master Payout XLSX
(`reports_export.MASTER_PAYOUT_COLUMNS`, column AJ 'Rate Grid'), which
printed `SME-2026-07` beside an EDITed 4% exactly as beside the grid's
5% - the defect, re-created in the export. `_master_grid_ref` now appends
`by rule <code>` / `EDITED at <step>, was <x>%` from the same two server
verdicts (no third wording, no added column - the A1b contract is 36
wide). RED on revert via
`test_master_payout_export_says_when_a_rate_is_an_edit_or_a_rule`. The
partner-facing payout advice is deliberately NOT changed (PROPAGATION_MAP).
No money decision changes; `reports_export` still imports no engine.

### s102 review addendum 4 (2026-08-26, follow-on 3 - the EDIT lifecycle lens)

FILES: backend/core/approvals.py, backend/core/ledger.py (+ tests_approvals
FigureShapeBeltTests / FinalStepSelfOverrideTests / MoneyEditFlagTests /
DecideChainTests, tests_ledger)

A fresh adversary walked every legal sequence through EDIT / APPROVE /
SEND_BACK / REJECT on a database copy and found four things the belts of
addendum 2 did not cover. Each re-verified at its line before anything
changed; all in `approvals.py` (+ `ledger.py` for the clock).

1. THE GENERAL RULE (without naming the bug). (a) A money override needs a second pair
of eyes: the person who last EDITed a record's figures cannot be the one
whose APPROVE makes them final. (b) An EDITED record's figures must follow
from its rate by the blessed formula on its own inputs. (c) The first
approval step's SEND_BACK returns the record to the calculation run.
(d) An EDIT that changes nothing is not an edit. (e) Every timestamp a
screen shows is local-time ISO.

2. ADJACENT INPUTS, measured. (a) At an intermediate step the next
signer sees the EDITED marker (s102), so self-edit-then-approve there is
checked by three people; only the LAST step had nobody after it - the
lens got a figure to APPROVED under one account. DR-5's identity guard
compares the prior-step APPROVE actor only; an EDIT at the same step by
the approver was never considered. (b) An EDIT may set any subset of the
money fields: the lens changed the rate alone (gross/GST/TDS/net left at
the old rate's values - foots, reads computed), the net alone (caught only
at generate by the drift bound), and a set typed to foot (gross 2.3x the
premium reached a document). Measured before building: 40/40 live priced
records and 58/58 on the applied sandbox (incl. both audited July EDITs)
follow from their rate by `engine.compute_amounts` on
`policy.net_premium`. (c) A record the belt refuses could not be
recomputed (run_cycle skips in-chain), sent back (refused at step 0) or
un-rejected (nothing does) - stuck forever, and the belt's own message
promised "recompute the cycle". (d) 12 -> 12 marked a record EDITED
forever. (e) `ledger._history_event` emitted a raw UTC datetime; the
drawer read 07:37 for an event at 13:07.

3. THE SAME VALUE ELSEWHERE. (b) is checked only on
EDITED records - the engine's output is trusted by construction (fixture
money in 200+ tests does not follow from its rate and must keep passing).
`money_edit_for` is the one verdict: `before` is now the PRE-OVERRIDE
figure (the first money edit's before), never a previous edit's; an
override the record no longer carries (withdrawn and recomputed) is not
reported. The chain row, the chip, the queue tag, the review diff, the
drawer and the export all read that one dict. The first-step Send back
button stays live and says "Send back to calculation".

4. SURVIVES REGENERATION (a re-load or a new month). Nothing here touches ingestion or the run
site; a withdrawn record is recomputed by the next run exactly as an
untouched one. COUPLING recorded in PROPAGATION_MAP: `figures_off_formula`
re-derives on `policy.net_premium`, as `engine.calculate_for_policy` does
today - a motor OD/TP base (D-03) or a divided multi-year base (MY-1) must
teach it the same base the day it is built, or every such EDITED record
is refused at approval (loud, not wrong).

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? All hold-side: (a)/(b) refuse an APPROVE, (c) opens a
way OUT of a refusal, (d) refuses a write, (e) is presentation. None can
price. RED on revert: `FinalStepSelfOverrideTests`, `FigureShapeBeltTests`,
`test_send_back_at_first_step_withdraws_to_calculation`,
`test_a_no_op_edit_is_refused_and_leaves_no_mark`,
`test_two_edits_on_different_fields_report_both_from_the_original`,
`test_a_withdrawn_and_recomputed_override_is_not_reported`,
`test_history_when_is_local_time`. Two pins RECALIBRATED, not weakened:
`test_send_back_at_first_step_refused` -> withdraws;
`test_the_latest_money_edit_wins` -> `before` is 20.0000, the original.
## 2026-08-27 (s103) - a Health-PA segment row is HEALTH business, not travel

FILES: backend/core/ingestion.py (+ tests_ingestion.MapProductOverrideTests)

RED PROOF: reverting `backend/core/ingestion.py` alone, with every other
change still in place, turns
`MapProductOverrideTests.test_health_pa_maps_to_health_not_travel` and
`test_both_spellings_of_health_pa_are_listed` RED - the old table returns
TRAVEL for the first and None for the second. Verified by
`scripts/fix_proof.py` on 2026-08-27.

1. THE GENERAL RULE
The segment cell decides the PRODUCT LINE, and a variant token maps to the
product line the client has ruled it belongs to - under every spelling of
that token the client actually uses. Where two answers exist, the one that
governs is the latest one that answers the question as asked; an older
answer to a differently-worded question does not survive it. A token nobody
has ruled on still returns None and ERRORs the row, so the table never
invents a product line - it only records rulings.

2. ADJACENT INPUTS
Measured on 2026-08-27 by calling `ingestion.map_product` on each token
(`normalize_name` folds case and whitespace, keeps hyphens):

  'Health-PA'                -> HEALTH   (was TRAVEL)
  'Health-pa'                -> HEALTH   (was TRAVEL)
  '  HEALTH-PA  '            -> HEALTH   (was TRAVEL)
  'Health - PA'  (spaces)    -> HEALTH   (was None -> ERROR; key added)
  'HEALTH - PA'              -> HEALTH   (was None -> ERROR)
  'Health -PA' / 'Health- PA'-> None -> ERROR  (unchanged, deliberate)
  'Health PA' (no hyphen)    -> None -> ERROR  (unchanged, deliberate)
  'HealthPA'                 -> None -> ERROR  (unchanged, deliberate)
  'PA' / 'Personal Accident' -> None -> ERROR  (unchanged, deliberate)
  'Health-GPA'               -> None -> ERROR  (unchanged, deliberate)
  'Group Personal Accident'  -> None -> ERROR  (unchanged; that token is a
                                Type-of-Policy value, handled by the s102
                                TYPE_OF_POLICY_PRODUCT_OVERRIDES table on a
                                DIFFERENT column, and it maps to SME)
  'Health-Travel' / 'Health - Travel' -> TRAVEL (unchanged)
  'Health'                   -> HEALTH   (unchanged)

The spaced spelling was added because the client uses both: her 2026-08-03
mail writes "Health - Travel, and Health - PA" with spaces, the sheet's
Segment column writes "Health-PA" without. That is the same reason the
travel twin has been listed under both spellings since S-0. The half-spaced
forms are NOT added - nobody has ever written them, and their failure mode
is a loud ERROR.

WHAT IS ACTUALLY IN THE BOOKS, counted 2026-08-27 with openpyxl on the
Segment column: `Tanish_July_test Files.xlsx` - Health 95, Health-PA 1,
Health-Travel 2, Motor 126, SME 23, Sme 5. `Master payout July __to be
shared for Tanish.xlsx` - Health 104, Health-PA 1, Health-Travel 4, Motor
135, SME 29, Sme 4, Adjustment 3. The single Health-PA row in each is
Tirupati's (sheet row 12 of the 25-Aug book), rate 0, net payable 0, and
Tirupati is in-house with no payout (D-04). No policy and no staged row in
the local database carries any PA segment at all - the local template does
not map the Segment column, so every loaded row has segment '' or 'Retail'.
NO FIGURE MOVES ON THIS CHANGE TODAY. It decides the next such row.

3. THE SAME VALUE ELSEWHERE
`SEGMENT_PRODUCT_OVERRIDES` is read in exactly one place,
`ingestion.map_product` (grep: two hits, the definition and that function).
`map_product` is the only writer of `Policy.product` at the front door, and
`Policy.product` is what selects the grid in `rate_resolver`. The other
product-steering table, `TYPE_OF_POLICY_PRODUCT_OVERRIDES`, keys on a
DIFFERENT column and runs AFTER this one; it re-points 'Group Personal
Accident' to SME (D-37) and 'Asia' to TRAVEL (D-17), and neither table
knows about the other's keys. That ordering is unchanged. Which health ROW
a PA policy then takes is `pa_guard`'s job, not this table's, and a row it
cannot identify still HOLDs.

4. SURVIVES REGENERATION
This is a front-door table, so it applies at INGEST time only. A row already
loaded keeps the product it was given - the same limitation D-17 hit, and
the reason `scripts/s98_travel_reclassify.py` had to exist for the one row
that predated its fix. There is nothing to reclassify here: zero loaded
rows carry the segment (counted above), so a re-ingest of either July book
is the whole of the change's reach. A NEW month behaves the same way,
because the table is not month-scoped and the ruling is not month-specific.
If a Health-PA row is ever loaded BEFORE this change reaches an instance,
it will need the same one-row reclassify act.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY?
It holds, on the reading that matters. If the client meant travel after all,
a Health-PA policy now lands on the HEALTH grid, where `pa_guard` refuses
any PA policy it cannot place on a real PA row and the record HOLDs with the
reason on it - it does not silently take a health rate. The previous
behaviour was the dangerous one: the travel grid is a flat rate that
resolves cleanly, so a wrong travel classification PAYS. The added spaced
key moves a row from ERROR to HEALTH, which is a move from "no record at
all" to "a record that must still clear the PA guard" - also hold-side.
The one thing this cannot protect against is the client having meant
something neither answer says; that is why C-06 records both answers and
why this entry names the three sources that agree (Pooja 2026-08-26 and
2026-08-19, finance 2026-07-10 C5) against the one that does not
(2026-08-03).


## 2026-08-27 (s104, GRID-1) - a second grid MONTH, and the motor block that must not be read from it

FILES: backend/core/grid_parse_specs.py (+ tests_grid_mayjun),
backend/core/management/commands/grid_load_books.py

RED PROOF: reverting `backend/core/grid_parse_specs.py` alone, with every
other change still in place, turns 10 of the 14 tests in
`core.tests_grid_mayjun` RED - `BOOK_85_MAYJUN` / `BOOK_70_MAYJUN` stop
existing, so `RealBooksTupleTests` (5 tests) and
`MayJuneDimensionParityTests` (3) fail on the missing entries and
`MayJuneBookFileTests.test_mayjun_paths_name_the_may_june_books` and
`test_the_omitted_motor_block_would_store_a_zero_rate` fail on the empty
May-June selection. Reverting
`backend/core/management/commands/grid_load_books.py` alone turns
`GridLoadBooksProvenanceTests.test_a_spec_with_no_load_ref_is_refused`
RED - the old command silently stamps its hardcoded "BLESS load
2026-08-03" string instead of refusing. Verified by
`scripts/fix_proof.py` on 2026-08-27.

1. THE GENERAL RULE
A grid book is loaded for the MONTH its rates govern, and a policy prices
on the book in force at its own issue date. Adding a month is therefore
adding a spec entry, never editing one - and a spec entry declares only
the blocks whose cells are the client's own written rates. A block whose
cells are DERIVED inside the workbook (a formula reading another block) is
not the client's rate for that cell; it is a spreadsheet artifact, and the
spec enumerates it unparsed with the reason rather than storing its
result. Separately: every stored version records the ACT that loaded it,
so a second month cannot inherit the first month's provenance and
sign-off.

2. ADJACENT INPUTS
MEASURED 2026-08-27 by parsing each spec through `grid_loader.parse_book`
and diffing every persisted cell (rate, basis, display decimals, text
flag) against the July book of the SAME slab:

  the two May-June specs, as shipped   -> 343 parsed cells each.
                                          TYPE_1: 343 shared with July,
                                          **0 differing values**, 0 cells
                                          only in May-June, 28 only in
                                          July - all 28 MOTOR.
                                          TYPE_2: same, 32 only in July -
                                          all 32 MOTOR.
  the two July specs                   -> unchanged: 371 / 375 cells.
  a May-June spec WITH the motor block -> 37 motor cells, of which TWO are
                                          an explicit 0.00 payout rate:
                                          `Motor_ Grids!D11` and
                                          `!D18`. D18 is the May-June-only
                                          one; D23/D24/D25/D26 come back
                                          21.857.. / 30.357.. / 26.714.. /
                                          25.499.., which the '0%' format
                                          renders 22/30/27/25 - the 85%
                                          book's OWN Cat A figures, grossed
                                          out of the "70 % grid"
                                          comparison strip in columns U/V.
  the same book, wrong md5             -> BLOCKING `book_md5_mismatch`,
                                          0 blocks parsed.
  the 70% May-June path pinned to the
  85% md5 (the two files swapped)      -> BLOCKING `book_md5_mismatch`,
                                          0 blocks parsed. This is the pin
                                          earning its keep: the four books
                                          sit in one directory and their
                                          names differ by a few characters.
  a hand-copied dimension declaration  -> `MayJuneDimensionParityTests
                                          .test_mayjun_dimension_
                                          declarations_are_identical_to_
                                          july` RED (see section 3).
  a 2026-06-01 spec set as well        -> not created, deliberately.
                                          `rate_resolver` takes the latest
                                          ACTIVE version with
                                          `effective_month__lte=as_of`
                                          (rate_resolver.py:910-914), so a
                                          June policy already resolves the
                                          2026-05-01 set; a second set
                                          would only duplicate the
                                          membership and alias work.

A FINDING THAT IS NOT ABOUT MAY-JUNE AT ALL, and the reason the table
above lists TWO zero cells rather than one: `Motor_ Grids!D11` is
`=V11*(85/70)` over a blank `V11` in BOTH 85% books, and the JULY motor
load already stored its cached 0. Read off the database: MOTOR/TYPE_2
version 14 (DRAFT) and the archived version 4 each carry exactly one
zero-rate cell, `category=CAT_B|vehicle_row=PVT2W_TP_MOTORBIKE_GODIGIT`,
`from Motor_ Grids!D11`. Nothing is payable on it - motor has never been
activated (D-03; both motor versions are DRAFT) - but the landmine the
May-June book was going to lay is already lying in the July draft. It is
in the backlog for the motor release, not fixed here: changing a blessed
July grid version is its own act.

3. THE SAME VALUE ELSEWHERE
Two shared values matter here, and both are read by more than this file.

`RateDimension` is the sharper one. It has NO `effective_month` column -
the same 13 live rows govern May, June and July - and
`grid_loader.persist_draft` (grid_loader.py:702-757) does
`get_or_create(product=..., name=..., is_active=True, defaults=...)` and
then, on an EXISTING row, writes `token_vocabulary`, `match_kind` and
`source_ref` in place (each audited); `specificity_weight`,
`group_specificity_weight` and `is_required` are create-only defaults and
a change to them is silently ignored. So a May-June spec that declared its
dimensions differently would RETROACTIVELY change how JULY resolves. The
May-June entries therefore call the SAME `_health_block()`,
`_travel_block()`, `_life_block()` and `_sme_block()` builders as July -
not copies - and the parity test compares the resulting declarations key
by key. MEASURED: 11 shared declarations per slab, 0 differing; the only
declarations absent from May-June are `MOTOR.category` and
`MOTOR.vehicle_row`, which no May-June block touches, so those two live
rows are not read or written at all. Also verified: no May-June dimension
carries a book-specific `source_ref` (they are field and table names like
`health_rate_row`, never a path or md5) - the book label and md5 go only
into `RateGridVersion.source_ref` (grid_loader.py:872), which is
per-version and per-month by construction.

The second is the month itself. `effective_month` is read the same way by
every layer that versions on it: `rate_resolver._latest_active` and the
version lookup (rate_resolver.py:191-193, 910-914),
`grid_membership._active_table` (grid_membership.py:63-67),
`partner_slabs.slab_for` (partner_slabs.py:46-52) and
`engine.resolve_config` (engine.py:102) all take the latest non-archived
row with `effective_month__lte=as_of`, and `as_of` is the POLICY ISSUE
DATE in both entry points (`rate_resolver.py:879`, `engine.py:265`;
`calc_runs.py:461` calls `record_commission(policy)` with no override).
One reading, five layers. `grid_loader.activate_version`
(grid_loader.py:929-934) archives only the ACTIVE version matching
`(product, partner_slab, effective_month)` - the SAME month - so
activating a 2026-05-01 set cannot touch the July set.

4. SURVIVES REGENERATION
Partly, and the parts that do not are named acts, not accidents.

The SPEC survives everything: it is tracked code, md5-pinned to files that
never change, and `grid_load_books` skips any (product, slab, month) key
already holding a non-ARCHIVED version, so a re-run is a no-op rather than
a duplicate draft.

What does NOT carry is the DATA a month needs beside its cells, and that
is deliberate (`grid_membership.py:31-35`: aliases "do NOT carry into a
new month's table ... deliberately not a silent auto-carry"). A new month
needs, each as its own act: its membership aliases re-applied at that
month (`map_grid_names --month`), the platform-authored `sme_sub_line_map`
table and its entries recreated (no book declares it - `_sme_block`
declares only `sme_insurer_category`), and a `PartnerSlabAssignment`
effective on-or-before that month for every partner with a policy in it.
The failure mode of forgetting any of them is a HOLD, not a rate: an
absent slab row returns None and holds at resolution step 0, an absent
membership table holds at `[MEMBERSHIP]`, an absent alias holds the same
way. `scripts/s104_grid1_may_june.py` performs all of them in one
transaction and refuses if the counts it was written against have moved.

The one thing that would NOT survive a re-load is a wrong dimension
declaration, because the re-sync writes it to the live row for every
month at once. That is what section 3's parity test guards, and it runs on
every commit.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY?
It holds, and the shape of this change is chosen so that it does.

The omission is the hold-side choice. If the five May-June Cat B motor
cells were in fact the client's real rates and we are wrong to skip them,
a motor policy on those rows finds no cell and HOLDs, exactly as it does
today - motor is platform-held anyway, so nothing changes. Had we parsed
them and been wrong, `D18` would have PAID: an explicit 0.00 is a real
zero to every layer downstream, and a partner would have been shown a
finished Rs 0.00 line for a policy that was owed something, with no hold
to look at. `grid_loader` states that asymmetry itself - a dash or blank
is ABSENT (HOLD), an explicit 0 is a real 0.00 payout - and the four
grossed-up cells would have paid too, at rates no human wrote.

Omitting the motor block also closes a structural hole rather than just a
five-cell one. `rate_resolver` picks the latest ACTIVE version with
`effective_month__lte=as_of`, and BOTH July motor versions are DRAFT, so
there is no ACTIVE motor version at any month. A 2026-05-01 motor version
that was ever activated would therefore have become the only ACTIVE motor
grid and would have served JULY motor policies as well as May's. With no
May-June motor draft created at all, `grid_activate --month 2026-05-01`
has nothing motor to activate even if someone passed `--include-motor`.

On the July side the failure mode is not a hold but a no-op, which is
stronger: the cell diff above is 0 differing values on all 343 shared
cells of both slabs, so even if the resolver picked the May-June version
for a July policy by mistake, it would read the same rate. The provenance
change is hold-side in the same way - a spec with no `load_ref` raises
`CommandError` before anything is persisted, rather than defaulting to
another act's name.

## 2026-08-28 (s106, ALIAS-DECLARE-1) - a client answer that exists only as audit history

FILES: backend/core/grid_name_maps.py backend/core/grid_membership.py backend/core/management/commands/map_grid_names.py backend/core/management/commands/check_alias_declarations.py

RED PROOF: reverting `backend/core/grid_name_maps.py` alone turns
`core.tests_alias_declare.DeclaredRealPairsTests
.test_all_nine_client_answers_are_declared` and
`.test_every_declared_sme_sub_line_pair_carries_its_discriminator` RED -
the nine pairs stop existing, so the declared set no longer covers the
aliases the live tables carry. Reverting
`backend/core/grid_membership.py` alone turns all six
`UndeclaredLiveAliasTests`, all three `AliasSignatureTests` and all three
`CheckAliasDeclarationsCommandTests` RED (`alias_signature` /
`declared_signatures` / `undeclared_live_aliases` do not exist).
Reverting `map_grid_names.py` alone turns
`MapGridNamesRefusesUndeclaredTests
.test_apply_fails_when_a_live_alias_is_undeclared` RED - the old command
prints `Applied: 1 added` and exits 0 with an undeclared answer still
live. Reverting `check_alias_declarations.py` alone turns the three
`CheckAliasDeclarationsCommandTests` RED (no such command).

BEYOND THE SUITE, on the real data: `docs/probes/s106/
book_load_loss_probe.py` on a sandbox copy of `backend/db.sqlite3` went
from RED (scenario A 2 of 9 aliases lost / Rs 935.07 stops pricing;
scenario B 9 of 9 lost / Rs 45,162.46 stops pricing) to GREEN (34 of 34
applied aliases survive both scenarios, Rs 0 stops pricing), with its
health control passing on both runs.

1. THE GENERAL RULE
A decision the platform has been given is not held by the row it wrote;
it is held by the DECLARATION that rewrites that row whenever the data
underneath is rebuilt. Any state a rebuild recreates - a membership
table, and by the same argument any other versioned config the monthly
load regenerates - may only carry values that some tracked source can
replay. Applying a value without declaring it stores an answer in a place
the next rebuild does not read, and audit history is a record of what was
done, never an instruction to do it again.

2. ADJACENT INPUTS
MEASURED 2026-08-28 through `rate_resolver.resolve_rate` on the real
local database, mutating the policy in memory and saving nothing. Base
case: `NI5130007328`, Tata AIG, `type_of_policy='Fire Insurance'`,
as_of 2026-07-07.

  type_of_policy, as it is today       -> RESOLVED 12.0000
  'fire insurance' (lower case)        -> RESOLVED 12.0000
  'FIRE INSURANCE' (upper case)        -> RESOLVED 12.0000
  'Fire Insurance ' (trailing space)   -> RESOLVED 12.0000
  'Marine Insurance' (an SME line we
      did NOT declare)                 -> HOLD, no cell derivable
  'Fire (Decline)' (the D-22/F-4
      exception that cannot be read)   -> HOLD, no cell derivable
  the attribute missing entirely       -> HOLD, no cell derivable

  insurer swapped, same policy:
  'Tata AIG General Insurance
      Company Limited' (canonical)     -> RESOLVED 12.0000
  'IndusInd General Insurance'         -> RESOLVED 12.0000
  'Care Health Insurance Ltd'          -> HOLD - declared CAT_A by D-18,
                                          but no sub-line pair covers Fire
                                          for it, so it holds on sub_line.
                                          Care carries no SME business this
                                          cycle; the category pair is
                                          declared so the answer survives,
                                          not because a row needs it today.
  'Go Digit General Insurance Limited' -> HOLD (no pair - correct)
  'tata aig general insurance company
      limited' (lower case)            -> HOLD

The casing rows are the point of the table: the four `type_of_policy`
spellings agree because `_attr_equal` compares match_attrs through
`normalize.normalize_name` (casefold + whitespace collapse), which is how
the front door reads `Type of Policy`. The INSURER row does NOT normalise
- `rate_resolver.py:288` compares `entry.source_key` byte-exact - so a
lower-cased canonical name holds. Both behaviours are pre-existing and
unchanged by this fix; they are measured here because a pair that only
worked for one spelling would be a patch.

3. THE SAME VALUE ELSEWHERE
`type_of_policy` is read by `ingestion` (through `normalize_name`, which
is what re-points a group PA row onto its own grid), by
`rate_resolver._attr_equal` (through the same `normalize_name` - the s99
fix), and by nothing else that selects a rate. The pairs added here store
the raw client spelling and are compared through that same path, so all
three readings agree. The alias SIGNATURE is the second shared value: it
is defined ONCE in `grid_membership.alias_signature` and used by the
command, by `map_grid_names` and by the tests. Both probes under
`docs/probes/s106/` deliberately re-implement it instead of importing it
- a probe that shares the code it is checking cannot contradict it.

4. SURVIVES REGENERATION
This IS the regeneration question, so it was executed rather than
reasoned about. `docs/probes/s106/book_load_loss_probe.py` loads the same
books at 2026-08-01 on a sandbox copy, activates them, runs
`map_grid_names --apply`, and re-resolves every SME and HEALTH policy at
an August as_of. Two scenarios, because the nine entries do not live in
the same kind of table:
  - book load alone: `sme_insurer_category` is a BOOK table, so a new
    month recreates it without aliases (2 lost). `sme_sub_line_map` is
    platform-authored, so a book load does not recreate it and the
    resolver keeps serving July's (7 survive).
  - book load PLUS the per-month `create_mapping_table` the operator
    actually performs (s102 did it for July, s104 for May): all 9 lost.
After declaring the nine: 34 of 34 applied aliases survive BOTH
scenarios. The gate now fails if a live applied alias is ever undeclared
again, so this cannot silently return.
Records already calculated are not affected either way: a policy resolves
at its own as_of and keeps its own month's tables (D-43). The plan's
wording "those records HOLD" was wrong about that and is corrected.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY?
It HOLDS, in both directions, and that was checked rather than assumed.
A pair that is WRONG cannot invent a rate: `add_alias` refuses any
member_value that is not already a legal token of the table, so the worst
a bad pair does is point a name at an existing row. A pair that is
MISSING leaves the dimension underivable and the record HOLDs - every
neighbour in section 2 that lacks a pair holds, none price at a
fallback. The nine pairs re-declare values that are ALREADY live and
already priced, so they change no rate today: the local database reads
the same 10 priced SME records and the same Rs 45,162.46 before and
after (both probes print it). The gate itself fails closed - it exits 2
rather than 0 on a database with no alias acts in it, because "0
undeclared out of 0" is not evidence.

## 2026-08-29 (s106 follow-on 5) - the alias gate could report green for a product nobody declared

FILES: backend/core/grid_membership.py backend/core/management/commands/map_grid_names.py

RED PROOF: reverting `backend/core/grid_membership.py` alone turns
`core.tests_alias_declare.GateFalseGreenTests
.test_a_pair_for_one_product_does_not_cover_another_product` and
`DeclaredRealPairsTests.test_all_nine_client_answers_are_declared` RED.
Reverting `map_grid_names.py` alone turns
`GateFalseGreenTests.test_apply_still_refuses_when_the_product_has_no_
declared_pairs` RED. Verified by `scripts/fix_proof.py` 2026-08-29:
3 checks, 0 failed, 2 source files re-proven.

Both defects were in the gate shipped EARLIER THE SAME DAY, and both were
found by an independent adversarial sweep of that work, by execution - not
by re-reading it.

1. THE GENERAL RULE
An identity used to decide "is this already declared?" must carry every
field that makes two records distinct in the store. `MembershipTable` is
unique per (product, name, effective_month), so the NAME alone does not
identify a table and the alias key must carry the product. Separately: a
gate that answers a question about the WHOLE database must not be reachable
only through a code path that some argument can skip - if narrowing scope
can bypass the check, the check is advisory.

2. ADJACENT INPUTS
MEASURED 2026-08-29 (`core.tests_alias_declare`, and the gate command
against the real local database):

  a LIFE table named 'health_rate_row' with an
     applied alias, declared only for HEALTH   -> BEFORE: reported declared
                                                  (silent green).
                                                  AFTER: reported UNDECLARED.
  the nine real SME pairs, declared for SME    -> declared, before and after
                                                  (gate still exit 0 on the
                                                  real DB: 68 alias acts,
                                                  none undeclared).
  `map_grid_names --product MOTOR --apply`
     with an undeclared SME alias live         -> BEFORE: exit 0, "No pairs
                                                  declared for MOTOR".
                                                  AFTER: CommandError naming
                                                  the SME alias.
  `map_grid_names --product HEALTH --apply`
     with an undeclared SME alias live         -> refuses, before and after.
                                                  Deliberate: the question is
                                                  a property of the database,
                                                  not of this run's scope.
  a dry-run or `--list` with the same state    -> still a pure read, still
                                                  exit 0, nothing written.

3. THE SAME VALUE ELSEWHERE
The alias identity is defined once, in `grid_membership.alias_signature`,
and the KEY around it is built in exactly two places -
`declared_signatures` (from the declared pairs) and
`undeclared_live_aliases` (from the live rows). Both now prepend
`str(product)`; if only one had, every alias would report undeclared, which
the real-database run would have shown immediately. The two probes under
`docs/probes/s106/` deliberately re-implement a LOOSER key and are
unaffected - they are an independent cross-check, not the gate.

4. SURVIVES REGENERATION
Nothing here is stored; both are pure functions over the audit trail and
the live tables, recomputed each run. A new month's tables carry their own
product, so the key is correct by construction rather than by carry-over.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY?
It HOLDS, and more loudly than before. Both changes only ever make the gate
refuse in MORE cases; neither can cause an alias to be written, a rate to be
selected, or a figure to change. Getting the product key wrong in the other
direction (too strict) would report a declared alias as undeclared - a
false RED, which stops a run and is investigated, never a payment. Measured
after the change: the real database still reports 0 undeclared and the 10
priced SME records still total Rs 45,162.46.

## 2026-08-29 (s106 follow-on 8) - AUD-B7-002: a partner's TDS basis could be edited out from under the money computed from it

FILES: backend/core/invoices.py backend/core/payout_holds.py

RED PROOF: reverting `backend/core/invoices.py` alone turns 9 of the 12
tests in `core.tests_tds_basis_drift` RED (the label tests, every generate
refusal, and the whole scope class). Reverting
`backend/core/payout_holds.py` alone turns the same suite RED at
`resolve_tds_pct` (it does not exist without the change). Verified by
`scripts/fix_proof.py` on 2026-08-29 - see the run pasted in WORKLOG
s106 follow-on 8.

GATE 1 (before any code): `docs/probes/s106/tds_basis_drift_probe.py`
reproduced it on a byte copy of the REAL database, through the production
document builder, with a control partner that held: after flipping one
partner's basis the advice printed 'Individual' beside 2.00% and Rs 40.63,
both computed under 'Organisation', and `generate_batch` minted the batch
without complaint. GATE 3: the same probe, UNCHANGED, now reports the
document stating 'Organisation' and generate refusing, naming all five
policies with their dates.

1. THE GENERAL RULE
A document may not attribute a figure to an input the figure was not
computed from. Where a printed label describes HOW a stored number was
produced, that label is derived from the same snapshot as the number, never
re-read from a master that can move independently of it. And where the two
can be compared and disagree, the PAY POINT refuses - it does not recompute,
because re-deriving a blessed figure during a document build is exactly what
seam (a) forbids, and it does not paper over it either.

2. ADJACENT INPUTS
MEASURED 2026-08-29 (`core.tests_tds_basis_drift`, the probe on a real-data
copy, and a read-only sweep of the live July cycle):

  ORGANISATION -> INDIVIDUAL after
     calculation, rates configured   -> BEFORE: advice said 'Individual'
                                        beside 2.00%; generate SUCCEEDED.
                                        AFTER: advice says 'Organisation';
                                        generate REFUSES, naming 5 policies.
  a partner nobody edited            -> label 'Organisation', generate runs.
                                        Same before and after (the probe's
                                        control, byte-identical).
  an INDIVIDUAL partner computed at
     the individual rate             -> label 'Individual'. The label is
                                        DERIVED, not pinned to one value.
  a TDS rate versioned mid-cycle
     (ORG 2% to 5% from 07-15, one
     policy each side)               -> NOT drift. Each row is correct at
                                        its OWN as_of; generate runs.
  no TDS_PCT configured for ANY
     basis at that date              -> NOT reported as drift. The engine's
                                        own config hold owns that case.
                                        (The first cut refused here and
                                        fired on 63 unrelated suite cases.)
  basis edited AND an audited
     tds_pct override on the record  -> NOT refused. The override IS the
                                        deliberate decision this exists to
                                        force.
  basis edited, an unrelated audited
     edit on the record              -> STILL refused. The exemption is keyed
                                        on 'tds_pct' being in after_values,
                                        not on an approval existing.
  THE LIVE JULY CYCLE, read-only     -> 22 partners with payable rows: 22
                                        CLEAN, 0 drifted. This fix blocks
                                        nothing that works today.

3. THE SAME VALUE ELSEWHERE
`tds_pct` is written in exactly two places - `engine.py:350` (the snapshot,
from `config.tds_pct[partner.tds_basis]`) and the audited approval-edit path
(`approvals._MONEY_SHAPE_FIELDS`). It is read by `invoices._tds_rate` (the
printed rate), `approvals` (the consistency belt) and now
`tds_basis_drift` / `_tds_basis_label`. All of them read the SNAPSHOT; none
re-derives it. The basis LABEL had been the odd one out - three sites read
`partner.tds_basis` live (advice, MIS, detail drawer) - and all three now go
through `_tds_basis_label`, so the label cannot be printed without passing
the same attribution. The new `payout_holds.resolve_tds_pct` deliberately
mirrors `engine.resolve_config`'s (key, qualifier, latest effective_month
on-or-before as_of) rule WITHOUT importing the engine, the same way
`resolve_gst_pct` already did.

4. SURVIVES REGENERATION
Nothing is stored. Both functions are pure reads over the record snapshot
and the versioned CalcConfig rows, recomputed on every document build and
every generate. A re-load, a new month or a re-ingest changes the inputs,
not the check. A record recalculated by a fresh run gets a fresh snapshot at
the CURRENT basis, which is precisely the human act the refusal asks for -
so the fix ends by deleting its own trigger rather than persisting a flag
that could go stale.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY?
It HOLDS. Every branch either refuses at the pay point before anything is
written (`generate_batch` raises before the PayoutBatch get_or_create -
pinned by `test_generate_writes_nothing_when_it_refuses`) or withholds /
derives a LABEL. No branch can change a rate, an amount or a net payable:
the money is never recomputed here, only compared. Being wrong in the strict
direction produces a FALSE REFUSAL, which stops a run and gets investigated;
being wrong in the lax direction returns to today's behaviour, which is the
defect - it cannot be made worse. The one judgement call, that missing
config is not reported as drift, is narrowed deliberately and pinned by
`test_missing_config_is_not_reported_as_drift` so it cannot widen back
silently; that case is already a LOUD hold one layer up, at
`engine.calculate_for_policy`, which refuses to price at all without a
configured rate.

## 2026-08-29 (s106 follow-on 10) - MOTOR-HOLDTEXT-1: both motor gates told the reader the client was blocking work that was ours

FILES: backend/core/engine.py backend/core/rate_resolver.py
       backend/core/models.py

SEAM (a): the engine gate is INSIDE the frozen compute region. Signed off by
Tanish this session, verbatim - I asked "Say the word on the motor message
and I'll do it under your sign-off" and he answered "u have my go". The
region md5 was recomputed in the SAME commit
(2a93ba77b918f3983b48a1c44ed2aea3 -> 1f8fc9ab64c9ad4afc170acb2f836d8c) with
the recompute history recorded above the constant.

RED PROOF: reverting `backend/core/engine.py` alone turns
`core.tests_motor_hold_text.EngineMotorHoldTextTests` RED (3 of its 4 -
the control, that motor still holds, correctly passes either way).
Reverting `backend/core/rate_resolver.py` alone turns
`ResolverMotorHoldTextTests.test_resolver_text_is_not_stale_either` RED.

GATE 1: read on the live local database - all **116** motor records carry
`'Motor is platform-held until finance settles the motor book (D-2; OD/TP
basis matrix OQ-8) - not activated in the bless.'`, 116 of 116 mentioning
both `OQ-8` and `finance`.

1. THE GENERAL RULE
A hold reason names what is ACTUALLY preventing the money, and attributes it
to whoever owns it. A message that points at a party who owes nothing is not
untidy, it is misrouting: it sends real work to the wrong desk. In this repo
that has a specific cost - asking the client something they already answered
is a rule violation, and this exact sentence already caused one (the s105
plan drafted a re-ask of the OD/TP matrix off it).

2. ADJACENT INPUTS
MEASURED 2026-08-29 (live local database, plus
`core.tests_motor_hold_text`):

  the ENGINE gate, motor policy      -> BEFORE: cites OQ-8 and "until
                                        finance settles". AFTER: says not
                                        activated, names what is OURS,
                                        points at D-03. STILL HOLDS.
  the RESOLVER gate, same policy     -> textually DISTINCT and equally
                                        stale ("until the OD/TP basis
                                        conflict is reconciled ...
                                        OQ-8/OQ-14"). Same treatment;
                                        still refuses with PLATFORM.
  the ResolveHoldCategory.PLATFORM
     LABEL                           -> read `'Product platform-held
                                        (motor, OQ-14)'` - the SAME retired
                                        citation in a third place, and a
                                        TextChoices label propagates to
                                        every serializer, screen and report
                                        (docs/PROPAGATION_MAP.md). Found by
                                        question 3, not by looking for it.
                                        Corrected; the stored VALUE is
                                        untouched, so no data moves and
                                        `makemigrations --check` reports no
                                        changes.
  a non-motor policy (HEALTH/SME)    -> unaffected at both gates; the suite
                                        (1813 -> 1819 tests) stays green.
  the 116 live records ALREADY held  -> UNCHANGED, and deliberately. See 4.

3. THE SAME VALUE ELSEWHERE
Three surfaces stated this, in three different wordings, and all three are
now consistent: `engine.calculate_for_policy`'s hold (the one that returns
FIRST on the production money path), `rate_resolver.resolve_rate`'s own
PLATFORM refusal, and the `ResolveHoldCategory.PLATFORM` display label. The
remaining mentions are source COMMENTS and module docstrings
(`grid_parse_specs.py`, `seed_motor_basis.py`, `config_service.py`), which no
user ever reads; they are prose about the same fact, not the fact itself.
D-03 remains the single authority and every one of the three now cites it.

4. SURVIVES REGENERATION
It does NOT retro-fix anything, and this must not be misread as done. A
`hold_reason` is a STORED STRING, written when the record was calculated;
changing the code changes what the NEXT calculation writes. **All 116 live
motor records still carry the old sentence until the July cycle is
recalculated.** That is stated here rather than glossed because "the motor
message is fixed" would otherwise be read as "the records read correctly
now", which is false. The right moment to clear them is the next real motor
run - the same run that would activate motor at all.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY?
It HOLDS - and it cannot do anything else. Nothing in this change touches a
formula, rate, rounding mode, threshold or branch condition; the diff inside
the frozen region is two string literals and their comments. Motor holds
before and after, on exactly the same condition, at both gates, and
`test_motor_still_holds` asserts it as the control rather than assuming it.
The worst case for a wrong wording is a human reading a less useful
sentence - never a payment. The one real risk was mechanical, not semantic:
editing inside a frozen region at all. That is why the md5 was recomputed in
the same commit with the sign-off quoted, and why the full suite was run
across the change.

## 2026-08-29 (s106 follow-on 11) - AUD-B7-004: the GST arm - an advice that said "no GST is charged" beside a net that still contained it

FILES: backend/core/invoices.py backend/core/payout_holds.py

RED PROOF: reverting `backend/core/payout_holds.py` alone turns the
`DriftDetectionTests` and `GenerateRefusesTests` classes of
`core.tests_gst_registration_drift` RED (the drift function does not exist
without it). Reverting `backend/core/invoices.py` alone turns
`GenerateRefusesTests` and `AdviceDescribesItsOwnMoneyTests` RED.

GATE 1/3, by the SAME probe unchanged
(`docs/probes/s106/gst_registration_drift_probe.py`, on a byte copy of the
real database, every write rolled back). BEFORE: 17 GST-registered partners
with payable rows -> advice refused 7, published 10, **10 of those printed
"The partner is not GST-registered, so no GST is charged" beside a live GST
total** (Nuarch Rs 998.66 on a net of Rs 6,435.78; Bluegrid Rs 1,695.99 on
Rs 10,929.72; Bonvista Rs 1,821.29 on Rs 11,737.23) - **and generate ran for
10 of them.** AFTER: generate refuses 17 of 17, contradictions 0.

1. THE GENERAL RULE
A document describes the money on its own page. Where a printed statement
explains how a stored figure was produced, it follows the FIGURE, not a
master that can move independently of it - and the pay point refuses when
the two disagree rather than recomputing, because re-deriving a blessed
figure during a document build is what seam (a) forbids. Same rule as the
TDS arm, applied to the other flag; that it had to be applied twice is the
point, and `payout_holds.gst_registration_drift` sits beside
`invoices.tds_basis_drift` so the third instance has an obvious home.

2. ADJACENT INPUTS
MEASURED 2026-08-29 (`core.tests_gst_registration_drift`, plus the probe on
real data):

  registered -> unregistered with
     GST in the stored money        -> BEFORE: advice published the
                                       contradiction, generate ran. AFTER:
                                       drift reported, generate REFUSES
                                       naming the policy, nothing written.
  the OTHER direction (registered
     on the master, money computed
     with NO GST, gross > 0)        -> also reported. Underpaying silently
                                       is the same defect facing the other
                                       way.
  a registered partner whose gross
     is genuinely 0                 -> NOT drift. Zero gross carries no GST
                                       correctly; the zero_payout block
                                       already explains it.
  a genuinely unregistered partner  -> NOT drift, and the advice still
                                       carries its "no GST is charged" note
                                       exactly as before. The change must
                                       not take the note from the partners
                                       it was written for.
  a partner nobody edited           -> generates normally. Live sweep: 62 of
                                       62 payable records clean, so nothing
                                       that works today is blocked.

3. THE SAME VALUE ELSEWHERE
`gst_registered` is read at 7 sites in `invoices.py`. Two of them decided
what the ADVICE ASSERTS about the money - `_gst_block`'s `applicable` and
the `gst_not_applicable_note` - and those are the two that moved: both now
key on the GST actually present in the figures. The rest are descriptive
partner metadata on the drawer / MIS / detail payloads (the supplier block
still states the partner's registration status, which is a fact about the
partner, not a claim about this money). The re-derivation itself already
existed as `payout_holds._belt` and is UNCHANGED - `git diff` on that file
is purely additive - because the belt answers a bigger question (the whole
chain) than this one, and widening it took 7 unrelated tests RED on
synthetic fixtures. That wider check may well be worth making unconditional;
it is its own item, with its own evidence, not a rider on this one.

4. SURVIVES REGENERATION
Nothing is stored. Both the drift check and the advice's applicability are
pure reads over the record snapshot and the live partner row, recomputed on
every build and every generate. A recalculated record gets a fresh snapshot
at the current flag, which is exactly the human act the refusal asks for -
so the fix deletes its own trigger rather than persisting a flag that goes
stale.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY?
It HOLDS. The refusal raises before the PayoutBatch is created (pinned by
`test_nothing_is_written_when_it_refuses`), and the document change can only
suppress a sentence or flip a presentational boolean - `taxable_value`, the
GST amount and `net_payable` are untouched in every branch, which is the
same invariant the place-of-supply logic already carries. Being wrong in the
strict direction is a false refusal: a run stops and a human looks. Being
wrong in the lax direction returns to today's behaviour, which is the
defect. The judgement call - that a zero-gross registered partner is not
drift - is pinned by its own test so it cannot silently widen into a false
refusal on every zero payout.

## 2026-08-29 (s106 follow-on 12) - RECON-1 stage 1: two real insurer statements were refused as binary blobs because gzip is not ZIP

FILES: backend/core/misfile.py backend/core/recon.py

RED PROOF: reverting `backend/core/misfile.py` alone turns the whole of
`core.tests_misfile_gzip` RED (`unwrap_compressed` and `KIND_GZIP` do not
exist without it). Reverting `backend/core/recon.py` alone turns
`ParsePathTests.test_a_gzipped_tab_statement_parses` and
`test_it_parses_identically_to_the_uncompressed_file` RED - the sniffer can
recognise gzip but the parser never asks it to unwrap.

GATE 1 / GATE 3, on the REAL files (read-only; `client_data/` is protected
and nothing under it was modified). Running the production
`recon.parse_mis_workbook` over all 17 statements in
`client_data/reincomingcommissionconcord/`: BEFORE **13 parsed, 4 refused**;
AFTER **15 parsed, 2 refused**, with `hdfc 1_193_BC100104_EXM.zip` yielding
33 rows and `hdfc _193_BC100104.zip` 28.

A NOTE ON HOW GATE 1 NEARLY WENT WRONG: my first census called
`parse_mis_workbook(raw, name)` and reported **0 of 17 parsing**. The second
positional argument is `sheet_name`, not the filename, so every file was
asked for a sheet that did not exist. That would have been an alarming and
completely false headline. It was caught by reading the signature before
reporting, which is the only reason it never left this machine.

1. THE GENERAL RULE
Unwrap a container to see what is inside it, then judge the INSIDE on its
own bytes - and never unwrap unboundedly. The existing design was already
right (DR-1c: sniff the container, never trust the filename); gzip was
simply a container it had not been taught. This adds a member to that
vocabulary rather than adding a special case for HDFC.

2. ADJACENT INPUTS
MEASURED 2026-08-29 (`core.tests_misfile_gzip`, plus the real 17-file
census):

  gzip-wrapped tab text (the 2 real
     HDFC statements)               -> BEFORE: 'unrecognised binary file
                                       format'. AFTER: parses, 33 and 28
                                       rows.
  the SAME statement uncompressed   -> parses identically, asserted
                                       row-for-row. A wrapper must change
                                       nothing about the data, or a
                                       compressed file and its plain twin
                                       would reconcile differently.
  plain text / real XLSX / OLE2     -> untouched: unwrap_compressed returns
                                       non-gzip bytes as-is, and the 13
                                       files that parsed before still parse.
  a real OLE2 .xls (Shriram)        -> STILL refused, deliberately, with the
                                       same message. Pinned by a test so
                                       "unwrap gzip" cannot drift into
                                       "guess at every container".
  an .xlsb (Go Digit)               -> STILL refused. Both remaining
                                       refusals need a third-party binary
                                       parser; the refusal already tells the
                                       sender to re-export, and two fewer
                                       binary parsers reading money is worth
                                       more than two files.
  a decompression bomb              -> LOUD refusal at the cap, never a
                                       truncated parse.
  gzip nested past the depth limit  -> LOUD refusal.
  corrupt / truncated gzip          -> LOUD refusal naming a way forward.

3. THE SAME VALUE ELSEWHERE
`sniff_kind` has exactly three callers: `recon.parse_mis_workbook` (changed
here), and two inside `misfile` itself. Only the recon path unwraps, and
that is deliberate for now - the closure-ingestion path has never been
handed a gzip file and widening it without a real example would be
speculative. `KIND_GZIP` is NOT a terminal kind that downstream code must
learn: `unwrap_compressed` peels the wrapper and the INNER bytes are
re-sniffed, so every existing branch sees exactly the kinds it already
handled. That is why nothing downstream of the sniffer changed.

4. SURVIVES REGENERATION
Nothing is stored and nothing is cached; this is a pure function over the
uploaded bytes, run per file per upload. A new month's statements go through
the identical path. If an insurer switches container format again, the
behaviour is the designed one: an unknown container is a LOUD refusal
naming what to send instead, not a guess.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY?
It HOLDS, at every branch, and it cannot reach money at all: this layer
turns bytes into rows and computes nothing. A wrong unwrap yields either a
refusal (the caps, the corrupt-stream branch, an unknown container) or
garbage that fails header mapping downstream and is refused there. The one
failure mode that would NOT hold is a SILENTLY TRUNCATED statement - short
rows reconciling against a full book would under-report a mismatch, which is
the silent-wrong-payout shape exactly - and that is why the size cap raises
instead of returning what it has, with a test asserting the refusal says so.
Stage 2 of RECON-1 (stage/reconcile against real records) is seam (c) and
is NOT part of this change: nothing here writes.

## 2026-08-31 (s107) - RECON-1 stage 1: declared statement layouts and the zero-write dry run

FILES: backend/core/recon_statement_maps.py (NEW, added to MONEY_PATH),
backend/core/recon_dryrun.py (NEW), scripts/recon_dryrun.py (NEW),
backend/core/tests_recon_dryrun.py (NEW, 17 tests)

1. THE GENERAL RULE
A statement is only ever read through a layout DECLARED ONCE AS DATA -
canonical column to verbatim header label, sheet, header row, pinned
master-insurer canonical name. An undeclared file, an unknown canonical
key, or an insurer the master lacks is refused or surfaced LOUDLY, never
parsed by generic guessing. And: a dry run produces the production
verdicts while persisting nothing - guaranteed by reusing the production
classifier and matcher themselves (never a reimplementation) inside a
force-rolled-back transaction whose write-bearing table counts are
asserted unchanged.

2. ADJACENT INPUTS
Measured on all 17 real files (scripts/recon_dryrun.py output, s107):
15 parse through declared layouts; OLE2 .xls and .xlsb refused with
recorded reasons; both gzip-named-.zip HDFC files parse. Neighbours
measured, not reasoned: summary rows with no policy_no ERROR and are
counted (TATA: 15, verified to be its own TDS-total rows); Care's '-'
placeholder rows ERROR (2); Reliance surfaces 14 of 14 rows because the
master has no Reliance row; Kotak's cancellation pair stays two rows
(differing amounts would surface AMBIGUOUS at reconcile, never resolved
silently); HDFC endorsement twins are 13 false DUPLICATEs under the
16-digit Policy_Num and 0 under Certificate_Num (both runs kept);
the book's space-grouped HDFC numbers cannot match the unspaced
certificate form under the recorded internal-space-preserving rule - 4
unspaced book twins match, the spaced ones surface as NOT_FOUND.

3. THE SAME VALUE ELSEWHERE
The match key is recon.policy_match_key (normalize_name +
normalize_policy_no) - the dry run CALLS it, on both the statement side
(via recon._classify_mis_cell) and the book side, so the two sides can
never normalise differently. Premium comparison and verdicts are
recon._reconcile_one, reused verbatim; tests_recon_dryrun
ProductionParityTests proves by EXECUTION that the dry-run verdict counts
equal recon.reconcile_workbook's on the same statement and scope. The
canonical column vocabulary is recon.MIS_COLUMNS; a declaration naming
any other key fails the declaration test. Leading-apostrophe stripping
lives once, in normalize.strip_text_marker, which is why HDFC and
Reliance statement numbers land on the same key ingestion stored.

4. SURVIVES REGENERATION
Layouts are code-declared data: a book re-ingest, a new cycle, or a
database rebuild does not touch them, and the runner re-derives the whole
report deterministically from declarations + files. A NEW statement file
in the drop makes the runner REFUSE (exit 2, file named) until a layout
is declared - never a generic guess. Stage 2 will write MisColumnMapping
rows FROM these declarations via recon.save_mapping (audited); the
declarations remain the single source those rows are diffed against.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY?
Stage 1 cannot pay: nothing is written (belt: DryRunWriteError +
unconditional rollback + count assertions in tests), and no output of
the dry run feeds any figure. If a declared column is subtly wrong the
failure direction is a LOUD variance/error in the report - over-flagging,
never a number. The measured incident is the proof: PREMIUM_FOR_PAYOUTS
read 0 on a real advance-booked SME row and produced a Rs 3000 variance
in the REPORT, which is how it was caught and corrected to GWP before
any mapping row exists. Even a wrongly-MATCHED verdict in stage 2 would
only leave a record un-held - today's behaviour for every record while
REQUIRE_RECONCILED_TO_GENERATE stays off (RECONGATE-1) - and stage 2 is
seam (c) with its own sign-off; nothing in this change runs it.

RED PROOF: reverting backend/core/recon_statement_maps.py alone turns
core.tests_recon_dryrun RED (DeclarationTests import and census fail);
reverting backend/core/recon_dryrun.py alone turns core.tests_recon_dryrun
RED (DryRunVerdictTests / ZeroWriteTests / ProductionParityTests import
fail). Verified by scripts/fix_proof.py on baseline 940b0f4e92f9, s107.

## 2026-08-31 (s107 follow-on 6) - MOTOR-PARAMS-1: five future motor columns, captured ahead of their arrival

FILES: backend/core/ingestion.py, backend/core/source_templates.py

1. THE GENERAL RULE
A column the client has said will matter is mapped BEFORE it exists in any
file, so its first real value lands the day the sheet carries it - with no
code change, no release, and no window where the data flows past uncaptured.
Absence stays absence: a mapped-but-missing column contributes NOTHING to
the stored attributes (never a defaulted ''), so existing books ingest
byte-identically. A captured attribute is NOT a pricing input: nothing may
key a rate on one of these fields without its own seam-(a) act.

2. ADJACENT INPUTS
Measured: (a) a July-shaped file WITHOUT the five columns consolidates with
all five keys ABSENT from product_attributes (test pins absence, not '');
(b) a file WITH all five lands all five values verbatim; (c) the one column
of Pooja's six that already existed (Vehicle Make/Model) was already mapped
and is untouched; (d) the AUG25 layout derives from JULY_HEADERS, so it
inherits the five automatically (pinned); (e) the June/hybrid layout is
HISTORICAL and deliberately does NOT get them - the same call s98 made for
remark, asserted by the exact-difference census test (24 -> 29 fields,
RECALIBRATED in the same commit).

3. THE SAME VALUE ELSEWHERE
The single source of what lands in product_attributes is
ingestion.ATTRIBUTE_FIELDS; CANONICAL_FIELDS derives from it (+ tuple), so
the template-key vocabulary and the capture loop cannot disagree. The
labels live once, in source_templates.JULY_HEADERS, spelled exactly as her
mail spells them, and ingestion matches the stripped header byte-exact.
The five names are NOT referenced by any resolver, grid spec, or engine
path - verified by the absence of any other reader.

4. SURVIVES REGENERATION
The map is code-declared data; a book re-ingest or a new cycle re-reads it.
The DB SourceTemplate row is synced by the audited `ensure_source_template
--update-map` act - NOT run in this change (a real-data config write, its
own go); until it runs, the declared map and the DB row differ by exactly
these five additive keys, and the ensure command's dry run states that
difference rather than hiding it.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY?
It cannot pay: the five fields feed no money path - no rate keys on them,
no engine read, no hold logic. The failure directions are (a) a value
silently NOT captured (the status quo before this change, now closed) or
(b) a spurious capture into product_attributes, which changes no figure.
Content-signature note: attributes captured from a NEW column change a
row's content signature exactly as any new client data does - a re-upload
of an OLD book (no columns) stays byte-identical, measured by (a) above.

RED PROOF: reverting backend/core/ingestion.py alone turns
core.tests_source_templates.MotorFutureColumnsReachTheAttributesTests RED
(test_the_five_are_capture_fields, test_the_values_land_when_the_columns_
appear); reverting backend/core/source_templates.py alone turns the same
class RED (test_the_july_map_carries_the_five_exact_labels and the census
recalibration). Verified by scripts/fix_proof.py, s107 follow-on 6.

## 2026-08-31 (s107 follow-on 8) - RECON-1 stage 2: a run reconciles its OWN insurer's records, not everyone's

FILES: backend/core/recon.py, backend/core/views.py,
backend/core/invoices.py

REFUTER-HARDENED BEFORE SHIP: a three-lens adversarial sweep over the
first cut found THREE REAL defects, each then fixed and pinned here -
(1) the pay-point gate was cycle-level, so ONE insurer's run satisfied it
for every insurer's records (the first cut's own section 5 claimed the
opposite - that claim was FALSE); (2) one insurer's multiple files
destroyed each other's verdicts; (3) the scope keyed on the insurer
STRING snapshot and a master rename emptied it silently.

1. THE GENERAL RULE
A reconciliation run's verdicts may only cover records its statement could
possibly speak about. A statement arrives one insurer per file, so a run
whose mapping pins an insurer evaluates ONLY that insurer's slice of the
cycle (fresh records plus that insurer's carried OPEN holds); a record of
another insurer is not evaluated, not NOT_FOUND, not superseded - its
reconciliation state belongs to its own insurer's runs. A run with no
pinned insurer keeps the full-cycle scope, byte-identical to before.

2. ADJACENT INPUTS
Measured by test on a two-insurer fixture: (a) pinned run evaluates
exactly its insurer's record (report total 1); (b) the OTHER insurer's
record grows NO ReconciliationItem at all; (c) sequential per-insurer
uploads COMPOSE - insurer A's MATCHED verdict and A's OPEN hold both
survive insurer B's upload un-superseded (the fifteen-uploads-one-survivor
shape from the stage-1 measurement, pinned dead); (d) carried holds:
an August-scope run pinned to A sees only A's July OPEN hold, not B's;
(e) no mapping and an unpinned mapping both yield the full-cycle scope
(set-equal to default_scope_for_cycle); (f) a trivially respelled
Policy.insurer string stays IN scope (normalize_name on both sides -
the same normalisation the match key uses).

3. THE SAME VALUE ELSEWHERE
The scope's insurer identity is the RENAME-PROOF foreign key
(policy.insurer_ref == mapping.insurer) - the same master row ingestion
resolved the policy to; the string snapshot is only the fallback for a
FK-less policy, through normalize.normalize_name, the match key's own
folding. The pinned insurer comes from MisColumnMapping.insurer, the same
field _classify_mis_cell already uses as default_insurer; one pin drives
scope, staging and (per-record) the pay gate. The only production caller
(views.py upload) passes the SAME mapping to parse and scope, and refuses
a mapping whose pinned insurer is deactivated - the same is_active rule
every per-row insurer cell gets. Reconciled-ness has ONE reader too:
invoices.unreconciled_note (per-record when given records) feeds the
generate refusal, the index row, the drawer and the audit stamp alike.

4. SURVIVES REGENERATION
Scope is derived per run from live data (default_scope_for_cycle) plus
the run's own mapping - nothing is stored that a re-ingest or new cycle
could orphan, and a master RENAME cannot empty it (FK). A re-run of the
same insurer's statement supersedes only that insurer's prior items. One
insurer's MULTIPLE files (ICICI 2, HDFC 2, Royal Sundaram 3 - measured)
reconcile as ONE merged run via reconcile_statement_sources: the files
form a single MIS universe, so a weekly file cannot NOT_FOUND-hold the
policies of its siblings; a mixed-insurer or unpinned file set is refused
LOUDLY. The dry-run engine is unaffected: it never calls scope_for_run.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY?
The first cut's answer here was WRONG, and the refuter proved it: it
claimed the cycle-level RECONGATE-1 flip would refuse a never-reconciled
record, but that check was satisfied by ANY one RECONCILED run - a
no-statement insurer's records had no item, displayed CALCULATED, and
were payable with no word. NOW: invoices.unreconciled_note is PER RECORD
- a payable member with no ReconciliationItem for the cycle makes the
note non-None, which (flag on) REFUSES generate naming the records, and
(flag off, today's stated decision) prints on the index row, the drawer
and the audit stamp. A record wrongly OUT of scope is therefore a named
refusal at the pay point, not a payment; a record wrongly IN scope gets
a NOT_FOUND hold - over-holding, recoverable at release. A zero-record
pinned run additionally stages a WARNING notification instead of
completing as a quiet RECONCILED. No path exists where scoping alone
turns a hold into a payment: matching, premium checks and
incoming>outgoing are untouched production code.

RED PROOF: reverting backend/core/recon.py alone turns
core.tests_recon_scope RED (ScopeForRunTests, RenameProofScopeTests,
MergedStatementSourcesTests - scope_for_run and
reconcile_statement_sources gone); reverting backend/core/views.py alone
turns UploadApiScopingTests RED (the API evaluates the other insurer's
record again; the deactivated-insurer refusal vanishes); reverting
backend/core/invoices.py alone turns PerRecordUnreconciledGateTests RED
(the uncovered record's note comes back None and generate stops naming
it). Verified by scripts/fix_proof.py, s107 follow-on 8.

## 2026-08-31 (s107 follow-on 8b) - the mapping pin resolves like an inbound insurer cell

FILES: backend/core/recon_statement_maps.py

1. THE GENERAL RULE
One declaration must pin each instance's OWN master row: the pinned
insurer resolves exactly as an inbound insurer cell does - exact
canonical name first, then ingestion.resolve_insurer (case/whitespace
folding + explicit alias rows, deterministic, never minting a row).

2. ADJACENT INPUTS
Measured: local resolves 'Royal Sundaram General Insurance Company
Limited' as the exact canonical; hosted's canonical is the SHORT 'Royal
Sundaram' with the long form as an ALIAS (AUD-F1-004's divergence), and
the apply script REFUSED there under exact-only matching (9 of 10
created, 1 problem - the refusal output is the measurement). With the
fallback: an alias-only spelling resolves (pinned by test), an unknown
name still surfaces as None (pinned by test), and every exact-canonical
case is untouched (first branch unchanged).

3. THE SAME VALUE ELSEWHERE
ingestion.resolve_insurer is THE resolution every inbound insurer string
already gets at the front door; the pin now goes through the identical
function, so a name that ingests cannot fail to pin and vice versa.

4. SURVIVES REGENERATION
Nothing stored: resolution happens at build time against the live master.
If an alias is later removed, the pin degrades to None and every caller
surfaces it loudly (the dry run prints NO MASTER ROW; the apply script
refuses).

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY?
It holds: a wrong resolution can only come from an EXPLICIT alias row a
human created (the same trust ingestion already places in it); an
unresolvable pin yields None -> loud refusal, no mapping row, no
reconciliation, and RECONGATE-1's flip refuses unreconciled money.

RED PROOF: reverting backend/core/recon_statement_maps.py alone turns
core.tests_recon_dryrun.MappingPinResolutionTests
.test_the_pin_resolves_through_an_alias RED (the alias-only pin comes
back None). Verified by scripts/fix_proof.py, s107 follow-on 8b.

## 2026-08-31 (s107 follow-on 12) - RECONGATE-1: the reconcile-before-generate switch is ON

FILES: backend/core/invoices.py

1. THE GENERAL RULE
Money is not footed before it is checked: a payout batch may only be
GENERATED when every payable member has been evaluated by a
reconciliation run for its cycle. The switch was born False with its
trigger stated in writing ("flip it the moment a real insurer MIS file
exists"); the trigger fired 2026-08-31 when the first real reconciliation
ran on both instances, and the flip landed the same day.

2. ADJACENT INPUTS
D-20 method - measured on the live July book BEFORE flipping: 22 partners
carry payable records; 19 generate under the gate, 3 refuse (XLNC 15
payable members, Param Investopedia 3, Money2me 1 - exactly the partners
whose members' insurers sent no readable statement). 0 local batches
exist, and hosted's standing batches are untouched by construction: the
gate fires at GENERATE only, and the stage-time drift belt already guards
the footed ones. A COVERED batch generates unmocked (pinned by test); an
UNCOVERED one refuses naming its records (pinned by test, unmocked).

3. THE SAME VALUE ELSEWHERE
One reader: invoices.unreconciled_note (per-record since follow-on 8)
feeds this refusal, the index row, the drawer and the audit stamp - the
flip changed WHO WINS an argument, not how the argument is computed.
The approval gate (REQUIRE_APPROVAL_TO_GENERATE) is the same switch
pattern; the two are independent and both now default to their strict
side at the pay point.

4. SURVIVES REGENERATION
The gate reads live coverage at every generate - a new cycle starts
uncovered and REFUSES until its statements are reconciled, which is the
desired steady state for August onward. Five legacy test modules that
exercise other machinery keep the pre-flip default via a clearly labeled
module-level patch (their fixtures never reconcile); the gate's own tests
run it UNMOCKED in tests_recon_scope, so the default cannot silently
drift back without a red.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY?
It holds, by construction: the flip can only ever REFUSE a generate that
yesterday would have proceeded - a named, per-record refusal. The wrong
direction (a refusal on genuinely covered money) was measured at zero on
the live book (19 of 19 covered partners generate) and is recoverable by
reconciling; no path pays where it previously held.

RED PROOF: reverting backend/core/invoices.py alone turns
core.tests_recon_scope RED
(RecongateDefault: test_the_gate_is_on_by_default asserts the constant;
test_generate_refuses_an_uncovered_batch_unmocked runs the real gate
with only the approval flag stubbed; PerRecordUnreconciledGateTests
loses the note mechanics). Verified by scripts/fix_proof.py, s107
follow-on 12.

## 2026-08-31 (s107 follow-on 13) - THE MOTOR RELEASE: 61% of the book leaves the platform hold

FILES: backend/core/engine.py, backend/core/rate_resolver.py
FILES: backend/core/motor_vehicle_rows.py (NEW, added to MONEY_PATH)
FILES: backend/core/grid_name_maps.py, backend/core/grid_parse_specs.py

1. THE GENERAL RULE
A motor policy prices exactly like every other product: through declared,
single-source vocabulary maps and versioned config - and holds PER GAP
with the gap named when any link is missing. The grid row derives from
(vehicle type, policy type, insurer) through ONE module whose same
reading also picks the OD/TP basis cell; the insurer category resolves
through declared book-key aliases; the basis gates against the versioned
matrix AND the cell's own stored basis, which must agree; an OD row
multiplies the rate by od_amount, never net premium. Nothing anywhere
guesses: two known ambiguities (Go Digit two-wheeler TP's two rows;
IndusInd CV-GCV vs the book's 'Reliance' key) HOLD with their reasons.

REFUTER ROUND (same day, before ship): a three-lens sweep measured a
LIVE overpay the first cut would have made - 3 July policies store
od_amount = net x 1.18 (GST-inclusive; one exact to the paise) and
priced on it, +Rs 742.46 - fixed with the od > net HOLD gate (an ex-GST
OD cannot exceed its net premium; 0 July false positives) plus od <= 0
now holds (the zero-mints-a-finished-record class). The Shriram pair
was DROPPED (the 70 book's own Cat A list omits 'Sriram'; one
product-scoped table serves both slabs - a pair would guess for
TYPE_1). Surface propagation landed the same round: calc_basis_label,
approvals.figures_off_formula, the drawer chain's calc_base, the Calc
Config matrix note, and the stale platform-held prose across ten
files.

2. ADJACENT INPUTS
The raw maps ARE the measured July book (probe s107, all 116 policies):
3 vehicle-type spellings + 1 blank, 8 policy-type spellings including
the double-space variant - every one in RawMapTests; an unmeasured
spelling is ABSENT and pinned so. Neighbours measured: blank
vehicle_type holds naming the field; unlisted CV insurers take the
book's own catch-all row EXCEPT IndusInd (held, reason names the open
category question); Bajaj/Zuno/IndusInd/USompo have NO category pair
(Pooja's open ask) and their records still hold - pinned by
test_an_uncategorised_insurer_still_holds, so the release widened
nothing for them. Motor code-change still forces NIL through the same
gate as every product.

3. THE SAME VALUE ELSEWHERE
motor_vehicle_rows is THE single reading: rate_resolver._raw_input
('vehicle_row') and the engine's basis gate (derive_matrix_cell) call
the same maps, so a policy cannot be one vehicle to the rate and
another to the basis. The row tokens are grid_parse_specs' own
(anchor-verified against the book at load); the vehicle/policy-type
members are the models.py single sources motor_basis.MATRIX_1_3 uses;
the category tokens are the loaded membership table's own two members.
The cell's stored basis (parsed FROM the book) is cross-checked against
MotorBasisRule (loaded from finance 1.3) at compute - two independent
recordings of the same fact, and a disagreement HOLDs naming both.

4. SURVIVES REGENERATION
The maps and pairs are code-declared data: a book re-load, a new month,
or a database rebuild does not touch them; the alias_declared preship
gate keeps applied vs declared in step, and MotorSpecDeclarationTests
pins the spec's derived source_ref so a future load cannot recreate the
seven-week empty-source_ref hole. MotorBasisRule is versioned config
with an idempotent loader. A NEW spelling in a future book is ABSENT ->
HOLD naming the token - the failure that arrives with new data is loud,
never wrong.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY?
Every failure direction is a HOLD with the gap named: underivable row,
unresolved category, unloaded matrix, basis disagreement, missing
od_amount, negative anything. The one direction that would PAY WRONG -
a wrong BASE - is gated three deep (matrix cell derivation, versioned
matrix lookup, cell-vs-matrix agreement) and golden-pinned: the OD test
hand-derives 5000 x 16% / 1.18 = 677.97 against the 1627.12 the net
base would give, so a silent fallback to net premium is a red test, not
a wrong payout. The blessed formula itself is byte-untouched (freeze
re-pin 4c1719212a9fa7d1de37403406abd5c0 documents the exact scope).

RED PROOF: reverting backend/core/engine.py alone turns
core.tests_motor_release.EngineMotorMoneyTests RED (the OD golden
figure, the disagreement hold, the motor-only refusal scope); reverting
backend/core/rate_resolver.py alone turns ResolverMotorReleaseTests RED
(motor resolves; the ambiguity reason reaches the hold); reverting
backend/core/motor_vehicle_rows.py alone kills the module import
(DeriveVehicleRowTests et al RED); reverting
backend/core/grid_name_maps.py alone turns MotorPairsDeclarationTests
RED; reverting backend/core/grid_parse_specs.py alone turns
MotorSpecDeclarationTests RED. Verified by scripts/fix_proof.py, s107
follow-on 13.

## 2026-09-02 (s107 follow-on 18) - LIFE-PPT-1: the answered PPT question becomes appliable - the band supersede path plus the widened PPT_5

FILES: backend/core/grid_parse_specs.py
FILES: backend/core/grid_loader.py

1. THE GENERAL RULE
A client answer that changes a rate-selection key must be able to LAND
as versioned data through an audited path - an answer the system cannot
apply is indistinguishable from an unanswered question, and it resurfaces
as a fake platform bug the day the data arrives. Two halves: the declared
spec carries the answer (PPT_5 widens from [5,5] to [1,5]; Pooja
2026-08-07, grid numbered answers item 2, "for all months INCLUDING
July"), and BandScheme.is_archived gains its FIRST and ONLY writer
(supersede_band_scheme, audited, reason mandatory) so the corrected
scheme can replace the live one - the loader's differing-scheme refusal
stays exactly as loud as before for everyone else.

2. ADJACENT INPUTS
Measured on the live local database before writing: exactly TWO active
LIFE ppt_band schemes (2026-05-01 pk=4, 2026-07-01 pk=2), both PPT_5
[5,5]; ZERO Life policies loaded on either instance, so exposure today
is Rs 0 by count. The neighbouring bands are pinned untouched by test
(PPT_0 stays [0,0] - her answer names 1-4, not 0; PPT_6 lower stays 6;
PPT_15_PLUS upper stays open). grid_proof does not read band intervals
(verified: zero matches for band/interval in grid_proof.py), so the
oracle's cell-vs-book claims are unaffected - rates do not move, only
which PPT values reach the PPT_5 column.

3. THE SAME VALUE ELSEWHERE
One binning consumer: rate_resolver._derive_band reads the ACTIVE scheme
by (product, dimension, as_of) - archived schemes are already filtered
by every reader, so the supersede is invisible except to the month it
retires. The loader's band loop now CALLS the extracted
ensure_band_scheme rather than owning the logic, so a book re-load and
the act script run the SAME create/skip/refuse code - no second
implementation to drift. The act script (scripts/life_ppt_apply.py)
recreates from the declared spec, never from its own literals.

4. SURVIVES REGENERATION
A future re-load of any Life book goes through ensure_band_scheme
against the CURRENT spec: identical -> skip, so re-loading July or
May-June after the act is a no-op; a book whose headers genuinely
disagree with the spec still refuses LOUDLY. A NEW month's first load
creates its scheme from the spec, which now carries the answer - the
U-06-style trap (an act that a re-load deletes) does not apply because
the spec itself changed, not just the data.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY?
Holds-biased in every direction I can construct: a PPT 1-4 Life policy
that yesterday HELD on the band gap will price on the PPT_5 column -
which is exactly what the client instructed in writing; if her answer
were later reversed, the same supersede path re-lands the narrow scheme
and PPT 1-4 goes back to HOLD (never a silent number). A value in no
interval still HOLDs - the gap MECHANISM is untouched and pinned by the
resolver's own gap test. The supersede itself cannot invent a rate: it
only retires a scheme, and a missing scheme is a HOLD, not a price.

RED PROOF: reverting backend/core/grid_parse_specs.py alone turns
core.tests_life_ppt RED (LifePptSpecTests pins [1,5];
LifePptResolutionTests.test_ppt_3_prices_on_the_ppt_5_cell holds on the
gap under the old spec). Reverting backend/core/grid_loader.py alone
turns core.tests_life_ppt RED (ensure_band_scheme /
supersede_band_scheme do not exist). Verified by scripts/fix_proof.py,
s107 follow-on 18.

## 2026-09-02 (s107 follow-on 19) - MOTOR-MIS-1: the Partner Payout MIS names the amount each rate was applied to

FILES: backend/core/invoices.py

1. THE GENERAL RULE
A partner-facing document may not present a figure as derived from an
input it was not derived from. Every MIS row reads "Net premium x Rate =
Gross referral"; a motor row paid on the OD premium contradicts its own
row unless the base is on the page. So the row carries the amount the
rate was ACTUALLY applied to (Calc base) and which basis that is (Base:
Net / OD), read from the record's own engine provenance
(applied_rules['motor_basis']) - the same snapshot the money came from,
never recomputed at render (the AUD-B7-002 attribution rule).

2. ADJACENT INPUTS
Measured on the live July book: 82 priced motor records, 39 OD-base +
43 net-base, all carrying step-8 provenance; 0 priced motor records
without it (a pre-release record would print a dash, pinned by test).
Non-motor rows: calc_base == net_premium on every one, tag 'Net'. Held
rows: both cells None (dash), like every computed cell. The totals row
carries None for both - a sum across two bases is meaningless and the
mockup signed off on that. The export writes the tag as plain text
(unknown kind -> text branch) and the footnote directly under the table.

3. THE SAME VALUE ELSEWHERE
payouts.calc_basis_label (the drawer + payout table) reads the same
provenance field with the same None-means-unresolved rule; approvals.
figures_off_formula re-derives from the same base. The document's two
cells and the footnote are the only NEW readers, and they read the
field through _motor_base_field - one function, one rule. The
spreadsheet export renders the payload's column list generically, so it
cannot disagree with the screen.

4. SURVIVES REGENERATION
Nothing is stored: the columns are computed at document build from the
record's persisted applied_rules, so a regenerate prints the same base
the money used. A re-calc that changes a record's basis changes its
applied_rules AND its money together (the engine writes both in one
result), so base and figure cannot drift apart.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY?
Presentation only - no rupee moves in any direction. The failure shape
would be a WRONG LABEL beside a correct figure; the pin against that is
the dash on missing provenance (never inferred from product or the
presence of od_amount) and the totals-row emptiness.

RED PROOF: reverting backend/core/invoices.py alone turns
core.tests_invoices.MisBaseColumnTests RED (the OD row's calc_base /
base_tag, the net row, the held row's dashes, the totals row's
emptiness, the footnote, and the export's footnote row). Verified by
scripts/fix_proof.py, s107 follow-on 19.

## 2026-09-02 (s107 follow-on 20) - OPERABILITY-1 slice A: the reconciliation thresholds get a write surface

FILES: backend/core/recon_config.py

1. THE GENERAL RULE
A configurable value that nobody can configure is a hardcoded constant
with extra steps. recon_config.append_config existed, audited and
validated, with ZERO production callers - the premium-match tolerance
finance may want (the RECON-1 Re 1 question) and the hold-aging SLA
could not be set on either instance by anyone. The change adds the
gate (RECON_CONFIG_EDIT_ROLES = Finance/Admin, single source), the
versioned read (history + resolved, defaults stated AS defaults) and,
in views.py, the CalcConfig-shaped endpoints. append_config's own
validation (unknown key, negative value) is untouched.

2. ADJACENT INPUTS
Live databases: 0 ReconConfig rows on local and hosted (verified: the
service had no caller), so both instances resolve tolerance 0 / SLA 7
today and keep doing so until a Finance/Admin user appends a row. The
read reports exactly that ('in_force': 'default'). Values present as
plain decimal strings ('1', not '1.0000') - presentation of the stored
Decimal, never rounding (pinned by the API tests).

3. THE SAME VALUE ELSEWHERE
Two consumers unchanged: recon.reconcile_run reads premium_tolerance
(Check 2) and escalate_aged_holds reads hold_sla_days - both through the
existing resolver, whose rule (latest non-archived row effective on-or-
before as_of) is the one history() flags is_current with. The
permission matrix derives its `recon_config_edit` row from the SAME
tuple the view checks (FULL-CHAIN; pinned by test).

4. SURVIVES REGENERATION
Append-only rows; nothing archives or edits in place; a re-load of any
book does not touch ReconConfig. A future cycle resolves the latest
row at or before it - a September tolerance never rewrites July's
verdicts (reconciliation snapshots per item; the API test proves July
and September resolve independently).

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY?
A tolerance set too WIDE could let a premium mismatch read as MATCHED -
that is the one direction that pays rather than holds, and it is
exactly why the write is Finance/Admin-gated, audited with actor and
note, and visible on the screen as a configured (not default) value.
No path here computes or moves a payout figure; the SLA only paces
escalation notices.

RED PROOF: reverting backend/core/recon_config.py alone turns
core.tests_operability_api.ReconConfigApiTests RED (no gate, no
history/resolved, the 403 and the payload shapes). Verified by
scripts/fix_proof.py, s107 follow-on 20.

## 2026-09-03 (s107 follow-on 22) - OPERABILITY-1 slice C: the month load as a staged surface

FILES: backend/core/grid_parse_specs.py, backend/core/grid_month_load.py

1. THE GENERAL RULE
A month whose book fits the declared layout must need no developer;
a book that does not fit must refuse exactly as today. grid_parse_specs
gains DECLARED_SHAPES / shape_spec / shape_choices: the four pinned
real-book specs MINUS their per-load provenance (path, md5 pin, month,
load_ref). Nothing about any existing spec, block, anchor or vocabulary
changes; REAL_BOOKS and every pinned load are byte-for-byte as before.
grid_month_load wraps the loader's own parse_book / lint_parsed_block /
persist_draft / activate_version and adds the gates a screen needs:
who may act, which bytes and which shape are acted on, what the reviewer
saw, and that no transition can happen twice.

2. ADJACENT INPUTS
Measured: each declared shape is its base spec with exactly the four
provenance keys removed (pinned by test). The synthetic health book
stages LINTED, a wrong-sheet workbook REFUSES with sheet_inventory_
changed, a non-workbook REFUSES with book_unreadable, an archive past
the unpacked cap REFUSES unopened, a 8 MB+1 upload is a 400 before it is
read. A stage of a key that already holds a version WARNs and the draft
skips it; a batch with nothing left to load refuses before writing.

3. THE SAME VALUE ELSEWHERE
The pinned CLI loads still carry their md5 in REAL_BOOKS and refuse a
foreign file; the surface records the uploaded file's md5 in the batch
and in every version's source_ref instead. The resolver's rule (only an
ACTIVE version prices; tables and bands picked by month) is untouched -
the surface now SAYS the second half (month_tables_go_live_at_draft).

4. SURVIVES REGENERATION
A re-stage of the same bytes for the same month warns key_already_loaded
and loads nothing; an abandoned draft archives only what it created
(versions, month tables, schemes) and names what it merely joined; a
shape edit between stage and draft refuses the draft (fingerprint).

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY?
Nothing prices until a Finance ACTIVATE, and activation is the loader's
own archive-then-activate. The one path that could PAY wrongly is a
month table going live at DRAFT with an alias missing - that is a HOLD
(no entry = no rate), and the U-06 refinement case is named in the
report rather than hidden. Abandon can only ARCHIVE (never delete) and
only rows this batch created.

RED PROOF: reverting backend/core/grid_parse_specs.py alone turns
core.tests_grid_month_load.MatrixAndSeamTests RED (no shape helpers);
reverting backend/core/grid_month_load.py turns the whole module RED.
Verified by scripts/fix_proof.py, s107 follow-on 22.

## 2026-09-05 (s107 follow-on 31) - GODIGIT-2WTP-1: a closed set of rows is not an underivable row

FILES: backend/core/motor_vehicle_rows.py, backend/core/rate_resolver.py

1. THE GENERAL RULE
When a policy's grid row cannot be narrowed to ONE book row, but the set of
rows it could be is KNOWN and CLOSED, the resolver evaluates every reading
and prices only if all of them resolve to the same rate AND basis - holding
and naming each reading otherwise. That is the s101 candidate-set rule; it
was reachable only from a MEMBERSHIP dimension, and it belongs to any
dimension whose derivation can enumerate its readings. A derivation that
knows it has exactly two answers should say "these two", not "I cannot
tell". The converse is the guard: an OPEN set - a row that may not cover
this insurer at all - is still a refusal, because agreement between two
readings says nothing when a third is possible.

2. ADJACENT INPUTS
MEASURED on the loaded books (both ACTIVE motor versions, read cell by
cell 2026-09-05), for the two rows the set names:

  slab    category  PVT2W_TP_ONLY  PVT2W_TP_MOTORBIKE_GODIGIT  ->
  TYPE_1  CAT_A     22.0000 NET    23.0000 NET                 HOLD (differ)
  TYPE_1  CAT_B      2.0000 NET    (row absent)                HOLD (one reading unresolved)
  TYPE_2  CAT_A     27.0000 NET    27.0000 NET                 PRICE 27.0000
  TYPE_2  CAT_B      2.0000 NET     0.0000 NET                 HOLD (differ)

Every cell is NET, so agreement on the rate is agreement on the pair. The
live six (XLNC, TYPE_2, Go Digit CAT_A) are the third row: they pay 27.
The TYPE_2 CAT_B line is MOTOR-ZERO-1's formula-over-blank cached 0 - it
DISAGREES with the 2 beside it, so the set holds and can never turn that
landmine into an agreed zero payout. Neighbours, each measured by test:
another insurer's two-wheeler TP still derives ONE row and matches ONE
cell; Go Digit two-wheeler OD, Go Digit four-wheeler TP, a blank vehicle
type and IndusInd CV-GCV all return NO candidates and behave exactly as
before.

3. THE SAME VALUE ELSEWHERE
`derive_vehicle_row` is unchanged and still refuses this policy - the new
`vehicle_row_candidates` is offered ALONGSIDE it, not instead of it, and a
test pins that. This matters because the module has another consumer:
`engine.py` reads `derive_matrix_cell` for the OD/TP BASIS, and the basis
must not move because the row became a set. It does not: both candidate
rows are stored NET, the matrix reads two-wheeler TP as NET, and
`_base_cell_lookup` compares (rate, basis) rather than rate alone, so a
pair that agreed on rate but not basis would still hold. The stored
provenance is kept honest too: the per-reading substitution no longer
writes `membership=<token>` for a dimension that is not a membership
lookup, and the disagreement hold takes its CATEGORY from the dimension
kind - DIMENSION here, MEMBERSHIP for the s101 case, whose text is
byte-unchanged.

4. SURVIVES REGENERATION
The set is CODE (declared in `motor_vehicle_rows`), not a data row, so a
month roll or a book reload cannot silently drop it the way a membership
refinement can (U-06). What CAN change is the book: if a later month drops
one of the two rows, that reading resolves to nothing, `len(priced) !=
len(readings)`, and the policy HOLDS naming the missing row - it never
falls back to the row that survived. Pinned by test. If a future book adds
a THIRD two-wheeler TP row for Go Digit, the declared set is stale and
would price on two of three readings - that is the one regeneration hazard
here, and it is why the set lives beside the rows it names in the same
module the book's spellings are declared in.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY?
IT PAYS - and that is stated plainly rather than argued away. This change
converts a HOLD into a payment whenever the readings agree. What it does
NOT do is widen the trust surface: to be wrong, the ENUMERATION must be
wrong (the true row is neither of the two), not the choice between them -
and the enumeration is exactly the claim the old refusal text already made
in words ("fits TWO book rows"). If that claim is wrong, today's hold text
is wrong too. Every other failure mode still holds: readings that differ,
a reading with no cell, a reading whose basis differs, a required
dimension that is genuinely underivable, and the whole IndusInd class.
The payment it produces is the same number under either reading, which is
the only condition under which a choice nobody can make is safe to skip.

## 2026-09-06 (s107 follow-on 33) - PA-1: the PA segment is the identifier, and a field no layout maps is a field that does not exist

FILES: backend/core/normalize.py, backend/core/ingestion.py, backend/core/rate_resolver.py, backend/core/grid_name_maps.py, backend/core/pa_guard.py

1. THE GENERAL RULE
Three rules, each stated without the bug. (a) A canonical field the front
door is asked to capture but that no layout maps is '' BY CONSTRUCTION on
every row, and every rule downstream that reads it is inert - so a field
that can be DERIVED from a mapped cell must default to that cell: `segment`
is the raw string the product line was read from, and it now falls back to
that cell whenever a layout maps no `segment` column (an explicit mapping
still wins, even blank). (b) A membership condition is a policy input like
any other and is READ the way every other input is read - through the one
input path - so a condition may name a Policy field or a derived token,
not only a product_attributes key. (c) A condition that sits beside every
insurer's ordinary entry must be DECIDABLE for every policy: it is keyed
on a TOTAL boolean, never on a spelling that can be absent. From those
three, the client's rule follows as data: one `health_rate_row` entry per
declared health insurer, WHEN health_pa_segment=True -> ROW_PA.

2. ADJACENT INPUTS
MEASURED. The backfill, on the real local database (189 policies, one
linked row each): Motor 116 / Health 55 / SME 13 / Health-Travel 4 / Sme 1
- every value a true raw cell (the 'Sme' is the F-5 travel row the book
itself segments that way); 532 of 597 staged rows. The derived input, by
test: '' False, 'Health' False, 'Health-PA' True, 'Health - PA' True,
'health -PA' True (HER spelling - a space before the hyphen only, which the
first draft of the key list MISSED; normalize_name keeps hyphen spacing,
so all four variants are listed), 'Health- PA' True, 'HEALTH-PA' True,
'Health-Travel' False, 'SME' False, 'Health PA' False, 'PA' False.
The resolver, by test on a synthetic grid (ROW_ACME 10 / ROW_PA 12): segment
'Health-PA' in all four spellings -> ROW_PA 12; segment '' + type Family ->
ROW_ACME 10 (the ordinary row, NOT undecidable - the line that protects the
55 policies loaded before segments were captured); segment 'Health' ->
ROW_ACME 10; segment '' + type Personal Accident -> ROW_ACME, then the
GUARD holds it (the backstop, unchanged); an insurer with no PA pair ->
HOLD 'no membership entry'; HDFC-style plan_name refinement + PA both
matching -> rivals -> HOLD. The front door, by test: unmapped segment ->
the product cell; explicit mapping -> its own cell, even when blank; a
'Health-PA' row -> product HEALTH and segment 'Health-PA', both spellings,
through to the Policy. END TO END on a throwaway copy of the real database
with the REAL July layout (its 29 headers copied, one synthetic row):
staged VALID, product HEALTH, segment 'Health-PA', consolidated, calc ->
CALCULATED 15.0000 on ROW_PA (the TYPE_2 PA cell), pa_guard silent. The
existing type_of_policy / plan_name conditions read exactly as before
(pinned).

3. THE SAME VALUE ELSEWHERE
The spellings of the PA segment (four hyphen-spacing variants) live in
normalize.HEALTH_PA_SEGMENT_KEYS and NOWHERE else: ingestion builds SEGMENT_PRODUCT_OVERRIDES from them
(the row goes to the HEALTH grid) and the resolver reads them through
is_health_pa_segment (the row goes to ROW_PA). Neither module imports the
other; both import normalize. A test pins that every key maps to HEALTH at
the front door AND is True for the resolver. `segment` is read by: the
front door (writes it), _content_sig / _policy_sig / _row_sig (duplicate vs
conflict - which is WHY the backfill exists, see 4), pa_guard (one of the
naming fields, unchanged), and now the resolver. The identity key
(normalize.policy_dedup_key) does NOT include segment, so populating it
cannot split a policy into two.

4. SURVIVES REGENERATION
The rule is CODE in three places and DATA in one. The fallback and the
derived input survive anything. The 20 PA entries are declared pairs in
grid_name_maps, so `map_grid_names` re-applies them on a month roll and
the alias_declared gate refuses a table that lost them (this is the U-06
class, closed for these). What a re-upload does: `segment` is in the
CONTENT signature, so a re-upload of a book loaded BEFORE this change would
compare '' (stored) against 'Health' (parsed) and surface a CONFLICT on
every row - loud, correct, and useless at 189 rows. The backfill in
scripts/pa1_apply.py writes each row's OWN raw product cell into
IngestionRow.segment and Policy.segment - the exact value the front door
now derives - and the act refuses if any stored segment disagrees with its
own row. After it, a re-upload compares 'Health' with 'Health'. Staged
rows are never re-derived from raw (`_staged_fields`), which is why the
backfill covers rows, not only policies. A layout that later maps `segment`
explicitly wins over the fallback by construction.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY?
Mostly HOLD, with one PAY path named. If the derived boolean is wrong in
the False direction (a PA policy whose segment is spelled a third way), the
policy prices on the ORDINARY row - and pa_guard, unchanged, holds it off
the naming fields: HOLD. If it is wrong in the True direction (a non-PA
segment matching the keys), the policy prices on ROW_PA at 12/15% - that
PAYS on the wrong row. The keys are the four hyphen-spacing variants of the
one segment the book and the client have used, and nothing else matches
them (pinned: 'Health', 'Health-Travel', 'SME', 'Health PA', 'PA' are
False) - and the first draft of that list was WRONG in the safe direction:
it missed her own 'health -PA', which the test caught before anything
shipped. A PA policy from an insurer nobody declared: HOLD on 'no
membership entry'. A backfill that reads a wrong cell: refused, because the
act compares every policy against its own row. What CHANGES for existing
data - nothing: the recompute on the real book moved 0 records, 0 reasons,
Rs 0.00, because for every policy loaded so far the condition is decidably
False.

## 2026-09-06 (s107 follow-on 35) - GAP-S5a R1: a cancelled policy is never paid, and what was paid is a Recovery row

FILES: backend/core/calc_runs.py, backend/core/cancellation_guard.py, backend/core/recoveries.py, backend/core/models.py (PolicyCancellation, Recovery), backend/core/reports.py, backend/core/dashboard.py

1. THE GENERAL RULE
A cancellation is a FACT about a policy, recorded once by a human with its
source stated. Its money consequence depends only on what the platform had
done with the record when the fact arrived: money that has NOT left is held
out of every payout, now and on every later run; money that HAS left is a
claim of exactly the figures paid, copied and never re-priced, netted
against the partner's next payout (D-46: the month after) or recovered
outside one (D-35). Nothing about a cancellation is inferred from a column,
because the client never said what starts one and no file carries it. The
approvals negative arm stays closed: a reversal is a Recovery row, never a
minus sign typed into a record.

2. ADJACENT INPUTS
Measured by test on synthetic fixtures. Unpaid record (CALCULATED) ->
NOTHING_PAID, record HELD with the cancellation as its reason, money nulled,
rate nulled, applied_rules kept. Paid record (APPROVED, in a GENERATED
batch) -> OPEN, gross / GST / TDS / net copied EXACTLY as stored, the record
UNTOUCHED (the money left; the figures are the evidence), recovery_cycle
the first of next month. Record in a DRAFT batch -> not paid (DRAFT has
NULL totals and no document). Policy with NO record -> the fact is
recorded, NOTHING_PAID, record_status_at_recording ''. Second cancellation
-> refused, nothing written. Future date, unparsable date, unknown source,
neither reference nor note, negative / NaN / sub-paise insurer amount ->
each refused, 0 rows and 0 audit rows written. Recovery cycle: 14 Jul ->
1 Aug, 31 Aug -> 1 Sep, 3 Dec -> 1 Jan next year. The run site: a cancelled
CALCULATED record holds on run 1 (counted), an ordinary record beside it
prices; on run 2 the engine re-prices it and the guard re-holds it - counted
again, exactly as the PA and multi-year guards behave. A record in a batch
is never touched by the guard. Settle: refuses an empty reference, a future
date, a non-OPEN recovery; write-off refuses an empty note; both audited.
Report: an OPEN row shows net paid 700.00 and insurer took back 650.00; a
NOTHING_PAID row shows a dash; a cancellation dated the next month is NOT
in this cycle's table; an empty cycle is an empty TABLE, `blocked` None,
exportable; a written-off recovery leaves the owed total. Dashboard: the
same totals() as the report. Roles: viewer reads and gets 403 on every
write; Operations records (201) and gets 403 on settle; Finance settles;
missing policy / recovery 404; bad input a LOUD 400 with the reason.

3. THE SAME VALUE ELSEWHERE
The hold is ONE implementation: cancellation_guard.apply_hold, called by
recoveries.record_cancellation (the moment the fact is recorded) and by
calc_runs._hold_cancelled (every run) - one prefix string
(cancellation_guard.HOLD_PREFIX, re-exported as calc_runs.CANCELLED_HOLD_
PREFIX), one nulling, one note. "Paid" is ONE definition
(recoveries.is_paid: a non-DRAFT payout batch), used at recording and
nowhere re-derived. The status vocabulary is ONE TextChoices pinned by a
CheckConstraint; the report's status column, the dashboard tile and the
index's `statuses` list all read RecoveryStatus. The money parser is the
ledger's own (_to_decimal) - NaN / Infinity / sub-paise refused the same
way a payment amount is. The role sets are imported: RECORD is
ingestion.CLOSURE_ROLES, SETTLE is ledger.LEDGER_EDIT_ROLES; the permission
matrix derives from them; a test cross-checks every cell.

4. SURVIVES REGENERATION
Both models are rows, not config, and nothing rolls them: a month roll, a
book reload and a re-ingest leave PolicyCancellation and Recovery exactly
where they are (PROTECT on every FK). A recompute of the cycle re-prices a
held cancelled record and the run-site guard re-holds it - pinned by the
two-run test - so the hold survives any number of runs. A re-upload of the
book cannot un-cancel a policy: the cancellation hangs off the Policy, which
identity dedup finds again. What does NOT survive on its own: the paid
figures copied onto an OPEN recovery are a snapshot - if the record is later
edited under maker-checker the recovery still says what was PAID, which is
the right thing for it to say (approvals refuses an edit to a paid record
anyway). R2 must read the recovery's own figures, never re-derive them from
the record.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY?
HOLD, in every direction that reaches money. A cancellation recorded on the
wrong policy HOLDS that policy (unpaid) - a human sees a held record with
the wrong cancellation named on it, and Finance corrects on the recovery;
it cannot pay anything. A cancellation on a paid record opens a CLAIM and
moves nothing until R2 nets it under its own gate. The guard is checked
BEFORE the row guards at the run site, so a cancelled policy never reaches
a cell. The one figure this slice creates - the OPEN recovery's net - is a
COPY of a stored, already-approved figure; if that copy were somehow wrong
it would be wrong on a claim that R2 has not yet acted on, visible on the
report with the record it came from named. Nothing in R1 changes a payout
total, a batch, a document or a ledger row.

## 2026-09-07 (s107 follow-on 36) - GAP-S5a R2: an open recovery nets into the next payout, whole, oldest first, and what was paid is what comes back

FILES: backend/core/invoices.py, backend/core/recoveries.py, backend/core/payout_holds.py, backend/core/ledger.py, backend/core/invoices_export.py, backend/core/models.py (PayoutBatch.total_recovered), backend/core/audit.py

1. THE GENERAL RULE
A payout batch states two figures: what its members are WORTH (the four
totals; net is the anchor the advice reconciles to) and what the partner is
PAID (amount_payable = net less the recoveries netted into it). A recovery
nets into the partner's next generated batch on or after its own cycle,
oldest first, and only WHOLE: it is never split across batches (which part
of a gross / GST / TDS / net set would go where is a rule nobody stated)
and a batch never recovers more than its members are worth. What does not
fit, or finds no payable business, stays OPEN and carries; at two cycles
past its own it is DUE FOR DIRECT RECOVERY (D-35) - a read, never an
automatic settlement. The figures a recovery claims are the figures the
batch PAID: the paid half when the batch withheld half (E7), the stored
figures otherwise. A re-generate re-opens what the batch had applied and
re-selects from the OPEN set as it stands.

2. ADJACENT INPUTS
Measured by test on synthetic fixtures. Members' net 17400, OPEN recovery
1160 (June policy paid in a June batch, cancelled 15 Jun -> due July):
generate -> total_recovered 1160.00, amount_payable 16240.00, the recovery
APPLIED naming the batch, cycles_carried 0, one RECOVERY_APPLIED audit row
with the batch and figures, the batch audit row carrying total_recovered /
amount_payable / the recovery ids. Nothing open -> 0.00 recovered, amount
payable == net, no block on either document, no recovery lines in either
export. A recovery of 23200 against a net of 17400 -> NOT applied, stays
OPEN, batch pays 17400 in full. Two recoveries 348 (June cycle, carried 1)
and 17400 (July cycle) against 17400 -> 348 applies first, 17400 no longer
fits and stays OPEN. Another partner's recovery -> never nets. A July
cancellation -> nets in AUGUST, not in July's batch. A recovery of 13920
applied, then org1 held so the live net is 5800 -> the re-generate re-opens
it BEFORE re-footing (the recovered-within-net constraint holds at every
save), leaves it OPEN, pays 5800; one RECOVERY_UNAPPLIED row. Same scope
re-generated -> un-applied once, re-applied once. Stage + withdraw -> the
recovery stays APPLIED (withdraw is a status act). Before generation the
index row and drawer show recovered 1160.00 / amount_payable 16240.00 /
recoveries_count 1, and an on-hold partner shows dashes. Both documents:
totals row / net_payable 17400.00 unchanged, the same recoveries block,
amount_payable 16240.00; the MIS xlsx carries the "Less: recoveries (1)"
line, the "Amount payable (after recoveries)" line and the per-policy
block; the advice xlsx prints Net payable 17400 / Less recoveries 1160 /
Amount payable 16240 in that order. Ledger: PAID 17400 refused naming
"amount payable (net 17400.00 less recoveries 1160.00)", PAID 16240 ok,
PARTIAL bounded by 16240, a batch recovered in full settles at PAID 0.00
and refuses PARTIAL 0.00, an ordinary batch still refuses 0.00 and still
says "net payable". KPIs net_total / recovered_total / payable_total foot.
Selection as a pure read (A 300 Jun, B 500 Aug, C 900 Aug, D 10 Sep) at
August: net 1000 -> A,B; 1700 -> A,B,C; 299.99 -> none; 0 / None -> none;
September at 320 -> A,D. The paid half: a renewal-only partner's REN1
(engine net 11600, batch paid 5800) cancelled -> the recovery says 5000 /
900 / 100 / 5800 - not 11600. paid_split_for: restated to the paise, None
for a full-paid or unbatched record, REFUSED naming the policy and both
figures when the stored held_amount no longer equals the re-derived one.
Carry: read at Aug 0 / Sep 1 / Oct 2 -> direct_due True at Oct, nothing
written; the report's status cell says "DUE FOR DIRECT RECOVERY - carried 2
cycles (D-35)" and the dashboard tile counts it; settling direct in
September leaves October's flag count at 0 and August's recovered count at
1. Constraints: total_recovered -0.01 unstorable; 100.01 against a net of
100 unstorable; equal to the net -> amount_payable 0.00; a DRAFT with no
net carries 0.00. Ledger index query count 5 -> 6 (one per-CYCLE prefetch;
the invariance test still holds with 11 batches); open_by_partner is one
query.

3. THE SAME VALUE ELSEWHERE
ONE selection (recoveries.select_for) backs the live projection (index row,
drawer), both documents before generation, generate_batch's persistence
and the drift leg; after generation every surface reads the batch's
APPLIED rows (recoveries.applied_on) and batch.total_recovered - the E7
plan discipline. ONE arithmetic for the paid half (payout_holds._split_
record), used by generation and by paid_split_for. ONE property
(PayoutBatch.amount_payable) read by the ledger, the drawer, the index, the
send log and the audit rows. ONE threshold (DIRECT_RECOVERY_AFTER_CYCLES)
read by the index, the report, the dashboard and shipped to the screen.
The audit actions live in RECOVERY_AUDIT_ACTIONS (5 now); audit.py's SCOPE
names all five (pinned). The frontend ledger settles against
settleFigure(row) = amount_payable ?? net_payable, and its messages say
"amount payable"; the record-payment dialog and the drawer read the same
row keys.

4. SURVIVES REGENERATION
A re-generate un-applies then re-selects (pinned, including the smaller-
net case that would otherwise trip the DB constraint). A withdraw leaves
the applications alone (pinned). A month roll / book reload / re-ingest
touches no Recovery row and no PayoutBatch row. total_recovered is a stored
figure with a default of 0.00, so every pre-R2 batch reads as "nothing
recovered" and amount_payable == net - exactly true of them. Migration 0036
adds the column and the two constraints; the constraints hold on every
existing row because the default is 0.00 <= any net.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY?
The one PAY direction and its guards: netting REDUCES what a partner is
paid, so a wrong application under-pays a partner (never over-pays
BeyondSure's money out). It is bounded twice - a recovery applies only
whole and only within the net (DB-pinned), and it is a COPY of figures the
platform itself paid, restated by the platform's own arithmetic or refused.
The paid-half correction moves in the partner-favourable direction (a
smaller claim than R1 would have made). A wrong NON-application HOLDS the
money as an OPEN claim that the drift belt names on the batch and the
report/tile flag at two cycles - visible, never lost. The D-35 flag settles
nothing by itself. Nothing here touches a rate, a formula or a record's
stored money.

## 2026-09-07 (s107 follow-on 37) - F-9a / F-9b: the gate is the constant, and the labels are one tuple

FILES: backend/core/ingestion.py, backend/core/dashboard.py, backend/core/reports.py

1. THE GENERAL RULE
A declared list IS the behaviour, or it is a lie waiting to be read. Where a
module publishes a constant that other layers import as the truth (which
fields a row must carry; which aging buckets exist), the code path that
acts on that truth must be DRIVEN by the constant - looked up per member,
never re-typed beside it - and the module must refuse to load if the
constant and its per-member handlers disagree.

2. ADJACENT INPUTS
Measured by test. Required fields: a blank policy_no -> ERROR naming
'policy_no'; a blank partner with the real constant -> ERROR 'Missing/
invalid required field(s): partner.' (byte-identical to before); the same
row with 'partner' removed from the constant under mock -> NOT an ERROR (it
becomes an unresolved partner downstream), proving the gate reads the
constant; three blanks at once -> 'policy_no, partner, net_premium
(missing or unparseable)' in the constant's order; unrecognised product
'Crop' -> the unrecognised-product item text unchanged; NaN / '1,50' net
premium -> the unparseable item unchanged; the >15-digit numeric policy_no
guard (step 0) still fires before the gate; every REQUIRED_CHECKS key is a
REQUIRED_FIELDS member and vice versa. Aging: the four labels on the
dashboard and the report are identical and equal AGING_BUCKETS; a five-
bucket scheme patched onto the dashboard reaches the report's aging table
with the same total count (4) and the 90+ member unchanged.

3. THE SAME VALUE ELSEWHERE
REQUIRED_FIELDS is read by template_edits (required-vs-optional severity,
the layout proposal payload's required_fields), by tests_source_templates /
tests_template_edits, and now by the gate itself through REQUIRED_CHECKS -
all the same tuple object. The ERROR item strings are read by
unresolved_names (_FIELD_LABELS keys + the 'Missing/invalid required
field(s): ' prefix) for the client-facing export: unchanged, and pinned by
the equality assertions above. AGING_BUCKETS is read by dashboard._bucket,
dashboard._hold_aging and reports._pending_payout; the frontend reads the
labels off the payload (AgingBucket.bucket is a string) and keeps only the
'90+' emphasis literal client-side (parts.tsx) - noted in PROPAGATION_MAP.

4. SURVIVES REGENERATION
Pure code; nothing here is data that a month roll, a book reload or a
re-ingest touches. A future field added to REQUIRED_FIELDS without a check
stops the app at import with the two lists named; a future bucket added to
AGING_BUCKETS with no _bucket branch is unreachable but breaks nothing;
a _bucket branch returning a label not in the tuple KeyErrors the first
aging build - LOUD, at the first hold, the failure this fix moves from
"one surface silently" to "both surfaces at once".

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY?
Neither path prices anything. A wrong required-field gate can only ERROR a
row that should have staged (LOUD, the operator sees the field named) or
stage a row missing a field - and a row missing insurer / partner / net
premium cannot price: the resolver holds on an unresolved name and the
engine holds on a NULL premium. The aging labels are presentation of holds
already made. No stored figure moves.

## 2026-09-07 (s107 follow-on 45) - the audit's own remainders: a zero base, a disputed base, an unconfirmed nil, and what a money cell stores

FILES: backend/core/calc_runs.py, backend/core/ingestion.py, backend/core/invoices.py, backend/core/zero_sweep.py, backend/core/recon.py

RED PROOF: reverting backend/core/calc_runs.py alone turns
tests_zero_premium.ZeroPremiumRunSiteTests, tests_twin_policy.TwinPremiumRunSiteTests
and tests_approvals.RunSiteGuardBeltTests.test_the_belt_names_every_run_site_guard_in_run_order
RED (no _hold_zero_premium / _hold_twin_premium, no counters); reverting
backend/core/ingestion.py alone turns tests_staging_precision (the raw read
shows the tail, 100.005 is not HALF_UP, the unmapped difference reads
DUPLICATE) and tests_twin_policy.SameNumberNoteAtStagingTests RED; reverting
backend/core/invoices.py alone turns tests_zero_stage RED (the signed zero
package stages); reverting backend/core/zero_sweep.py alone turns
tests_zero_premium RED (zero_premium_guard imports explained_for);
reverting backend/core/recon.py alone turns
tests_recon.ReconcileChecksTests.test_a_half_paisa_premium_matches_itself_on_both_sides
RED (the statement side rounds HALF_EVEN again). Verified by
scripts/fix_proof.py on 2026-09-07, not by hand.

1. THE GENERAL RULE
A figure the platform cannot explain does not travel. At the run site, a
payable figure computed on a base that is ZERO, or on a base another copy of
the same policy DISPUTES, is a HOLD with the fact stated - never a
finished-looking number (the PAY-3 shape, extended from the rate to the
base). At the last outbound gate, a package carrying a nil nobody has
explained or confirmed is not marked ready to send. At the front door, what
a money column stores is what every reader sees (one quantize, the blessed
mode); two source rows are 'identical' only when every cell the platform can
see - mapped or not - agrees; and a number arriving under two partners is
said out loud at staging, not discovered at payout.

2. ADJACENT INPUTS
Measured through the tests, on synthetic rows:
- net premium 0.00 with a resolvable rate -> HOLD 'ZERO PREMIUM HELD FOR
  REVIEW'; NULL or negative -> the engine's own hold, unchanged; 0.00 with a
  FORCE_NIL gate, a FORCE_NIL rule, a FORCE_RATE rule AT ZERO, or finance's
  confirmation on the policy (policy_facts.ZERO_CONFIRMED) -> CALCULATED
  0.00 (explained), untouched; 0.00 with a FORCE_RATE rule at a NON-ZERO
  rate -> HOLD (the refuter round's find: a flat rate explains the rate,
  not paying nothing - zero_sweep._explained now says so for the sweep and
  the belt too); a HOLD -> untouched.
- same insurer + number (compared as the identity key compares it: case
  and spacing folded) in the cycle under another partner, premiums
  12,760.00 vs 12,446.44 -> HOLD naming both; premiums equal -> no hold (the
  base is unambiguous; D-04 owns the partner); a twin in another cycle, the
  same partner, or a policy with no cycle -> no hold; this copy's premium
  confirmed on the policy (policy_facts.TWIN_PREMIUM_BASE) -> no hold, and
  the confirmation says nothing about the other copy.
- staged cell 422281.355932203 -> stored 422281.36 on a RAW read; 100.005 ->
  100.01 (HALF_UP; the read converter alone gave 100.00); blank -> NULL; the
  Policy inherits the 2dp; a re-upload at 422281.36 -> DUPLICATE, at
  422281.37 -> HELD (the s59 comparison semantics survive).
- two rows identical in every mapped field, customer cells 'SAROJ GUPTA' vs
  'Balmukund Agarwal' -> HELD naming 'Customer Name'; 'ASHWINI SURVE' vs
  '  ashwini   surve' -> DUPLICATE; 12446.44 vs '12446.440' -> DUPLICATE; a
  header only one side carries -> DUPLICATE.
- the same number under another partner in the same cycle two days apart
  -> VALID with the NOTE on both rows (three partners: each names the other
  two; re-validation changes nothing, also after a partner onboarded
  mid-way); a year apart, another cycle, or the same partner -> no note.
- a signed package with an unexplained zero -> stage refused naming the
  policy and the confirmation act; finance's confirmation on the policy
  (the act) -> stages; a ZERO-CONFIRMED token approvals.decide wrote ->
  counts; an explained nil, on a zero rate and on a zero premium alike ->
  stages; no zero -> unchanged; an unsigned member still reports first,
  drift before that.
- an 'identical' pair under two layouts where one layout maps 'Partner
  Name' and the other reads 'Partner Name Cleaned' -> DUPLICATE, and the
  same in ONE batch under the 25-Aug layout (a column ANY tracked layout
  reads is a mapped value, never an 'unmapped difference' - refuter round 2
  found the in-batch half); a blank cell against a filled one -> DUPLICATE
  (stated residual, pinned); the layout edited after staging, then
  re-validate -> REFUSED naming re-upload (the batch remembers the layout
  it was staged with; round 2 showed the HELD two-customer pair re-reading
  as DUPLICATE through that door).
- a renewal-only partner under a 100% hold -> every row's contribution is
  nil while every record pays: the marker says 'Nil this cycle - withheld'
  (explained by the rule) and the package stages (round 2's trap: it read
  as an unconfirmed zero and was refused).
- the same .xx5 premium on the book and on the insurer statement -> MATCHED
  at tolerance 0 (recon rounds the statement side HALF_UP at staging too;
  round 2's propagation: one side HALF_UP, the other HALF_EVEN, a 0.01
  mismatch).

3. THE SAME VALUE ELSEWHERE
'Explained' is read ONE way - zero_sweep._explained, exposed as
explained_for - by the sweep, the row chip, the approval token belt, the
zero-premium guard and the stage block; no second copy. The hold shape (NULL
money, applied_rules kept, prefix + the guard's own sentence) is the PAY-3 /
PA shape through one helper. approvals.RUN_SITE_GUARDS re-checks both new
guards in run order; the belt test pins the order and counts every
_hold_*( site in _run_one. RunSummary.as_dict, types.ts CalcRunSummary and
the run-summary test fixture carry both counters (and cancelled_held, which
the type had missed since R1). _sig_money still compares fresh and stored
values at the paise in the ONE mode this module rounds in (HALF_UP,
aligned to _store_money; round 2 proved the comparison mode inert by
construction - every value it sees is already 2dp - so it is alignment,
not a belt). The same mode now rounds the insurer statement's premium at
recon staging and in the recon dry run's mimic: the two premiums the check
compares round alike. The staged NOTE is one sentence (_TWIN_NOTE) written
by ONE pass after the classification loop (_refresh_twin_notes, shared by
stage_batch and revalidate_batch), scoped to the batch's cycle and the
normalized number with no date window - exactly the guard's scope, so it
promises what the run delivers; rendered verbatim by the closure screen's
issue panel, which now lists a VALID row that carries a reason. ONE zero
verdict for the document and the stage gate: _zero_marker (withheld-by-
rule / by rule / confirmed by finance / under review) is what the MIS and
advice print and what _zero_stage_block reads, so they cannot disagree
(round 2 found them disagreeing). The way out of both new holds and of the
stage refusal is one place: core/policy_facts (the confirmation act; a
wrong confirmation is cleared the same audited way), read by the guards,
the marker and the stage block.

4. SURVIVES REGENERATION
The guards run on every calculation run; a record CALCULATED before they
existed is refused at APPROVE until it is sent back and recomputed. The
stage block is evaluated on every build_detail and every stage_batch call.
The quantize runs on every staging, and re-validation reproduces the same
statuses and notes in one pass (a fixpoint, pinned with two and three
partners and with a partner onboarded between passes). Migration 0037
rounds what earlier batches stored - read RAW, since the ORM read hides the
tail; a no-op on Postgres; it prints how many rows moved; the insurer MIS
rows are swept too - and is idempotent (pinned). A book re-ingested
against consolidated policies compares its unmapped cells with the staged
row each policy came from over the columns no tracked layout, the current
layout or that policy's layout maps; a policy with no staged row on record
falls back to the mapped comparison. A batch remembers the layout it was
staged with (IngestionBatch.layout_snapshot, migration 0038) and refuses
re-validation under an edited one - the file is uploaded again - because
the staged fields were parsed under the old layout; batches staged before
the field existed carry an empty snapshot and are not refused (stated).
A confirmation recorded on a policy
(policy_facts) sits under the platform prefix, which every content
signature ignores, so a re-upload of the book is not turned into a conflict
by our own note.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY?
Every arm fails toward HOLD or refusal. An over-eager zero-premium or twin
guard holds a record a human releases (send back, correct at source,
re-run). An over-eager unmapped comparison HELDs a genuine duplicate and
names the column - a re-listed row whose serial-style column differs would
surface as HELD, loudly; nothing merges. An over-eager stage block refuses a
package that then needs the token or the rule. The one arm that changes a
stored figure, the quantize, moves at most half a paisa per cell under the
blessed mode, measured HALF_UP == HALF_EVEN on all 86 real values (AUD-C7-
001); a .xx5 tail read HALF_EVEN off a legacy stored row and HALF_UP off a
fresh parse would read as a one-paisa HELD conflict, never a silent
DUPLICATE. The refuter round found the way OUT missing from three of the
holds (FM-13) and it is now one act: finance confirms the fact on the
policy (core/policy_facts, scripts/confirm_policy_fact.py, audited) - the
nil for an unexplained zero (an APPROVED record can take no further
decision and the run skips it, so the token route the belts offer a
CALCULATED record does not exist from there), the base for a twin premium
where THIS copy is right. Residual, stated: a consolidated policy whose
stored premium is WRONG has no correction route (a corrected re-upload of
the same identity is HELD as a conflict by design) - PREM-FIX-1, a
premium-correction act, queued; a blank unmapped cell against a filled
one still reads DUPLICATE; a same-cycle pair with the SAME premium is not
held and only noted (the base is unambiguous); the ZERO-CONFIRMED token is
counted from any approver's row, as the PAY-3 belt always did. A wrong
confirmation is undone by the same act (--clear, audited); the act resolves
a policy by id, or by number only when the normalized number names exactly
one policy.

## 2026-09-07 (s107 follow-on 46) - PREM-FIX-1: the pricing base of a consolidated policy can be corrected, once, audited

FILES: backend/core/premium_corrections.py

RED PROOF: reverting `backend/core/premium_corrections.py` alone turns every
test in `backend/core/tests_premium_correction.py` RED (the module cannot
import). The behaviour each one pins, with the file present: the base moves
and the identity does not; the motor OD base moves too; six input refusals
write nothing; the record the correction invalidates is HELD with the change
named and NULL money, and a REAL run then recomputes it; every state the run
would SKIP is refused, with the named route DRIVEN in the test (send back
works; un-approve and unlink do not exist, and the refusals say so); the
twin-premium hold lifts when the copies agree; a re-upload of the old file is
a HELD identity conflict and of the corrected figure a DUPLICATE. Verified by
`scripts/fix_proof.py` on 2026-09-07, not by hand.

1. THE GENERAL RULE
Every input the engine prices ON must have exactly one audited way to be
corrected when it is wrong, and that way must refuse while the figure it
feeds is being signed or has been paid. The front door is one-way on
purpose - a book records what arrived - so the correction is a separate,
named act with its own audit row and its own refusals, never an edit
smuggled through the front door or a second create.

2. ADJACENT INPUTS
Measured through the tests, on synthetic rows:
- net_premium 12446.44 -> 12760.00 with a reason: written, audited
  before/after, stamped `concord:premium_corrected` on the policy, dedup_key
  unchanged; od_amount 8500.00: the same.
- the same figure again -> refused ('already holds'); a negative -> refused;
  an unknown field (customer_name) -> refused, naming the correctable set;
  a blank reason -> refused; no actor -> refused; an empty change set ->
  refused. None writes an audit row.
- every state the RUN skips -> refused, and the test drives the route the
  refusal names: APPROVED -> refused as terminal, and `approvals.enqueue`
  and `decide` both raise on it, so no route is claimed; REJECTED ->
  refused; in the chain -> refused naming SEND BACK, which is then DRIVEN
  and the correction accepted after it; in a payout batch -> refused, and
  `invoices.withdraw_batch` is DRIVEN to show the member stays linked; a
  VERIFIED reconciliation (a MATCHED item) -> refused, because the run
  protects those figures for good (the second refuter round's find: the
  first version allowed exactly this and left the money on the old base);
  a NON-PAYABLE partner's policy -> ALLOWED, nothing is computed for it.
  The policy is unchanged after every refusal.
- a CALCULATED record -> allowed, and the record is HELD with the change
  named and NULL money; a real `run_cycle` then recomputes it. No record at
  all -> allowed, nothing to hold.
- with a cycle twin at 12760.00: the twin-premium guard flags before and is
  silent after (the copies now agree).
- re-upload of the OLD file (12446.44) -> HELD identity conflict; re-upload
  of the corrected figure -> DUPLICATE.

3. THE SAME VALUE ELSEWHERE
`net_premium` is read by engine.calculate_for_policy (the base), by
rate_resolver's own base check and its gross-premium band, by
zero_premium_guard (== 0), by twin_premium_guard (the twin comparison), by
ingestion._content_sig through _sig_money (the re-upload verdict), by the
partner MIS (which renders the premium and the calc base LIVE off the
policy beside the record's stored figures) and by recon's premium check
against the insurer statement. All of them read the STORED policy field, so
one corrected value moves every reader at once - which is the point, and
which is why a record whose figures the run will NOT recompute must not
have its base moved at all: the refusal set is `calc_runs.classify` itself,
the run's own answer to "will this be recomputed", so it cannot drift from
the run. Where the correction IS allowed, the record is HELD, so between the
correction and the run nothing reads a payable figure derived from the old
base. `od_amount` is read by the motor OD basis in
the engine and by the same signature. The correction is stamped through
`policy_facts` under the platform prefix, which `ingestion.client_attributes`
excludes from every content signature, so our own note never turns a
re-upload into a conflict.

4. SURVIVES REGENERATION
The corrected value is on the Policy, which no re-ingest overwrites (the
front door creates, never updates), so a re-uploaded book cannot silently
undo it - it lands DUPLICATE if it carries the corrected figure and HELD if
it carries the old one. A month roll does not touch it. The next calculation
run recomputes the HELD record on the corrected base; until it runs the
record pays nothing, and the act says so in its output. The identity guard
is real: the key is RE-DERIVED from the corrected values through
`normalize.policy_dedup_key` and compared BEFORE the write, so if the de-dup
rule ever grows to include a corrected field the act aborts with nothing
written. (The first version compared a column its own `update_fields` could
not have written - no check at all; the second refuter round found it.)

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY?
It holds or refuses. A correction that should not have been made leaves a
LOUD trail (two audit rows and the stamp on the policy) and its immediate
effect is a HOLD - the record stops being payable anywhere until the run
recomputes it in the open, and the figure that comes out is then subject to
every existing belt (the zero sweep, the two premium guards, the approval
chain, the drift check at generate and stage). A correction attempted where
the run would not recompute does not happen at all.

Said plainly, because the second refuter round found the first version
claiming otherwise: two of those states have NO route back and the refusal
says so rather than inventing one. An APPROVED or REJECTED record is
terminal by design (D-10) - nothing un-approves - so a wrong premium under
a signed figure has to be handled where money is handled: before sign-off,
or as a Recovery once paid (D-61). A record in a payout batch cannot be
unlinked by anything the platform has (withdraw is a STATUS act) - that gap
is on the backlog as PAYOUT-UNLINK-1, not hidden here. A verified
reconciliation freezes its record's figures for good, by the run's own
design. In each case the act refuses rather than leaving a policy and a
record disagreeing, which is the only outcome that could pay wrongly.


## 2026-09-07 (s107 follow-on 54) - AUD-2ND-004 + AUD-A3-001: the hold category is a column, and the persist mapping is inside the freeze

FILES: backend/core/engine.py, backend/core/rate_resolver.py, backend/core/models.py, backend/core/serializers.py, backend/core/payouts.py, backend/core/migrations/0039_hold_category_column.py, backend/core/migrations/0040_hold_category_slab_member.py

SEAM (a), on Tanish's explicit go this session ("okay u have my go on those
items"), given to a question that named both items. The blessed formula is
BYTE-UNTOUCHED and the region hash is re-stamped in this commit.

**1. THE GENERAL RULE.** A fact the system decides belongs in a field of its
own, not inside a sentence meant for a human. The resolver decides exactly
one `ResolveHoldCategory` per hold; the engine was writing it as a `[VERSION]
` prefix on `hold_reason` and storing the result truncated at 500. Two facts
in one 500-character field must eventually lose one of them - and it lost
the tail of the sentence while keeping a label nobody reads. Stated as a
rule rather than "make the category readable", the second half follows too:
a *category* is only useful if it names the gate that actually fired, which
is why a STEP-0 slab miss stops being reported as VERSION.

**2. ADJACENT INPUTS.** Measured, not reasoned. Both engines were loaded in
one process - HEAD's `engine.py` imported as a second module beside the new
one - and run over ALL 189 policies of the real local book:

| input | before | after |
|---|---|---|
| all 189 policies, seven money fields + status | - | IDENTICAL on 189/189, 0 different |
| the 17 records whose reason carried a prefix | `[VERSION] Partner 7 has no...` | category `SLAB`/`VERSION`/..., reason clean |
| a hold from a gate ABOVE the resolver (blank plan type) | no category | category stays BLANK, not guessed |
| a partner WITH a slab and no ACTIVE version | VERSION | VERSION (unchanged - the control) |
| a partner with NO slab | VERSION | SLAB |
| a deactivated slab | VERSION | SLAB |
| a human-typed leading bracket, `[see the file] ask Pooja` | untouched | untouched (migration and humaniser both refuse it) |

**3. THE SAME VALUE ELSEWHERE.** Four layers read this value and they now
read it the same way. `rate_resolver` produces it (unchanged - it always
returned a structured category). `engine` carries it on `CalcResult` and
persists it. `serializers` exposes it on the commission-record payload,
where it was previously unreachable. `payouts.humanize_hold_reason` still
STRIPS a legacy prefix - deliberately kept, see question 4 - and
`grid_catalog` labels the set via `enum(value).label`, which picks up the
new member and the corrected `VERSION` label for free. The choice set moved
above `CommissionRecord` in `models.py` (body byte-identical, verified
against HEAD) because a model field's `choices` evaluates at import.

**4. SURVIVES REGENERATION.** Migration 0039 back-parses the prefix out of
existing rows and is REVERSIBLE (`rejoin_category` puts it back), so a
rollback is not one-way. The case that needs care is the window between a
deploy and its migrate, and any row 0039 deliberately skipped: such a row
still holds a prefixed reason. That is exactly why the display strip in
`payouts.py` STAYS - a deviation from the fix_sketch, which expected it to
become dead. A defensive strip whose input can still exist is not dead
code, and deleting it would be the tidy-up that produces the regression.
The migration runs on both instances by Tanish's hand; until it does, the
old rows read correctly through that strip.

**5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY?** It holds, and it cannot
pay differently at all - which is the strongest answer available here. The
edited engine line is on the HOLD branch, whose money set is entirely NULL;
the persist dict gained one NON-money column. A subtly wrong category
mislabels a record that is already refusing to pay, so the failure mode is
a triage annoyance, never a figure. The 189/189 parity run is the evidence
rather than the argument. The freeze widening cannot change behaviour at
all: it locks MORE lines, and its only failure mode is a future edit
tripping preship, which is the point.


## 2026-09-07 (s107 follow-on 59) - AUD-E1-004: a source template DECLARES its date order, and an ambiguous date under no declaration is refused

FILES: backend/core/ingestion.py, backend/core/models.py, backend/core/source_templates.py, backend/core/management/commands/ensure_source_template.py, backend/core/migrations/0042_source_template_date_format.py

**1. THE GENERAL RULE.** A date is read by what the FILE proves, then by
what the TEMPLATE declares, and never by a global default. Stated without
naming the bug, the third clause is the whole fix: `_DATE_FORMATS` was one
tuple with no month-first entry, so every ambiguous value got a reading
nobody chose. The rule also settles the two cases a "just add month-first"
patch would have got wrong - a value that proves its own order beats any
declaration (it is arithmetic, not a preference), and a value that
CONTRADICTS the declaration is refused rather than silently preferred.

**2. ADJACENT INPUTS.** Measured on the real book before designing, because
the obvious fix - refuse every ambiguous date - would have flipped 99 live
staged rows from VALID to ERROR:

| input | before | after |
|---|---|---|
| `25-07-2026` (first > 12, proves day-first) | 25 Jul | 25 Jul |
| `07-25-2026` (second > 12, proves month-first) | ERROR "unreadable" | 25 Jul |
| `04-03-2026`, template UNDECLARED | 4 Mar, silently | ERROR naming BOTH readings |
| `04-03-2026`, template DAY_FIRST | 4 Mar | 4 Mar |
| `04-03-2026`, template MONTH_FIRST | 4 Mar (wrong) | 3 Apr |
| `04/23/2026` in a DAY_FIRST layout | ERROR "unreadable" | ERROR "contradicts", naming the declaration |
| `2026-07-25` (ISO) | 25 Jul | 25 Jul |
| `31-02-2026` | ERROR | ERROR (no reading is a date) |
| whitespace / empty | VALID, no date | unchanged |

Per template, measured over every staged row: the July layout carries 121
rows PROVING day-first and 49 ambiguous; the 25-Aug layout 132 proving and
50 ambiguous; the synthetic demo layout only ISO. ZERO rows anywhere prove
month-first. So declaring those layouts DAY_FIRST is a fact about the files,
the 99 ambiguous rows keep the reading they already had, and nothing flips.

**3. THE SAME VALUE ELSEWHERE.** `parse_date` is the only reader of a source
date cell, and both of its call sites (issue_date, login_date) now pass the
template's declaration. `date_problem` is a separate function rather than a
second parser, so the front door and the row build cannot disagree about
what a value means - one says whether there is a date, the other says why
not. The tracked layouts declare it in `source_templates.TRACKED`, and
`ensure_source_template` writes it: it did NOT, which a test caught, and
without that the declaration would have been tracked data no instance
carried (the AUD-P6-005 shape).

**4. SURVIVES REGENERATION.** Migration 0042 DERIVES each existing
template's order from its own staged rows rather than from a list of names
typed into the migration - a name list would be a guess that looks like a
fact and would be wrong the moment a template is renamed or another instance
holds different files. A template whose rows prove nothing, or whose rows
contradict each other, is left UNDECLARED and said out loud. A re-ingest, a
new month or a new client file changes nothing: the declaration lives on the
template, and a NEW layout with no declaration gets loud errors on its
ambiguous dates rather than a silent reading, which is the correct default
for something nobody has looked at yet.

**5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY?** It holds. Every branch of
this change ends in either a correct date or an ERROR row: there is no path
that produces a date nobody chose. The direction of the change is entirely
toward refusing - the only values that newly SUCCEED are those that prove
their own order arithmetically, which cannot be read another way. If the
DECLARATION itself is wrong, the file's own proving rows contradict it and
the row is refused naming the conflict, so a wrong contract surfaces on the
first unambiguous date rather than silently repricing a book.


## 2026-09-08 (s107 follow-on 60) - PAYOUT-UNLINK-1: a record can leave a GENERATED payout batch, audited, and the batch says so

FILES: backend/core/invoices.py

**1. THE GENERAL RULE.** Every state a record can be put into needs a way
out of it, and the way out has to exist from the state the record is
actually in (FM-13). Linking a record to a payout batch was a one-way door:
`generate_batch` writes `payout_batch`, `calc_runs.classify` then skips the
record for being batched, and `premium_corrections` refuses to move a base
the run would skip. Three correct rules composing into a dead end is still a
dead end - and none of the three is wrong on its own, which is why it took a
refuter round to see it.

**2. ADJACENT INPUTS.** Measured against the real service, not reasoned:

| state of the batch | before | after |
|---|---|---|
| GENERATED, nobody acted | no route: correct refused, re-generate re-links, withdraw unlinks nothing | member unlinked, audited, batch drifts loudly |
| STAGED | same dead end | REFUSED, naming withdraw - which exists and is a status act |
| SENT / PAID | same dead end | REFUSED, saying there is NO route and why (a finance decision, not a membership edit) |
| a ledger settlement recorded | same dead end | REFUSED via `batch_acted_on`, the same single source the other guards use |
| record is not a member of that batch | n/a | REFUSED naming both ids |
| no reason given ('', '   ', None) | n/a | REFUSED, nothing written, no audit row |
| DRAFT batch | n/a | `unlink_block` says there is nothing footed to unlink |

**3. THE SAME VALUE ELSEWHERE.** "This batch has been acted on" is read from
`batch_acted_on` - the same single source `regenerate_block` and
`approvals.batch_lock_reason` already use - so the unlink cannot disagree
with the other two about whether money has moved. `unlink_block` mirrors
`unlink_member`'s refusals for the affordance, exactly as `withdraw_block`
mirrors `withdraw_batch`, so no screen can offer a button the server
refuses. The membership write is the same field `generate_batch` sets, and
the record becomes visible to `calc_runs.classify` again the moment it is
cleared - which is the whole point.

**4. SURVIVES REGENERATION.** It is a step IN a regeneration, not a state
that has to survive one: unlink, correct, re-run the cycle, re-generate. The
last step re-links the member from the payable scope and clears the drift -
pinned end to end by `TheDeadEndIsOpenTests`. Nothing about the unlink
persists except its audit row, which is the intent.

**5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY?** It holds, and the design
decision that makes that true is the one worth defending: the unlink does
NOT re-foot the batch. Removing a member leaves the stored totals covering a
member the batch no longer has, and `batch_drift` exists for exactly that -
it compares the member SET and the persisted net, every screen surfaces it,
and `stage_batch` refuses outright. This module's own rule is that a drifted
batch is surfaced rather than corrected, "that would re-foot money silently,
exactly the slice-1 hazard". An unlink that quietly re-footed would BE that
hazard. So the failure mode of being wrong here is a batch that loudly
cannot be staged, never a partner paid a figure nobody chose.


## 2026-09-08 (s107 follow-on 65) - GAP-S1j: the per-partner, per-quarter, per-segment aggregate - and it REFUSES to answer the question it was built for

FILES: backend/core/partner_period.py (new), backend/core/tests_partner_period.py (new)

**1. THE GENERAL RULE.** A measurement is not a decision, and a rule whose
measurement basis nobody has stated has no answer yet. Stated without naming
the feature: this platform is per-policy by design, three client rules are
per-partner-per-quarter, and the aggregate that bridges them must live ABOVE
the engine, measure what is settled, and refuse where the client has not
answered. The refusal is the deliverable as much as the arithmetic is - grid
note 9's threshold (7.5% of TOTAL business) is settled and its MEASUREMENT
BASIS (premium or policy count) is not, so a module that picked one would
release or withhold real money on a coin-flip.

**2. ADJACENT INPUTS.** Measured against the real service, not reasoned. The
four rows below the line were found by an adversarial pass and each is fixed:

| state of the quarter | before | after |
|---|---|---|
| 1 fresh + 3 renewals, basis named | n/a | ratio and verdict |
| basis NOT named | n/a | NO verdict; the sentence carries BOTH ratios so the ask to the client is concrete |
| threshold not given | n/a | NO verdict, naming the grid as where the figure lives |
| partner wrote nothing | n/a | NO verdict - "an empty quarter is not a failed quarter" |
| exact 7.499% vs a 7.5% threshold | PASSED (the 2dp figure rounds to 7.50) | FAILS, and the sentence shows 7.499% so it cannot contradict its own verdict |
| a NEGATIVE net premium in scope | ratio 2000%, verdict PASS | premium basis REFUSED; the count basis still answers |
| every policy at 0.00 premium | "wrote no HEALTH business at all" | "wrote 4 policies whose premiums total 0.00" - not an empty quarter |
| a hold on another partner / product / quarter, or a RELEASED hold | n/a | excluded, each clause red-proven by deleting it |

**3. THE SAME VALUE ELSEWHERE.** The product scope is
`payout_holds.HOLD_PRODUCT`, imported - a test refuses a second home for it in
this module. The transaction vocabulary is `normalize`'s, imported. The
quarter's records are `payouts.scope_for_cycle`, THE single source of what is
on a cycle's sheet, read once per cycle month. Nothing is retyped. The one
place this module deliberately DIFFERS from `payout_holds` is the fresh set:
the cycle-level hold treats PORTABILITY as not defeating a hold
(conservative - an over-hold is recoverable), while the release test counts
it as fresh because the client answered that it does (D-36). Same rule, two
ends, safe direction at both, and a named constant plus a test keeps the
asymmetry visible instead of looking like drift.

**4. SURVIVES REGENERATION.** It stores nothing, so there is nothing to go
stale: every figure is computed from the records that exist when it is asked.
That is a deliberate reversal of the row's own sketch, which named a
`PartnerPeriodAssessment` MODEL - a stored aggregate is a second copy of
derivable numbers, and this session has spent two commits on records that
drifted from the truth they mirrored. The snapshot that a release WILL need
belongs on the release act's own evidence, where `CommissionHold` already
pins it (a release without its run-2 batch, trigger policy and timestamp is
unstorable).

**5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY?** It holds, and that was
designed rather than hoped: there is no path through `test_release` that
returns a verdict without an explicitly named basis and threshold, and three
further states (empty quarter, unusable premium basis, negative premium)
return None rather than a boolean. `release_block` has no branch that returns
None, so no surface can offer a release button - the release writer does not
exist and this module does not create the appearance that it does. The one
case where being wrong could have PAID was the 7.499-rounds-to-7.50 boundary
and the negative-premium denominator; both were found before shipping, both
now refuse, and both are pinned RED.

## 2026-09-10 (s109) - Pooja's 09-Sep answers: two Care travel regions join the front-door list, and the April book becomes a third version month

FILES: backend/core/ingestion.py (TYPE_OF_POLICY_PRODUCT_OVERRIDES), backend/core/grid_parse_specs.py (BOOK_70_APRIL, _april_blocks, _april_enumerated, REAL_BOOKS, DECLARED_SHAPES), backend/core/grid_name_maps.py (_TRAVEL_S109 - the Tata AIG travel allowlist pair), backend/core/recon_statement_maps.py (GO_DIGIT layout + the 'go digit (converted).xlsx' file entry); tests: backend/core/tests_ingestion.py, backend/core/tests_grid_mayjun.py, backend/core/tests_grid_membership.py, backend/core/tests_recon_dryrun.py

**1. THE GENERAL RULE.** A client answer changes what the platform does
only where the platform already has a slot for it, and never wider than
the answer. Two answers arrived on 2026-09-09. "Yes" to "every Care Health
travel-region plan is Travel, whatever the Segment says" adds the two
tokens she was asked about to a LIST that re-points an already-mapped
product; it does not become a pattern, because an unlisted region would
then pay on a grid nobody chose. "April Alone" makes the AMJ book a third
version month; only the three blocks that parse identically to the
May-June book are loaded, and the two that differ are enumerated so an
April policy of those lines holds for want of a version rather than
pricing on a later month's rate.

**2. ADJACENT INPUTS.** Measured, not reasoned. Front door: 'Europe' and
'WW excl US/CAN- Silver' re-point to TRAVEL exactly as the July book spells
them and under case / whitespace noise (normalize_name); 'Americas', 'WW
incl US/CAN- Gold' and 'Schengen' - shapes a future book could carry - stay
on the segment's line and HOLD on the SME sub-line. Grid: the AMJ book
parsed under the new spec has ZERO blocking findings anywhere (its two
'Large Partner' strips and the 'Feb Grid changes' strip sit at L2 / U2 /
AK2, not N2 / W2 / AM2 - the July enumerated list BLOCKED on title_mismatch
until April got its own); its travel, life and SME cells equal the May-June
70% book's on (key, displayed rate, basis) - a test parses BOTH files and
compares, 1 + 216 + 36 cells; health and motor carry skip reasons that name
what differs. April carries ONE slab (TYPE_1) by her own word; the tuple
test that demanded two per month is recalibrated to say so. The load's
rehearsal found the two April policies (Tata AIG travel) still holding on
MEMBERSHIP in every month: the travel allowlist prints 'Tata AIG', the
master's one Tata AIG entity carries the long name, and no pair bridged
them - the same spelling gap D-03 met on motor. One pair, declared with
that measurement and pinned by name.

**3. THE SAME VALUE ELSEWHERE.** The override table is the ONE place a
type-of-policy token re-points a product; `apply_type_of_policy_product_
override` is its only reader. The April blocks are built by the SAME
functions as July and May-June, so every RateDimension declaration is
byte-identical and the load writes nothing on the live dimension rows (the
tuple test compares the declarations). The April slab is assigned through
`partner_slabs.assign_slab`, the only write path, in the same act that
activates the versions.

**4. SURVIVES REGENERATION.** The override list is code with provenance,
so a re-load of any book leaves it untouched; the April versions are
md5-pinned to the AMJ file and, like every other month, are skipped by the
loader on a re-run (a non-archived version at the key). A new April-like
book from the operator's screen loads against the declared APRIL_70 shape
and refuses on the first anchor that differs.

**5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY?** Front door: a wrong
listing would send a Care travel-region row to the TRAVEL grid, where it
prices only if its insurer is on the travel allowlist - Care is - at the
flat rate; the class today is Rs 0 (every July row is Tirupati) and the
listing is her verbatim "Yes" to the exact question. Grid: an April cell
that differed from May-June would have made the comparison test RED; an
April health or motor policy holds. The April slab is TYPE_1 for the one
partner with April business, on her sentence about the only grid that
existed then; a TYPE_2 April policy holds for want of a version rather
than reading the 70% book. Being wrong holds.

Reconciliation (added by the s109 refutation pass): the GO_DIGIT layout
reads `policy_number` / `net_premium` / `TOTAL_AMT` off the converted
statement. A statement column steers no payout - a wrong column makes a
MISMATCH or NOT_FOUND verdict and an OPEN hold, never a figure. TOTAL_AMT
is the insurer's total payment (IRDA_AMT + REWARD_AMT), the reading Care
Health's 'Total Amount' takes; HDFC ERGO's TOTAL_COMM and IndusInd's
FinalIRDAComm read the base. Whether check 3 compares base or total is
finance's open question (docs/INSURER_MIS_FORMATS.md 3.1; DECISIONS
still-open 5(e)), and it has a measured consequence: on the July run none
of the 21 scored Go Digit items trips out>=in under TOTAL_AMT, six would
under IRDA_AMT (partner net above the insurer's base, below base + reward).
So being wrong on this column leaves six MATCHED records without a margin
flag for review; it mis-pays none - their figures come from the engine on
the client's grid. The question is on the call list with those numbers.

RED PROOF: reverting backend/core/ingestion.py alone turns
core.tests_ingestion.test_the_answered_regions_repoint_to_travel RED;
reverting backend/core/grid_parse_specs.py alone turns
core.tests_grid_mayjun.AprilBookTupleTests RED (no BOOK_70_APRIL);
reverting backend/core/grid_name_maps.py alone turns
core.tests_grid_membership.test_the_tata_aig_travel_pair_is_declared RED;
reverting backend/core/recon_statement_maps.py alone turns
core.tests_recon_dryrun.test_the_census_is_18_files_16_mapped_2_refused
and test_the_go_digit_layout_pins_its_three_columns RED (the second was
added after a refuter showed the census test alone let a swapped
commission column through). The first three and the census test were
verified by scripts/fix_proof.py in s109's commit; the pin test was
red-proved BY HAND in the follow-up, because the follow-up's only source
change is a comment and fix_proof re-proves nothing on that: the pre-s109
file gives 'FAILED (failures=1, errors=1)', the file with TOTAL_AMT
swapped for IRDA_AMT gives 'FAILED (failures=1)' on the pin test alone,
the restored file md5 4dce9f85dcd2bb2d1388d897752d0182 gives OK (25).

## 2026-09-14 (s109 follow-on 4) - ADJ-1: a partner adjustment is money with no policy row behind it, and its figures come from the blessed back-half at the run site

FILES: backend/core/calc_runs.py, backend/core/adjustments.py, backend/core/models.py, backend/core/views.py, backend/core/urls.py, backend/core/admin.py, backend/core/migrations/0043_adjustment_entries.py, backend/core/tests_adjustments.py, backend/core/tests_calc_runs.py

TOUCHED: calc_runs.py - adjustment_figures, the ONE derivation site, and the engine import surface widened to exactly record_commission + resolve_config + compute_from_gross; adjustments.py - the service (validation, the chain, the fail-closed release gate, audit, projections); models.py - AdjustmentKind, AdjustmentStatus, AdjustmentEntry, AdjustmentDecision + four CheckConstraints (migration 0043); views.py + urls.py - the five /api/adjustments/ routes; admin.py - read-only registration; tests_calc_runs.py - the surface pin recalibrated.

**1. THE GENERAL RULE.** An amount a partner is owed OUTSIDE any policy row
(D-39: "make provision for such cases to add the amount later") is entered
as the ex-GST GROSS - the "Gross Referral fee" column of finance's own sheet
- and everything else about it is DERIVED the way a policy's figures are:
GST, the final referral, TDS and the net through `engine.compute_from_gross`
with the GST % and TDS % that are CONFIG effective for the cycle. It is
derived in exactly one place, `calc_runs.adjustment_figures`, at the
production run site - the only module allowed to import the engine - so no
second copy of the arithmetic exists anywhere. It is approved through the
SAME chain as a commission record with the same two identity guards, and it
cannot be RELEASED until the payout advice prints it (fail-closed).

**2. ADJACENT INPUTS.** Measured, not reasoned. GST-registered organisation
on 10,000.00: 1,800.00 / 11,800.00 / 200.00 / 11,600.00 - digit-equal to
`engine.compute_from_gross` called directly. Non-GST individual: GST an
explicit 0.00 (never NULL), TDS 1%, net 9,900.00. Round-at-end: 33.33 gives
GST 6.00 (5.9994 HALF_UP at the paise - a first draft of the test wrote
5.99 and the engine corrected it) and net 38.66. No GST % for a registered
partner, no TDS % for the basis -> a LOUD ValueError from the run site,
surfaced as a refused draft; never a default. A draft whose stored figures
no longer follow from the config effective for its cycle (the config moved
under it) is refused at SUBMIT with both values named. Gross: not positive,
more than two decimals, above the per-entry ceiling -> refused at the
field's own message; the DB repeats gross > 0, reason present, status
valid, and step-present-iff-IN_CHAIN as CheckConstraints. The chain: the
raiser's SUBMIT is the Operations-check signature; the same person cannot
sign two consecutive steps (Admin included - a role property, never an
identity bypass); the raiser can never sign the release; the role at each
step is `approvals.STEP_ROLE_POLICY`, imported, not copied; REJECT needs a
ten-character note. Archive: Admin, DRAFT or REJECTED only. REFUTED AND
CORRECTED THE SAME DAY (15 verdicts, three lenses): (1) submit() let Finance
/ Admin submit another's draft, which put the SUBMITTER's name on the
Operations signature and freed the raiser to sign Review on their own entry
- now only the raiser submits, and the raiser signs NOTHING after
submission (a test reproduces the old hole and the new bar); (2) NaN /
Infinity / a 1e30 gross, a list where text was expected, a partner filter
of 10**20 and a JSON-list body were 500s - now every one is a 400 in the
service's words; (3) the percentages are stored at CalcConfig's own 4dp so
the snapshot IS the value applied; (4) the calc_runs surface pin now
refuses an aliased binding, importlib and getattr; (5) this register's
parser could not read a bold section header - seven earlier entries were
parsing as 0 of 5 sections and passing only through older covering entries
- so the parser strips the bold and a harness test pins it.

**3. THE SAME VALUE ELSEWHERE.** The GST/TDS split lives in one function of
the frozen engine region, called from one function in calc_runs, called
from one function in adjustments; the percentages are `CalcConfig` rows
read through `engine.resolve_config`, the same reader the cycle run uses.
The chain order is `models.APPROVAL_CHAIN`; the step-role map is
`approvals.STEP_ROLE_POLICY`; the decision vocabulary is
`ApprovalDecision` restricted by a CheckConstraint to APPROVE / REJECT.
Nothing is redeclared. The calc_runs import-surface test now pins EXACTLY
three engine names - widening it again is a seam-(a) decision.

**4. SURVIVES REGENERATION.** An entry stores its percentages and its
partner's GST flag and TDS basis as snapshots, so a later config append or
a master correction changes nothing already derived, and the figure stays
explainable as it stood; a re-derivation happens only on an explicit EDIT
of a DRAFT, and SUBMIT refuses a draft the config has moved under. A
re-migration of 0043 is idempotent; the admin is read-only; the service is
the only writer and every write is an AuditLog row.

**5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY?** Wrong arithmetic is
impossible in a way that pays differently from a policy: it IS the
policy's arithmetic. A wrong role map or a missed identity guard is caught
before any signature is written (tests pin both). And the last step is
FAIL-CLOSED: `ADVICE_PRINTS_ADJUSTMENTS` is False until invoices.py prints
a Released entry as its own line and foots it, so today NO entry can reach
RELEASED, NO document can carry an adjustment, and NO batch can foot one -
the worst case is an entry that stays IN CHAIN at Finance release with a
message naming the constant. Being wrong holds.

RED PROOF: reverting backend/core/calc_runs.py alone turns
core.tests_adjustments.FiguresTests RED (no adjustment_figures) and
core.tests_calc_runs.CalcRunImportSurfaceTests RED (the surface is no longer
the three names); reverting backend/core/adjustments.py alone turns
core.tests_adjustments.ServiceTests and EndpointTests RED; reverting
backend/core/models.py alone turns the whole module RED (no
AdjustmentEntry); reverting views.py or urls.py alone turns
core.tests_adjustments.EndpointTests RED; reverting admin.py alone turns
test_admin_registers_both_models_read_only RED. Verified by
scripts/fix_proof.py, s109 follow-on 4.

## 2026-09-14 (s109 follow-on 5) - two statements: Manipal Cigna declared as it prints, and a DECLARED policy-number wrap lets Raheja QBE's core-only numbers match the book

FILES: backend/core/recon.py, backend/core/recon_statement_maps.py, backend/core/models.py, backend/core/recon_dryrun.py, backend/core/serializers.py, scripts/recon_apply_mappings.py, backend/core/migrations/0044_miscolumnmapping_policy_no_wrap.py, backend/core/tests_recon_dryrun.py

TOUCHED: recon.py - policy_no_wrap_of + the optional policy_no_wrap threaded through _classify_mis_cell / stage_mis_run / reconcile_workbook / reconcile_statement_sources, save_mapping validates and stores the two fields, _mapping_snapshot audits them; recon_statement_maps.py - MANIPAL_CIGNA and RAHEJA_QBE declared, build_mapping_from_decl passes the wrap, FILE_LAYOUTS gains both files; models.py - MisColumnMapping.policy_no_prefix / policy_no_suffix (migration 0044); recon_dryrun.py - the simulated staging takes the wrap; serializers.py - the two fields on the read shape; recon_apply_mappings.py - the no-op comparison and the save include them.

1. THE GENERAL RULE. A statement matches the book on the number the BOOK
carries, and a layout may declare, per insurer, how the statement's
spelling is rebuilt into the book's - a fixed prefix and suffix around the
core the insurer prints - measured on the real file, never inferred and
never applied to a layout that did not declare it. Everything else about
matching is unchanged: exact after normalize_policy_no, one insurer per
run, NOT_FOUND when the rebuilt number is on no book row.

2. ADJACENT INPUTS. Measured. Raheja's 'POLICY NUMBER' is the core of the
book's number on 4 of 5 rows (book 010H002955800000 = '010' + 'H0029558' +
'00000'); with the declared wrap those 4 match and their 'PREMIUM' equals
the book's net premium to the paise; the fifth is an online policy the
book carries as QH006091 and the statement prints as H0028410 - the wrap
makes 010H002841000000, on no book row, so it is NOT_FOUND from the book's
side: a hold for a human, never a false match. A layout with no wrap (every
other one) behaves exactly as before (the test parses the same core-only
statement without the wrap: 0 matched, 3 NOT_FOUND). A wrap with a space or
longer than 20 characters is refused at save. Manipal: 'Policy Number'
equals the book's on 4 of 8 July policies (the 16-31 Jul statement is not
in yet), 'Net Premium' carries paise where the client's sheet carries whole
rupees, so all four score MISMATCH by 0.06-0.49 under tolerance 0 AND
out-above-in (the partner is paid about 28.5% of premium net while Manipal
paid the broker 12.71% base) - surfaced, not hidden.

3. THE SAME VALUE ELSEWHERE. The wrap lives on the MisColumnMapping row
(config data, audited through save_mapping like every other field), is
read by exactly one function (policy_no_wrap_of) and applied at exactly one
site (_classify_mis_cell), which every path - production runs, the merged
multi-file run, the read-only dry run - reaches. The declarations are the
single source the apply act and the dry run both build from
(build_mapping_from_decl); the no-op comparison in the apply act includes
the wrap so a changed wrap is a DIFFERS refusal, never a silent no-op.

4. SURVIVES REGENERATION. The wrap is a stored field on the mapping row, so
a re-run, a re-upload or a later file for the same insurer rebuilds the
same numbers; a mapping edited through the editor keeps its wrap (the
editor does not touch the two fields); the staged row's raw JSON keeps the
statement's own spelling for anyone reading the trail.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? A wrong wrap builds a number
on no book row - NOT_FOUND, a hold; it cannot build a DIFFERENT book row's
number unless two policies share a core with different prefixes, which the
book's own numbering does not do (measured: the 4 rebuilt numbers are the 4
book rows, one each). A missing wrap is today's behaviour: NOT_FOUND. The
column choices steer flags, never a payout figure. Being wrong holds.

RED PROOF: reverting backend/core/recon.py alone turns
core.tests_recon_dryrun.PolicyNumberWrapTests RED (no policy_no_wrap_of;
the wrapped core never matches); reverting backend/core/recon_statement_maps.py
alone turns the census, the MANIPAL and RAHEJA pin tests and the round-trip
test RED; reverting backend/core/models.py alone turns the whole
round-trip RED (no field); reverting recon_dryrun.py alone turns
test_with_the_declared_wrap_the_core_matches_the_book RED (the dry run
stages without the wrap). Verified by scripts/fix_proof.py, s109 follow-on 5.

## 2026-09-14 (s109 follow-on 6) - ADJ-1 refutation: the same-person guard withholds APPROVE only, a percentage never crosses the money quantizer, and the screen keeps no copy of any server word

FILES: backend/core/adjustments.py, backend/core/tests_adjustments.py

TOUCHED: adjustments.py - decide() applies the prior-signer guard to APPROVE only (REJECT stays, with the raiser-signs-nothing guard unchanged); actions_for returns reject=True beside the blocked_reason for a prior signer and a new raise_again flag on REJECTED; _user carries role_label; gst_pct / tds_pct leave through _pct_str (the exact snapshot), never _money; _row carries first_step / after_submit; index carries kinds (the AdjustmentKind vocabulary with labels).

**1. THE GENERAL RULE.** The same-actor guard exists so no ONE person can
ADVANCE money two steps in a row (D-10). A REJECT advances nothing - it
stops the entry - and the spec's section 5 says "Reject stays, because any
signing role may stop an entry"; approvals.py (the precedent the chain
copies) guards APPROVE the same way. So decide() refuses APPROVE from the
prior signer and lets REJECT through; the raiser still signs nothing after
submission, either way. A percentage is a CONFIG snapshot, not a money
figure: it leaves the wire exactly as stored (18.125 stays 18.125, never
18.13), and the screen prints it as sent. Every word the screen shows - the
signer's role, the kind list, the first step, the step a submission goes
to, whether "Raise again" is offered - is a server field.

**2. ADJACENT INPUTS.** Measured. A prior signer who is NOT the raiser
(Admin signs REVIEW on ops1's entry, meets it at APPROVE): actions_for says
approve False / reject True with the previous-step reason; decide APPROVE
raises NotAuthorized, decide REJECT lands REJECTED. A prior signer who IS
the raiser: both False, the raiser reason. gst 18.125 / tds 2.075 on
10,000.00: the money figures are unchanged (HALF_UP at the run site) and
the wire strings are '18.125' / '2.075'; the provenance says "GST 18.125%".
raise_again: True for OPERATIONS / FINANCE / ADMIN on a REJECTED entry,
False for a Viewer, absent (False) on every other status. after_submit is
REVIEW / Operations on a DRAFT and null otherwise.

**3. THE SAME VALUE ELSEWHERE.** The guard lives in decide() and its
projection in actions_for - the two are pinned against each other by the
same test (what actions_for offers, decide accepts; what it withholds,
decide refuses). The percentage helper _pct was already the prose form; the
wire form is the same function with null for none - one helper. The step
views come from _step_view over APPROVAL_CHAIN, the single source; the
kind list from AdjustmentKind.choices, the single source (PROPAGATION_MAP).

**4. SURVIVES REGENERATION.** Nothing here is stored: every field is
projected at read time from the entry, the chain and the choice sets, so a
re-read after any write carries the current truth. The screen holds no
constant that could drift from them.

**5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY?** Letting a prior signer
REJECT can only STOP money, never move it; the APPROVE refusal is
unchanged. A percentage string is display only - the money figures were
derived at the run site and are unchanged. A wrong step label or role word
misdescribes a state, it moves nothing. Being wrong holds.

RED PROOF: reverting backend/core/adjustments.py alone turns
core.tests_adjustments.ServiceTests.test_the_prior_signer_may_still_reject_but_not_approve
RED (decide refuses the REJECT; actions_for offers no reject),
test_raise_again_and_the_step_views_ride_the_wire RED (no raise_again /
first_step / after_submit / kinds / role_label) and the 18.125 precision
test RED (the wire carries '18.13'). Verified by scripts/fix_proof.py, s109
follow-on 6.

## 2026-09-15 (s109 follow-on 7) - ADJ-1 build note 4: a released adjustment prints as its own line and foots WITH the policy rows into the batch's four totals, and the release gate opens

FILES: backend/core/invoices.py, backend/core/adjustment_lines.py, backend/core/adjustments.py, backend/core/ledger.py, backend/core/invoices_export.py, backend/core/models.py, backend/core/admin.py, backend/core/audit.py, backend/core/migrations/0045_adjustment_payout_line.py, backend/core/tests_invoices.py, backend/core/tests_adjustments.py, backend/core/tests_ledger.py, backend/core/tests_audit_coverage.py, scripts/fix_proof.py

TOUCHED: invoices.py - _totals / _rounding_adjustment / _drift_suspects take the adjustment lines; _adjustment_rows / _adjustment_block / _adjustment_mis_row / _adjustment_contribution; the lines on partner_payout_advice (referral_fees + the block), partner_mis_document (a row per line, the totals label, the block), build_detail, _partner_row (build_index prefetches both legs once) and send_log; batch_drift's adjustments leg (unprinted while a re-generate is possible; the stored 'of which' must match the linked lines); generate_batch locks the lines, runs the TDS-basis and GST-registration belts on them, foots them, links them and refuses if the locked and linked sets differ; _gst_rate / _tds_rate / _tds_basis_label / tds_basis_drift read the lines' snapshots. adjustment_lines.py (NEW, models-only) - select_for / open_by_partner / applied_on / applied_by_batch / lock_for / apply_to_batch / unapply_from_batch / unapplied_for / adjustments_total / advice_line_label, the audit snapshot + writer. adjustments.py - ADVICE_PRINTS_ADJUSTMENTS True; re-exports the line API; prints_on_advice is a fact about RELEASED money; the row's advice_line_label names the printed cycle; ADJUSTMENT_AUDIT_ACTIONS. ledger.py - the row's adjustments ('of which'), the kpis' adjustments_total, settle_label (R2 wording), _drift_map prefetches both legs. invoices_export.py - REFERRAL_FEES_LABEL + each line above the taxable value, the block on both workbooks (the MIS rows print through the generic row writer). models.py - PayoutBatch.total_adjustments (non-negative AND within the net), AdjustmentEntry.payout_batch (+ link-only-when-RELEASED). admin.py / audit.py / fix_proof.py MONEY_PATH.

**1. THE GENERAL RULE.** A partner adjustment is additional referral fee.
So a RELEASED adjustment prints on the next payout GENERATED for its
partner on or after its own cycle as ITS OWN line ('Adjustment - <kind>',
the server's one label, its cycle named when it prints later than it
belongs) and is FOOTED WITH the policy rows: its gross is taxable value,
its GST and TDS are inside the document's GST and TDS - and so inside the
TDS the ledger says is due and the GST the advice states - and its net is
inside the net payable. That is the shape of finance's own July sheet,
where the adjustment rows sit under the policy rows and foot into the same
totals. The batch's four totals are the whole document's; the batch also
records the lines' net as 'of which' (total_adjustments, inside the net,
pinned at the store); amount payable stays net less recoveries; the advice
still reconciles to the MIS exactly. The recovery room stays the MEMBERS'
net (D-61): a line never lets a recovery fit that would not have. The
batch that printed a line is written on the entry once, inside
generate_batch's transaction, on row-locked entries; a re-generate unlinks
and re-selects; a release that lands after a batch was footed is DRIFT on
that batch while a re-generate can still print it, and CARRIES to the next
payout once the batch is sent or paid. With the line built the release
gate opens - a named constant, so one flip closes it again by name; it
gates RELEASE, never whether released money prints.

**2. ADJACENT INPUTS.** Measured (tests_invoices.AdjustmentLineTests 20,
tests_adjustments.PayoutLinkTests 6, tests_ledger.AdjustmentAwareSettlement
Tests 4). Org, GST-registered organisation, members 15,000 / 2,700 / 300 /
17,400; one released REWARD on 10,000.00 -> the line 10,000.00 / 1,800.00 /
200.00 / 11,600.00; the batch 25,000.00 / 4,500.00 / 500.00 / 29,000.00,
'of which' 11,600.00, amount payable 29,000.00; the partner invoice record
29,000.00 / 4,500.00; the advice: referral fees 15,000.00, the line
10,000.00, taxable 25,000.00, GST 4,500.00, TDS 500.00 @ 2.00%
(Organisation), net 29,000.00 = reconciles_to_mis; the MIS: its own row
under the two policy rows and before the held, gross / GST / TDS / net in
the columns, the totals row 'Total (2 paid + 1 adjustment)' 29,000.00, TDS
500.00; both frozen workbooks carry the line and 29,000. Nothing released
-> everything as before (17,400, 'Total (2 paid)', no block, no audit row).
Two lines (a June CORRECTION on 1,000.00 with no June batch, a July
REWARD) -> two rows in cycle order, the first 'Adjustment - Correction (for
June 2026)' on the MIS, the advice and the adjustments drawer alike,
taxable 26,000.00, net 30,160.00, 'Total (2 paid + 2 adjustments)'. A
non-GST individual on 1,000.00 -> 1,000.00 / 0.00 (explicit) / 20.00 /
980.00, taxable 9,000.00, TDS 100.00, net 8,900.00, 'GST not applicable'
still (no GST in the money). An August release, an IN_CHAIN draft and
another partner's release -> none prints; the Org stays 17,400. Members
netting to ZERO plus a 1,000 line -> net 1,160.00 and the zero verdict is
NOT whole-document (the two nil rows are still listed). With a 1,160.00
recovery too -> 29,000 less 1,160 = 27,840.00, the recovery block's own
figures 29,000 / 27,840. A recovery of 18,000.00 against members worth
17,400.00 stays OPEN with the 11,600 line footed - the document's 29,000
does not widen the room. GST flag flipped after release -> generate
refused naming 'Adjustment - Reward (adjustment N, 11600.00)', nothing
written; TDS basis flipped -> refused '(adjustment N): derived under basis
ORGANISATION'. A line off by a paisa -> rounding delta -0.01 within the
bound (rows + lines); off by 10.00 -> refused naming 'adjustment N
(Adjustment - Reward) - its own columns are off by -10.00'. A release
AFTER generate -> drift '1 released adjustment totalling 11600.00
(Adjustment - Reward) would print on it and does not' on detail, index
(stale 1) and the ledger row; the generated advice prints no line and pays
17,400; stage refused; re-generate foots it (29,000) and stage passes. The
same release on a PAID batch -> no drift; the entry is selected for
August. Re-generate twice -> one unapplied + two applied audit rows, the
line once, 29,000. A partner with no payable policy -> generate refused as
before; the entry stays unprinted, payout_batch None. The payout index runs
2 adjustment-table queries for 1 generated batch and 2 for 2; the ledger
index 8 for 4 batches and 8 for 14 (two per-CYCLE prefetches; 7 -> 8
RECALIBRATED with the note). Store: a link on an IN_CHAIN entry, a negative
'of which' and an 'of which' above the net all refused at the DB. The gate
shut under a patch -> refuses by name, no RELEASE row, approve withheld
'not open', release_open False. Ledger: PAID of 17,400 refused 'must settle
the full net payable (29000.00)'; with a recovery the R2 wording names net
and recoveries only; the row's tds is 500.00 and tds_due_total 500.00.

**3. THE SAME VALUE ELSEWHERE.** ONE selection (adjustment_lines.select_for
/ applied_on through invoices._adjustment_rows) backs the payout index,
the drawer, both documents, both frozen workbooks and generate_batch. ONE
label (adjustment_lines.advice_line_label) prints on the advice, the MIS
row, both xlsx, the audit row, the drift sentence and the adjustments
drawer (the row projection now passes the printed batch's month, so a
carried entry reads the same everywhere). ONE foot (invoices._totals with
the lines) gives the batch totals, the documents' totals, the partner
invoice record, the live projection and the drift comparison; ONE 'of
which' (adjustment_lines.adjustments_total). The line's four figures are
its STORED figures from calc_runs.adjustment_figures - invoices.py sums,
never derives. The rate helpers read the lines' own snapshots the way they
read the records': a line at another GST % or TDS % withholds the printed
rate; a line under another basis or registration than the partner's
refuses generate. The payout builders and the ledger import
adjustment_lines (models only) - importing them no longer loads engine.py
transitively through the adjustments service. REFERRAL_FEES_LABEL is
mirrored word for word between invoices_export.py and documentLogic.ts;
the on-screen block heading is the screen's short word, as 'Recoveries' is
for RECOVERY_BLOCK_TITLE - stated, not claimed as mirrored.

**4. SURVIVES REGENERATION.** The link is the persisted fact and the
totals are footed from the linked set: a re-generate unlinks this batch's
lines (audited), re-locks the released set as it stands, foots and
re-links - a line printed on run 1 prints exactly once after any number of
re-generates, and a locked set that does not equal the linked set refuses
and rolls back. A withdraw keeps the links; a sent / paid batch cannot be
re-generated, so a printed line never leaves a document that has left.
Migration 0045 is idempotent; total_adjustments defaults to 0.00 and sits
inside the net, so every existing batch's four totals and amount_payable
are byte-for-byte what they were. A new month: a July line released after
July's batch left prints on August's batch as '(for July 2026)', footed
into August's totals; until a payable batch exists the adjustments drawer
says it awaits the next payout.

**5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY?** It holds. A selection
bug that misses a line leaves it RELEASED and unprinted - visible on the
adjustments screen, and as drift that refuses staging once a batch exists
without it; nothing is paid short silently. Printing twice cannot happen:
one FK, a row lock, apply skips a linked entry, the store refuses a link on
anything but RELEASED, and generate refuses when the locked and linked
sets differ. A wrong foot cannot pay a rupee the lines do not show: the
four totals are the Python sum of the rows' and the lines' stored figures,
the ledger settles the stored net less recoveries, and the 'of which' is
pinned within the net. A line whose snapshot left the partner master
refuses generate, named. The first cut of this build was wrong exactly
here - it added the line BELOW the totals, so the ledger's TDS due and the
advice's GST statement understated what the document deducted, a figure
that PAYS - and the same day's refutation (15 verdicts) caught it before
the commit. It was rebuilt as this entry describes.

RED PROOF: reverting backend/core/invoices.py alone turns
AdjustmentLineTests RED (the foot, the documents, the drift, the recovery
room, the belts); adjustment_lines.py alone RED (no select_for /
apply_to_batch); adjustments.py alone RED (no re-export, the gate);
ledger.py alone turns AdjustmentAwareSettlementTests, test_index_detail_
send_log_and_ledger_all_say_it and test_index_builds_every_trail_in_one_
query RED; invoices_export.py alone turns the export and frozen-workbook
tests RED; admin.py alone RED; models.py or the migration alone fails the
suite at load. Verified by scripts/fix_proof.py, 2026-09-15.

## 2026-09-15 (s109 follow-on 9) - LEDGER-UX-1: a recorded payment is only ever added to, every ledger write queues on the payout, and Generate is offered only where generate's first refusals let it through

FILES: backend/core/ledger.py, backend/core/invoices.py, backend/core/audit.py, backend/core/tests_ledger.py, backend/core/tests_recon_scope.py, backend/core/tests_audit_coverage.py

TOUCHED: ledger.py - record_payment: the payout batch row lock first (_lock_batch, all three writers and the reset), a future date refused (_not_in_future, payments and TDS deposits), a recording on a PART-PAID entry routed through _top_up_total (this transfer added to the total, PAID only at exactly the amount payable, references compared as ref_key, a transfer dated before the recorded one refused, and a part payment REPLACED before 2026-09-15 refused by _replaced_reason) and audited as the NEW action ledger_payment_added; a PAID entry refuses any further recording; save(update_fields) per writer's own columns. reset_payment (NEW) - the audited way out, with a required reason. The trail: _trail / _trail_map / compliance_trail (events, transfers since the last reset, the references they carried, the last replacement) with rows older than the entry skipped and a (timestamp, id) order; _payment_detail per action; the rehearsal-reset action shown; LEDGER_AUDIT_ACTIONS; _balance from the recorded amount (a PAID entry is not assumed zero); the row's balance_payable, payment_transfers, payment_blocked_reason. invoices.py - _reconcile_block and _non_payable_block (one source each, raised by generate_batch); the row and the drawer withhold can_generate on them; the row's reconcile_blocked_reason (none on a batch that has left, or a non-payable partner); the drawer's generate_blocked_reason in generate's order (payability, lifecycle, then approval, reconciliation, hold plan); _ledger_settlement names the latest reference. audit.py - the two new actions in the scope docstring. NEW scripts/reset_ledger_payment.py (dry run by default, --apply needs --actor, banner first). Frontend (vitest + a browser pass, not this gate): the server's file name on a download, a failed download says why (and only on the preview it came from), 'Paid on' required and not in the future, the payment modal records a TRANSFER against balance_payable and names the latest transfer when there are several, the drawer's latest-transfer labels and transfer count, the blocked reason on the Record payment action, the trail's evidence line, the audit screen's two new action labels, the Invoices row's 'not reconciled'.

**1. THE GENERAL RULE.** Three rules. (a) A recorded payment fact is only
ever ADDED TO: each recording is one bank transfer with its own amount,
date and reference; the entry holds the total recorded so far; nothing
already recorded is replaced or lowered, and every transfer keeps its
evidence on screen. A wrong record is not overwritten - it is RESET, with
the reason, by a named person, and the transfers are recorded again. (b)
Every write to one payout's ledger queues on that payout, so no write reads
a figure another is about to change. (c) A screen offers an action only
when the server's first refusals would let it through, and otherwise shows
the refusal the server would give, in the server's order - for Generate:
payability, the lifecycle, the approval, the reconciliation, the hold plan.
(The three drift refusals generate raises are NOT yet mirrored - see
LEDGER-UX-2.)

**2. ADJACENT INPUTS.** Measured - the new tests run against the code before
each change, then after (tests_ledger.PartPaymentTopUpTests 21,
tests_recon_scope.PerRecordUnreconciledGateTests +6,
tests_audit_coverage +1). Payout 1,000.00. PARTIAL 400 then PARTIAL 250:
before, the entry read 250.00 - the first transfer gone, the amount paid
LOWERED; now 650.00, balance 350.00, two transfers. PARTIAL 400 then PAID
600: before, refused (finance had to type 1,000 against the second
reference); now PAID 1,000.00, trail 'Payment recorded (partial)' then
'Payment added', audit actions recorded + added. PARTIAL 400 then PAID
1,000: before, accepted; now refused 'come to 1400.00'. PARTIAL 400 then
PARTIAL 600: before, accepted as 600; now 'record it as PAID'. PAID then any
recording: before, accepted (overwrite); now refused, 'reset, with the
reason'. The same reference again, as 'utr-1', 'UTR 1' or 'UTR1': before,
accepted; now refused. Earlier-dated transfer: refused, same day passes. A
date tomorrow (payment or TDS deposit): refused, nothing written; today
passes. A PAID entry of 900 on a payable of 1,000: balance 100.00, not 0.00.
A part payment replaced the old way (400 -> 250 under a recording action):
the row's payment_blocked_reason says so, balance null, the trail reads
'replacing 400.00', a further transfer is refused. reset_payment on it:
PENDING, balance 1,000.00, transfers 0, 'Payment record reset - Reset to
pending: <reason>', the audit row's before values keep 250.00; then 400 and
250 recorded again -> 650.00 (the old references do not refuse). Reset with
no reason, blanks, 501 characters, or nothing recorded: refused. A
rehearsal correction row: shown as 'Payment record reset (rehearsal)' with
its note, transfers 0. An audit row older than the entry (a reused id):
not in the trail, its reference not counted. First recordings: every
existing message byte-identical; the 62 pre-existing ledger tests pass
unedited. Generate: covered + uncovered member -> row and drawer withhold,
the sentence equals generate's raise; covered -> offered; gate off ->
offered, warning kept; nothing payable -> 'No payable policy'; a STAGED
batch with an uncovered member -> no reconcile note, the drawer's reason is
generate's lifecycle raise; a non-payable partner with an uncovered member
-> no reconcile note, the drawer's reason equals generate's NON-PAYABLE
raise. Browser, sandbox copy: the Generate cases, the download name and the
409 bar, the required date, two part payments on one payout (5.00 + 4.00 ->
9.00 of 16.56, balance 7.56, 'Latest transfer on 22 Jul 2026', '2
transfers make up the amount paid', both trail lines), a 'utr sbx c1'
duplicate refused by the server, a 2062 date refused in the form, the flash
naming the transfer and the total. scripts/reset_ledger_payment.py dry-run
on the sandbox: before / after / trail printed, rolled back; --apply
without --actor refused.

**3. THE SAME VALUE ELSEWHERE.** The figure a transfer settles is
batch.amount_payable everywhere: record_payment, _top_up_total, _balance,
the row; the modal validates against the row's balance_payable - the
server's figure, never subtracted in the browser - and its header still
states the amount payable. A reference is compared through ONE function,
ref_key, over the trail's recorded transfers since the last reset and the
entry's own. The trail is ONE derivation (_trail) behind the index, the
single-row return, the refusal of a replaced entry and the transfer count;
its detail lines read the audit row's own snapshots, never the live entry.
The action a write is audited under decides how it reads forever: 'added'
is always a transfer on a part payment, 'recorded' after a payment is only
ever a pre-rule replacement. The reconcile and non-payable refusals are one
sentence each, raised by generate and printed by the row and the drawer;
the regenerate lock message now says 'latest reference'.

**4. SURVIVES REGENERATION.** No migration, and no stored figure changes
shape: amount_paid was always the recorded total. Audit rows written before
this change read exactly: a 'recorded' row whose before already carried a
payment was a replacement and says so, and while one stands (since the last
reset) nothing more is added to that entry - it HOLDS until reset. The
trail drops rows older than the entry, so an id reused after an sqlite
table rebuild or a restore does not inherit another entry's history or
references. A re-generate is refused once a payment is recorded, so the
amount payable cannot move under a part payment by that route. The generate
gates are read per request from live coverage and the partner master.

**5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY?** It holds. Every new
branch in the writers is a refusal before any write, and the one new sum
(total = recorded + this transfer) is checked against the amount payable
in the same locked transaction. The old code was the one that paid: a
second part payment LOWERED the amount recorded, the next transfer would
have paid it twice, and two first recordings or a TDS write racing a
payment could save a stale copy over it. A refusal that is too strict
(date order, a legitimate reference that normalises onto another, a
pre-rule replacement) blocks a recording loudly with the way out named -
reset_payment, audited, by a named person. The generate changes only
withhold a button the server already refused; they move no figure.

RED PROOF: reverting backend/core/ledger.py alone turns
PartPaymentTopUpTests RED; reverting backend/core/invoices.py alone turns
the six new PerRecordUnreconciledGateTests RED. Verified by
scripts/fix_proof.py, 2026-09-15. (audit.py is a docstring-only edit, which
the gate exempts; test_scope_docstring_lists_every_ledger_action pins it.
scripts/reset_ledger_payment.py is an act script: proven by its dry run on
the sandbox copy.)

## 2026-09-15 (s109 follow-on 10) - MAYJUN-MOTOR-1: the May-June motor block loads for both slabs, belted by finance's own July sheet

FILES: backend/core/grid_parse_specs.py, backend/core/tests_grid_mayjun.py, scripts/s109_mayjun_motor.py, scripts/reprice_against_sheet.py, scripts/sheet_oracle.py

TOUCHED: grid_parse_specs.py - BOOK_85_MAYJUN_MOTOR / BOOK_70_MAYJUN_MOTOR (motor parsed, the other blocks enumerated), MAYJUN_85_CAT_B_HAZARD_ROWS, MAYJUN_MOTOR_BOOKS kept out of REAL_BOOKS, the _MAYJUN_MOTOR_SKIP text; tests_grid_mayjun.py - MayJuneMotorBookTests; three act/oracle scripts.

1. THE GENERAL RULE. A policy prices on its own month's grid (D-43), so
every product block a month's book prints must be loaded for that month -
and a cell the book fills by a formula over a comparison strip the
current month's book deleted is not a rate: it stays undeclared (absent
= HOLD), exactly as the same cell is on the month that left it blank.

2. ADJACENT INPUTS. Measured by parsing both books (the tests do it): the
70% May-June motor block equals the July 70% block on every cell; the 85%
one equals July's on every cell except Cat B on rows 18, 23, 24, 25, 26
(=V*(85/70) over the strip July deleted: D18 caches 0 over a blank V18,
D23..D26 gross a Cat A rate up). Those five stay undeclared; their Cat A
cells load. D11 caches 0 in BOTH books, July stores it too, so it loads
the same way and the zero sweep holds a policy that reads it. Health,
travel, life and SME were loaded 2026-08-27 as May-June versions and stay
enumerated here - a second load would be a second version of one month.
The act refuses a version whose cell count differs from the ACTIVE July
motor version of its slab. On the real July cycle (local, 2026-09-15):
8 motor records moved HOLD -> priced, every one MATCH against finance's
own sheet to the paisa (reprice_against_sheet refuses anything else); no
priced record changed a figure; priced net +12,914.31. Oracle after:
priced by both 143, MATCH 138; the 5 RATE_DIFFERS predate this change.

3. THE SAME VALUE ELSEWHERE. The cells go through the one loader
(grid_loader) and the one resolver; the motor basis rows are the same 16
rows as July (finance item 1.3 is a rule, not a month's rate); the name
pairs through map_grid_names --month; the partner's May slab is the slab
the partner holds for July (D-29, the Partner Type column IS the slab).

4. SURVIVES REGENERATION. The versions are stored data at 2026-05-01; a
re-price reads them like any month. The specs re-read the md5-pinned
May-June files, so a changed file refuses before any parse.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? The belt makes it hold:
reprice_against_sheet rolls the whole run back if any record newly
priced disagrees with finance's sheet by a rate or by more than 0.01, if
any priced record loses its price, or if any priced figure moves. An
undeclared cell is absent - a HOLD, never a 0.00 rate.

RED PROOF: reverting backend/core/grid_parse_specs.py alone turns
MayJuneMotorBookTests RED (no MAYJUN_MOTOR_BOOKS). Verified by
scripts/fix_proof.py, 2026-09-15. The three scripts are act/oracle
scripts: proven by their dry runs and the sandbox rehearsal.

## 2026-09-15 (s109 follow-on 10) - RECON-MATCH-1: a declared per-insurer policy-number match rule, so a statement that spells the number differently still finds the policy

FILES: backend/core/recon.py, backend/core/recon_dryrun.py, backend/core/recon_statement_maps.py, backend/core/models.py, backend/core/serializers.py, backend/core/migrations/0046_miscolumnmapping_policy_no_match.py, scripts/recon_apply_mappings.py, backend/core/tests_recon_match.py, backend/core/tests_recon_dryrun.py

TOUCHED: models.py - MisColumnMapping.policy_no_book_pattern / policy_no_statement_pattern (0046); recon.py - validate_match_pattern, policy_no_match_rule_of, policy_key_under, the rule threaded through _classify_mis_cell / stage_mis_run / _reconcile_one / reconcile_run / reconcile_workbook / reconcile_statement_sources, save_mapping validates and audits both fields; recon_dryrun.py - the per-insurer rules from the run's layouts reach the staging mimic, the book index, the scope keys and the verdict pass; recon_statement_maps.py - TATA_AIG, ICICI_LOMBARD, HDFC_ERGO declare their measured rules; serializers.py - both fields on the read shape; recon_apply_mappings.py - both fields compared and saved, --update-match-rules writes them (audited) onto a row that differs only in them; tests_recon_dryrun.py - the test patch passes the new argument through.

1. THE GENERAL RULE. A layout may declare, per insurer, how its
policy numbers compare with the book's: with a rule, both sides key on
the number's letters-and-digits form, and a number that FULLY matches
its side's pattern keys on the pattern's one captured group. Without a
rule the key is byte-identical to before. Both sides of one run go
through ONE function with ONE rule.

2. ADJACENT INPUTS. Measured on the real July statements and the local
July book (sandbox rehearsal, then local, identical record for record):
NOT_FOUND 62 -> 24, MATCHED 44 -> 67, MISMATCH 53 -> 68. 38 records moved,
all from NOT_FOUND: 23 to MATCHED, 15 to MISMATCH (premium differs, or
Tata's two commission lines - see 5). No MATCHED or MISMATCH record moved.
Tata: '617063256400', '6206496433 00 00', '6204802313 01 00',
'0239792220-02' all meet their 10-digit core; a 1- or 3-digit tail fits
no declared suffix and keys on its whole form (no match). ICICI:
'4225/1000815738/00/0000' meets '100081573800'; the long motor form meets
itself, and with a stray trailing comma on the book side too. HDFC ERGO:
the space-grouped book spelling meets the 19 digits. The 24 left are
absent from every statement under any spelling (4 are Manipal's 16-31
Jul file, not received). A pattern with no group, two groups, a bad
regex or over 100 characters refuses at the save.

3. THE SAME VALUE ELSEWHERE. The rule is stored on the mapping row (config
data, audited through save_mapping), read by exactly one function
(policy_no_match_rule_of) and applied by exactly one (policy_key_under),
which the staging classifier, the per-record verdict, the run's
ambiguity count, the merged multi-file run and the dry run all call. The
declarations are the single source the apply act and the dry run build
from. The editor API does not write the two fields, so an editor save
keeps them.

4. SURVIVES REGENERATION. Stored on the mapping row; a re-run, a re-upload
or next month's file for the insurer keys the same way. The staged row
keeps the statement's own spelling.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? It holds. Two book records
sharing one core are AMBIGUOUS and both held (tested); two statement rows
for one core with differing amounts are held (9 real Tata motor
policies: Tata posts a weekly commission line and a monthly top-up line
per policy - held for finance, not summed); a premium difference still
holds under the rule; a number that fits no pattern keys on its whole
form and at worst stays NOT_FOUND. A match releases no figure the engine
did not compute - reconciliation never prices.

RED PROOF: reverting recon.py, recon_statement_maps.py, models.py or the
migration alone turns tests_recon_match RED (the rule is gone or the
field is missing); reverting recon_dryrun.py alone turns
test_dry_run_counts_equal_production_under_the_rule RED; reverting
serializers.py alone turns test_the_rule_is_on_the_mapping_read_shape
RED. Verified by scripts/fix_proof.py, 2026-09-15.

## 2026-09-15 (s109 follow-on 12) - RECON-NOSTMT-1 + RECON-VIEW-1: an insurer that sends no statement can be recorded and its records released, and the Reconciliation table shows every record's standing result

FILES: backend/core/recon.py, backend/core/views.py, backend/core/urls.py, backend/core/tests_recon_nostatement.py, frontend/src/screens/reconcile/NoStatementPanel.tsx, frontend/src/screens/reconcile/Reconcile.tsx, frontend/src/screens/reconcile/reconcile.css, frontend/src/api/client.ts, frontend/src/api/types.ts

TOUCHED: recon.py - reconcile_run takes not_found_reason and its audit row carries run.notes; standing_items; uncovered_by_insurer, statement_run_for, record_no_statement; views.py - ReconStandingView, ReconNoStatementView; urls.py - recon/standing/, recon/no-statement/; the screen reads both.

1. THE GENERAL RULE. Every payable record must be released by a person
or checked against the insurer before its partner is paid; a record whose
insurer sent nothing gets a HOLD that says so, which a person releases.
And a screen that summarises a cycle reads every record's latest result,
never whichever run happened to be last.

2. ADJACENT INPUTS. Measured on a sandbox payout rehearsal of the real
July cycle (177 approved, all holds released): 27 partners generated, 5
refused - four because 17 records were never evaluated (Bajaj Allianz 8,
Zuno 5, Universal Sompo 3, Future Generali 1; XLNC's 90 records blocked by
14), one (Purple Finch) because every record is on calc HOLD. Tested: the
waiting insurer is listed and the covered one is not; recording holds
every waiting record with the wording, the note and who; the partner's
generate is refused before, still pays nothing after recording (the
record is held, not payable), and generates with both records after
Finance releases; a blank, whitespace or 301-character note refuses; an
insurer that sent a statement refuses ("re-run instead"); a second
recording refuses (nothing waiting); a VIEWER refuses; a statement
arriving later supersedes the hold with its real verdict. The standing
view: two insurers across three runs, a re-run of the first - each record
once, with its LATEST verdict, counts over them; the newest run alone
carries one of the two. Browser, sandbox copy: the panel lists the four
insurers (17 records), Record and hold stays disabled until a note is
typed, recording Future Generali put its one record in Pending payout
holds with the wording and removed the insurer from the panel; the table
shows 161 records (Matched 67, Mismatch 68, Pending 26) where it showed
Magma's empty run.

3. THE SAME VALUE ELSEWHERE. Coverage is the one existing definition
(invoices.reconciliation_coverage - any item for the cycle); the new run
produces items through reconcile_run, the single point every run passes,
so its audit row, notifications, hold lifecycle and supersession are the
production ones. Release is the existing recon.release_hold, Finance /
Admin. The gate to record is recon.can_upload_mis, the import panel's own.

4. SURVIVES REGENERATION. The run and its held items are stored like any
run; a calc re-run marks them stale like any verdict and a reconciliation
re-run supersedes them; a statement that arrives later supersedes the
hold with a real verdict (tested). Next cycle, an unreleased hold carries
like any OPEN hold.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? It holds. Recording
creates HOLDs; nothing becomes payable until a Finance person releases a
record, and that release is the same audited act it was before. The
refusals stop recording over a statement that did arrive. The standing
view changes what the table shows, not any verdict or figure.

RED PROOF: reverting backend/core/recon.py alone turns the
RecordNoStatementTests and StandingVerdictTests RED; reverting urls.py
alone turns the API tests RED; reverting views.py alone stops the suite
loading. Verified by scripts/fix_proof.py, 2026-09-15.

## 2026-09-16 (s109 follow-on 14) - DUPCOL-1 + RECON-MULTI-1: the client's July book loads as she sent it, and an insurer's several statement files reconcile as one run from the screen

FILES: backend/core/ingestion.py, backend/core/views.py, backend/core/tests_ingestion.py, backend/core/tests_recon_multifile.py, frontend/src/screens/reconcile/ImportPanel.tsx, frontend/src/api/client.ts

TOUCHED: ingestion.py - parse_workbook ignores a duplicate of a mapped header that is blank on every data row (the filled copy is read; the ignored column is named on the staged batch's notes), and still refuses when two copies carry values; views.py - ReconciliationUploadView takes several `file` parts and reconciles them through recon.reconcile_statement_sources as ONE run (needs a pinned insurer layout; a per-file sheet/header override is refused); the import panel selects several files and accepts HDFC's .zip.

1. THE GENERAL RULE. What a file says is read once, from the column that
says it: a repeated header is ambiguous only when two of its columns carry
values. And one insurer's statement for a month is ALL the files it sent
- they are reconciled together, never one after another.

2. ADJACENT INPUTS. Measured by pushing every file the client sent through
the real upload API on a copy of hosted. Closure: her July book as sent
refused on every template ("Duplicate source header(s) ... GST") - the
second GST column is blank on all 280 rows; now it stages (280 rows, the
note "Ignored an empty duplicate 'GST' column (column 35); read column
24"). Both columns filled -> still refused (the existing test). The filled
copy on either side is read (tested). Reconciliation, one file per upload
as the screen allowed: ICICI's two files 12 matched -> 1 (24 NOT_FOUND),
Royal Sundaram's week 2 alone 5 -> 0, HDFC file by file lost its mismatch;
all files together through the new path: ICICI 12 / 14 / 3, Royal Sundaram
5 / 0 / 0, HDFC 5 / 1 / 2 - equal to the cycle-run act, record for record.
The nine single-file insurers upload exactly as before. HDFC's two
statements are gzip named .zip: the server always read them; the screen
refused the extension - now accepted. Browser, sandbox copy: two files
chosen -> "2 files, one run: ..."; Reconcile disabled until a layout is
picked, with the reason on the button; one POST, 201, flash names both.

3. THE SAME VALUE ELSEWHERE. The merged run is the one service the cycle
act already used (reconcile_statement_sources), so staging, the
per-insurer scope, supersession and the audit row are unchanged. The
duplicate-column rule lives in parse_workbook, the one reader every
closure upload and act passes through.

4. SURVIVES REGENERATION. A re-upload of the same set supersedes the prior
run's verdicts with identical ones (measured). The batch note is stored.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? It holds. An ignored column
is blank - it carries no value that could be read wrongly; two filled
copies still refuse. A merged run can only find MORE of an insurer's rows
than a single file; a record in none of the files is NOT_FOUND and held,
exactly as before. The client's original July book re-uploaded over the
already-loaded July holds 33 rows as "same policy, other columns differ"
(the cycle was loaded from a corrected copy) - held, never loaded twice.

RED PROOF: reverting backend/core/ingestion.py alone turns the three new
ParseTests RED; reverting backend/core/views.py alone turns
MultiFileUploadTests RED (the control test stays green by design - it
pins the old one-file-at-a-time failure). Verified by scripts/fix_proof.py,
2026-09-16.

## 2026-09-21 (s109 follow-on 15) - GRIDSHAPE-1: a grid book staged under the wrong slab's shape is REFUSED by its own arithmetic, not caught by an eye

FILES: backend/core/grid_loader.py, backend/core/grid_month_load.py, backend/core/tests_grid_month_load.py

TOUCHED: grid_loader.py - SLAB_RATE_SIGNATURES ({'TYPE_1': (1,1), 'TYPE_2': (17,14)}) and lint_slab_signature (pure, DB-free, appends a BOOK-level finding); grid_month_load.py - _parse_and_lint runs it, so a mismatch is a BLOCKING finding and stage() REFUSES the batch before any draft exists.

1. THE GENERAL RULE. A book is loaded onto the slab its RATES sign, never
the slab its filename claims: the 70% (TYPE_1) base book prints clean
two-decimal percents on every cell, every other slab's book prints the
base rate grossed by its own declared fraction (TYPE_2: x 17/14), and a
book staged under a shape whose slab its rates contradict is refused. A
slab with no declared signature says so (INFO) and blocks nothing.

2. ADJACENT INPUTS. Measured first, on every real book through the
loader's own parse (2026-09-21): the three 70% books (July, May-June,
April AMJ) - 322 / 294 / 234 nonzero cells, EVERY one clean at 2dp, zero
exceptions; the two 85% books - 93 / 76 cells off the lattice, EVERY one
of them exactly a clean rate x 17/14, zero unclassifiable cells in any
book. Then all ten stage() pairings on a hosted-shaped copy: the five
right pairs LINT exactly as before (no new finding); the five wrong
pairs REFUSE - including the real hazard that opened this item, the 85%
11-Aug re-send under MAYJUN_70, which staged LINTED with 0 blocking
findings on 2026-09-16. Tolerance 1e-6 percent: float-repr noise is
~1e-11, the nearest genuine off-lattice distance is >= 1/1400 - five
orders of margin each side. Cells at 0 and cells clean under both
factors (multiples of 0.17%) count as evidence for neither side.

3. THE SAME VALUE ELSEWHERE. The check reads cell.rate_pct - the same
parsed value the loader stores (displayed_rate quantizes it; the raw
carries the signature) - inside _parse_and_lint, the ONE lint the staged
batch, its report and load_draft's blocking re-check all flow from. The
factor is declared once (SLAB_RATE_SIGNATURES), and slab_pct on
PartnerSlab stays what its help text says - informational, never read
here or anywhere as a multiplier.

4. SURVIVES REGENERATION. Next month's books arrive as new files: the
signature is arithmetic over whatever rates they carry, not a pin to
July's values. If finance ever re-issues an 85% book with clean rates,
the stage refuses LOUDLY and the way forward is a deliberate change to
the declared signature with sign-off - never a silent pass.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? It holds. Both mismatch
directions REFUSE the batch (bytes dropped, no draft, no version); a
false refusal blocks a legitimate load loudly with the offending cells
named, which is the HOLD failure, not the paying one. The old behaviour
was the one that could pay: an 85% book activated as TYPE_1 would gross
every Type-1 partner's rate by 17/14 across a whole month.

RED PROOF: reverting backend/core/grid_loader.py alone turns
SlabSignatureTests RED (no lint_slab_signature - the wrong pairs stage
LINTED); reverting backend/core/grid_month_load.py alone turns the two
refusal tests and the undeclared-slab test RED (the check is never
called). Verified by scripts/fix_proof.py, 2026-09-21.

## 2026-09-21 (s110) - INVOICE-DATE-1: the payout advice states WHEN it was made, and the date can never disagree between the screen and the frozen file

FILES: backend/core/invoices.py, backend/core/invoices_export.py, frontend/src/api/types.ts, frontend/src/screens/invoices/DocumentModal.tsx

TOUCHED: invoices.py - _advice_date + the advice_date/advice_date_label
payload keys (partner_payout_advice grows a freshly_generated flag that
generate-time rendering passes); invoices_export.py - the 'Advice date'
row under 'Advice no.'; the modal and the type mirror the payload.

1. THE GENERAL RULE. An outbound instrument states when it was MADE, not
only the cycle it settles (Tanish 2026-09-21). And a date on a frozen
document is the FROZEN COPY's own store moment - the JSON preview of a
generated batch reads the stored Document's created_at, so the screen
and the .xlsx a partner opens can never disagree about it.

2. ADJACENT INPUTS. Three states measured: ungenerated preview (no
frozen copy - today is the truthful date, the render is happening now);
generated batch (payload reads the frozen copy's moment - proven by
backdating the Document row and reading the payload); RE-generate (the
new bytes carry the re-generate day, never the superseded copy's date -
the freshly_generated flag exists exactly because the old frozen copy is
still present while the new payload renders).

3. THE SAME VALUE ELSEWHERE. One derivation (_advice_date) feeds the
payload; the xlsx builder and the modal print payload keys, never
re-derive. The MIS document is untouched (the ask was the instrument).

4. SURVIVES REGENERATION. A re-generate supersedes the document and the
date moves with the new render moment; a re-download of frozen bytes
serves the stored date unchanged.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? Neither figure moves - a
date is not money and feeds no total. The failure mode is a wrong DATE
on a document, and the frozen-copy sourcing makes the worst version of
that (screen and file disagreeing) structurally impossible.

RED PROOF: reverting backend/core/invoices.py alone turns all four
AdviceDateTests RED (no advice_date in the payload); reverting
backend/core/invoices_export.py alone turns the two xlsx-row tests RED
(no 'Advice date' row). Verified by scripts/fix_proof.py, 2026-09-21.

## 2026-09-21 (s110 item 2) - MIS-FORMAT-1: the Partner MIS is the client's own format, column for column

FILES: backend/core/invoices.py, backend/core/invoices_export.py, backend/core/tests_invoices.py, frontend/src/api/types.ts, frontend/src/screens/invoices/documentLogic.ts

TOUCHED: partner_mis_document - the 24-column client spec (labels verbatim
from her Abchlor book, her spellings included), the new fact cells, the
totals; _adjustment_mis_row keys; the footnote; the dead base helpers
excised. The xlsx builder and the modal render generically from the
column spec; the one behavioural change each carries is the policy_fact
flag (a FACT prints on held rows; computed money keeps the HOLD rule).

1. THE GENERAL RULE. The partner-facing MIS prints the CLIENT'S OWN
format (Pooja's 2026-09-16 'Partner MIS format' mail, Tanish's demo-
feedback instruction: "directly match all the columns ... and the whole
format"). A policy FACT (premiums, OD/TP, sum assured, plan, dates)
prints on every row including held ones - the fact exists either way;
a COMPUTED referral figure prints only on payable rows, em-dash/HOLD on
held - NO SILENT WRONG PAYOUT unchanged. An uncaptured fact prints
blank, never invented.

2. ADJACENT INPUTS. Measured on the REAL July book, partner = Abchlor
(the very partner of her template): all five policies row for row -
OD 292/3484/765/513, TP 4141/8322/8747/2654, premiums, GST, issue
dates, 'Comprehensive'/'Family', 'PVT - 4W' all IDENTICAL to her file;
premium-fact totals 5054 / 23864 / 63407 / 5205 EQUAL her book's own
totals row; referral totals 480.00 / 86.40 / 566.40 / 9.60 / 556.80 are
her sheet's 480 / 87 / 567 / 10 / 557 whole-rupee-rounded - and her
UNRATED rows are exactly Concord's HELD rows. Where her book prints a
value we do not capture (GST/Non-GST status on premium-GST-less health
rows) ours prints blank rather than a guess. Browser pass on the
sandbox copy: 24 headers verbatim, horizontal scroll, held rows print
facts + dashes, totals row correct.

3. THE SAME VALUE ELSEWHERE. The cells read the SAME stored figures
every other surface reads (policy fields; payout_holds.contribution for
money) - nothing recomputed. Referral fee Payable = gross + GST, the
identity the totals row keeps (fee_payable = t.gross + t.gst; net =
gross + GST - TDS asserted). The advice still reconciles to the MIS net
untouched. MOTOR-MIS-1's Calc base/Base pair is superseded ON THIS
DOCUMENT by the client's own OD/TP columns (recorded; the approvals
drawer keeps the full provenance chain - serializers.get_calc_base).

4. SURVIVES REGENERATION. The columns are code, the cells are per-row
reads - next cycle's book renders the same shape. Generate-time frozen
copies carry the new layout from the next generate; existing frozen
documents are untouched (E2).

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? It holds. No stored
figure moves - presentation only; the four batch totals, the advice and
the ledger are untouched (181-test invoices suite green, totals
identities asserted). A wrong FACT cell mis-describes a policy but pays
nothing; a held row still cannot show referral money (policy_fact is
never set on a computed column - pinned by test).

RED PROOF: reverting backend/core/invoices.py alone turns
MisClientFormatTests RED (old columns); reverting
backend/core/invoices_export.py alone turns the export tests RED (held
facts HOLD-marked, headers unchanged). Verified by scripts/fix_proof.py,
2026-09-21.

## 2026-09-21 (s110 item 4) - SIGNED-INVOICE-1: the partner-signed invoice comes back into the platform

FILES: backend/core/models.py (+ migration 0047), backend/core/invoices.py, backend/core/views.py, backend/core/urls.py, backend/core/tests_invoices.py, frontend (drawer + client + types)

TOUCHED: DocumentKind.PARTNER_INVOICE (the member PROPAGATION_MAP reserved
for exactly this E3 enforcement point); invoices.store_signed_invoice /
signed_invoice_document / signed_invoice_info + the drawer payload keys;
SignedInvoiceView (POST upload, GET download) on its own route above the
<slug:doc> catch-all; the drawer's SIGNED INVOICE section.

1. THE GENERAL RULE. The loop closes INSIDE the platform: the partner
signs the payout advice they were sent, and the signed PDF is stored
against the batch it signs - through the same audited, write-once
document store as the outbound artifacts (E2). Upload is Operations /
Finance / Admin; a re-upload supersedes; the platform still dispatches
nothing (an INBOUND record - seam (b) untouched).

2. ADJACENT INPUTS. Refused LOUDLY: no generated batch (nothing to sign
yet - and the drawer offers no upload), bytes that do not start %PDF-
(an xlsx-shaped file named .pdf included), a file over 10 MB, an
unknown partner, a viewer role (403 at the view). The API tests push a
real multipart through the view; 404 until a copy exists, then the
exact bytes serve back with the PDF content type and the original
filename.

3. THE SAME VALUE ELSEWHERE. One store (documents.store - the same
audit action, hash, and write-once freeze the frozen advice/MIS use),
one descriptor (signed_invoice_info) read by the upload response and
the drawer payload. The OUTBOUND frozen documents are untouched by an
intake (tested), and the batch's money fields are never read or
written here.

4. SURVIVES REGENERATION. A re-generate supersedes the advice/MIS but
NOT the signed copy (different kind; supersede is per-kind) - the
partner's signature is not destroyed by re-rendering our own artifacts.
A re-upload of a corrected signed copy supersedes cleanly, both stores
audited.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? Neither: no money moves
- the intake stores bytes and reads none of the totals. The failure
mode is a wrongly-refused or wrongly-typed attachment, and every
refusal is LOUD with the reason.

RED PROOF: reverting backend/core/invoices.py alone turns
SignedInvoiceTests RED (no service); reverting backend/core/views.py
alone turns SignedInvoiceApiTests RED (no view); reverting
backend/core/models.py alone turns the store tests RED (unknown kind).
Verified by scripts/fix_proof.py, 2026-09-21.

## 2026-09-21 (s110 item 5) - LEDGER-UX-2: five of the six deferred ledger/invoice polish items, each a refusal or a fact made honest

FILES: backend/core/ledger.py, backend/core/invoices.py, backend/core/tests_ledger.py, backend/core/tests_invoices.py, frontend/src/screens/ledger/RecordModals.tsx

TOUCHED: (1) invoices.generate_drift_block - ONE derivation of the three
generate-time drift refusals (TDS basis / adjustment GST snapshot /
member GST vs master), raised by generate_batch and CONSULTED by
build_detail, so the drawer withholds Generate with the refusal's own
sentence; (2) frozen_copy_missing_reason asks the generate gates before
advising a re-generate; (3) ledger._fmt_amount/_fmt_date - the trail's
evidence lines print money and dates the way the drawer does; (4) notes
APPEND on a later recording (cap refused LOUDLY at 500) and join the
audit snapshot; (6) a batch recovered in full settles at 0.00 with no
invented UTR/date - the record reads 'NIL - nothing transferred
(settled by recovery)' and the recording day. Item (5), correcting a
recorded payment in-app, stays the recorded FUTURE note.

1. THE GENERAL RULE. An affordance is offered only when its press would
succeed, and a refusal's sentence is shown BEFORE the press (items 1-2).
A fact reads one way on one screen (3), history is append-only in the
words too (4), and a record never demands evidence that cannot exist (6).

2. ADJACENT INPUTS. Item 1 measured both ways: gates clear -> Generate
offered; a TDS-basis flip -> can_generate false and
generate_blocked_reason EQUAL to str(generate_batch's raise), word for
word (asserted). Item 2 both ways: clear -> the re-generate advice with
no note; drifted -> 'a re-generate is currently REFUSED ... Resolve
that first.' Item 6 both ways: payable 0.00 -> records with NIL + today;
payable > 0 -> blank reference and missing date still refuse with the
same sentences as before. Item 4: append proven across a PARTIAL then
PAID recording; a 500-char overflow refuses and the stored note is
untouched.

3. THE SAME VALUE ELSEWHERE. generate_drift_block IS the generate-time
check (generate_batch raises what it returns - one text, two sites,
zero copies). The trail formatters mirror the drawer's formatMoney /
dateLabel shapes. The zero-settlement NIL reference flows through the
same snapshot, audit row and trail as a real UTR.

4. SURVIVES REGENERATION. Nothing here stores new derived state: the
drift block re-derives per request; the trail formats per read from the
frozen audit snapshots (old rows format identically - the data was
always exact decimals + ISO dates).

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? It holds. Items 1-2 only
WITHHOLD an action or amend advice text - the server-side refusals they
mirror are untouched and still refuse. Item 6 relaxes evidence only
when the amount payable is exactly 0.00 - a path where no money can
move; a real payment's requirements are unchanged (tested). Items 3-4
touch presentation and notes, never a figure.

RED PROOF: reverting backend/core/invoices.py alone turns
GenerateDriftMirrorTests RED (no generate_drift_block); reverting
backend/core/ledger.py alone turns LedgerUx2Tests and the four updated
PartPaymentTopUpTests evidence assertions RED. Verified by
scripts/fix_proof.py, 2026-09-21.

## 2026-09-22 (s110 item 7) - PARTNER-PORTAL-1: a partner login that can see its own data and nothing else

FILES: backend/core/models.py (+ migration 0048), backend/core/permissions.py (NEW), backend/concord/settings.py, backend/core/portal.py (NEW), backend/core/views.py, backend/core/urls.py, backend/core/users.py, backend/core/tests_portal.py (NEW), frontend (portal screens + App routing + Adjustments queue + Users link)

TOUCHED: Role.PARTNER + User.partner + AdjustmentTicket (+TicketStatus);
the DRF project default flips to core.permissions.InternalSurface with
PortalSurface per portal view; core.portal (summary / frozen-document
serve / released adjustments / tickets both sides); the users-service
link write + role guards + the matrix rows.

1. THE GENERAL RULE. Every endpoint is INTERNAL unless it explicitly
declares itself a portal surface - the fence is the PROJECT DEFAULT, not
a per-view habit, so tomorrow's view is inside it by construction. A
partner sees only its own book facts, PERSISTED batch figures and FROZEN
documents; its one write asks in words and moves no money.

2. ADJACENT INPUTS. The route sweep walks EVERY registered API route as
(a) a partner login and (b) a partner-LINKED staff login (the belt): 40+
routes, zero leaks, only portal//auth//health/ answer. Staff on the
portal: 403. An unlinked partner login: 403. Cross-partner reach: the
lookups are keyed on the LOGIN's linked partner - there is no partner-id
parameter to tamper with; the only-B-has-a-batch case reads 404 for A
(tested). A cycle with no built batch shows NO statement block (never a
zero). Ticket validation, the mandatory answer, the already-answered
refusal, the viewer-cannot-answer 403 - all tested; browser pass on the
sandbox copy ran the whole loop live (fence 403s included).

3. THE SAME VALUE ELSEWHERE. The portal serves the SAME frozen bytes the
internal export serves (documents.latest_for_batch), the SAME persisted
batch totals the ledger settles, and the SAME released adjustment rows
the advice prints - nothing re-derived. TICKET_RESOLVE_ROLES IS
adjustments.ADJUSTMENT_RAISE_ROLES (one source). The permission matrix
derives the portal rows from the imported gates like every other row.

4. SURVIVES REGENERATION. A re-generate supersedes the frozen documents
and the portal serves the new bytes by the same lookup; the sweep covers
routes added later because the DEFAULT is the fence.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? It holds. The portal
writes nothing but a worded ticket; every money surface it reads is
persisted or frozen upstream, behind its own gates. A fence bug REFUSES
(a partner seeing a 403 too many) rather than leaks - the leak direction
is exactly what the sweep pins, both ways, on every route.

RED PROOF: reverting backend/concord/settings.py alone turns the route
sweep RED (the default falls back to IsAuthenticated and internal routes
answer a partner login); reverting core/permissions.py, core/portal.py,
core/models.py, core/views.py, core/urls.py or core/users.py each turns
its own tests_portal class RED. Verified by scripts/fix_proof.py,
2026-09-22.

## 2026-10-05 (s112 follow-on 1) - RECON-POSTINGS-1 + the two SME lines: Pooja's 5-Oct answers applied as declared data

FILES: backend/core/recon.py, backend/core/models.py, backend/core/migrations/0049_miscolumnmapping_posting_ref_column.py, backend/core/recon_statement_maps.py, backend/core/serializers.py, backend/core/grid_name_maps.py, backend/core/tests_recon_postings.py, backend/core/tests_alias_declare.py

TOUCHED: recon.py - parse_mis_workbook reads a layout's DECLARED posting
column into the staged row; _summed_postings + _reconcile_one sum a
policy's rows when they are separate postings; reconcile_run marks every
summed row MATCHED and names the sums on the run's audit row; save_mapping
validates and audits the new field. models.py - MisColumnMapping
.posting_ref_column (migration 0049). recon_statement_maps.py - Tata AIG
declares `sap_doc_posting_no`. grid_name_maps.py - the two D-73 pairs
(Tata AIG Workman -> LIABILITY_ALL; ICICI Group Mediclaim -> GMC_GPA_GTLI).

1. THE GENERAL RULE. (a) One receivable paid in several postings is one
receivable: statement rows a layout DECLARES as separate postings - the
same premium, DISTINCT values in the declared posting column - are
summed. Every other shape of "more than one row" keeps the ambiguous
HOLD. (b) An SME policy takes the grid line finance names for its
(insurer, type of policy), declared once and applied to every month's
table.

2. ADJACENT INPUTS. Postings, measured on Tata's real July file: 16
policy numbers carry more than one row; 12 differ in sap_doc_posting_no;
the nine July records that held as ambiguous are all summed (2 rows
each) - 3 now MATCH, 6 stay MISMATCH on a premium difference of Rs 116 to
348, exactly the split predicted on 2026-09-15. Tested each way out of
the rule: no declared column (holds as before - the control), a
repeated posting value (a duplicate row, holds), a blank value (holds),
differing premiums (holds), a declared column the file does not carry
(holds). Identical-amount rows never reach the rule (the staging
duplicate guard takes the second) - they understate, which holds. SME:
the dry run showed 6 entries (2 pairs x April, May-June, July tables),
the re-price moved exactly two records HOLD -> CALCULATED and
scripts/reprice_against_sheet.py judged both MATCH against finance's own
sheet (4016/x/100076671600 at 4.0000 = 11,130.67; 5190094589 at 12.0000
= 699.40); nothing priced changed.

3. THE SAME VALUE ELSEWHERE. The summed figure is the item's
incoming_commission, the record's mirrored incoming_commission, the
margin the out >= in check compares, and Reports -> Insurer's
"Commission in" - one value, all read from the item. The premium
tolerance (D-72) is the existing ReconConfig key the same check already
read; no code changed for it. The pairs are declared in
grid_name_maps.PAIRS, so check_alias_declarations and a future book
re-load both see them.

4. SURVIVES REGENERATION. A re-run re-stages and re-sums from the file;
the declaration lives on the mapping row (audited) and in
recon_statement_maps (so recon_apply_mappings re-creates it). The SME
pairs survive a book load through map_grid_names.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? Postings: summing RAISES
incoming, which can turn an out >= in hold into a match - the paying
direction - so the rule is narrow on purpose (declared column, distinct
non-blank references, one premium) and rests on the client's own words
("Consider it received."); every doubt falls back to the hold. The
premium check is untouched by it (6 of the 9 still hold). SME pairs: a
wrong pair prices a policy at the wrong line - which is why both were
put to her as a rate with the policy number and she confirmed each, and
why the re-price is belted by her own sheet.

RED PROOF: reverting backend/core/recon.py alone turns PostingSumTests
RED (the sum never happens; the audit key is absent); models.py or
migration 0049 alone - the field is gone (every posting test errors; the
migration-drift test fails); recon_statement_maps.py alone -
DeclarationTests RED; serializers.py alone - MappingApiTests RED;
grid_name_maps.py alone - DeclaredS112PairsTests RED. Verified by
scripts/fix_proof.py, 2026-10-05.

## 2026-10-05 (s112 follow-on 6) - TOPUP-APPLY-1 + ZERO-DISPOSE-1: a pinned plan type prices, a recorded confirmation reaches the run

FILES: backend/core/normalize.py, backend/core/payout_holds.py, backend/core/partner_period.py, backend/core/calc_runs.py, backend/core/tests_normalize.py, backend/core/tests_engine.py, backend/core/tests_payout_holds.py, backend/core/tests_partner_period.py, backend/core/tests_zero_sweep.py

TOUCHED: normalize.py - the bare top-up token ('top up' / 'top-up' /
'topup') maps to FRESH; is_top_up() is the one predicate for it.
payout_holds.py - a top-up does not defeat the renewal-only hold.
partner_period.py - a top-up is not counted as fresh business in the
release measure. calc_runs.py - _hold_unexplained_zero leaves a zero
alone when finance's confirmation is recorded on the policy.

1. THE GENERAL RULE. (a) A plan type the client has pinned in writing to
a transaction category prices under that category; one it has not pinned
holds. (b) What PRICES as Fresh is not thereby fresh BUSINESS for the
renewal-only 50% rule - only what the client has named counts there.
(c) A hold whose stated way out is a recorded confirmation is lifted by
that confirmation at every layer that reads the hold, not at some.

2. ADJACENT INPUTS, measured. Vocabulary: 'Top Up', 'top up', ' TOP  UP ',
'Top-up', 'TOP-UP', 'TOPUP', 'Topup' -> FRESH; 'Super Top Up' and 'Top Up
Renewal' -> unrecognised, HOLD (her next answer sends a Super Top-up to
Renewal rates, so a longer cell is not decided here). The real book's
plan types: Fresh 136, Portability 7, Renewal 22, RENEWAL 23, Fresh
Multi-Year 1, Top Up 1 - one policy moves. `26-26-0002561-00` priced in
memory both ways before the change: as Fresh 10.0000 -> net 227.77; as
Renewal 6.0000 -> net 136.66. Finance's July sheet, line 272: 10.0000,
227.77. Hold composition: a PRICED top-up beside two renewals - the
renewals stay halved and the top-up pays in full; a calc-held 'Top Up' or
'Super Top Up' row - no change. Zero: a confirmed zero is not held; the
same zero on an unconfirmed policy holds (control); an engine-explained
nil is untouched. `7700057776` and `NA` carry no confirmation and hold
before any rate is read (slab date; vehicle row) - unchanged, and still
pay zero on her sheet. Whole-cycle dry run: 0 priced records moved, 3
HOLD -> priced, each agreeing with the sheet; net +227.77.

3. THE SAME VALUE ELSEWHERE. plan_type is read through ONE function
(normalize.normalize_transaction_type) by the engine gate and
is_renewal, the resolver's business_type token, payout_holds and
partner_period; is_top_up is the one predicate the two "fresh business"
readers share. The zero confirmation (policy_facts.zero_confirmed) was
read by the zero-premium guard and the stage gate and NOT by the run -
the defect. The sweep's own verdict is deliberately unchanged: the row
still reads as a zero no rule explains and the approval belt still asks
for its token (tested).

4. SURVIVES REGENERATION. The vocabulary is code. The confirmation lives
on Policy.product_attributes under the `concord:` prefix, which the
content signature excludes, so a re-upload neither drops it nor turns it
into a conflict; a recompute re-reads it - which is the fix. It is PER
INSTANCE data: hosted has to be given the same two confirmations by the
same audited act.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? Top-up as Fresh PAYS the
Fresh rate where Renewal's might be owed (10 against 6 here, Rs 91.11) -
which is why only the bare token maps, on her written rule, belted by her
own sheet to the paisa, and anything longer holds. The two "fresh
business" exclusions fail towards holding. A wrong zero confirmation
pays NOTHING where something was owed - not silent: the row keeps its
zero flag, the approval demands the token, and `confirm_policy_fact.py
--clear` undoes it.

RED PROOF: reverting normalize.py alone turns test_bare_top_up_is_fresh,
test_is_top_up_is_only_the_bare_token, test_bare_top_up_prices_exactly_
as_fresh and test_a_TOP_UP_is_business_but_is_not_counted_as_fresh RED;
payout_holds.py alone - test_a_priced_top_up_does_not_defeat_and_is_not_
held and test_blank_and_unrecognised_do_not_defeat; partner_period.py
alone - test_a_TOP_UP_is_business_but_is_not_counted_as_fresh;
calc_runs.py alone - test_a_zero_finance_confirmed_on_the_policy_is_not_
re_held. Verified by scripts/fix_proof.py, 2026-10-05.

## 2026-10-05 (s113) - LATE-RELEASE-1: a policy released after its payout closed is paid with the partner's next payout, once

FILES: backend/core/payout_carry.py, backend/core/invoices.py,
backend/core/ledger.py (and, off the money path: policy_facts.py,
invoices_export.py, reports.py, dashboard.py)

WHAT WAS WRONG. Every payout step read the record's own cycle only. A
policy whose hold was released after its partner's batch was staged could
not be paid: its own batch refused a re-generate, the next cycle's scope
did not contain it, no screen showed it waiting, and the staged batch read
STALE for a policy it could never take (July rehearsal, 2026-10-05).

1. THE GENERAL RULE. A payable record is paid by exactly one payout batch.
While its own cycle's payout can still be re-footed it belongs there; once
that payout is closed (the existing definition, invoices.batch_acted_on) a
payable record in no batch is paid by the next payout generated for its
partner in a later cycle that has business of its own. A member of one
batch is never counted on another's sheet. A carried record is judged by
its own cycle - the 50% rule's composition and percentage, and its
reconciliation - never the paying cycle's. A carried record whose policy
number a later sheet lists again is held back until finance records that
they are two policies.

2. ADJACENT INPUTS, measured (tests_payout_carry, synthetic, chain-exact).
- Own payout STAGED, hold released: off July's sheet, July not stale;
  August pays it - net 8,120.00 = 2,320.00 own + 5,800.00 carried.
- Own payout withdrawn BEFORE any carry: it is July's again; August does
  not offer it; July re-generates to 17,400.00.
- Own payout withdrawn and re-generated AFTER August carried it: it stays
  August's; July re-foots on 11,600.00; neither batch drifts.
- Two later months loaded: offered on both, the first generated takes it,
  the other stops offering it.
- A later month with no policies loaded: takes nothing, generate refused.
- An earlier month: never.
- A partner with nothing new in August: a row, and a payout of the carried
  policy alone (1,160.00).
- Hold never released; calc-held: not carried.
- Carried FRESH into a renewal-only August: August's renewals stay halved
  (gross 9,500.00 = 5,000 + 2,500 + 2,000); the carried one pays in full.
- Carried RENEWAL from a renewal-only July into an August with a Fresh:
  the carried one is halved (3,000.00 held, hold row on the August batch);
  August's own renewal pays in full.
- A late-released Fresh leaves closed July's sheet: July's renewal still
  reads paid in full, no drift (it stays in July's composition).
- Reconcile gate ON: carried policy with only a July item - covered;
  August's own policy with no August run - refused; a carried policy
  priced late and never reconciled - refused, named; a payout of carried
  policies alone with no August run - generates.
- The August sheet lists the number again (other casing and spacing,
  customer respelt, other date): held back, the later row pays; under
  another partner: held back; a REJECTED re-list: carries; another number:
  carries; a same-month twin (D-27): both carry; carry_distinct recorded:
  carries; cleared: held back again; the re-list arriving AFTER the carry:
  the batch reads stale, staging is refused, a re-generate drops it.
- A sheet handed a record another batch already holds: the generate
  refuses and writes nothing.

3. THE SAME VALUE ELSEWHERE. "Which payout pays this record" is read
through payout_carry.sheets by the payout index, the drawer, both
documents, generate, stage and the ledger's drift map - one derivation.
invoices._split classifies with payout_carry.is_payable. "Closed" is
invoices.batch_acted_on, the same clause regenerate_block, the approvals
batch lock and unlink read. Deliberately NOT moved: the cycle-of-business
readers (dashboard figures, the reports, partner_period, the zero sweep,
the Master Payout list, reconciliation) still read the record's own cycle -
a carried policy stays in its own month's business and is not counted in
the paying month's. Recoveries and the paid-half restatement read
record.payout_batch, so they follow the link wherever it points.

4. SURVIVES REGENERATION. The link is the stored foreign key. A
re-generate of the paying batch re-selects its linked members and whatever
is waiting. A calculation re-run skips a linked record (SKIP_BATCHED) and
treats a waiting one like any unbatched record. Loading the next month's
file is what makes the carry available, and is also what can trip the
re-list belt. The carry_distinct fact sits on the policy under the
`concord:` prefix (outside the content signature, so a re-upload neither
drops it nor conflicts) and is per instance - hosted needs its own act.
The hold percentage resolves at the record's own cycle, so a later change
to the percentage does not reach back.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? A wrong selection cannot
put a record in two batches: the link is conditional (no batch, or this
one) and a short count rolls the generate back. The 50% rule fails towards
the record's own month, never towards the paying month's hold being
defeated. An unreconciled carried record is refused. A re-listed number is
held back, with a recorded way out. A month with no business takes
nothing. WHAT STILL PAYS, and is NOT closed here: a policy already PAID in
any batch and listed again later under a different de-duplication key is
paid again as the later month's own record. That exposure is older than
the carry (ingestion's key includes the customer spelling and the date)
and belongs at the front door - backlog RELIST-PAID-1.

RED PROOF: reverting invoices.py alone turns
test_a_carried_FRESH_policy_does_not_defeat_the_paying_months_hold,
test_a_carried_RENEWAL_is_halved_by_its_own_months_rule,
test_a_carried_policy_nothing_ever_reconciled_is_refused and
test_a_held_or_unpriced_policy_is_never_carried RED (first four named);
ledger.py alone - test_the_ledger_reads_neither_batch_as_stale,
test_a_late_released_FRESH_policy_still_counts_on_its_own_sheet,
test_index_builds_every_trail_in_one_query; invoices_export.py alone -
test_both_documents_carry_the_row_and_say_so; reports.py alone -
test_the_pending_payout_report_lists_it_with_what_it_waits_for;
dashboard.py alone - test_the_dashboard_counts_it_and_puts_it_first;
policy_facts.py alone - the carry tests; scripts/fix_proof.py alone -
test_whoever_derives_the_renewal_hold_is_on_the_money_path; without
payout_carry.py the suite does not load. Verified by scripts/fix_proof.py,
2026-10-05.

## 2026-10-06 (s112 follow-on 10) - CARRY-VERDICT-1: a later month's run does not rewrite what an earlier month's statement showed

FILES: backend/core/recon.py, backend/core/tests_recon_carried.py

TOUCHED: recon.py - reconcile_run restates a carried hold's verdict when
the run has no row for the policy (_is_carried_hold, _restated_verdict,
RESTATED_FIELDS); record_no_statement and uncovered_by_insurer cover the
month's OWN records only (belongs_to_cycle); default_scope_for_cycle loads
the ingestion batch it is now asked about.

1. THE GENERAL RULE. A reconciliation run changes the verdict on a record
carried in from an earlier cycle only when it has new evidence about that
policy - a row of its own statement. A run with nothing about it restates
the earlier verdict; only the cycle and the carry count move. A "no
statement received" record speaks for its own month's policies.

2. ADJACENT INPUTS, measured. On a copy of the real book with the August
testing file loaded and "no statement" recorded for 17 insurers through
the screen: all 77 July holds were re-evaluated and every one read "No
statement received ... for August 2026" - 29 that were "not in the
statement", 19 "out >= in", 17 July no-statement, 11 "premium differs", 1
both; the insurer's incoming figure was gone from the standing verdict.
After the fix, on a fresh copy with nothing loaded for August: 77 holds in
August's scope, the August "not checked" list is EMPTY, the act REFUSES
for Tata AIG, all 77 still carry their July verdict. Tests: a later
statement WITHOUT the policy restates (result, figures, reason, margin);
one WITH it replaces (new evidence wins - matched, hold cleared); a
restated verdict is restated again the month after; a July no-statement
hold keeps "July" in its words; a SAME-month re-run without the row still
reads NOT_FOUND (a correction of that month, not a carry).

3. THE SAME VALUE ELSEWHERE. The standing verdict is the record's latest
ReconciliationItem, read by the hold queue, Pending Payout, the error
report, hold aging and the payout gates. The restated item carries the
same fields those read, and the lifecycle is unchanged: one OPEN item per
record, first_held_cycle and the SLA anchor preserved, cycles_carried + 1.

4. SURVIVES REGENERATION. A re-run of the later month restates again from
the same prior. A re-run of the hold's OWN month is not a carry and
re-evaluates as before. Each later month restates the last, so the
original evidence travels however many months the hold waits.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? It HOLDS, with the true
reason. The defect was the paying direction: a hold made on the insurer's
own figures relabelled as "no statement received", which finance releases
per partner on trust. If restating is ever wrong (a later run SHOULD have
cleared a hold), the hold stays and a person releases it.

RED PROOF: reverting backend/core/recon.py alone turns six of the nine
tests in tests_recon_carried RED (the two no-statement scope tests, the
uncovered-list test, restate, restate-again, the July no-statement
wording). Verified by scripts/fix_proof.py, 2026-10-06.

## 2026-10-06 (s112 follow-on 11) - RELIST-GUARD-1: a policy listed again is not a new policy

FILES: backend/core/ingestion.py, backend/core/normalize.py, backend/core/tests_ingestion_relist.py

TOUCHED: ingestion.py - _resolve_and_dedup step 3c holds a row whose
insurer + number already belongs to a policy of the same partner unless
the two are provably different (_relisted_policy, _relisted_reason,
RELIST_RENEWAL_GAP_DAYS). normalize.py - policy_number_prefix, the
"which number" part of the identity key.

1. THE GENERAL RULE. A policy number under one partner is ONE policy
until something proves otherwise: two different named customers, issue
dates far enough apart to be a new term, or finance's recorded word. A
blank field proves nothing.

2. ADJACENT INPUTS, measured. The real August testing file, staged on a
copy of the real book, 350 rows. With the customer column MAPPED (July
was loaded without it): before - 190 VALID, 0 duplicates, 40 of them July
policies (8 payable in both months, Rs 29,782.69); after - 150 VALID, all
40 HELD by the guard. With it NOT mapped: 36 exact DUPLICATES as before,
the 2 whose issue date moved now HELD (they loaded as new before), 2
identity conflicts as before. Tests: blank-then-named and named-then-blank
hold; a date a month on holds; 299 days holds and 300 does not; a renewal
a year on, two different named customers, another partner's same number
and a rejected policy's re-list all stay VALID; an exact re-upload is
still a DUPLICATE; a second upload of the SAME month under a layout that
now maps the customer column holds every row instead of doubling the
month (U-08); recording CARRY_DISTINCT and re-checking frees the row; the
longest real shape of the sentence still ends with its instruction inside
500 characters.

3. THE SAME VALUE ELSEWHERE. The number is compared through
normalize.policy_number_prefix, built from the same two normalisers as
policy_dedup_key, so the guard and the identity key cannot disagree about
what "the same number" is. payout_carry's re-list belt (LATE-RELEASE-1
rule 5) compares the same two parts and reads the same fact
(policy_facts.CARRY_DISTINCT): one way out, two readers. revalidate_batch
shares _resolve_and_dedup, so "Re-check batch" applies the guard and its
release identically.

4. SURVIVES REGENERATION. It is evaluated at every staging and every
re-check against the policies that exist then. The release is a fact on
the earlier policy under the `concord:` prefix, which re-uploads do not
disturb.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? It HOLDS a row at
staging - nothing is priced - and one audited act frees it. Known
over-holds, accepted: a genuine second policy on one number inside 300
days, and a monthly-instalment policy listed every month (each needs the
fact recorded once per listing). The thing replaced PAID one policy twice.
NOT covered, by decision: the same number under ANOTHER partner in a
later month - the twin rule (AUD-C3-001) notes it and its premium guard
is same-cycle only; logged as RELIST-GUARD-2.

RED PROOF: reverting backend/core/ingestion.py alone turns the hold
tests, the gap test, the sentence test and the release test RED;
normalize.py alone - every test that stages a re-list errors (the prefix
is gone). Verified by scripts/fix_proof.py, 2026-10-06.

## 2026-10-06 (s112 follow-on 13) - UPLOAD-MONTH-GUARD-1: a policy issued after the month ended is not that month's business

FILES: backend/core/ingestion.py, backend/core/serializers.py, backend/core/views.py, backend/core/tests_ingestion_month.py

TOUCHED: ingestion.py - _resolve_and_dedup step 2b holds a row whose issue
date falls after the last day of the month the upload is for
(issued_after_month, _later_month_reason, _month_of); month_check, the read
projection the screen words. serializers.py - the batch detail carries
month_check. views.py - the upload's own answer carries it, so the first
message on the screen can say it.

1. THE GENERAL RULE. An upload is for one month. A policy issued after
that month ended cannot be its business, whoever uploads it and whatever
else is right about the row. An earlier date is not judged (business is
reported late; a policy listed again is RELIST-GUARD-1's) and a blank date
proves nothing.

2. ADJACENT INPUTS, measured. The real July book: 0 of 598 staged rows are
dated after July (169 policies in the month, 21 earlier) - nothing genuine
is held. The upload that caused this (hosted batch 23, read from a proven
backup): 306 of 350 rows dated later. Drilled with the real August testing
file on a throwaway copy of the real book - under July: 0 VALID, 0
consolidated, policies 190 -> 190 (152 held by this guard - the same 152
that were loaded on hosted - the rest on unknown names, duplicates,
errors); under August: 150 VALID exactly as before the guard. Tests: the
last day of the month loads and the first of the next holds; December to
January; a month given as text (the ingest_workbook command) is read the
same way instead of failing the upload; an unknown partner still says so
and stays in the onboarding rollup, and resolving the name frees the row
only as far as this hold; re-check holds it again; a later-dated copy of a
policy already loaded says wrong month, not duplicate.

3. THE SAME VALUE ELSEWHERE. "After the month" is decided once, in
issued_after_month; the hold, month_check and the screen's banner all read
it - the screen words the server's counts and never reads a date. Every
route that stages a file reaches it: the upload view, the ingest_workbook
command and the act scripts all go through stage_batch, and re-check
through the same _resolve_and_dedup. NOT the same value: an insurer
statement uploaded under the wrong month. That path can only add holds
(nothing matches), so it is not built here.

4. SURVIVES REGENERATION. Evaluated at every staging and every re-check
against the batch's own month; nothing is stored that a re-run could lose.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? It HOLDS a row at staging;
nothing is priced. Known over-hold, accepted: a policy listed in a month's
file with a date in the next month. The real August file carries six - all
in-house, all dated 1 September - and whether finance counts such a policy
in the month it is listed is NOT ASKED. The way out is the month its date
says: it loads with the next month's file, which is where finance lists
pending policies anyway. The thing replaced put a whole month's file into
the wrong month with no warning and no screen route back.

RED PROOF: reverting backend/core/ingestion.py alone turns every hold test
RED and errors the month_check tests; serializers.py alone - the batch
detail test; views.py alone - the upload-response test. Verified by
scripts/fix_proof.py, 2026-10-06.

## 2026-10-06 (s112 follow-on 14) - D-80: the margin check reads the base for Go Digit and Aditya Birla Health

FILES: backend/core/recon_statement_maps.py, backend/core/tests_recon_d80.py, backend/core/tests_recon_dryrun.py

TOUCHED: recon_statement_maps.py - two declared statement layouts read a
different incoming-commission column: GO_DIGIT `IRDA_AMT` (was
`TOTAL_AMT`), ABHI_JULY `Base Commission Amt` (was `Total Comm Amt`).
scripts/s112_d80_base_columns.py writes that one difference onto the two
stored layouts through recon.save_mapping.

1. THE GENERAL RULE. Which statement column counts as "what the insurer
paid" is finance's decision per insurer, declared once per layout. Hers,
2026-10-06 item 9: Go Digit the IRDA amount, Aditya Birla the base; Care,
IFFCO Tokio, Magma and Raheja everything she listed, which is the column
each already reads.

2. ADJACENT INPUTS, measured on the real July statements. Go Digit:
IRDA_AMT 41,270.14 + REWARD_AMT 20,185.78 = TOTAL_AMT 61,455.92. Aditya
Birla: Base 11,752.12 + Incentive 14,179.09 = Total 25,931.20. Local
re-run, before -> after: 105 / 31 / 46 -> 99 / 37 / 46 (matched /
mismatch / not found), 77 -> 83 on hold. Exactly six verdicts moved, all
Go Digit, all XLNC's, all matched -> on hold (payout 11,797.28 against a
base of 6,584.26) - the six the s109 measurement predicted. Aditya Birla:
two received figures moved, no verdict. No hold was removed. All 190
records' rates and rupees are identical before and after.

3. THE SAME VALUE ELSEWHERE. The declaration is the single source; the
stored layout row is written from it and the re-run reads the stored row.
The pinned-column test (tests_recon_dryrun) and the new D-80 tests both
read the declaration. The four layouts that stay on the total are pinned
by name so a later edit to them is noticed.

4. SURVIVES REGENERATION. The column is data on the stored layout; every
later import and re-run reads it. recon_apply_mappings.py compares the row
with the declaration and reports NO-OP once both agree.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? It HOLDS: counting less as
received can only make the "payout is as much as, or more than, the
insurer paid" check fire more often. It moves no payout figure - the
engine prices from the grid, never from a statement. Finance releases a
hold knowingly on the Reconciliation screen.

RED PROOF: reverting backend/core/recon_statement_maps.py alone turns
tests_recon_d80 and the Go Digit pin in tests_recon_dryrun RED. Verified by
scripts/fix_proof.py, 2026-10-06.

## 2026-10-06 (s112 follow-on 15) - D-79: the OD-above-net hold gets its one way out (FROZEN REGION, re-stamped)

FILES: backend/core/engine.py, backend/core/policy_facts.py, backend/core/tests_od_base_confirmed.py

TOUCHED: engine.py, INSIDE the frozen compute region - the hold on an
OD-basis motor policy whose stored OD exceeds its net premium now reads
policy_facts.od_base_confirmed(policy); the hold text names that way out;
a record priced through it carries `od_above_net` in its motor_basis
provenance. policy_facts.py - the fact OD_BASE_CONFIRMED, its reader and
its refusals. scripts/freeze_region.py re-stamped
(63e344dc... -> 3b3cc62e8f85b36048e3ebe5da3bd5c9) with the reason on the
constant. SEAM (a): Tanish's go of 2026-10-06, given after being told
this answer was not yet applied.

1. THE GENERAL RULE. An OD component above the net premium it is part of
is a data defect and HOLDS - unless finance has said, on that policy and
about that figure, that it is the base. The confirmation is a recorded
fact, one audited writer, and it names the figure: the reader compares it
with the stored od_amount every time.

2. ADJACENT INPUTS, measured. PARITY on a throwaway copy of the real
local book, HEAD's engine loaded beside the new one, all 190 policies:
nothing confirmed - money identical on 190 of 190 (hold text differs on
exactly the 3); the three confirmed - money identical on 187, different on
exactly 2302208785952800000 / 2302208792083300000 / D280319913. Tests: an
ordinary OD row (OD within the net) is untouched and carries no note; a
confirmation on a since-changed OD confirms nothing (holds again); a value
that is not the stored OD, is not a number, or is on a policy nothing
holds is refused and writes nothing; clearing it holds the policy again;
another fact on the same policy is not this one.

3. THE SAME VALUE ELSEWHERE. The base a record was priced on is read
downstream from applied_rules.motor_basis.base_field - approvals.py (the
edited-record re-derivation) and payouts.py both follow it, so a record
priced on its OD re-derives on its OD. The hold itself exists in one
place. rate_resolver's own OD belt is the missing / non-positive case and
is untouched.

4. SURVIVES REGENERATION. The fact lives on Policy.product_attributes
under the `concord:` prefix, which re-uploads do not disturb; every
calculation run re-reads it. A premium correction that changes the OD
makes the stored confirmation stale and the hold returns.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? This one PAYS MORE, by
design: Rs 742.46 across three policies, on finance's own instruction
given three times. What stops it paying wrongly: nothing prices without
the per-policy recorded fact; the re-price ran under
reprice_against_sheet.py, which refuses any newly priced record that
disagrees with finance's own sheet - all three read "sheet: MATCH" (rate
18%, net 2,760.05 / 688.69 / 1,418.57); and reconciliation then holds the
two whose payout is as much as, or more than, the insurer paid - finance
releases those knowingly. Any other policy with an OD above its net still
holds.

RED PROOF: reverting backend/core/engine.py alone turns the pricing tests
RED (the confirmed policy holds); policy_facts.py alone - every test
errors (the fact is gone). Verified by scripts/fix_proof.py, 2026-10-06.

## 2026-10-06 (s112 follow-on 18) - UPLOAD-WITHDRAW-1: an upload can be withdrawn from the screen while nothing has been done on it

FILES: backend/core/batch_retire.py, backend/core/views.py, backend/core/serializers.py, backend/core/users.py, backend/core/management/commands/retire_ingestion_batch.py, backend/core/tests_batch_retire.py

TOUCHED: batch_retire.py (new) - the belts, the delete and the audit row of
the W-6 command, moved into ONE service: can_retire, blockers, outlook,
retire. The command now calls it. views.py - POST
ingestion/batches/<id>/retire/. serializers.py - the batch detail carries
`retire` (may this user, how much goes, what stops it). users.py - the
permission matrix mirrors the gate.

1. THE GENERAL RULE. An upload can be taken back by a person, on the
screen, for as long as nothing has been done on its policies - and never
after. "Done" is the command's four belts, unchanged: a commission record,
an approval, a released-hold trigger, an insurer-statement match.

2. ADJACENT INPUTS, measured. On a sandbox copy of the real book, on the
screen: Operations - no button; Finance on a July upload whose policy
carries a commission record - the dialog shows the server's sentence, no
reason field, the button off; Finance on an August upload consolidated a
minute earlier (150 policies, 350 staged rows, no calculation yet) - an
empty reason is refused in the dialog, a reason withdraws it, POST 200,
the month reads "Nothing ingested for August 2026 yet". Tests: one policy
with money computed refuses the WHOLE upload and writes nothing; a staged
upload with no policies goes too; Operations and Viewer get 403 before any
write; no reason is a 400; work done is a 409 carrying every blocker; the
command's own 23 tests pass unchanged on the shared body.

3. THE SAME VALUE ELSEWHERE. One body: the command and the endpoint both
call batch_retire.retire, so the belts and the audit row cannot differ.
The screen reads the server's verdict (batch_retire.outlook) and words
it; the endpoint refuses again on the act. The role set lives once
(RETIRE_ROLES) and the permission matrix reads it.

4. SURVIVES REGENERATION. Nothing is stored; the verdict is derived on
every read from what exists on the policies at that moment.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? It deletes - so the belts
are the point. It can only delete policies on which NOTHING has been
computed, signed, released or matched: no figure anyone has seen can be
lost, and the same file can be uploaded again. Finance / Admin only, a
reason required, one audit row keeping the filename, month, counts, every
policy number, who and why. If a belt were wrong the database's own
PROTECT keys (commission record, approval, hold trigger) still refuse the
delete.

RED PROOF: reverting batch_retire.py alone errors every test (and the
command); views.py alone - the endpoint tests; serializers.py alone - the
detail tests; users.py alone - the matrix test. Verified by
scripts/fix_proof.py, 2026-10-06.

## 2026-10-07 (s112 follow-on 20) - UPLOAD-LAYOUT-DATE-1: a layout made on the screen can declare its date order

FILES: backend/core/template_edits.py, backend/core/models.py, backend/core/ingestion.py, backend/core/migrations/0050_templateproposal_date_format.py, backend/core/tests_template_dates.py

TOUCHED: models.py + migration 0050 - TemplateProposal.date_format.
template_edits.py - the proposal carries the date order
(_clean_date_format), it is a SETTING_FIELD (so the diff, the fingerprint,
the apply and the audit all cover it), the layout and proposal rows show
it, and _date_findings counts the dates in the sample the layout would
refuse. ingestion.py - the upload refusal names the door.

1. THE GENERAL RULE. Which way round a file writes its dates is part of
the layout, declared by a person and reviewed like any other setting.
Undeclared stays legal and stays blank: an ambiguous date is then refused
at upload, never read one way by default.

2. ADJACENT INPUTS, measured. The real August testing file on a throwaway
copy, proposed as a NEW layout the way the screen does: no order - WARN
"34 of the 40 dates checked under 'Policy Issue Date' can be read two
ways"; Day first - no warning; applied by Finance and the file uploaded
under August with it: 150 valid, 8 errors, none a date (before: 100 rows
refused). Tests: a made-up order is a 400; an edit that does not mention
the order keeps the layout's own (the older screen); the order moving
under a pending proposal refuses the apply; a date that proves itself
('25-08-2026') catches the wrong declared order; no issue-date column, no
date finding.

3. THE SAME VALUE ELSEWHERE. SourceTemplate.date_format is still the one
value the upload reads (ingestion._template_date_format); this only adds
the screen route to it. The tracked layouts in core/source_templates.py
carry their own date_format, and the existing drift check now compares it
too (it iterates SETTING_FIELDS).

4. SURVIVES REGENERATION. It is a column on the layout; `ensure_source_
template` for the tracked layouts writes the same field. A proposal made
before this change carries a fingerprint without the order, so it is
refused as stale rather than applied with a blank order.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? A wrong declared order
could read 05-08 as 8 May: a wrong month's grid. Three things stand in the
way: a date that proves its own order is read that way whatever is
declared and a contradiction is refused (unchanged); the sample check
shows the contradiction before the layout exists; and a layout change is
proposed by one person and applied by Finance or Admin. Undeclared, it
refuses the row - the state before this change.

RED PROOF: reverting template_edits.py alone turns the proposal, apply and
finding tests RED; models.py alone - every test errors (no such field);
ingestion.py alone - the refusal-names-the-door test. Verified by
scripts/fix_proof.py, 2026-10-07.

## 2026-10-07 (s112 follow-on 22) - D-82: an HDFC ERGO renewal not marked deductible prices on the four non-deductible rows

FILES: backend/core/grid_name_maps.py, backend/core/rate_resolver.py, backend/core/normalize.py, backend/core/tests_d82_hdfc_renewals.py, backend/core/tests_grid_membership.py, backend/core/tests_pa_guard.py

TOUCHED: grid_name_maps.py - ONE new declared pair (_HEALTH_D82): HDFC
ERGO WHEN business_type=RENEWAL, deductible_plan=False,
health_pa_segment=False -> the four non-deductible rows. rate_resolver.py
- the derived, total boolean `deductible_plan`. normalize.py -
is_deductible_plan (the Plan Name says so). The pair is written to the
live tables by scripts/s112_d82_hdfc_renewals.py through
grid_membership.add_alias. SEAM (a): rate SELECTION, not the formula - the
engine and its frozen region are untouched.

1. THE GENERAL RULE. A policy is on the Deductibles row only when it is
marked as a deductible plan. Finance said it for renewals, so it is
declared for renewals: nothing is priced by a typed rate - the entry only
removes one candidate ROW, and the resolver still prices solely where the
remaining rows agree.

2. ADJACENT INPUTS, measured. Local, the real July book, re-priced under
reprice_against_sheet.py: exactly three records move, HOLD -> priced at
2.8% (net 1,623.81 / 909.72 / 115.11); her sheet says MATCH on two and
agrees on the rate of the third, whose figures she left blank; no priced
record changes; reconciliation then holds all three (two not on the HDFC
statement, one premium difference of 5,093). Tests: a TOP UP renewal
prices (her sheet pays one 2.8%); a renewal whose plan name says
deductible HOLDS exactly as before; "Non Deductible" / "No deductible" are
not marks; a FRESH policy keeps the five-row hold; a Personal Accident
renewal stays on ROW_PA.

3. THE SAME VALUE ELSEWHERE. "Marked deductible" has one home
(normalize.is_deductible_plan) and one reader (_raw_input). The two
declaration guards that pin what an HDFC pair may say
(tests_grid_membership, tests_pa_guard) were RECALIBRATED to admit exactly
this pair - its condition and its four rows - and nothing wider; each
keeps its earlier assertions.

4. SURVIVES REGENERATION. The pair is declared in PAIRS, so the
alias_declared gate accepts it on a live table and map_grid_names re-adds
it to a newly loaded table. A new month's health table needs the act (or
map_grid_names) re-run, as every pair does.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? It PAYS - 2.8% where it
held - so: it pays only where the four remaining rows AGREE; a policy
marked deductible still holds; the re-price ran under her own sheet and
would have refused a rate or figure that disagreed; and all three records
are, as it happens, held again at reconciliation, where finance releases
them knowingly. The mark is the Plan Name: a deductible plan whose name
does not say so would price at the non-deductible rate - which is exactly
the rule as she confirmed it ("unless the policy is marked").

RED PROOF: reverting grid_name_maps.py alone turns the declaration tests
RED; rate_resolver.py alone - the entry is undecidable and the pricing
tests hold; normalize.py alone - the mark tests error. Verified by
scripts/fix_proof.py, 2026-10-07.

## 2026-10-07 (s112 follow-on 23) - D-81: the release MEASURE follows finance's settled rule (nothing is released by it)

FILES: backend/core/partner_period.py, backend/core/tests_partner_period.py

TOUCHED: partner_period.py - the fresh numerator now counts a Top Up
(D-78, her "yes") and can apply a sum-insured floor (D-77); year_to_date;
assess_release, which measures the quarter AND the financial year so far
at the client's 30% and says which, if either, is met;
CLIENT_THRESHOLD_PCT and FRESH_SUM_INSURED_FLOOR declared with their
provenance. scripts/release_report.py prints it per partner, read-only.
NO PRODUCTION CALLER: nothing on the payout path reads this module yet -
the 50% is held exactly as before and nothing can be released.

1. THE GENERAL RULE. The 50% is released when fresh health business is
30% of the partner's total by net premium, over the quarter or over the
financial year so far, whichever is met first; a fresh policy counts only
at 5,00,000 sum insured or more; portability and a Top Up count as fresh.

2. ADJACENT INPUTS, measured. The real July book, read-only: 20 partners
with health business - 9 meet 30% on July alone, 11 do not (each 0% fresh,
i.e. renewal-only), none untestable. Tests: exactly 30% passes and
29.9999% does not; exactly 5,00,000 counts, 4,99,999.99 and an unknown sum
insured do not; missed in the quarter but met over the year so far
qualifies by the year; met in neither says both; a partner with no health
business is undecidable, not failed; the year so far stops at the month
asked about.

3. THE SAME VALUE ELSEWHERE. The Top Up reading has one source
(normalize.is_top_up) and now two readers that DIFFER ON PURPOSE:
payout_holds.derive_holds still does not let a Top Up stop a hold (not
asked - an over-hold is recoverable), while this measure counts it (asked,
"yes"). The same deliberate asymmetry the module already keeps for
portability (FRESH_DIFFERS_FROM_HOLD_PREDICATE).

4. SURVIVES REGENERATION. Pure measurement over what is stored; nothing is
written.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? Neither - it is not on the
payout path. When the release act is built on it, a wrong PASS would pay
the held half; that act must show finance both periods and what would be
released, and take their decision. The one earlier test that pinned "a Top
Up is not counted" was rewritten to the client's new answer, with the
reason on it.

RED PROOF: reverting backend/core/partner_period.py alone turns the D-81
tests and the Top Up test RED. Verified by scripts/fix_proof.py,
2026-10-07.

## 2026-10-07 (s112 follow-on 26) - RELIST-GUARD-2: a policy listed in a later month under ANOTHER partner is held

FILES: backend/core/ingestion.py, backend/core/tests_ingestion_relist.py, backend/core/tests_twin_policy.py

TOUCHED: ingestion.py - _relisted_policy now also returns ANOTHER
partner's policy of the same insurer + number when it was loaded under a
DIFFERENT month (it takes the batch's month); _relisted_reason words that
case naming both partners (_RELISTED_OTHER). The same-partner rule
(RELIST-GUARD-1) and the same-month twin rule (AUD-C3-001) are unchanged.

1. THE GENERAL RULE. One policy is paid to one partner. A number already
loaded under one partner is not a new policy because a later month's file
lists it under another - unless something proves it: two different named
customers, issue dates a renewal apart, or finance's recorded word.

2. ADJACENT INPUTS, measured. The real August file on a throwaway copy of
the real book, before and after: 0 of its rows re-list a July policy
under another partner, and its outcome is byte-for-byte the same (150
VALID / 156 HELD / 36 DUPLICATE / 8 ERROR without the customer column;
150 / 192 / 8 with it) - no real row is newly held. Tests: held, naming
both partners and both months; held when the earlier load had no customer
name and the later one does; held whichever month is loaded first; a
renewal a year on under a new partner, two different named customers and
a rejected earlier policy all stay VALID; carry_distinct frees it on
re-check; the SAME month under another partner still loads with the twin
NOTE; with no month named the other-partner check is off.

3. THE SAME VALUE ELSEWHERE. "The same number" is still
normalize.policy_number_prefix, one home. An IDENTICAL identity under
another partner was already an "Identity conflict" hold at step 3b and
still is - this guard covers what 3b cannot see (a moved date, a customer
spelled on one side only). The run-site twin guard is untouched and still
scoped to one cycle.

4. SURVIVES REGENERATION. Evaluated at every staging and re-check against
the policies that exist then; the release is the carry_distinct fact on
the earlier policy.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? It HOLDS a row at staging.
Known over-hold, accepted: a policy that genuinely moved from one partner
to another mid-term is held until finance says what it is - which is the
question that case needs asked. The two tests that pinned the old
behaviour (a later-month copy loads) were RECALIBRATED, each saying so.

RED PROOF: reverting backend/core/ingestion.py alone turns the
AnotherPartnersNumberInALaterMonth tests and the recalibrated twin test
RED. Verified by scripts/fix_proof.py, 2026-10-07.

## 2026-10-07 (s112 follow-on 28) - RELIST-CONFIRM-1: Finance confirms on the screen that a held re-list is a different policy

FILES: backend/core/ingestion.py, backend/core/views.py, backend/core/serializers.py, backend/core/users.py, backend/core/tests_relist_confirm.py

TOUCHED: ingestion.py - DISTINCT_ROLES / can_confirm_distinct;
relisted_rows (each row held as "listed again" with the earlier policy it
is held against); confirm_distinct (records policy_facts.CARRY_DISTINCT
on the EARLIER policy, then re-checks the batch). views.py - POST
ingestion/rows/<id>/confirm-distinct/. serializers.py - the batch detail
carries `relisted` and `can_confirm_distinct`. users.py - the permission
matrix mirrors the gate.

1. THE GENERAL RULE. A hold a person is expected to clear has its way out
on the screen, for the role whose decision it is. "These are two different
policies" is finance's decision, so it is Finance's and Admin's act, with a
reason, on the held row itself.

2. ADJACENT INPUTS, measured. The real August file staged on a sandbox
copy with the customer column mapped: 40 rows held as listed again.
Operations: 40 such rows, no button. Finance: 40 buttons; the dialog shows
this row and the July policy side by side; an empty reason is refused in
the dialog; with a reason - POST 200, that one row freed (150 -> 151
loadable, 40 -> 39 buttons), the other 39 untouched. Tests: the fact lands
on the EARLIER policy with who, when, why and which row; another partner's
copy is freed the same way; no reason, a row held for another cause, and a
consolidated batch each refuse and write nothing; Operations and Viewer
get 403 before any write.

3. THE SAME VALUE ELSEWHERE. The earlier policy is found by
_relisted_policy - the lookup the guard itself runs - so the pair on the
screen is the pair that holds the row. The fact has one writer
(policy_facts.confirm) and the developer command still calls it; the two
routes cannot record different things.

4. SURVIVES REGENERATION. The fact is on the earlier policy under the
`concord:` prefix; a re-upload or re-check reads it again.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? It frees a row to be
PRICED, so a wrong confirmation pays one policy twice. What stands in the
way: the money tier only (not the person who uploaded the file); the two
listings shown side by side with their dates, premiums and the earlier
one's status; a sentence saying both will be payable; a required reason;
an audit row. A re-list that IS the same policy needs no act at all - the
default is the hold.

RED PROOF: reverting ingestion.py alone errors every test (no such
service); views.py alone - the endpoint tests; serializers.py alone - the
detail tests; users.py alone - the matrix assertion. Verified by
scripts/fix_proof.py, 2026-10-07.

## 2026-10-07 (s112 follow-on 30) - D-84: two SME names the August file is the first to carry

FILES: backend/core/grid_name_maps.py, backend/core/tests_d84_august_names.py

TOUCHED: grid_name_maps.py - two declared pairs: Shriram General Insurance
Company Limited -> SME CAT_A (`_SME_D84_CATEGORY`); ICICI Lombard +
Type of policy "Burglary Insurance" -> BURGLARY (`_SME_D84_SUB_LINE`).
Applied to the live tables by scripts/s112_d84_august_names.py, which also
adds the insurer spelling "HDFC Life Insurance Company Limited".

1. THE GENERAL RULE. An answer the client has given is applied as a
DECLARED pair the first time a real policy needs it - not re-asked, and not
left as a hold that reads like a missing rate.

2. ADJACENT INPUTS, measured on the real August file (throwaway copy of the
local book, before and after): 134 priced / 17 held -> 135 / 16. The one
policy that moved is the ICICI Lombard burglary renewal: 11%, gross
116.53, net 135.17 - her August sheet to the paisa. The Shriram SME policy
("Fire and burglary Insurance") still HOLDS, now on the sub-line alone.
ICICI Lombard's three other declared types (Fire, Professional Indemnity,
Group Mediclaim) are untouched - a test pins the four. July: 188 priced /
2 held, net 3,27,609.53, before and after.

3. THE SAME VALUE ELSEWHERE. The burglary reading is the one the IndusInd
pair already applies; the Cat A answer is the sentence D-18 applied for
IndusInd. Shriram MOTOR is a different table and a different question (the
70% motor book omits Shriram) - a test pins that it stays unpaired.

4. SURVIVES REGENERATION. Declared in PAIRS, so `map_grid_names` replays
both after a book load and the ALIAS-DECLARE gate covers them.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? It pays - one policy today,
135.17, at the rate her own sheet pays; and Shriram SME business at Cat A
once its sub-line is named, on her written "Cat A". What stands in the
way: the act refuses if any LOADED policy would re-price; nothing is
guessed between Fire and Burglary for the combined type; every priced
record still passes the four approvals before a payout.

RED PROOF: reverting grid_name_maps.py alone fails
tests_d84_august_names (both declared pairs missing; the ICICI set is
three, not four). Verified by scripts/fix_proof.py, 2026-10-07.

## 2026-10-07 (s112 follow-on 31) - HOLD-CONFIRM-1: Finance confirms a nil or an OD base on the held record

FILES: backend/core/hold_confirm.py, backend/core/policy_facts.py, backend/core/views.py, backend/core/urls.py, backend/core/users.py, backend/core/tests_hold_confirm.py

TOUCHED: hold_confirm.py (new) - what a held record can be confirmed as
(`options` / `outlook`) and the one write (`confirm`). policy_facts.py -
`confirm` takes an optional `note`, kept on the audit row. views.py - the
drawer payload carries `hold_confirm`; POST payouts/<id>/confirm-hold/.
urls.py - the route. users.py - the permission matrix mirrors the gate.
No engine, rate or guard is touched: the facts and their readers are the
ones the developer command already wrote and read.

1. THE GENERAL RULE. A hold a person is expected to clear has its way out
on the screen, for the role whose decision it is. "Nothing is due on this
policy" and "we pay on this OD" are finance's statements, so they are
Finance's and Admin's act, with a reason, on the held record itself.

2. ADJACENT INPUTS, measured. Sandbox copy with the real August file and
one D-79 July policy put back on hold. Finance: the zero-premium record
offers "Confirm nil", the OD record "Pay on this OD"; an empty and a
two-letter reason are refused in the dialog; confirmed - POST 200, the
button is gone, the drawer says it is priced on the next run. Operations:
no option in the payload, no button, POST 403. After a calculation run:
the nil is CALCULATED at 0.00; the OD policy at 18% on 15,598.00, net
2,760.05. Tests: a priced record, a record held for another reason, the
wrong kind for the hold and an unknown kind each refuse and write nothing;
the OD marker is pinned to the engine's own hold sentence.

3. THE SAME VALUE ELSEWHERE. One writer (policy_facts.confirm); the
command still calls it. The zero-premium guard, the stage gate and the
engine's OD hold read the fact exactly as before - a confirmation made on
the screen and one made by the command are the same attribute.

4. SURVIVES REGENERATION. The fact is on the policy under the `concord:`
prefix; a re-upload or re-run reads it again. The OD fact still confirms
nothing once the stored OD changes (the reader re-checks the figure).

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? A wrong nil pays NOTHING on
a policy that was due - the partner is short, and it shows as a 0.00
record through four approvals. A wrong OD confirmation PAYS on an inflated
base. What stands in the way: the money tier only; the two figures shown
side by side; a sentence saying what will be paid on; a caution that an OD
above the net usually includes GST; a required reason; an audit row with
the name; and the act prices nothing - the run, then four approvals, come
after it.

RED PROOF: reverting hold_confirm.py alone errors every test (no such
module); policy_facts.py alone - the audit-note assertions; views.py alone
- the endpoint and payload tests; urls.py alone - the endpoint tests;
users.py alone - the matrix assertion. Verified by scripts/fix_proof.py,
2026-10-07.

## 2026-10-07 (s112 follow-on 34) - STMT-AUG-1: statement layouts for National, Shriram and Future Generali

FILES: backend/core/recon_statement_maps.py, backend/core/tests_recon_aug_layouts.py

TOUCHED: recon_statement_maps.py - three declared layouts (sheet, heading
row, policy / premium / commission column). Written to the database as
audited rows by scripts/recon_apply_mappings.py, unchanged.

1. THE GENERAL RULE. A statement in hand that Concord cannot read is a
"no statement" hold for no reason. A new insurer's statement gets a
DECLARED layout the day its first file arrives - each column measured on
that file against the book, never taken from its label.

2. ADJACENT INPUTS, measured on the real August package (throwaway copy,
August priced, one merged run per insurer). National: 3 of 7 rows are book
policies and 'Premium Amount' equals the book's net premium on all 3.
Shriram: 5 of 7, 'GrossAmt' equals it on all 5 - 'PremiumForComm' does
NOT (it is the OD part on a package policy). Future Generali: its one row
is a July book policy, 'GWP' 15,387.45 against 15,387.00. Run: National
reads 4 rows and Shriram 6 (no record of theirs is priced yet, so nothing
is in scope); Future Generali's July record, held as "no statement", comes
out MATCHED. The eleven layouts already declared read their August files
unchanged. Zuno is NOT declared: its policy rows have no heading row.

3. THE SAME VALUE ELSEWHERE. One constructor (build_mapping) for the dry
run, the apply and the screen's stored row; the three use nothing the
other fourteen do not.

4. SURVIVES REGENERATION. The declaration is the source; the stored row is
re-checked against it by recon_apply_mappings (a differing row refuses).

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? It holds. Reconciliation
computes no payout: a wrong premium column gives a mismatch and a wrong
policy column a not-found - both OPEN holds a person reads. The one
direction that could clear a hold wrongly is counting too MUCH as received
on the margin check, so Future Generali reads the BASE commission until
finance says total (the D-80 shape).

RED PROOF: reverting recon_statement_maps.py alone fails all eight tests
in tests_recon_aug_layouts (no such layouts). Verified by
scripts/fix_proof.py, 2026-10-07.

## 2026-10-08 (s112 follow-on 38) - D-86: finance's August answers - six name pairs, the PSU age band, the passenger rows, the August layout, the Zuno statement

FILES: backend/core/grid_name_maps.py, backend/core/health_age_band.py, backend/core/rate_resolver.py, backend/core/motor_vehicle_rows.py, backend/core/ingestion.py, backend/core/source_templates.py, backend/core/recon_statement_maps.py, backend/core/tests_d86_august_answers.py, backend/core/tests_d84_august_names.py, backend/core/tests_recon_aug_layouts.py, backend/core/tests_grid_membership.py, backend/core/tests_recon_match.py, backend/core/tests_motor_release.py

TOUCHED: grid_name_maps.py - six declared pairs, each one line of her
reply. health_age_band.py (new) - the ONE reading of the health PSU row's
joint age-and-sum-assured band. rate_resolver.py - `_derive_band` asks that
module for `age_sa_band` instead of looking for a scheme that cannot
express a joint band. motor_vehicle_rows.py - two passenger-vehicle
spellings and the passenger rows. ingestion.py - two captured columns
(`age`, `remark_description`) and a described Remark staged under its typed
attribute. source_templates.py - the August file's tracked layout.
recon_statement_maps.py - the Zuno layout. Applied by
scripts/s112_d86_august_answers.py and scripts/recon_apply_mappings.py.

1. THE GENERAL RULE. A row the book prices by a fact the file did not
carry holds until the file carries it - and then the fact is read by ONE
declared reading, not by a spelling test at each site. The PSU row is
priced by age and sum assured together (three headings); a passenger
vehicle by its passenger count (two rows). Neither is a new rate: every
token these changes reach was loaded with the book and anchor-checked.

2. ADJACENT INPUTS, measured on the re-sent August file (throwaway copy of
the local book, deleted): 167 rows load, 164 price, 3 hold (net premium 0;
OD 0; plan type "MultiYear"). Each answer against her own sheet: Bajaj
travel 10% = 10%; HDFC Life term PPT 5 28% = 28%; Shriram fire 12% = 12%;
Shriram passenger vehicles 12% and 35% = 12% and 35%; Shriram goods
vehicle Comprehensive 20% = 20%. Differences, each the grid's own: HDFC
Medisure 14% (sheet 17.5% - her answer says pay the grid); Shriram goods
vehicle TP 20% (sheet 35%); National renewals 2.5% and 6% (sheet 10.5% and
14.5% - asked). Edges tested: age 44 / 45 / 59 / 60 / 61, a blank, a word,
a fraction; sum assured 9,99,999.99 and exactly 10 lakh; passengers 3 / 4 /
5 / 6 / 7, blank, a word, 4.5; a Remark whose description is not
"Passengers". July: 188 priced, 2 held, net 3,27,609.53 before and after;
the act lists every loaded policy whose reading changes - none.

3. THE SAME VALUE ELSEWHERE. The age band has one home (health_age_band)
and one caller (the resolver's band derivation); the passenger rows have
one home (motor_vehicle_rows), read by the resolver's row derivation AND
its candidate set, and the vehicle type by the engine's basis lookup - a
passenger vehicle is MISD / PCV there, Net for every policy type, which is
the basis the loaded cells carry. `total_passengers` is the attribute the
September column was already mapped to (D-58); the described Remark stages
under that same key, so the two sources cannot disagree in name.

4. SURVIVES REGENERATION. Pairs are declarations (map_grid_names re-applies
them after a book load); the layout and the statement layout are tracked
specs re-checked against the database by their own commands. The age band
and the passenger rows are code read at every resolve - nothing is stored.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? Mostly it holds: an age
cell that is not a number or the one declared spelling holds; age 60
holds; a missing, fractional or under-4 passenger count holds; exactly 6
pays only if both rows agree; an undeclared vehicle spelling holds; a
Remark not described as "Passengers" stays a remark. It PAYS in three
places, each on her written word and her own sheet's figure: (a) her
`<= 45` read as the under-45 heading - if a customer is exactly 45 the
45-to-59 heading is one point lower on renewal; recorded in D-86 as her
spelling, not ours; (b) `PCV` read as the passenger rows - her sheet pays
that policy 35%, the 4-to-6 cell, not the plain PCV row's 40%; (c) a
three-wheeler entered under one of the two declared spellings with 4 or
more passengers would price as a taxi - it must arrive as its own
spelling. Every priced record still goes through the approval chain.

RED PROOF: reverting any one of the seven source files fails
tests_d86_august_answers (and, for grid_name_maps, the three recalibrated
older tests). Verified by scripts/fix_proof.py, 2026-10-08.

## 2026-10-08 (s112 follow-on 39) - REL-1: Finance releases the held half of a renewal hold; it is paid as one adjustment line

FILES: backend/core/hold_release.py, backend/core/partner_period.py, backend/core/adjustments.py, backend/core/models.py, backend/core/migrations/0051_hold_release.py, backend/core/views.py, backend/core/urls.py, backend/core/users.py, backend/core/tests_hold_release.py, backend/core/tests_partner_period.py

TOUCHED: hold_release.py (new) - the Renewal holds read and the ONE release
writer. partner_period.py - the fresh predicate is one function
(fresh_state) that assess() and the new largest_fresh_policy() share;
assess_release takes pre-read scopes; release_block returns None when a
period may be released. adjustments.py - create_hold_release (an entry born
RELEASED, kind HOLD_RELEASE) and RAISABLE_KINDS (the raise form never
offers that kind). models.py + migration 0051 - AdjustmentKind.HOLD_RELEASE;
CommissionHold.released_adjustment; the RELEASED shape accepts a batch OR
an adjustment as what pays it. views / urls / users - three endpoints and
one permission row.

1. THE GENERAL RULE. Held money leaves by ONE door: a named person, a note,
and the client's test measured again at that moment. And money owed outside
a policy row is paid by ONE route - a released adjustment line footed into
the partner's payout - so a release has no payout arithmetic of its own:
its GST and TDS come from the same back-half every adjustment uses, on the
gross being paid (finance 2026-08-05: "GST + TDS are computed on the half
actually paid").

2. ADJACENT INPUTS, each a test: met by the quarter (only the quarter's
rows go; an earlier quarter's stays held); met by the year so far (every
row of the year goes, the earlier quarter grouped and included - D-83);
does not meet (refused, with the shortfall); a negative premium (cannot be
tested - refused); meets with nothing held (refused); a fresh policy under
the 5 lakh floor (counts for nothing - D-77); a partner not GST-registered
(no GST on the release); a stale page (the token differs - refused); a
second release (refused); an empty or 501-character note; Operations
(403). Money, hand-checked: gross 1,317.52 -> GST 18% 237.15, TDS 2% 26.35,
net 1,528.32.

3. THE SAME VALUE ELSEWHERE. The share is partner_period's and only
partner_period's - hold_release formats it. "Held" is the same filter the
measure counts held money with. The released line is read by the payout
through adjustment_lines.select_for like any other; its label is
advice_line_label ("Adjustment - Renewal hold release"); the Adjustments
screen, the advice, the partner portal and the exports print the server's
kind_label, so the new kind needs no second list (PROPAGATION_MAP ADJ-1).

4. SURVIVES REGENERATION. Nothing is derived and stored twice: a hold is
RELEASED with its adjustment, trigger, time and note in one transaction,
with one audit row. A re-generate of the paying batch unlinks and re-links
the line (ADJ-1), which does not touch the hold.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? A release PAYS - that is
its job - so every doubt refuses instead: the role, the note, the re-test
under a lock on the partner, the held rows re-read under a lock, the page
token, a missing trigger policy, a missing GST or TDS setting. The
database refuses a RELEASED hold with nothing paying it, no trigger or no
time. What a wrong release would cost is bounded: it pays a partner its
OWN already-approved half early, as a visible line on a payout that still
has to be generated, staged and recorded by a person.

RED PROOF: reverting hold_release.py, partner_period.py, adjustments.py,
models.py, views.py, urls.py or users.py alone fails tests_hold_release.
Verified by scripts/fix_proof.py, 2026-10-08.

## 2026-10-08 (s112 follow-on 39) - GAP-XLSX-1: the gap analysis downloads with a line per policy

FILES: backend/core/reports.py, backend/core/reports_export.py, backend/core/tests_gap_xlsx.py

TOUCHED: reports.py - the Insurer report carries a `detail` table
(gap_analysis_detail): every policy in scope with what Concord pays, what
the insurer paid, the margin, the statement result and the payout hold.
reports_export.py - a report with a detail table gets a second sheet.

1. THE GENERAL RULE. A summary figure must be traceable to its rows in the
same file. Read-only: every value is a stored figure of the record or of
its current reconciliation.

2. ADJACENT INPUTS, each a test: matched (out, in, margin as stored); a
loss (negative margin, on hold, its reason); no statement yet (in and
margin EMPTY); not found; a held policy with no figure (out EMPTY, never
0); the partner and product filters; a report with no detail table keeps
one sheet; the summary sheet and its totals are unchanged.

3. THE SAME VALUE ELSEWHERE. The current reconciliation is
payouts.latest_reconciliation, the one the summary and every screen use.

4. SURVIVES REGENERATION. Nothing is stored; the sheet is built on request.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? Neither - it is a report. A
wrong cell misleads a reader, so a figure that is not there is left empty.

RED PROOF: reverting reports.py or reports_export.py alone fails
tests_gap_xlsx. Verified by scripts/fix_proof.py, 2026-10-08.

## 2026-10-08 (s112 follow-on 39) - PARTNER-DOC-FMT-1: the payout advice carries GST details, PAN and both registered addresses

FILES: backend/core/partners.py, backend/core/document_config.py, backend/core/invoices.py, backend/core/invoices_export.py, backend/core/serializers.py, backend/core/models.py, backend/core/migrations/0051_hold_release_and_document_details.py, backend/core/tests_partner_doc_details.py

TOUCHED: models.py - Partner.pan, Partner.registered_address; three
DocumentConfigKey members (ENTITY_ADDRESS, ENTITY_GSTIN, ENTITY_PAN).
partners.py - two validators in COMMERCIAL_FIELDS (the audited correction
route). document_config.py - three readers and their place in resolved().
invoices.py - the advice payload's supplier (pan, address) and recipient
(address, gstin, pan). invoices_export.py - six lines on the Excel advice.
serializers.py - the partner DETAIL returns the two fields (the directory
rows do not).

1. THE GENERAL RULE. A document field has ONE home as data - the partner
master for what is the partner's, the dated document settings for what is
the paying entity's - and a field that is not on record prints "Not on
record", never a default and never a guess. None of these is read by the
engine or any rating path.

2. ADJACENT INPUTS, each a test: a PAN in lower case (upper-cased); five
strings that are not a PAN (refused, nothing written, no audit row); a PAN
cleared; an address typed on several lines (one line); 501 characters
(refused, never truncated); a Viewer (403); the three settings unset (None,
"not on record") and set (resolve, audited); the advice with nothing on
record and with everything on record; an advice payload frozen BEFORE the
fields existed (still renders); the money on the advice before and after
(unchanged).

3. THE SAME VALUE ELSEWHERE. The advice payload is the one source for the
screen's document view and the Excel file; both print from it. The partner
detail serializer is the one source for the Partners drawer.

4. SURVIVES REGENERATION. A generated advice is frozen as bytes; a new
generate reads the master and the settings as they stand. Changing a field
re-prices nothing (update_partner_commercials returns no recompute warning
for a printed field).

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? Neither - no figure moves. A
wrong value prints on a document, which is why every write is validated,
audited before -> after, and correctable on the screen.

RED PROOF: reverting partners.py, document_config.py, invoices.py,
invoices_export.py, serializers.py or models.py alone fails
tests_partner_doc_details. Verified by scripts/fix_proof.py, 2026-10-08.

## 2026-10-08 (s112 follow-on 40) - REL-1: a hold releases only after the payout that withheld it is staged

FILES: backend/core/hold_release.py, backend/core/payout_holds.py, backend/core/tests_hold_release.py

TOUCHED: hold_release.py - unstaged_block: a hold whose payout is still
only generated is not releasable; the row, the drawer and the release act
all say which month's payout to stage first. payout_holds.py - the
re-generate refusal names what pays a released hold (the adjustment line),
where it used to print "run-2 batch None".

1. THE GENERAL RULE. Two acts that can each move the same money must not
be open at once. A generated payout can be generated again; a released
hold forbids that (re-deriving it would pay the half twice). So the hold
waits until its payout can no longer be re-generated - staged.

2. ADJACENT INPUTS, each a test: holds under a generated payout (row not
releasable, "stage its payout first", the drawer's sentence, nothing in
"could be released"); a forged release on them (refused, nothing written);
the same holds once the payout is staged (released); re-generating a payout
under a released hold (refused, naming the adjustment line).

3. THE SAME VALUE ELSEWHERE. "Left the building" is the same three statuses
invoices.regenerate_block uses (staged, sent, paid).

4. SURVIVES REGENERATION. That is the point of it: the payout cannot be
regenerated once its holds are releasable.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? It holds: the guard only
ever delays a release, and says how to clear it.

RED PROOF: reverting hold_release.py or payout_holds.py alone fails
tests_hold_release (OnlyAStagedPayoutsHoldsRelease /
AReleasedHoldBlocksItsPayoutsReGenerate). Verified by scripts/fix_proof.py,
2026-10-08.

## 2026-10-09 (s112 follow-on 42) - the ICICI statement match rule reads any product code and a renewal block

FILES: backend/core/recon_statement_maps.py, backend/core/tests_recon_match.py

TOUCHED: recon_statement_maps.py - ICICI_LOMBARD's two policy-number
patterns: book '([0-9]{12})', statement '[0-9]{4}([0-9]{12})0000' (were
'([0-9]{10})00' and '4225([0-9]{10})000000').

1. THE GENERAL RULE. ICICI's health statement wraps the book's number as
<4-digit product code>/<10-digit core>/<2-digit block>/0000, and the book
carries the core plus the block. The rule keyed on what July's five
records happened to show - code 4225, block 00 - so it was a rule about
July, not about the insurer. The key is now the 12 digits under any code.

2. ADJACENT INPUTS, each a test or a measure. MEASURED on the real files
with recon.policy_key_under: August (re-sent file, cycle 1 and cycle 6) 33
-> 37 of 45 matched, none lost - the four gained print 4226/.../01/0000,
4193/.../01/0000, 4226/.../00/0000 and 4008/.../00/0000, and each one's
statement premium sits beside the book's (5,647 / 5,646.38; 31,590 /
31,590.70; 14,419 / 14,285.45; 13,001.69 / 13,000.00). July (local book,
both July files) 26 -> 26. TESTS: the four shapes meet their book number;
a renewal ('01') does not meet its own first year ('00') in either
direction; a last block other than 0000 is not unwrapped; the 18-digit
motor form is never read as a wrap; July's 4225/.../00/0000 case and the
long forms still pass unchanged.

3. THE SAME VALUE ELSEWHERE. One declaration, read by build_mapping, the
apply act and the dry run; the stored row is written from it by
recon_apply_mappings --update-match-rules (audited). Tata's rule drops an
endorsement suffix on purpose and is not touched: there the book carries
the suffix and the statement does not.

4. SURVIVES REGENERATION. A fresh database takes the rule from the
declaration. An existing one keeps its stored row until the act writes it;
the act refuses a row that differs in anything but the match rule.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? It holds. Reconciliation
pays nothing: a match is then tested on premium and on margin, and a
difference is a mismatch a person reads. Two statement rows can now share
a key only if they carry the same 12 digits under different product codes
- measured 0 on both months - and a shared key is held as ambiguous, never
merged (RECON-MATCH-1). The error this removes was a not-found hold on a
policy the insurer's statement lists.

RED PROOF: reverting recon_statement_maps.py alone fails
tests_recon_match.MatchKeyTests.
test_icici_wrap_under_any_product_code_and_a_renewal. Verified by
scripts/fix_proof.py, 2026-10-09.

## 2026-10-12 (s112 follow-on 44) - MY-FULL-1: a multi-year policy is released on the record, on its full premium; the bare 'MultiYear' type reads as Fresh

FILES: backend/core/normalize.py, backend/core/calc_runs.py, backend/core/hold_confirm.py, backend/core/policy_facts.py, backend/core/multi_year_guard.py, backend/core/tests_hold_confirm.py, backend/core/tests_normalize.py, backend/core/tests_multi_year_guard.py

TOUCHED: normalize.py - the bare multi-year word ('MultiYear', 'Multi-Year',
'Multi Year') is a FRESH transaction type (it was unrecognised).
policy_facts.py - a fact MULTI_YEAR_BASE whose only value is FULL_PREMIUM
(the multi-year guard's own attribute). hold_confirm.py - a third
confirmation, "Pay on the full premium", on a record held by the
multi-year guard. multi_year_guard.py and calc_runs.py - the hold's wording
(no behaviour). The engine is not touched.

1. THE GENERAL RULE. A hold a person is expected to clear has its way out
on the screen, for the role whose decision it is (HOLD-CONFIRM-1). The
multi-year hold was the last of that kind still cleared by a developer
command. And a type the client's own book writes must not hold as
"unrecognised" when its meaning is settled (D-25: multi-year is Fresh).

2. ADJACENT INPUTS, each a test or a measure. TESTS: the bare word in five
spellings is FRESH and flagged multi-year; a spelling that says more
('Renewal Multi-Year', 'MultiYear Renewal', 'Multi Year (3 Yrs)', a
suffix) is still unrecognised and holds; the policy holds with the
multi-year reason, not "Unrecognised"; Finance is offered the one
confirmation and Operations none; confirming prices nothing by itself and
the next run prices on the FULL premium (3,508.00 at 12% -> gross 356.75);
a record on another hold is not offered it; no base other than
FULL_PREMIUM can be recorded. MEASURED on a throwaway copy with the August
file of 2026-10-12: `3005/404471821/01/000` holds with the multi-year
reason; after the confirmation and a run it prices at the grid's 15% on
3,508.00 (net 517.28) and August is 167 of 167; July is unchanged.

3. THE SAME VALUE ELSEWHERE. The attribute is multi_year_guard's
(CONFIRMED_BASE_ATTR / FULL_PREMIUM), pinned equal by a test because
policy_facts cannot import the guard. One writer (policy_facts.confirm);
the run-site hold and the approval belt both read multi_year_guard.flag_for.
The July policy confirmed by the s101 act carries the same attribute.

4. SURVIVES REGENERATION. The fact is on the policy under the platform
prefix, which a re-upload of the same book does not disturb; a run reads it
every time.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? It holds. Reading the bare
word as Fresh does not pay it: the multi-year guard holds every such
record until Finance confirms, with a reason, on a dialog that says the
rule divides and Concord does not; then four people sign it. If the word
ever marks a later-year renewal, it is still held, and the dialog says it
is priced as a new policy. Her own sheet paid both multi-year policies
seen so far on the full premium; the grid's rate for this one is 15%
against her sheet's 18%, which is the review's to see (D-44).

NOT BUILT: dividing the premium by the term (D-40) - MY-1. A policy that
must be paid that way stays on hold.

RED PROOF: reverting normalize.py, hold_confirm.py, policy_facts.py or
calc_runs.py alone
fails tests_hold_confirm.AMultiYearPolicyIsReleasedOnItsFullPremium /
tests_normalize; reverting multi_year_guard.py alone fails
tests_multi_year_guard. Verified by scripts/fix_proof.py, 2026-10-12.

## 2026-10-12 (s112 follow-on 45) - RATE-EDIT-1: an approval edit that changes only the rate takes its other figures from the formula

FILES: backend/core/approvals.py, backend/core/tests_approvals.py

TOUCHED: approvals.py - formula_set(record): the one derivation of the
five figures a rate produces (figures_off_formula now reads it);
_apply_edit: when the rate is the only money field an EDIT changes, the
other five are written from formula_set. The engine is not touched -
formula_set calls its public compute_amounts, as the belt always did.

1. THE GENERAL RULE. What a person is asked to do by hand must not be
something the platform can only accept when done to the paisa by a
developer. Finance names per-policy rates ("follow my rates", D-38, D-87);
the audited EDIT is the mechanism (D-44); but a rate typed on its own kept
the old rate's figures, and the figures-follow-the-rate belt then refused
the record for ever. So each exception was a developer script
(s102_july_sheet_overrides). A rate-only EDIT now means "pay at this rate".

2. ADJACENT INPUTS, each a test or a measure. TESTS: a rate-only EDIT
writes the five figures, records every moved figure before and after on
the audited row, leaves the record at its step, and the belt then passes;
a rate typed WITH another figure is applied exactly as typed and the belt
still refuses it in its old words; a note beside the rate does not stop
the derivation; formula_set equals an independent compute_amounts call;
with no GST % on record the EDIT is applied as typed and APPROVE refuses
in words (unchanged). MEASURED on a throwaway copy with the August file of
2026-10-12: the two National renewals edited to 10.5% and 14.5% come to
3,853.26 and 2,060.33 - her sheet's nets to the paisa - and take the first
sign-off. BROWSER (sandbox copy): the panel says what a rate-only change
does, the preview says the other figures will follow, and the applied
record shows 3,853.26, marked Edited.

3. THE SAME VALUE ELSEWHERE. One derivation: the EDIT writes from
formula_set and the APPROVE belt re-checks against formula_set. The base
follows the record's own motor_basis provenance in both, so an OD-priced
record derives from its OD.

4. SURVIVES REGENERATION. A record in the chain is never recomputed by a
calculation run; an edited record keeps its figures until it is sent back.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? It cannot write a figure
the formula would not: the figures come from the same public function the
engine's own output is checked against, on the record's own premium, TDS %
and GST status. What a person controls is the rate, as before - audited,
with a required reason, the Edited mark on every later step, three more
signatures, and the rule that the editor cannot give the final one.

RED PROOF: reverting approvals.py alone fails
tests_approvals.FigureShapeBeltTests (the rate-only tests and
test_formula_set_is_what_the_belt_checks). Verified by
scripts/fix_proof.py, 2026-10-12.

## 2026-10-14 (s112 follow-on 47) - four ways money could be paid twice or stay stuck, closed

FILES: backend/core/ingestion.py, backend/core/twin_premium_guard.py, backend/core/hold_confirm.py, backend/core/policy_facts.py, backend/core/multi_year_guard.py, backend/core/multi_year_base.py, backend/core/approvals.py, backend/core/calc_runs.py, backend/core/serializers.py, backend/core/views.py, backend/core/tests_ingestion_relist.py, backend/core/tests_twin_policy.py, backend/core/tests_hold_confirm.py, backend/core/tests_multi_year_guard.py

TOUCHED, by fix:
- RELIST-GUARD-3 (ingestion.py). A re-listed number whose customer is
  spelt differently no longer counts as a second policy; and the same
  number twice in ONE file for one partner, under two identities, holds
  the later row (LISTED-TWICE). Both used to load and both were priced.
  And the re-list check runs again at Consolidate: two uploads of a month
  staged before either consolidated each saw the other's policy as absent
  (the same identity stays the insert guard's duplicate/conflict call).
  Three older tests pinned the DR-4 reading "another customer is another
  policy" and are recalibrated: the one real case of that shape, B6894857,
  was a mistyped number (D-27).
- TWIN-PAYABLE-1 (twin_premium_guard.py, hold_confirm.py). One number
  under two PAYABLE partners in one month with the SAME premium used to
  price both - the "same premium is not a finding" rule was safe only
  while one copy of every pair was in-house. Both now hold; Finance names
  the paid copy on screen ("Pay this copy").
- CONFIRM-UNDO-1 (hold_confirm.py, policy_facts.py). A confirmation made
  in error is withdrawn on the record with a reason; a CALCULATED record
  goes back on HOLD at once (money nulled), so it cannot be sent for
  approval on the withdrawn fact. Before: a developer command.
- MY-1 (multi_year_base.py new, policy_facts.py, multi_year_guard.py,
  approvals.py, calc_runs.py, serializers.py, hold_confirm.py, views.py).
  Finance's rule D-40 - divide a multi-year premium by its term. Finance
  confirms the term on the held record ("Pay on premium / term"; PT
  pre-fills it and must match); the run site re-derives the five figures
  on the divided base, rounded to the paisa, with approvals.formula_set -
  the derivation the approve-time belt checks. The frozen engine is not
  touched: it prices the full base and its rate and TDS stand.

1. THE GENERAL RULE. When two listings or two copies could be one policy,
Concord holds and asks; it never decides "different" from a spelling. A
fact a person records must be one a person can withdraw. A rule finance
gave (D-40) must have a way to be applied that is not a developer.

2. ADJACENT INPUTS, each a test or a measure. RELIST-GUARD-3: a respelt
customer held and freed by finance's word; a second row with another date,
another customer, re-checked; a renewal a year apart in one file still two
policies; another partner in the same file left to the twin rule; an
identical row still a duplicate; after consolidating, the row comes back
as RELIST-GUARD-1. TWIN-PAYABLE-1: same premium under a non-payable twin
not a finding; under a payable twin a finding from both sides;
confirming one prices it and keeps the other held. CONFIRM-UNDO-1:
offered on a priced record, cleared with the reason on the audit row,
held at once, the next run holds it on the zero rule again; not offered in
the approval chain; Operations refused; a fact not there refused. MY-1:
the option asks for the term and pre-fills PT; confirmed with 3, the next
run prices 3,508.00 / 3 = 1,169.33 at 12% -> gross 118.91, and the
figures equal formula_set's; the drawer chain starts at "Net premium / 3
years"; a term that is not PT, out of range or not whole is refused; a
later PT that disagrees holds it again; withdrawn, the chain starts at the
full premium again. MEASURED before the change, on a throwaway copy with
the July book and the August file of 2026-10-12 loaded and priced: no
same-month pair under two payable partners and no same-partner number
twice in a month; no layout in use maps the customer column. BROWSER
(sandbox copy, August loaded): the multi-year dialog with the term field;
confirmed with 3 and run, the record reads Net premium / 3 years =
1,169.33, 15%, gross 148.64, net 172.43; withdrawn, back on hold.

3. THE SAME VALUE ELSEWHERE. The re-list rule is one function on both the
upload and the re-check path. The twin rule is one predicate read by the
run site and the approval belt. Each confirmation and its withdrawal go
through policy_facts' one writer. The divided base is one function
(multi_year_base) read by formula_set, which both the run site and the
belt use.

4. SURVIVES REGENERATION. The facts live on the policy under the platform
prefix (a re-upload does not disturb them); every run reads them.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? It holds, in every case:
each change turns a quiet second payment into a hold a person can free, or
adds a way out of a hold. The one that moves money - the divided base - is
Finance's act on a record, audited, with the term checked against the
file, and four people still sign it.

RED PROOF: reverting ingestion.py alone fails tests_ingestion_relist;
twin_premium_guard.py alone fails tests_twin_policy and tests_hold_confirm;
hold_confirm.py, policy_facts.py, calc_runs.py, approvals.py,
serializers.py or multi_year_guard.py alone fails tests_hold_confirm or
tests_multi_year_guard. Verified by scripts/fix_proof.py, 2026-10-14.

## 2026-10-14 (s112 follow-on 49) - LEDGER-RESET-1: a wrong payment record is reset on the Ledger screen

FILES: backend/core/views.py, backend/core/urls.py, backend/core/tests_ledger.py

TOUCHED: views.py - LedgerResetPaymentView, POST
ledger/batch/<id>/payment/reset/ {reason}, Finance/Admin, calling the
existing ledger.reset_payment (audited; the reason required; the TDS and GST
facts untouched). urls.py - its route. The frontend gains the drawer button
and its modal. ledger.py is not changed.

1. THE GENERAL RULE. A mistake a person can make on a screen must be
correctable on that screen by the role that made it. A payment recorded
wrongly could only be reset by a developer command.

2. ADJACENT INPUTS, each a test. Viewer and Operations refused (403); no
reason refused in the server's words (400); a part payment reset to pending
with the reason in the history; a second reset refused - nothing recorded
(400); an unknown payout 404. BROWSER (sandbox copy, one synthetic partner
and payout): the button shows only on a paid or part-paid record, the
empty reason is refused under the field, the reset lands, the record reads
pending, the history line carries the reason, and the button is gone.

3. THE SAME VALUE ELSEWHERE. One writer, ledger.reset_payment, shared with
the command scripts/reset_ledger_payment.py.

4. SURVIVES REGENERATION. The reset is an audit row and a pending entry;
re-recording adds transfers as before.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? Neither: it records nothing
at the bank and moves no payout figure - the payout's balance shows the
amount as unpaid again until each transfer is recorded.

RED PROOF: reverting views.py or urls.py alone fails
tests_ledger.LedgerApiTests.test_reset_payment_is_finance_on_screen.
Verified by scripts/fix_proof.py, 2026-10-14.

## 2026-10-14 (s112 follow-on 50) - PREM-FIX-SCREEN: a premium loaded wrongly is corrected on the payout drawer

FILES: backend/core/premium_corrections.py, backend/core/views.py, backend/core/urls.py, backend/core/tests_premium_screen.py

TOUCHED: premium_corrections.py - can_correct (Finance, Admin) and outlook
(the drawer payload: may this user correct, why not right now - the
module's own blocked_reason - and the two figures as stored). views.py -
the payload carries it; PayoutCorrectPremiumView, POST
payouts/<id>/correct-premium/ {net_premium?, od_amount?, reason}, runs the
existing correct_premium in one transaction. urls.py - its route. The
frontend gains the drawer button and its dialog. correct_premium itself is
not changed.

1. THE GENERAL RULE. A figure loaded wrongly must be correctable by the
money tier on the screen, not by a developer command; and the screen must
never offer what the server refuses (the button shows only when
blocked_reason is None).

2. ADJACENT INPUTS, each a test. The payload for Finance and for
Operations; a correction lands, holds the record, writes the audit row with
the reason, and the next run prices it; Operations refused before any
write; no reason and no change refused in the server's words; a record in
the approval chain refused, and the payload says why; an unknown record
404. BROWSER (sandbox copy, August loaded): the dialog shows both figures,
the correction lands, the record is on hold with the change named.

3. THE SAME VALUE ELSEWHERE. One writer, correct_premium, shared with the
command; one refusal, blocked_reason (the run's own skip set).

4. SURVIVES REGENERATION. The corrected figure is on the policy; the next
run prices on it.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? It holds: a correction puts
the record on hold with null money until a run recomputes it, and the
recomputed record goes through four approvals.

RED PROOF: reverting premium_corrections.py, views.py or urls.py alone fails
tests_premium_screen. Verified by scripts/fix_proof.py, 2026-10-14.

## 2026-10-14 (s112 follow-on 52) - PAYOUT-UNLINK-SCREEN: a wrong record is taken out of a generated payout on the record drawer

FILES: backend/core/payout_unlink.py, backend/core/premium_corrections.py, backend/core/views.py, backend/core/urls.py, backend/core/tests_payout_unlink_screen.py

TOUCHED: payout_unlink.py (new) - can_unlink (the generate tier), blocked_reason
(invoices.unlink_block plus an APPROVED refusal), outlook (the drawer
payload), unlink (resolves the batch from the record and calls the existing
invoices.unlink_member). views.py - the payload carries it;
PayoutUnlinkView, POST payouts/<id>/unlink/ {reason}, in one transaction.
urls.py - its route. premium_corrections.py - the batched refusal names the
way out that now exists (text only; the old test's point that withdrawing
does NOT unlink is kept in the words). The frontend gains the drawer button
and its dialog. invoices.unlink_member is not changed.

1. THE GENERAL RULE. A record whose figure is wrong must be correctable on
the screen in the normal flow. Payouts may be generated before approval
(D-20), so a record sent back in approvals is usually already in a
generated payout - and the run skips a batched record, so the correction
was refused with no way out but a developer.

2. ADJACENT INPUTS, each a test. The payload for Finance and for
Operations, and for a record in no payout; the act lands, is audited with
the reason and tells the user to generate again; Operations refused before
any write; no reason refused in the server's words; an APPROVED member
refused and the payload says why; a STAGED payout refused and told to
withdraw; an unknown record 404; the premium refusal names the way out;
the whole sequence on the routes (take out -> correct -> on hold, the run
no longer skips it). BROWSER (sandbox copy, deleted after): the button, the
dialog, the empty-reason refusal, the take-out, then Correct premium
appears, the correction lands, the record holds with the change named. A
statement-matched record correctly stays refused by the correction after
the take-out (its own reason).

3. THE SAME VALUE ELSEWHERE. One writer, invoices.unlink_member; one
refusal source, invoices.unlink_block, wrapped, not redeclared.

4. SURVIVES REGENERATION. Generating the payout again takes the corrected
record back with its new figure and clears the drift (tests_payout_unlink).

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? It holds: a payout with a
member taken out drifts, and staging refuses it until it is generated
again; the record itself pays nothing until it is recomputed and approved.

RED PROOF: reverting payout_unlink.py, views.py, urls.py or
premium_corrections.py alone fails tests_payout_unlink_screen. Verified by
scripts/fix_proof.py, 2026-10-14.

## 2026-10-14 (s112 follow-on 54) - PARTNER-PAYABLE-SCREEN: a partner's payout stopped or restarted on the Partners screen

FILES: backend/core/partners.py, backend/core/views.py, backend/core/urls.py, backend/core/tests_partner_payable_screen.py

TOUCHED: partners.py - PAYABILITY_ROLES (Finance, Admin) and can_set_payable.
views.py - PartnerPayableView, POST partners/<id>/payable/ {is_payable,
reason}, calling the existing audited partners.set_payable; is_payable must
be a JSON boolean (never coerced). urls.py - its route. The frontend gains
the Payout field, Stop payouts (with the reason) and Restart payouts on the
partner drawer. set_payable is not changed.

1. THE GENERAL RULE. A partner that must not be paid is stopped by the
money tier on the screen; the refusal text already sent people to "the
Partners screen", which had no control for it.

2. ADJACENT INPUTS, each a test. Finance stops with the reason (audited,
reply carries the change); restart clears the reason; Operations refused
before any write; no reason refused in the server's words; "false", "true",
0, 1 and null refused, nothing written; unknown partner 404; the payload
carries the state; the role gate. BROWSER (sandbox copy, deleted after):
Paid shown; no reason refused; stopped with the reason, NON-PAYABLE and the
reason shown, the warning named the two computed records; restarted.

3. THE SAME VALUE ELSEWHERE. One writer, partners.set_payable, shared with
the command; one wording, payabilityChip, shared with the partner list.

4. SURVIVES REGENERATION. The flag is on the partner; the run and generate
read it each time (calc_runs.classify, invoices.generate_batch).

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? A wrong stop holds (the
partner's records are skipped and visible; restart reverses it). A wrong
restart pays only through the run and the four approvals.

RED PROOF: reverting partners.py, views.py or urls.py alone fails
tests_partner_payable_screen. Verified by scripts/fix_proof.py, 2026-10-14.

## 2026-10-26 (s114) - STMT-COLS-1: a statement file the chosen layout cannot read is refused

FILES: backend/core/recon.py, backend/core/views.py, backend/core/tests_stmt_cols.py, backend/core/tests_u4_slices.py, backend/core/tests_misfile_gzip.py

TOUCHED: recon.py - parse_mis_workbook refuses a file with no policy-number
column under the chosen layout (or, with none, under any generic header),
naming the layout, the column it reads and the columns the file has
(_no_policy_column_reason). reconcile_statement_sources reads every file
before staging and names each misfit in one refusal. mis_error_split
splits a run's ERROR rows into rows with no policy number (a total or note
line - all 31 ERROR rows of hosted's July statements were these) and rows
whose values could not be read; views.py returns it with each import. The
frontend's import line (importSummary) counts every statement-row outcome
and turns red only for unread values or a file where nothing was read - red
on every total line would teach people to ignore it.

THE INCIDENT. Hosted, 2026-10-21: fourteen statement files of twelve
insurers went up in one upload under ICICI Lombard's layout. None had its
policy column, so all 679 rows staged as ERROR "Missing policy_no.", the
run completed RECONCILED, and the screen said "679 MIS rows staged" on a
green line. ICICI's 14 carried holds were re-held under September (they
were already held; no figure moved).

1. THE GENERAL RULE. A statement is read only through columns that are in
it. A file with no policy-number column under the chosen layout is the
wrong file or the wrong layout, and is refused whole with the reason;
several files are each checked before anything is staged.

2. ADJACENT INPUTS. MEASURED on all 40 real July and August statement files
on disk (client_data/reincomingcommissionconcord and _7oct2026), each
through the hosted copy's own layout, old parser (HEAD) against new: 0
changed - every file parses to the same rows; the four OLE2 / .xlsb files
are refused exactly as before. The same files through the WRONG layout
(ICICI Lombard's): 31 files that used to give rows with 0 policy numbers
(TATA 124, HDFC 36, Care 6...) are now refused with the reason. Tests: a
header differing only in case still reads; a blank policy cell in a file
that has the column is still one row ERROR, not a refusal; a header row set
on a banner is refused; a generic file with no policy header is refused.

3. THE SAME VALUE ELSEWHERE. One parser, parse_mis_workbook, read by the
single-file upload, the multi-file upload, recon_dryrun (which already
catches ValueError per file and reports it as refused) and
scripts/recon_cycle_run.py (through reconcile_statement_sources). All
four now refuse the same file the same way.

4. SURVIVES REGENERATION. The check runs on every parse; a layout edited
on MIS Mappings is read fresh each upload. Nothing is stored.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? It refuses. A wrong refusal
stages nothing and touches no hold (tested: a carried hold stays as it
was); the user picks the right layout or file and uploads again. It cannot
produce a figure.

RED PROOF: reverting recon.py alone fails tests_stmt_cols (and the
recalibrated tests_u4_slices / tests_misfile_gzip cases). Verified by
scripts/fix_proof.py, 2026-10-26.

## 2026-10-26 (s114 follow-on 3) - STMT-WITHDRAW-1 / STMT-TRACKER-1 / STMT-ROWS-VIEW-1: withdraw your own upload; the statement tracker; each upload's rows

FILES: backend/core/statement_withdraw.py, backend/core/batch_retire.py, backend/core/statement_tracker.py, backend/core/statement_rows.py, backend/core/models.py, backend/core/views.py, backend/core/urls.py, backend/core/users.py, backend/core/tests_statement_withdraw.py, backend/core/tests_statement_tracker.py, backend/core/tests_statement_rows.py, backend/core/tests_batch_retire.py

TOUCHED: statement_withdraw (new) - undo one statement upload or
no-statement record: its items go; a hold it superseded reopens; a later
upload of the month stands; with nothing earlier the record is unchecked;
incoming_commission becomes the standing item's figure. batch_retire - the
uploader may withdraw their own policy file (Tanish's sign-off 2026-10-26
on Pooja's 2026-10-24 item 3; relaxes our own 2026-10-06 rule). The tracker
and the rows view are reads. Two derived choice sets in models.py
(StatementTrackerState, StatementRowResult) - no column, no migration.
Signed-off mockups: frontend/design-reference/prototypes/ (untracked).

1. THE GENERAL RULE. Withdrawing an upload puts every record it checked
back exactly where the upload found it, and is refused once anyone acted
on its results (a released hold, a payout advice, a later month's check,
an approval after it). Who: the uploader, or Finance / Admin.

2. ADJACENT INPUTS, each a test. Only upload (unchecked); a superseded
hold (reopened); a later upload of the month (stands, its figure kept);
an earlier match (stands, its figure back); a no-statement record; a
failed upload; each of the four refusals, nothing written; all blockers
listed together; the uploader, another Operations user (403), Finance
(anyone's), no reason (400); a 409 carries every blocker. Policy file:
uploader yes, other Operations no, role-level no. BROWSER (sandbox copy of
the local book, deleted after): a MAGMA upload that checked no record and
a TATA upload whose 38 records a later upload re-checked were withdrawn;
the no-statement dialog read its one record.

3. THE SAME VALUE ELSEWHERE. One writer of incoming_commission besides
reconcile_run (this undo); one place that reopens a hold besides release
(this undo); one who-rule per surface, read by both screens as `can`.

4. SURVIVES REGENERATION. A withdrawn upload is gone; the next upload or
no-statement record for the month rebuilds the standing verdicts the
usual way. The tracker and rows view recompute on every read.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? It holds. The undo only
reopens a hold or restores a result that stood before; a record left
unchecked cannot be paid (invoices.REQUIRE_RECONCILED_TO_GENERATE), and
any act on its results refuses the withdraw.

RED PROOF: reverting statement_withdraw.py, batch_retire.py,
statement_tracker.py, statement_rows.py, models.py, views.py, urls.py or
users.py alone fails the new tests. Verified by scripts/fix_proof.py,
2026-10-26.

## 2026-10-26 (s114 follow-on 5) - RECHECK-AFTER-1: Re-check and Consolidate on a batch already consolidated

FILES: backend/core/ingestion.py, backend/core/tests_recheck_after.py, backend/core/tests_master_onboarding.py, backend/core/tests_relist_confirm.py

TOUCHED: revalidate_batch re-checks a CONSOLIDATED batch's rows that never
became a policy (HELD, and VALID left by an earlier re-check); its
CONSOLIDATED, DUPLICATE and ERROR rows are not touched. relisted_rows and
confirm_distinct accept a consolidated batch too. consolidate_batch is
unchanged (it promotes VALID rows and was already safe to run again); the
screen offers Re-check while rows wait and Consolidate once rows are valid.

THE INCIDENT. Hosted, 2026-10-26: Pooja consolidated September before
mapping its unknown names; Re-check disappeared and the held rows had no
way in but uploading the whole file again (WhatsApp of that day).

1. THE GENERAL RULE. A staged row that never became a policy can be
re-checked and consolidated whenever its batch is not closed by failure;
a row that became a policy is never re-classified.

2. ADJACENT INPUTS, each a test. A held row freed by an alias, then
consolidated (one new policy, the batch's first policy untouched); the
same batch's CONSOLIDATED, DUPLICATE and ERROR rows byte-identical after
a re-check, every Policy unchanged; a name still unknown stays held; a
consolidated batch with nothing waiting re-checks to 0 changes; a FAILED
batch and an UPLOADED one still refused; both routes. BROWSER (sandbox
copy, deleted after): consolidated July batch #9 shows Re-check to
Operations and answers "Nothing changed ... 86 rows still held".

3. THE SAME VALUE ELSEWHERE. One classifier (_resolve_and_dedup) for
staging, re-check and both batch states; the in-batch de-dup index and the
policy table guard a freed row exactly as at staging; consolidate_batch's
re-list and insert guards run again on the second consolidate.

4. SURVIVES REGENERATION. Nothing is stored beyond the row's status; a
later re-check re-derives it.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? It holds: a freed row is
only a VALID staged row until consolidated, a duplicate or conflict is
re-detected at consolidation, and a new policy is priced only by the
next calculation run and its four approvals.

RED PROOF: reverting ingestion.py alone fails tests_recheck_after.
Verified by scripts/fix_proof.py, 2026-10-26.

## 2026-10-26 (s114 follow-on 6) - PARTNER-CODE-NAME-1: "<name> (<code>)" resolves when both halves name one partner

FILES: backend/core/ingestion.py, backend/core/tests_partner_code_name.py

TOUCHED: resolve_partner_detail - after the exact name and the alias, a
spelling "<name> (<code>)" resolves (basis 'name_code') only when the
bracket is a partner's own partner_code (case-insensitive) AND the name
before it is that same partner's name or alias. vendor_sync imports the
same function; its code-first match is unchanged.

THE INCIDENT. Hosted, 2026-10-26: the client's September policy file
wrote partners the way Concord's own picker shows them ("Prithvi Money
IMF Pvt. Ltd (Prithvi)" 9 rows, "Insurance JITO (VICTRY)" 5 rows); every
row held as an unknown name and needed an alias per spelling.

1. THE GENERAL RULE. A partner is named once, by a spelling the master
knows; "<name> (<code>)" is known only when name and code agree.

2. ADJACENT INPUTS, each a test. Name + own code; an alias + own code;
case and spacing; no space before the bracket; one partner's name beside
another's code (unresolved); an unknown code; an unknown name; a bare
"(CODE)"; a partner with no code; an exact name or a stored alias still
wins first; staged end to end (VALID with the partner / HELD "Unresolved
partner").

3. THE SAME VALUE ELSEWHERE. One resolver for staging, re-check and the
vendor sync (DR-3). The in-house guard is untouched: "Tirupati (SIBL)"
is not the name of the partner carrying SIBL, so it stays held.

4. SURVIVES REGENERATION. Nothing is stored; no alias is written. Every
re-check derives it again from the master.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? It holds: a spelling that
does not match both halves stays HELD as before; a resolved row is a
staged VALID row priced only by the next calculation run and its four
approvals.

RED PROOF: reverting ingestion.py alone fails tests_partner_code_name.
Verified by scripts/fix_proof.py, 2026-10-26.

## 2026-10-26 (s114 follow-on 7) - PARTNER-FIX-1: a messy partner is put right on the screen

FILES: backend/core/partners.py, backend/core/views.py, backend/core/urls.py, backend/core/tests_partner_fix.py

TOUCHED: create_partner refuses a code with brackets or spaces (naming the
bare code), a code another partner holds case-insensitively, and a
look-alike of an existing partner (company suffix spelled out, a trailing
"(CODE)" dropped, or the bracket being another partner's code) unless
confirm_new is a real True. New: set_partner_identity (rename through
rename_partner, which keeps the old name as an alias; code set or
cleared, audited) and merge_partner (staged rows, policies, aliases and
vendor rows move to the partner kept; the duplicate's name becomes an
alias; the duplicate is deleted; audited with every policy number).
Endpoints: partners/<pk>/identity/, partners/<pk>/merge/ (GET plan, POST
merge), partners/lookalike/.

THE INCIDENT. Hosted, 2026-10-26 13:58-14:25: Create partner was used for
September's new names: codes typed "(HOOG)", "(Shubham)", "(BSFIN)"; HOOG
created twice; "Ezymoneydeals Capital Pvt Ltd" created beside the existing
"Ezymoneydeals Capital Private Limited" (EZYMONEY). No screen route could
fix any of it; the next portal pull would have minted three more.

1. THE GENERAL RULE. One firm, one partner row, one code; the code is the
portal's, alone. A correction never orphans a spelling, and money already
done on a partner never moves between books.

2. ADJACENT INPUTS, each a test. Codes "(HOOG)", "HO OG", "[HOOG]",
"{HOOG}", "HOOG)" refused; trimmed code stored; "hoog" vs "HOOG" clash.
Look-alike: "Pvt Ltd" / "Pvt. Ltd." / "Private Limited" / trailing "(EZY)"
share a key, "Ezymoney Capital" does not; an alias counts; "Name (CODE)"
finds the code holder; confirm_new 'true' (a string) does not count.
Identity: rename + code together (old name resolves by alias), a bracketed
code corrected makes "Name (CODE)" rows resolve, a held code refused,
'' clears and None leaves, a bad code with a good name writes nothing.
Merge: rows, policies, aliases move and the duplicate is gone (audited);
refused with a commission record, with a slab assignment (generic
relation sweep), into itself, with an unpaid partner on either side; the
plan writes nothing. API: Viewer refused both writes; Operations merges.
BROWSER (a copy of hosted's 14:30 data, deleted after): HOOG's code fixed
on the drawer, the HOOG duplicate merged (2 staged rows moved, its
spelling now an alias), Ezymoneydeals flagged as EZYMONEY's look-alike.

3. THE SAME VALUE ELSEWHERE. One code rule (_validate_partner_code) for
create and edit; one code-holder lookup (case-insensitive, as the
"Name (CODE)" resolver reads); the rename is rename_partner (s97), not a
second copy. The merge's blocker sweep walks Partner._meta.related_objects,
so a relation added later refuses a merge until it is listed as movable.

4. SURVIVES REGENERATION. A merged spelling is a stored alias; a re-check
or a later upload resolves it to the partner kept.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? It holds: a merge is refused
once any record, approval, payout batch, recovery, adjustment, document
or slab assignment exists on the duplicate, and a moved policy is priced
only by the next calculation run under the kept partner's commercials,
which the merge plan states before the press.

RED PROOF: reverting partners.py alone fails tests_partner_fix.
Verified by scripts/fix_proof.py, 2026-10-26.

## 2026-10-26 (s114 follow-on 7) - IN-HOUSE-TAG-1: BeyondSure's own business reads In-house, not Held

FILES: backend/core/ingestion.py, backend/core/serializers.py, backend/core/tests_inhouse_tag.py, backend/core/tests_ingestion_month.py, backend/core/tests_master_onboarding.py

TOUCHED: a row whose partner is in-house (inhouse_entities) stays HELD
with no partner, exactly as before, but its reason now says "In-house
business (<entity>) - no payout ... nothing to do" instead of "add it to
the partner master". unresolved_masters lists in-house spellings apart
('in_house', with the entity); is_in_house_row / in_house_row_count feed a
per-row in_house flag and a per-batch in_house_rows count. The screen
counts them apart from Held. Three tests that compared the rollup to an
exact two-key dict were recalibrated (marked).

THE INCIDENT. Pooja, WhatsApp 2026-10-26 13:53: "Tirupati should not come
under held. It should have in house tag to it." September showed 85
Tirupati rows as held names to map - the one instruction that must never
be followed for them.

1. THE GENERAL RULE. In-house business never earns and is never a name to
map; it is said once, calmly, and kept out of every "needs attention".

2. ADJACENT INPUTS, each a test. Tirupati and an exact in-house spelling
(RAGHAV SIBL(TIRUPATI)) tagged; an unknown name still "Unresolved
partner"; a Tirupati row whose INSURER is unknown is held on the insurer,
not tagged; re-check and consolidate keep in-house rows out (no policy);
the batch detail and list carry the flag and the count.

3. THE SAME VALUE ELSEWHERE. One predicate (inhouse_entities.is_in_house)
for the refusal to create / alias / rename and for this tag.

4. SURVIVES REGENERATION. Derived on every read; a re-check rewrites the
reason.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? It holds: the status is
still HELD and the partner still unresolved, so nothing consolidates or
prices; only the words and the count changed.

RED PROOF: reverting ingestion.py alone fails tests_inhouse_tag.
Verified by scripts/fix_proof.py, 2026-10-26.

## 2026-10-26 (s114 follow-on 10) - GENERIC-SCOPE-1: a Generic statement checks only the insurers it names

FILES: backend/core/recon.py, backend/core/tests_generic_scope.py

TOUCHED: reconcile_workbook - with no layout, or a layout pinning no
insurer, the records checked are narrowed (after staging) to the insurers
the statement's rows resolved to (_insurers_in_statement, the same
rename-proof slice as scope_for_run). A pinned layout is unchanged.

THE INCIDENT. Found writing the user guide (the month-in code pass): one
insurer's file uploaded under "Generic" marked every other insurer's
record of the month NOT_FOUND, held it, and superseded its earlier
verdict. Nothing stopped it.

1. THE GENERAL RULE. A statement speaks only for the insurers it names.

2. ADJACENT INPUTS, each a test. One insurer's rows: only its record is
checked; another insurer's earlier verdict stands (latest item is still
its own run's); rows of two insurers: both checked; rows of an unknown
insurer: nothing checked; a pinned layout: unchanged. The 186 existing
recon / statement / partner tests pass unchanged.

3. THE SAME VALUE ELSEWHERE. The multi-file path already refuses
without a pinned layout (views._multi); the no-statement path scopes by
insurer itself.

4. SURVIVES REGENERATION. Derived per run from its staged rows.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? It holds: a record not
checked keeps its earlier verdict or stays "not checked against a
statement", which the pay point refuses (invoices.unreconciled_note).

RED PROOF: reverting recon.py alone fails tests_generic_scope.
Verified by scripts/fix_proof.py, 2026-10-26.

## 2026-10-26 (s114 follow-on 10) - MERGE-SLAB-1: only a live slab assignment blocks a merge, in honest words

FILES: backend/core/partners.py, backend/core/tests_generic_scope.py

TOUCHED: merge_blockers counts only non-archived slab assignments; the
refusal says the kept partner decides the slab, that there is no screen
button to remove one, and to ask Tanish. merge_partner deletes the
duplicate's archived assignments and lists them in the audit snapshot.

THE INCIDENT. Found writing the user guide: the refusal sent users to a
remove control that does not exist, and an archived (history-only)
assignment blocked every merge.

1. THE GENERAL RULE. A refusal names a way out that exists.
2. ADJACENT INPUTS, each a test. Archived only: merges, recorded; live:
refused with the new words, nothing written.
3. THE SAME VALUE ELSEWHERE. The generic relation sweep is unchanged for
every other relation.
4. SURVIVES REGENERATION. Nothing derived is stored.
5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? It holds: a live slab still
refuses; an archived one never priced anything.

RED PROOF: reverting partners.py alone fails tests_generic_scope.
Verified by scripts/fix_proof.py, 2026-10-26.

## 2026-10-29 (s115) - LONG-POLICY-WORDS-1: the long policy number error, in plain words

FILES: backend/core/ingestion.py, backend/core/tests_ingestion_u1.py

TOUCHED: the Error reason for a policy number that arrived as an Excel
NUMBER of more than 15 digits (GAP-S2d). The rule is unchanged; only the
words: Excel stored it as a number, kept 15 digits and turned the rest into
zeros, it is not the real number, long numbers are fine as text, set the
column to Text, put in the real number, upload the row again. Two tests
that checked for the upper-case word TEXT were recalibrated (marked).

THE INCIDENT. Pooja, WhatsApp: "Policy no. can be more than 15 Digit / It
should not come under the errors" - she read "floating-point precision" as
Concord refusing long policy numbers.

1. THE GENERAL RULE. A refusal says what happened and what to do, in the
user's words.
2. ADJACENT INPUTS, each a test. The float and int cases still Error with
"text" and "15"; the new test checks every plain phrase and that
"floating-point" is gone; a 15-digit number still loads.
3. THE SAME VALUE ELSEWHERE. One message, one guard
(numeric_id_precision_lost).
4. SURVIVES REGENERATION. Re-derived at every staging and re-check.
5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? It holds: the row is still
an Error and never loads; only the text changed.

RED PROOF: reverting ingestion.py alone fails tests_ingestion_u1.
Verified by scripts/fix_proof.py, 2026-10-29.

## 2026-10-30 (s115) - UNMATCHED-STMT-REPORT-1: a downloadable report of unmatched statement rows

FILES: backend/core/statement_rows.py, backend/core/reports.py, backend/core/tests_unmatched_report.py

TOUCHED: a new report (Reports, "Unmatched"): every statement row of the
month that no record took - No record matched, Could not be read,
Conflicting - with the insurer's figures, the drawer's own reason, and
where that policy number is in Concord (another month and its state, or a
policy file not loaded yet). A number a LATER upload of the month matched
is dropped. Read-only; the export is the generic report export.

THE INCIDENT. Pooja, mail 2026-10-30 item 6: unmatched statement rows were
on screen one upload at a time only, with no download.

1. THE GENERAL RULE. What a statement says that Concord did not take is
listed in one place, with where to look next.
2. ADJACENT INPUTS, each a test. Matched rows not listed; figures, result,
reason, row; in Concord under another month (and the row opens that
record); only in a file not loaded; a later matching upload removes it;
unread rows listed, total lines not; insurer filter; another month apart;
registered tab, Excel export and the API. BROWSER (sandbox copy of the July
book): 2,400 rows (2,266 Care Health - its statement lists business that
is not partner business), 40 found in the July file not loaded; 1.5 s.
3. THE SAME VALUE ELSEWHERE. Result and reason come from row_result /
rows_for - the upload drawer's own - never re-decided.
4. SURVIVES REGENERATION. Derived on every read.
5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? Neither - it is a read; it
moves no record and no money.

RED PROOF: reverting statement_rows.py or reports.py alone fails
tests_unmatched_report. Verified by scripts/fix_proof.py, 2026-10-30.

## 2026-10-31 (s115) - STMT-SEP-1: statement layouts for Chola, HDFC Life and Universal Sompo

FILES: backend/core/recon_statement_maps.py, backend/core/tests_recon_oct_layouts.py

TOUCHED: recon_statement_maps.py - three declared layouts. Written to the
database as audited rows by scripts/recon_apply_mappings.py, unchanged.

1. THE GENERAL RULE. The STMT-AUG-1 rule: a new insurer's statement gets a
declared layout the day its first file arrives, each column measured on
that file against the book, never taken from its label.

2. ADJACENT INPUTS, measured on the 31-Oct files against hosted (read-only).
Chola: 2 of 2 rows are in the September file, 'NET_PREMIUM' within Re 1.
HDFC Life: 3 of 4 policies are in the September file, 'Premium amt' equal on
2; the third differs by Rs 1,577, which the run will surface; the fourth is
a renewal premium with no book policy. Universal Sompo: 'final_Policy_No'
matches 0 of 3, 'ilpos_Policy_Number' 2 of 3, 'net_Premium' equal on both;
'gwp' is the same total on every row. Max Life: 0 of 3 in the book, no master
insurer, NOT declared.

3. THE SAME VALUE ELSEWHERE. One constructor (build_mapping) for the dry run,
the apply and the stored row. tests_recon_postings pins that only a layout
finance has spoken for declares a posting column, and it refused HDFC Life's
here, rightly: the column came out and the guard stands.

4. SURVIVES REGENERATION. The declaration is the source; recon_apply_mappings
re-checks a stored row against it and refuses a difference.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? It holds. Reconciliation
computes no payout. A wrong column gives a mismatch or a not-found, both open
holds a person reads. The one direction that could clear a hold wrongly is
counting too much as received: Chola reads the base, and HDFC Life sums
nothing. Its two lines on one policy hold as ambiguous until finance says
both count, the state Tata AIG sat in before D-76.

RED PROOF: reverting recon_statement_maps.py alone fails
tests_recon_oct_layouts (no such layouts). Verified by scripts/fix_proof.py,
2026-10-31.

## 2026-11-04 (s115) - RECON-RANGE-1: an out-of-range statement amount is not stored

FILES: backend/core/recon.py, backend/core/tests_recon.py

TOUCHED: recon.py `_classify_mis_cell` - the range check. Found and first
fixed on the mysql-copy branch (MYSQL-COPY-1); both files are taken from that
branch byte for byte, so main and the copy stay identical here.

1. THE GENERAL RULE. A value is stored only if its column can hold it. A
row that fails a check is still saved, as an ERROR, so everything it saves
must fit; what does not fit stays in the reason and the raw cells.

2. ADJACENT INPUTS, measured by tests_recon on MySQL 8.1.0 and on SQLite,
2026-11-04 (PostgreSQL enforces the same numeric(14,2) limit; not run here).
Commission 999999999999999.99 with premium 1000.00: ERROR, commission empty,
premium 1000.00 kept. Premium -999999999999999.99 with commission 10.00:
ERROR, premium empty, commission kept. Both 1E12 (one past the limit):
ERROR, both empty, the reason names premium. Both at the limit
(999999999999.99 / -999999999999.99): stored as they are, not an ERROR.
Unparseable amounts: unchanged (ERROR, values None as before). Before the
fix every out-of-range row was stored with its amount, which PostgreSQL and
MySQL refuse, so the whole upload failed.

3. THE SAME VALUE ELSEWHERE. statement_rows reads the value back from the
reason text (`Amount ... out of range ...: <value>.`), whose format is
unchanged. The stored amounts feed the duplicate key and reconcile only for
UNMATCHED rows, never for an ERROR row.

4. SURVIVES REGENERATION. Re-staging a run clears and re-classifies every
row through the same function.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? It holds. The row is an
ERROR either way and reconciles nothing; the only change is that the upload
no longer fails on PostgreSQL. An empty amount on an ERROR row moves no
money.

RED PROOF: reverting recon.py alone fails
tests_recon.AmountRangeTests.test_an_oversized_amount_is_not_stored_in_its_column
(the oversized commission is stored). Verified by scripts/fix_proof.py.


## 2026-11-20 (s115) - XLS-XLSB-1: insurer statements in legacy .xls and .xlsb are read

FILES: backend/core/misbinary.py, backend/core/misfile.py, backend/core/recon.py, backend/core/tests_misbinary.py

TOUCHED: misbinary.py (new: rows of a legacy .xls by xlrd, of an .xlsb by
pyxlsb's record stream); misfile.sniff_kind (a ZIP carrying the binary
workbook part is KIND_XLSB, not KIND_XLSX); recon.parse_mis_workbook (the
OLE2 refusal becomes a read; .xlsb routed). Everything after the rows is
the one existing pipeline, untouched. D-91.

1. THE GENERAL RULE. The container a statement arrives in must not change
what reconciliation sees. A workbook saved as .xlsx, .xls or .xlsb yields
the same rows, value and type.

2. ADJACENT INPUTS, measured 2026-11-20. One synthetic workbook written by
Excel and saved three ways (tests_misbinary): .xls identical to .xlsx on
every cell of both sheets; .xlsb identical but for 5 date cells, which
arrive as serial numbers. Its cases: a policy number typed as a NUMBER
(9876543210 - an int from all three; before the int rule the old formats
gave 9876543210.0, a different key); leading zeros and kept spaces as
text; float noise; negatives; whole numbers either side of 1e16 (measured
on Excel: plain digits up to 9999999999999990, "1E+16" from there on);
booleans; #N/A and #DIV/0!; a TEXT cell reading "0x2a" (pyxlsb's public
rows() cannot tell it from an error cell - the reason the record stream is
walked); a blank row; a banner above the header; a second sheet. The six
real statements held locally (Shriram x2, Manipal Cigna x2, Go Digit x2),
each against its Excel save through its own declared layout: IDENTICAL,
every row. Raw cell compare on those: the four .xls identical on every
cell; Go Digit differs in dates and in one unmapped column whose text ends
in a carriage return (the .xlsx reader shows it as _x000D_).

3. THE SAME VALUE ELSEWHERE. One reader per container, one router
(parse_mis_workbook). The dry run, the import and reconcile_workbook all go
through it. Policy files (ingestion) and rate books (grids) keep their own
openpyxl-only readers and are not changed.

4. SURVIVES REGENERATION. Nothing is stored about the container; a
re-upload re-reads. The two libraries are pinned exactly and
tests_misbinary fails on any other version, so an upgrade cannot change
the reading unseen.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? It holds. Reconciliation
pays nothing: a wrong premium or commission read from a statement shows as
a MISMATCH or NOT FOUND, both holds a person reads. The direction that
could clear a hold wrongly is reading a figure that happens to equal the
book's - excluded for the real files by the identical-rows measurement. A
file that cannot be read in full is refused whole; a partly read sheet is
never returned.

RED PROOF: reverting recon.py alone fails tests_misbinary (the old formats
are refused again); reverting misfile.py alone fails
SniffTests.test_each_container_is_told_apart_by_its_bytes; removing
misbinary.py fails the module's import. Verified by scripts/fix_proof.py.

## 2026-12-07 (s115) - UPLOAD-WITHDRAW-2: a calculated upload can be withdrawn and replaced

FILES: backend/core/batch_retire.py, backend/core/management/commands/retire_ingestion_batch.py, backend/core/views.py, backend/core/tests_batch_retire.py, backend/core/tests_retire_batch.py

TOUCHED: batch_retire.blockers (a payout nobody acted on is no longer a
blocker; cancellations and confirmed facts are; the statement refusal names
the upload to withdraw first); batch_retire.retire (deletes those payouts
first, keeps each on the audit row); outlook and the endpoint answer how
many payouts go. Pooja, 2026-12-07: October could not be replaced once it
was calculated.

1. THE GENERAL RULE. An upload may be withdrawn while only the machine has
worked on its policies; any act of a person on them keeps it.

2. ADJACENT INPUTS, measured by the tests (tests_batch_retire,
tests_retire_batch): CALCULATED goes; HOLD goes; sent for approval keeps;
APPROVED keeps; REJECTED keeps; on a payout advice keeps; a held part keeps;
a cancellation keeps; a confirmed fact (ZERO_CONFIRMED) keeps; a
`concord:` key that is not a confirmed fact goes; an approval row keeps; a
released-hold trigger keeps; a statement item keeps and names the upload; a
matched statement row alone keeps and names it; after that statement is
withdrawn the upload goes.

3. THE SAME VALUE ELSEWHERE. One body: the command and the Closure screen
both call batch_retire (pinned by OneBodyTwoCallers). Statement withdraw is
unchanged and is the named way through a statement check; it is never
called from here, because a statement covers every policy of its insurer in
the month, not only this upload's.

4. SURVIVES REGENERATION. Nothing new is stored. The next calculation on
the replacement file makes the payouts again through the same engine, and
re-uploaded statements check them again.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? It holds. Removing a payout
pays nothing; the next calculation makes it again or holds it. A link the
belts miss is a PROTECT foreign key (approval, payout hold, cancellation,
statement item), which refuses the delete inside one transaction: nothing
written. Every removed payout's policy number, status and net payable stay
on the audit row.

RED PROOF: reverting batch_retire.py alone fails the calculated-upload
tests (the old rule refuses); verified by scripts/fix_proof.py.

## 2026-12-14 (s116) - VOLUME-GRIDS-1: a grid cell can be keyed on the partner's commitment slab

FILES: backend/core/rate_resolver.py, backend/core/volume_slabs.py, backend/core/volume_views.py, backend/core/grid_slab_specs.py, backend/core/models.py, backend/core/urls.py, backend/core/users.py, backend/core/tests_volume_slabs.py, backend/core/tests_volume_api.py, backend/core/tests_grid_slab_specs.py

TOUCHED: rate_resolver._raw_input and _derive_dimension (a dimension whose
source is `commitment_slab` asks volume_slabs for the policy's slab; a new
_derive_commitment_slab carries the reason and what was measured); the
engine's frozen region is untouched (freeze_region PASS). New:
volume_slabs (the slab and the conditions), VolumeConfig and
PartnerSlab.is_volume (migration 0055), the Volume Slabs API and screen,
grid_slab_specs. Pooja, 2026-12-14 (D-97): the slab is the partner's fresh
net premium with each insurer in the month. Our choices: D-98.

1. THE GENERAL RULE. A grid cell keyed on a commitment slab is read only
when the partner's slab with that insurer for that month is known from
the month's own uploads and the dated settings; when it is not known, a
cell that needs it is not read.

2. ADJACENT INPUTS, measured by the tests (tests_volume_slabs,
tests_grid_slab_specs): fresh at a floor earns that slab, one paisa under
does not; each insurer alone (two insurers in one grid row get their own
slabs); spelling noise in the insurer name is one insurer; portability,
renewal and code change do not count; a cancelled policy and another
month's upload do not count; an unsure plan type that could change the
slab leaves it unknown, one that could not changes nothing; an unset
setting, a setting dated later, floors that do not rise: unknown; exactly
the share asked is met; a missed health or motor share: unknown; a Pocket
share above 0: unknown; mix missed both ways: No commitment; mix reading
two ways: unknown; a line that earned No commitment is read there
whatever the mix; a renewal on a volume grid prices with the slab
unknown; a partner on a plain slab never reads the month; a policy with
no upload has no month: unknown; a slab token outside the vocabulary:
hold. Unknown is a HOLD on the fresh policy in every case.

3. THE SAME VALUE ELSEWHERE. One body: the resolver and the Volume Slabs
screen both read volume_slabs (slab_for_policy and month_view build on
the same _build). The slab tokens are models.CommitmentSlab everywhere:
the dimension vocabulary, the book columns, the resolver, the screen
labels (pinned by test_slab_tokens_are_the_single_source). The dimension
name is volume_slabs.DIMENSION in the resolver and in the book specs.
Fresh is normalize's canonical FRESH, the same reading the business-type
dimension uses.

4. SURVIVES REGENERATION. Nothing is stored: the slab is worked out at
every read, so a withdrawn or replaced upload, a cancellation or a new
setting changes it at once and the next calculation prices with it. A
new month reads the latest setting on or before it. A new month's grid
load carries the dimension with the book. A record already calculated
keeps the slab it was priced at on its provenance until it is
recalculated, as every other input does.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? It holds, with one named
exception. Every unknown (settings, share, mix disagreement, unsure
policy, no month) is an underivable dimension, so the cell is blocked and
the policy holds with the reason. The exception: a slab worked out too
high or too low would pay a real cell. It is bounded by what the screen
shows before the run (fresh premium, the floor, the slab, per insurer),
by the provenance on every record (what was measured and the slab read),
and by the fact that nothing is loaded: no partner is on a volume grid
and no slab cell is active until the books are approved and loaded.

RED PROOF: reverting rate_resolver.py alone fails ResolverTests (the slab
cell is never matched) and SlabSheetThroughTheLoaderTests; verified by
scripts/fix_proof.py.

## 2026-12-14 (s116) - GRID-HIDDEN-1: a value the sheet does not show is never loaded

FILES: backend/core/grid_loader.py, backend/core/tests_grid_hidden_cells.py

TOUCHED: grid_loader.parse_block (a rate cell or an insurer-list cell on
a hidden row, a hidden column, or a row / column collapsed under one unit
is a BLOCKING `cell_not_shown` finding and is not parsed); new
sheet_shown_state and not_shown_reason; stats gain not_shown_cells.
Found 2026-12-14: the 85% volume health sheet keeps three superseded
insurer rows and both fresh columns hidden, and two asks went to the
client on them.

1. THE GENERAL RULE. The loader takes a value from a book only when the
sheet shows the cell it is in.

2. ADJACENT INPUTS, measured by the tests (tests_grid_hidden_cells): a
hidden row refuses its rates and its insurer list; a hidden column
refuses; a column of width 0.09 with no hidden flag refuses; a hidden
span D:F covers every column in it; a row of height 0.5 refuses; a cell
hidden both ways names both; an empty or dash cell on a hidden row is
nothing to refuse; a narrow column (width 4) and a short row (height 12)
are read; hidden rows and columns outside the book shape change nothing;
a block with a refused cell cannot become a draft (no version, no cell
written). On the real 85% volume health sheet: E7 is read (shown 12),
E10, E13, G7, G10, G13 are refused. On all nine declared books (July,
May-June, April, May-June motor, the two slab books): zero refusals, so
no load that was blessed changes.

3. THE SAME VALUE ELSEWHERE. One reader: parse_block is the only place a
book cell becomes a rate or a membership entry. parse_book, the Grid
Loads screen (grid_month_load), grid_dryrun_lint and grid_load_books all
go through it. A hidden SHEET is a different matter and is unchanged: it
is read and reported (Life_Regular is real content).

4. SURVIVES REGENERATION. Nothing is stored. The check runs at every
parse, so a new month's book is checked when it is staged. A book
re-saved with a row unhidden has a new md5 and needs its pin re-taken,
as any changed book does.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? It holds. Too strict (a
real rate on a row hidden on purpose): the block refuses to load and
names the cell; nothing is priced from it. Too lax (a way of hiding it
does not know, such as white text): the cell loads as it did before this
change, still under the anchors and the cell-by-cell proof. It adds
refusals and removes none.

RED PROOF: reverting grid_loader.py alone fails tests_grid_hidden_cells;
verified by scripts/fix_proof.py.

## 2026-12-15 (s116) - VOLUME-NAMES-1: canonical insurer names reach the volume grid's own rows

FILES: backend/core/grid_name_maps.py, backend/core/management/commands/map_grid_names.py, backend/core/tests_grid_volume_names.py

TOUCHED: grid_name_maps gains 46 declared pairs for the table
`health_volume_row` (20 plain, 5 HDFC, 21 Personal Accident),
VOLUME_ROW_TABLE, OPTIONAL_TABLES, VOLUME_HEALTH_LABELS and VOLUME_PAIRS.
map_grid_names skips, out loud, the pairs of an OPTIONAL table that is
not in force for the month. No existing pair, table or token changes.

1. THE GENERAL RULE. A policy carries the master's canonical insurer
name; each grid lists insurers in its own spelling and its own rows. A
declared pair joins the canonical name to the row THAT grid lists the
insurer in. The volume grid has its own table, so it has its own pairs.

2. ADJACENT INPUTS, measured by tests_grid_volume_names on the client's
two health files (test database only):

| Policy | Result |
|---|---|
| Tata AIG renewal | 12 |
| Niva Bupa renewal, 10 lakh and above / below | 13 / 10 |
| Raheja renewal (moved to the Manipal row) | 12 |
| Manipal fresh below 10 lakh, No Commitment / Rs 2 lakh | 23.2 / 26.7 |
| Manipal fresh 10 lakh and above, No Commitment / Rs 2 lakh | 29.0 / 33.4 |
| Care portability | 0, as shown |
| HDFC renewal, not deductible | 3 |
| HDFC renewal, plan marked deductible | HOLD |
| HDFC fresh, no plan name | HOLD (the rows disagree) |
| HDFC fresh, OPTIMA SECURE PLUS / My-Health Medisure | 21.0 / 17.0 |
| Care PA renewal | 12 |
| Care PA fresh | HOLD (no shown cell, G13) |
| National (a PSU age row) | HOLD, no entry |
| Chola (no health canonical name in the master) | not declared, HOLD |

Static: every pair's row is the row the tracked label lists that
spelling in; every standard health insurer but the PSU block has a
volume pair; the only extra is IndusInd, which the cluster row names.

3. THE SAME VALUE ELSEWHERE. The pair list has three readers:
map_grid_names (applies), check_alias_declarations and the preship gate
(compare live aliases to it; more declarations only widen what is
vouched for). The HDFC pairs are generated from the standard HDFC
tuples, so the two tables cannot drift. The act scripts that filter the
list do so by table or by a 'D-NN' provenance prefix; the one that
filtered by insurer only (s101_rate_acts) is now scoped to its table.

4. SURVIVES REGENERATION. The pairs are declared, so every month's
map_grid_names run replays them onto that month's table. In a month
with no volume grid the table is absent and they are skipped with a
printed line; when the grid is loaded the same run applies them.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? A missing pair holds
(no membership entry). A wrong ROW would pay that row's rate - which is
why every row comes from the tracked labels by test, the HDFC rows are
copied by rule and not retyped, and nothing is declared for an insurer
whose row needs a reading we do not have (PSU age, Chola). A skipped
table writes nothing.

RED PROOF: reverting grid_name_maps.py alone, or map_grid_names.py
alone, fails tests_grid_volume_names; verified by scripts/fix_proof.py.

## 2026-12-15 (s116) - VOLUME-LOAD-1: the volume grids load from the Grid Loads screen

FILES: backend/core/grid_loader.py, backend/core/grid_slab_specs.py, backend/core/grid_name_maps.py, backend/core/grid_membership.py, backend/core/grid_month_load.py, backend/core/management/commands/map_grid_names.py, backend/core/models.py, backend/core/views.py, backend/core/migrations/0056_grid_load_books.py, backend/core/tests_grid_volume_load.py, backend/core/tests_grid_volume_names.py, backend/core/tests_grid_slab_specs.py

TOUCHED: grid_loader gains `strip_list_prefix` and a membership option
`strip_prefix` (a list cell that starts with a label, "CAT A - ..."),
refused as `membership_prefix_missing` when the label is not there.
grid_slab_specs: the motor slab block reads its two insurer lists from
C4 / H4 into the table `motor_volume_category`; the health PSU line is
ONE row token `VROW_SBI_NI_UNITED` keyed on `age_sa_band`, as the
standard grid keys it; VOLUME_SLAB and VOLUME_SHAPES declare the grid
type and its three layouts. grid_name_maps: 17 motor pairs and the PSU
pairs for the volume tables. grid_membership: `classify_pairs` /
`apply_plan`, the two passes map_grid_names already ran, moved so the
screen can run the same ones. grid_month_load: a layout may take
several files (`GridLoadBook` pins files 2 and on); a joined layout is
parsed by grid_join into one block; a grid type in SLAB_SEEDS is made
on its first stage; the DRAFT step applies the declared names to the
tables it loaded. views: the upload takes `file_2` ... No engine line,
no resolver line, no existing shape, pair or token changes.

1. THE GENERAL RULE. A grid is loaded only by a person on the screen,
only from the files they uploaded, and only what the sheet shows. Every
name a policy can carry must reach the row the sheet lists it in, or
the policy holds. A grid read from two files is one grid: both files
are pinned, both are re-read at the DRAFT step, and a disagreement
between them refuses the load.

2. ADJACENT INPUTS, measured on the client's four files through the
real endpoints (tests_grid_volume_load, test database only):

| Case | Result |
|---|---|
| Health: slab file + volume file | LINTED, 140 cells, one version |
| Health: one file only | 400, "takes 2 file(s)", nothing created |
| Health: the files the wrong way round | REFUSED, no bytes kept |
| Halves that list an insurer differently | REFUSED, join_membership_conflict |
| Motor slab file | 120 cells; activation needs the motor second key |
| Life (volume file) | 216 cells |
| The standard 85% book under a volume layout | REFUSED |
| A second file whose bytes moved after the lint | draft 400, "file 2" |
| Manipal fresh below 10 lakh, No Commitment | 23.2 |
| Tata AIG renewal | 12 |
| Tata AIG private car, OD, No Commitment / Rs 2 lakh | 18.0 / 20.7 |
| National renewal, age 40 / 50 / 65 at 10 lakh and above | 7 / 6 / 3 |
| National renewal below 10 lakh, any age | 3 |
| National, age blank or exactly 60, 10 lakh and above | HOLD |
| National fresh, 10 lakh and above, by age | 15 / 9 / 3 |
| National fresh below 10 lakh | HOLD (the sheet prints two figures) |
| A motor insurer on neither list | HOLD |
| A declared name the book cannot take | none applied, draft stands, named |

3. THE SAME VALUE ELSEWHERE. The two-pass name apply has two callers
now - map_grid_names and the DRAFT step - and one implementation
(grid_membership). The shape list has one reader for the screen
(`grid_month_load.offered_shapes`); `grid_parse_specs.DECLARED_SHAPES`
and REAL_BOOKS are untouched, so the pinned real-book loads and the
dry-run lint see exactly what they saw. The PSU band tokens are the
standard grid's own (`health_age_band`), not a second list. The motor
insurer lists are tracked text checked against the sheet's own cells at
parse time (anchors), so a re-issued file with a different list refuses.

4. SURVIVES REGENERATION. Everything is declared data replayed at each
load: the shapes, the grid type, the names. A new month is a new
upload of the same layouts; its tables are made by that draft and the
declared names go on in the same act. Abandon archives the tables the
draft made (names with them) and drops every pinned file.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? Holds, with two
exceptions looked at directly. (a) A wrong name-to-row pair would pay
that row's rate: every motor pair is checked by test against the list
the sheet puts that insurer in, and the PSU pair is generated from the
standard grid's own pair, not retyped. Insurers whose list or row we
cannot read off a sheet are not declared (Reliance, United and Chola
for motor; SBI, New India, United and Chola for health) and hold.
(b) Names applied at the DRAFT step go live with the month's table, as
the book's own spellings already did; a refused name applies none and
is shown on the load, and the grid still cannot price until a Finance
or Admin user activates it - which is where the client's own approval
sits.

## 2026-12-15 (s116) - VOLUME-LOAD-2: a volume file may not change what the standard grids read

FILES: backend/core/grid_month_load.py, backend/core/grid_slab_specs.py, backend/core/tests_grid_volume_load.py

TOUCHED: the three volume layouts carry `keeps_shared_tables`. For such
a layout the DRAFT step compares every insurer list and band it made
for the month with the same list or band of the month before
(`_refuse_shared_change`), after the declared names went on. Any
difference, or any entry it added to a list already loaded for the
month, raises: the draft rolls back whole and the load stays LINTED.
The volume grid type also lists after the standard ones (`ordering`).
No standard layout, no resolver line, no engine line changes.

1. THE GENERAL RULE. Insurer lists and bands are picked by MONTH, for
every grid type. A file that is only about volume partners must not be
able to move a list the 70% and 85% partners are priced from.

2. ADJACENT INPUTS (tests_grid_volume_load):

| Case | Result |
|---|---|
| Volume health, motor, life for November after the real July 85% book | all three load; life plan list, sa_band and ppt_band equal July's, entry for entry |
| The same, with one extra plan on July's life list | life draft 400, names the list, no version |
| Synthetic: the month before has one more entry | 400, nothing loaded, no name added, batch still LINTED |
| Synthetic: the month before has the same list | loads |
| Synthetic: an unmarked (standard) layout with a different list | loads, as before |
| A list only the volume grid uses (no earlier month) | loads |

3. THE SAME VALUE ELSEWHERE. The month-pick is in the resolver and is
not touched. The lint's existing "not carried" warning stays for the
standard layouts, where a new month's book IS the truth. The check
reads the rows as stored, so it cannot drift from what the resolver
would read.

4. SURVIVES REGENERATION. It runs inside every volume draft, on the
database as it stands then; nothing is cached or precomputed.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? It holds: the failure
mode of this check is a refused load with the reason, never a loaded
one. Without it a volume life file could have re-priced standard
partners' life policies from its month on with only a warning line.

## 2026-12-16 (s117) - VOLUME-RULES-1: Pooja's answers on the volume grid conditions (D-105)

FILES: backend/core/volume_slabs.py, backend/core/rate_resolver.py, backend/core/grid_slab_specs.py, backend/core/tests_volume_slabs.py, backend/core/tests_grid_volume_load.py

TOUCHED: three holds replaced by her answers of 2026-12-16 (seam (a)
go: Tanish, "Yes, build them", same session). (1) A missed 20% health
or motor share reads every slab line of the partner at No commitment
instead of holding (`_build`). (2) The 30:70 fresh mix is read on the
whole health book only; the per-insurer reading and `_both` are gone.
(3) A volume grid type with no ACTIVE grid of its own for Life, SME or
Travel reads its declared base grid type (`grid_slab_specs.
BASE_SLAB_CODES`, VOL_85 -> TYPE_2) through
`volume_slabs.base_grid_slab`; the resolver records `grid_from`. The
engine and its frozen region are not touched.

1. THE GENERAL RULE. A volume condition that is MISSED takes the slab
uplift away and nothing more; a condition that cannot be MEASURED holds.
The mix belongs to the partner's health book, like the shares belong to
the partner's book. A volume grid type changes only health fresh and
motor; any other line is the same-share standard grid's.

2. ADJACENT INPUTS (tests_volume_slabs, all measured):

| Case | Result |
|---|---|
| Motor share 16.7%, health line earned Rs 2 lakh | paid No commitment, reason names the motor share |
| Same, the motor line that earned nothing | No commitment, with the reason |
| Health share 10%, motor line earned Rs 5 lakh | motor line No commitment (the share is the partner's) |
| Pocket share set above 0 and motor missed | still HOLDS (unmeasurable beats missed) |
| Book 65% fresh, one insurer 25% | that insurer keeps Rs 2 lakh |
| Book 25% fresh, one insurer 100% | that insurer No commitment |
| Book mix straddles 30% on unsure premium | HOLDS, "cannot be settled" |
| Missed share, resolver | prices at the No commitment cell (29), reason in the record |
| Missed share, the production run on a screen-loaded grid (tests_grid_volume_load) | CALCULATED at 29, less than the balanced partner's 33.4 on the same premium |
| Volume SME / Travel / Life, no volume grid | 85% grid's cell, `grid_from` TYPE_2, the 85% version id |
| Volume SME with its own volume grid | its own grid, no `grid_from` |
| Volume health or motor, no volume grid, 85% grid present | HOLDS (VERSION), never falls back |
| Base pays 70% | HOLDS, "must be the same share" |
| Base deactivated / itself volume / missing | HOLDS, each named |
| Base has no grid for the product | HOLDS naming the base |
| Plain slab with no SME grid | HOLDS as before, no base read |

3. THE SAME VALUE ELSEWHERE. `line.paid` / `paid_reason` are read by the
resolver (`slab_for_policy`) and by the Volume Slabs screen
(`month_view`) from the same `_build`, so the screen shows the same
No commitment and reason the run prices at. The base grid is used only
inside `resolve_rate` STEP 1; every reader of a priced record's grid
(`payouts` grid label, the quote API's provenance) reads
`applied['version']`, which is the 85% version actually used. The grid
catalog lists versions per slab and is unchanged: it shows the TYPE_2
version as resolving, which is what prices.

4. SURVIVES REGENERATION. Nothing is stored: the position is measured
live each run, and the base version is picked by month like any other.
A new month's 85% SME grid is picked up as soon as it is ACTIVE. If
TYPE_2 is ever re-coded or re-shared, the base check holds every
fallback policy with the reason.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? (1) and (2) now PAY the
No commitment rate on a miss - that is her answer, word for word, and
No commitment is the lowest rate the grid offers, so an error here can
only under-pay the uplift, never over-pay it; an unmeasurable condition
still holds. (3) a wrong base would pay a wrong rate, so the base must be
active, non-volume and the same share as the volume grid type or the
policy holds; health and motor never fall back, so a missing volume grid
cannot be priced at the 85% rate.

## 2026-12-16 (s117) - REL-DRAWER-1: a reconciliation hold could not be released from the record drawer

FILES: backend/core/views.py, backend/core/tests_api_payouts.py, frontend/src/api/types.ts, frontend/src/screens/master-payout/PayoutDrawer.tsx, frontend/src/screens/master-payout/ReleaseHoldDialog.tsx, frontend/src/screens/master-payout/MasterPayout.tsx

TOUCHED: Pooja (Admin, production) opened a record held for out>=in
in the Master Payout drawer and found no release and no approve. The
release existed only on the Reconcile hold queue; sending for approval
only as a bulk tick on the sheet. The drawer payload now carries
`recon_release` ({item_id} when the latest reconciliation item is OPEN
and recon.can_release(user)) and `can_send_for_approval` (CALCULATED,
not in the chain, approvals.can_act at the first step). The drawer
offers "Release hold" (dialog, optional note) and "Send for approval",
calling the EXISTING audited endpoints; the sheet re-reads in place.
No figure, rate, hold rule or role list changes. Engine untouched.

1. THE GENERAL RULE. Where a hold is shown, the way out that this user
is allowed to take is shown with it; a user who may not sees no button.

2. ADJACENT INPUTS (DrawerReleaseAndSendTests, measured):

| Case | recon_release | can_send_for_approval |
|---|---|---|
| OPEN mismatch, Admin | {item_id} | true |
| OPEN mismatch, Finance | {item_id} | false (first step is Operations) |
| OPEN mismatch, Operations | null | true |
| OPEN mismatch, Viewer | null | false |
| Released item, Admin | null | true |
| Never reconciled, Admin | null | - |
| Calc HOLD record, Admin | - | false |
| After send, Admin | - | false (in the chain) |

3. THE SAME VALUE ELSEWHERE. Release gate: recon.can_release, the one
the release POST and the hold queue's role check use. Send gate:
approvals.can_act on APPROVAL_CHAIN[0], as the sheet's can_submit and
approvals.enqueue. "Open" is hold_state OPEN on the latest item
(payouts.latest_reconciliation), as display_status and ChainView read
it. Nothing is redeclared.

4. SURVIVES REGENERATION. The flags are derived per request from stored
state; a re-reconcile that re-opens the hold re-offers the button.

5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY? A wrong flag only shows or
hides a button. Both POSTs re-check role and state on the server and
refuse loudly; a release still needs a human click and is audited. It
moves no money by itself: the record still needs the full approval
chain before any payout.
