# SPRINT - BUILDABLE NOW (authored 2026-08-09, session 71 top-up 5)

> **EXECUTED 2026-08-09 (session 71 top-up 6).** W-0 pins written first and
> seen to FAIL on HEAD; W-1, W-2, W-3, W-6 and W-4 all landed GREEN. **W-5
> (the consolidate confirm) was NOT built** - it was marked last and
> droppable and is the only thing outstanding from this brief. Full record,
> including the two things the work found that this plan did not know, is in
> the WORKLOG s71 top-up 6 entry. In short:
>
> - **W-1** `core/zero_sweep.py` + the seventh report + `manage.py
>   zero_sweep`. No totals row on purpose (all-zero money would read as
>   "fine"); premium-at-risk lives in the note.
> - **W-2** `core/unresolved_names.py` + `core/unresolved_export.py` +
>   `manage.py unresolved_export`. Four sheets, no suggested matches, refuses
>   to write inside the repo.
> - **W-3** `core/inhouse_entities.py`, enforced at `create_partner`, at
>   `add_alias` AND in `vendor_sync` - **the last two were holes this brief
>   did not name.** Modal also warns that a new partner has no slab.
> - **W-6** `manage.py retire_ingestion_batch`, dry-run default, four
>   abort-whole belts. **Built, dry-run pasted, NOT applied.**
> - **W-4** `insurers.remove_alias` + its DELETE route.
>
> **Open question this raised, needing one line from the client:**
> "BeyondSure Private Limited" is already a partner in the master with a slab
> assigned and 17 June policies that would price. Deliberately not added to
> the in-house list - see the ledger entry.

> Executor brief. The subset of `docs/SPRINT_RUN_WEEK_READINESS_PLAN.md` that
> needs **NOBODY except us** - no client answer, no credential, no dashboard
> act, no meeting. Everything here can start the moment this brief is read.
>
> Every claim below was verified FIRST-HAND (session 71 top-up 4) against the
> cited file:line or against the proven hosted backup. This brief inherits
> that vet; it does not re-argue it.

**Why now.** Today is Sunday 2026-08-09. The client's July closure book is
expected Monday; the hard stop is Thursday 13 EOD. Everything in this brief
either (a) closes a money-safety hole that has no mechanism at all, or (b)
builds the tool an act next week will need, so that next week is execution and
not authoring.

**Standing constraints.** The engine is FROZEN (seam (a)) and nothing here
touches it. Nothing dispatches (seam (b) stays closed by construction). No
slice writes a real figure; W-6 builds a tool and deliberately does not run
it. House discipline applies throughout: RED pin first, evidence pasted after
the last edit, full preship before commit, ASCII only, and any file over 1000
lines edited by script.

**Suggested order.** W-0 -> W-1 -> W-2 -> W-3 -> W-6 -> W-4 -> W-5.
W-1 and W-2 carry the money value. W-3 is minutes. W-6 is what makes Monday
executable. W-4 and W-5 are hardening and may be dropped if time runs short -
say so out loud rather than half-doing them.

---

## W-0 - THE PINS (do first, they must FAIL on HEAD)

The house rule: a sprint starts by writing the tests that fail today, so the
GREEN at the end means something. One pin per slice:

- **W-1:** a cycle containing a CALCULATED record with a zero payout and a
  non-zero net premium; assert a sweep surfaces it. Fails today because no
  sweep exists.
- **W-2:** a staged batch where row A fails on an unknown insurer AND carries
  an unknown partner; assert the export names that PARTNER too. Fails today
  because the reason field reports one cause and nothing looks past it.
- **W-3:** `create_partner` with an in-house entity spelling; assert a LOUD
  refusal and that nothing is written. Fails today - it succeeds.
- **W-4:** add an insurer alias, remove it, assert it is gone and the removal
  is audited. Fails today - there is no `remove_alias` on insurers.
- **W-6:** the cleanup command against a batch whose policies have commission
  records; assert it REFUSES whole and deletes nothing.

---

## W-1 - THE ZERO-RATE SWEEP  [highest money value]

**The hole.** Queue S7 calls this sweep mandatory. Verified: no report, no
filter, no run-summary count exists anywhere (`grep` over reports.py,
payouts.py, calc_runs.py returns only an unrelated `ZERO` Decimal constant).
The June pass found a Care portability cell resolving to an explicit `0.0000`
-> CALCULATED with a ZERO payout, where the client actually pays 10%.

**Why it is the one that matters.** Every other failure mode routes to HOLD
and is LOUD. A zero rate pays nothing and looks *finished*. It is the only
shape that violates NO SILENT WRONG PAYOUT without tripping anything.

