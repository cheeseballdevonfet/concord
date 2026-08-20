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