**Build.**
1. `backend/core/zero_sweep.py` - a read-only service. `sweep(cycle_month)`
   returns one row per CALCULATED record in the cycle whose computed
   commission is zero (or whose resolved rate is zero) while net premium is
   greater than zero: policy no, partner, insurer, product, premium, rate,
   payout, and the rate provenance already stored on the record. Totals summed
   in PYTHON, never `DB Sum()` (GAP-S1d). It must NOT import `engine.py` -
   pin that with the existing no-engine-import test pattern.
2. A **seventh report**. `reports.REPORT_META` is a declared list
   (reports.py:64-93) and the frontend picker is built from the server payload
   (`Reports.tsx:170` maps `index.reports`), so **the screen and its Excel
   export come for free** - backend only. This is the cheapest possible route
   to putting it in front of finance.
3. `manage.py zero_sweep <cycle>` for the same data on the command line, since
   the run week may be driven from either.

**Full-chain:** a new report key joins `REPORT_META`, its builder, and the
export path. No new choice set, no new role gate (reports are all-roles view).

**Seams:** none - read-only over already-computed records.
**Done when:** the pin is GREEN, the report renders, and its .xlsx loads back.

---

## W-2 - THE UNRESOLVED-NAME EXPORT, INCLUDING THE MASKED LAYER

**The hole.** Nothing produces the artifact the client has to answer.
`ingestion.unresolved_masters` (ingestion.py:642) feeds the Closure screen with
names and row counts only - no export, and **no money**. The fallback plan in
the queue depends on telling Pooja "the row count AND THE RUPEE VALUE your
sheet is blocking"; that number is computed nowhere.

**The part that is genuinely new.** A staged row records ONE reason. Where the
insurer fails first, the partner name is never evaluated, so it never appears
in any list. Measured on the real hosted batch: the visible list is 42 names /
148 rows, but **a further 192 rows are held on an insurer whose partner would
ALSO fail, across 30 more distinct partner spellings** (Tirupati 102, XLNC 32,
Bonvista, Prithvi Money, Abchlor, LEAZ9, ASHIKA, Jericho Ventures, MMPL).
Fixing insurers UNCOVERS a second wave. An export that reports only the
surfaced reason would understate the work by about half and would be quoted at
a planning meeting as if it were complete.

**Build.** `manage.py unresolved_export <batch> --out <path.xlsx>`, over a
read-only service:
- one sheet per side (INSURER, PARTNER), each row = spelling, row count,
  summed net premium, and a `masked` flag for names discovered behind another
  hold;
- a third sheet for rows that are NOT a name problem (blank/unknown product,
  missing policy number) so the client can fix the file itself;
- a headline line: N distinct names blocking M rows carrying Rs X.

Mirror the resolver exactly (`ingestion.resolve_insurer` / `resolve_partner`,
ingestion.py:93-140) rather than re-implementing matching - and re-resolve
every stored reason against the master AS IT IS NOW, because the reason text
is frozen at upload time and goes stale the moment an alias is added.

A working reference implementation already exists at
`<scratchpad>/unresolved_from_backup.py` (it produced the numbers above from
the backup). Productionising it means pointing it at the DB instead of a dump,
adding the .xlsx writer, and adding tests.

**Seams:** none - read-only. The artifact is a K-2 internal file; **sending it
is a separate human act** (seam (b) is not crossed by writing a file).
**Done when:** the pin is GREEN and the workbook loads back with the masked
names present.

---

## W-3 - THE IN-HOUSE PARTNER GUARDRAIL  [minutes, high consequence]

**The hole.** Queue S6 says in bold: never create the in-house entity
"Tirupati" - it would attach a slab and MINT payouts on the client's own
direct business. It is the largest single masked name at 102 rows. But
`PARTNER_EDIT_ROLES = (OPERATIONS, FINANCE, ADMIN)` (partners.py:23), and the
create-master modal sits on the Closure screen - exactly where an Operations
user lands while the screen tells her names are blocking her file. **The rule
is guarded by nothing but memory, on the screen most likely to break it.**

**Build.**
1. `backend/core/inhouse_entities.py` - the in-house spellings as TRACKED DATA
   with their provenance (the `source_templates.py` precedent: pure module,
   imports nothing, provenance in the docstring). Match on the normalised key
   so case and punctuation variants are covered.
2. A LOUD refusal at the `create_partner` entry point naming the reason:
   "this is BeyondSure's own direct business - its rows are recognised but not
   payable, and they hold on purpose." A refusal NARROWS what can be written,
   so it needs no new sign-off.
3. While in that flow: the audit found nothing tells the operator that a newly
   created partner has **no slab and therefore cannot be rated**. Say it in
   the modal, so a well-meant creation does not produce silently-holding rows
   and a confused hour on Wednesday.

**Seams:** none. **Done when:** the pin is GREEN and the modal wording is
visible in a browser pass.

---

## W-6 - THE BATCH-CLEANUP TOOL: BUILT NOW, RUN LATER

**Why it is here.** R-1 (the July cycle is not clean) is the sprint's only
BLOCKER, and its *execution* waits on one client answer - "was the 30-July
upload real or a test?". But the **tool** does not wait. Authoring a
destructive DB act on Monday under time pressure is exactly how a mistake
happens; authoring it today, with tests, is free.

**Build.** `manage.py retire_ingestion_batch <pk>` - DRY-RUN by default,
modelled on `retire_dev_fixtures` (the house precedent for a guarded
destructive act):
- prints the batch identity (pk, filename, cycle, template, row-status counts)
  and the exact policies it would delete, and stops;
- `--apply` requires `--confirm-filename <name>` matching the stored filename,
  so a wrong pk cannot proceed;
- **abort-whole belts, any hit = nothing written:** refuses if ANY policy in
  the batch has a `CommissionRecord`; refuses if any is inside a payout batch,
  carries an approval, or is referenced by a reconciliation item; refuses if
  the batch is not the one named;
- audited (`ingestion_batch_retired`), one transaction.

**Do NOT run it this sprint.** Running it is a seam-(c) act gated on the
client's answer. The deliverable is a tested tool plus a dry-run against a
local fixture.

**Full-chain:** a new audit action joins `audit.py`'s SCOPE docstring,
`types.ts` `AuditAction`, `auditActionMeta`, and the coverage test.

**Seams:** none while unrun. **Done when:** the pin is GREEN and a local
dry-run prints a plan without writing.

---

## W-4 - INSURER ALIAS REMOVAL (PARITY WITH PARTNERS)  [may be dropped]

**The hole.** `partners.py` has `add_alias` AND `remove_alias`;
`insurers.py` has `add_alias` only (verified: `grep -c "def remove_alias"`
returns 1 and 0). **A wrong insurer alias cannot be undone anywhere in the
product** - not by API, not by screen. With ~25 insurer spellings to map under
time pressure this week, a wrong one is a live possibility, and it would
silently route policies to the wrong insurer.

**Build.** `insurers.remove_alias`, mirroring the partner implementation
exactly (partners.py:100+): the before-snapshot in the AuditLog IS the history,
so removal is honest and reversible by re-adding, with no orphan row blocking
a future re-add. Gate on the existing `INSURER_EDIT_ROLES`. Add the route
beside the alias-add route.

**Full-chain:** `insurer_alias_removed` joins `audit.py`'s SCOPE docstring,
`types.ts` `AuditAction`, `auditActionMeta`, and its coverage test.

**Seams:** (c) shape - a master-data write route. Additive, audited, and it
only ever removes a mapping a human added.

---

## W-5 - THE CONSOLIDATE CONFIRM  [may be dropped]

**The hole.** Consolidate is a ONE-WAY DOOR: `revalidate_batch` LOUD-refuses a
CONSOLIDATED batch (ingestion.py:731-736). The button has no confirmation and
does not say how many HELD rows it will strand (Closure.tsx:624-655). It has
already stranded 339 rows once, on hosted - including 191 that WOULD resolve
today but never can.

**Build.** A confirm modal on the existing `cl-rm-` recipe, naming both
numbers: "promote N valid rows - M held rows will be left behind and this
batch can never be re-checked again." Derived logic in a pure module with
vitest, per the Closure screen's existing pattern.

**Note.** The audit's verifier argued the S5 operating instruction ("resolve
and Re-check until the rollup stops shrinking; consolidate ONCE, last") closes
the run-week risk on its own, and recovery is a re-upload rather than a client
round trip. That is fair - which is why this is last and droppable. The modal
is worth it only if W-1..W-3 and W-6 are already done.

---

## Explicitly NOT in this sprint

- **Anything needing a client answer:** the HSN/SAC and payment-terms config
  appends, the entity name on documents, the TDS question, the name sheet
  itself. All are in the readiness brief under R-4 and R-6.
- **Anything needing the hosted database:** the acts are ready; they need the
  connection string and, for R-1, her answer.
- **The grid-token mapping UI.** Resolving a name at ingestion does not make a
  row payable, and `grid_membership` has no API or screen. Building one this
  week would put new tooling on the critical path - the queue already rejected
  a bulk alias loader for exactly that reason. The command works; use it.
- **Any engine change.** Frozen, and none of the above needs one.

## Done-check for the whole sprint

```
[x] every W-0 pin written FIRST and seen to FAIL on HEAD
[x] python scripts/preship.py (full) exit 0 - summary pasted
[x] a browser pass for W-3 and the W-1 screen (W-5 was not built)
[x] W-6 dry-run pasted, and NOT applied
[x] WORKLOG session entry appended; this brief stamped EXECUTED with what
    the work found that the plan did not know
[x] no seam touched; nothing dispatched; engine byte-identical
```
