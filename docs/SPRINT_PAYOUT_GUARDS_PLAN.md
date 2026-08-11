# SPRINT: PAYOUT LIFECYCLE GUARDS + THE PARTNER CORRECTION ROUTE

> **DONE - session 88, 2026-08-11.** The four briefed slices built RED->GREEN
> and committed separately (f876e71 slice 1, c436524 slice 2, d655322 slice 3,
> cdf8135 slice 4), plus an UNBRIEFED slice 5 - the withdraw route - added when
> the decision below made it necessary. Suite 1475 OK, full preship 6/0 on every
> commit, `engine.py` zero-line diff throughout, nothing sent, no real-DB write.
> Every UI mirror was verified in a real browser on a THROWAWAY database,
> including the withdraw loop end to end. Full record: WORKLOG session 88.
>
> **The two design decisions the checklist asked to surface, as decided:**
> 1. *Slice 1 - refuse vs supplementary run:* REFUSED, per the recommendation.
>    Supplementary runs (`run_no` > 1) stay out of scope as a finance decision,
>    and every refusal message says so. A run-2 batch existing at all now also
>    blocks a run-1 re-generate.
> 2. *Slice 2 - refuse vs require un-staging:* REFUSED, and **widened beyond
>    the brief:** REJECT is guarded alongside EDIT (it removes a record from the
>    payable scope after the batch already paid it - the same clobber from the
>    other side). APPROVE / SEND_BACK stay open.
>
>    **RE-DECIDED, session 88, on Tanish's "do whatever is recommended":** the
>    block STAYS, and **SLICE 5 removes the trap that made it questionable.**
>    Staging was TERMINAL - nothing moved a batch back from STAGED and there is
>    no un-link action - so slices 1+2 together left a record inside a staged
>    batch that could be neither corrected, killed nor re-footed BY ANY ROUTE.
>    Choosing which side of a dead end to be stuck on was the wrong question.
>    `invoices.withdraw_batch` (STAGED -> GENERATED, audited, Finance/Admin,
>    refused once a settlement is recorded) restores the loop: withdraw ->
>    correct or reject -> regenerate. Both guards release themselves, because
>    each reads the same `batch_acted_on`. Re-opening REJECT is still one tuple
>    entry (`approvals._BATCH_LOCKED_DECISIONS`) if it is ever wanted.
>
> **Owed after this sprint** (backlog, not silently dropped): a GENERATED
> batch whose member is EDITed keeps its stored totals until someone
> re-generates - deliberately allowed, but currently invisible; the fix is a
> derived stored-vs-live comparison on the invoices row/drawer. Plus a UI for
> the partner correction route (section 4 called it out of scope), and MMPL's
> real correction (section 5), which needs its own seam-(c) sign-off.
>
> **What withdraw deliberately does NOT do:** it cannot recall an advice a
> human already emailed (staging dispatches nothing, so the platform never
> knows). The confirm modal says exactly that at the point of the click,
> because the server cannot detect it and pretending otherwise would be worse
> than saying so.

> **Authored 2026-08-11 (session 87) at Tanish's instruction** ("take up both
> in a fresh new chat"). Two independent pieces of work, both in our court,
> both with NO client dependency:
>
> **A. The payout-lifecycle guards** - one FATAL and two SERIOUS defects found
> by a post-audit 6-lens hunt (NOT in the audit's own findings log; the audit
> is closed). All three are the SAME family: **money can be changed after a
> payout has already been footed, sent, or paid.**
>
> **B. The partner correction route** - closing the gap the s87 admin lockdown
> created. There is currently NO sanctioned way to correct a partner's GST /
> TDS / type. The client's answers to those exact questions are arriving NOW.
>
> **Nothing here is currently broken in production**: no real payout has ever
> been generated (0 real PayoutBatch rows, 0 Document rows, local and hosted).
> Every defect below bites on the FIRST REAL RUN. That is why it lands before
> the run, not after.

---

## 0. Read first (a fresh chat has no memory of any of this)

1. `docs/WORKLOG.md` - newest 3-4 session entries only (it is long).
2. `CLAUDE.md` - seams, rules, environment, the full-chain-propagation list.
3. `DEFINITION_OF_DONE.md` - the 5-step evidence protocol.
4. This file.

Context for the hunt findings: they were produced by a 6-lens adversarial
workflow in s87 and the FATAL one was **re-verified first-hand** before this
brief was written (evidence inline below). Re-verify every file:line anchor
yourself before building - code moves.

---

## 1. Session discipline (non-negotiable)

- **Seams - do NOT touch without a fresh recorded sign-off:**
  (a) **blessed calc logic** - `backend/core/engine.py`'s frozen compute
  region. NOTHING in this sprint edits it. Every slice is a GUARD (a refusal)
  or a READ projection - no formula, rate or rounding changes. If a fix seems
  to need an engine change, STOP.
  (b) **external sends** - nothing is dispatched.
  (c) **real commission data** - build and test on SYNTHETIC fixtures only.
  Applying MMPL's real correction (section 4) is a SEPARATE act needing its
  own explicit sign-off in the session that does it.
- **Evidence over memory:** every "done/fixed/passes" claim needs pasted
  command output produced AFTER the last edit.
- **RED -> GREEN for every behaviour change:** write the failing test FIRST,
  show it red, fix, show it green.
- **ASCII only** in authored files.
- **Large-file edit rule (IN FORCE):** any authored file over 1000 lines is
  edited by SCRIPT, never the interactive Edit tool; verify brace/paren
  balance + 0 NUL bytes + md5 + py_compile after each edit. Re-count sizes,
  do not trust these: `invoices.py` ~1166, `models.py` ~3023, `views.py`
  ~2062, `tests_invoices.py` ~1029 are all over the line.
- **Gates:** `python scripts/preship.py` (full) after every edit batch;
  commit through the pre-commit hook, never `--no-verify`.
- **Commit each slice separately** once green. If the chat gets long, STOP
  after Slice 1 - it is the one that matters most.

---

## 2. THE FATAL ONE - Slice 1: the payout batch has no lifecycle guard

### What is wrong (verified first-hand 2026-08-11, all anchors re-checked)

`invoices.generate_batch` will happily re-write a payout batch that has
ALREADY been staged, sent and paid:

- `backend/core/invoices.py` ~1042: `PayoutBatch.objects.get_or_create(
  month=cycle, partner=partner, run_no=1, ...)` - returns the EXISTING batch
  **whatever state it is in**. `run_no` is hard-pinned to 1, so a
  supplementary run is not even expressible.
- ~1049-1054: the four totals are overwritten unconditionally and
  `status` is reset to `GENERATED`. **There is no status precondition.**
- `_store_generated_document(..., supersede=True)` reaches
  `backend/core/documents.py` ~112:
  `payout_batch.documents.filter(kind=kind).delete()` - which **deletes the
  frozen bytes of the document that was actually sent**. With the default DB
  storage backend the blob IS the only copy; all that survives is a
  `document_stored` audit row carrying a sha256 with no bytes behind it.
- `backend/core/invoices.py` contains **no reference to the ledger at all** -
  so a recorded payment is never re-validated. `ledger.record_payment`
  validates `amount_paid` against the net only AT RECORD TIME, and the DB
  constraint enforces presence, not equality.

**The contrast that proves it is an oversight, not a design:** `stage_batch`
IS guarded - `invoices.py` ~1124: `if batch.status != GENERATED: raise`.
And `calc_runs.py` ~175 explicitly SKIPS a record whose `payout_batch_id` is
set, precisely to avoid moving money under a footed batch. Generate is the
one door into that state with no guard on it.

**The affordance is reachable in one click:** `can_generate` (`invoices.py`
~569-570) tests role + payable + hold_error + approval block - it does NOT
consult `batch.status`. The drawer therefore offers "Regenerate" on a staged,
paid batch.

### The failure, concretely

1. Finance generates partner P's July batch: net Rs 184,813.55, two frozen
   documents stored.
2. Stage -> `STAGED`. The advice is emailed. NEFT goes out. Finance records
   the payment: `PAID`, 184,813.55, with a UTR.
3. Next day a held policy for P frees up (a name mapping is fixed, a recon
   hold is released, a late approval lands) - the ordinary run-week loop.
4. Someone presses **Regenerate**. Totals become Rs 212,000.00, status drops
   back to `GENERATED`, the emailed advice's bytes are deleted, and the batch
   vanishes from the send log (which filters on `STAGED`).
5. The ledger row now reads **net 212,000.00 | PAID | 184,813.55** and is
   counted as fully settled. **Nothing anywhere flags the Rs 27,186.45 still
   owed**, and the UI's payment track is read-only once PAID, so there is no
   route to record the balance.

The mirror case is worse: if the re-generate LOWERS the net (a member is
rejected out of scope), `amount_paid > total_net_payable` persists silently -
a concealed OVER-payment reported as settled.

### The fix (the design decision this slice must make)

**Recommendation: REFUSE, loudly.** `generate_batch` must reject a re-generate
when the existing batch is beyond `GENERATED` (i.e. `STAGED`, or any status
that means it left the building) **or** when a `PaymentLedgerEntry` records a
payment against it. A LOUD 400 naming the batch, its state and its recorded
payment - never a silent overwrite. This mirrors `stage_batch`'s own guard and
`calc_runs`' batched-record skip, so the platform becomes consistent.

`can_generate` must mirror the same rule so the button is not offered, and
`generate_blocked_reason` should carry the human sentence.

**Deliberately OUT of scope:** implementing supplementary runs (`run_no` > 1).
The model already carries `run_no`, so a genuine "pay the difference" flow is
expressible later - but what that SHOULD do with money is a finance decision,
not a safe fix. Refusing is the safe half and can ship alone. Say so in the
refusal message ("a supplementary run is not yet supported") so the operator
is not left guessing.

### Proof (RED -> GREEN)

In `tests_invoices.py` (SCRIPT edit, >1000 lines):
- generate -> stage -> record a payment -> generate again = **refused**, and
  assert the batch totals, its status, AND its stored Documents are all
  byte-identical afterwards (the document survival is the point).
- generate -> generate again (still `GENERATED`, nothing sent) = **still
  allowed** - re-generating an un-staged draft is legitimate and must not
  regress.
- `can_generate` is False with a reason once staged.
Red before, green after.

---

## 3. Slice 2 + Slice 3: the two SERIOUS ones (same family)

### SLICE 2 - an approval EDIT can rewrite money already inside a paid batch

`backend/core/approvals.py` contains **no reference to `payout_batch`**
(grep-verified) - while `calc_runs.py` ~175 guards exactly this. So the
audited EDIT money-override can rewrite a record that is already a member of
a footed, staged, paid batch. The batch totals do not move with it, so the
batch silently stops footing to its own members.

**Fix:** refuse an EDIT on a record whose `payout_batch_id` is set and whose
batch has left `DRAFT`/`GENERATED` - or, if finance wants corrections to stay
possible, require the batch be un-staged first. Recommend REFUSE with a
message naming the batch. RED -> GREEN in `tests_approvals.py`.

### SLICE 3 - the 50/50 renewal hold is invisible to every aggregate

`reports.py` and `dashboard.py` contain **no reference to `payout_holds` /
`CommissionHold`** (grep-verified) - they sum raw `net_payable`. `invoices.py`
DOES apply the hold. So for a held health renewal the Partner Payout MIS
report and the Dashboard payable KPI state the FULL amount while the actual
payout is half.

**Fix:** route those aggregates through the same per-record contribution the
invoices service already uses, so one number means one thing everywhere. This
is a READ-projection change only - no engine, no stored figure.
RED -> GREEN in `tests_reports.py` / `tests_api_dashboard.py`.

**Note:** this only bites once `RENEWAL_HOLD_PCT` is configured (today the
hold refuses loudly because no row exists). Fix it before that config lands,
not after.

---

## 4. Slice 4: the partner correction route (the s87 self-inflicted gap)

### What is wrong

There is **no sanctioned route to correct an existing partner's commercial
fields** (`gst_registered`, `tds_basis`, `partner_type`, `state_code`,
`gstin`). Verified 2026-08-11:

- `backend/core/urls.py` ~123-132: partner routes are list / create /
  detail-GET / aliases / slab. **No update route.**
- `partners.py` has `create_partner` only - no update service.
- `vendor_sync.commit_batch` is additive-only BY DESIGN - a changed value is
  a CONFLICT it deliberately never applies.
- No management command does it.
- The bare Django admin WAS the only edit-in-place route - and the s87
  slice-4 lockdown made Partner view-only there.

The audit finding said "the only edit route is the bare admin, ungated and
unaudited". s87 read that as *lock the admin* when it meant *there is one
route and it is the wrong one*. The back door closed; no front door opened.

### Why it is urgent NOW

Pooja is answering the 31-item mail. She has already confirmed one correction
(MMPL -> Non-GST, `correspondence/2026-08-11-consolidated-open-asks-ANSWER-LOG.md`).
Items 6 and 7 of that mail ask her to adjudicate **GST status for six
partners and TDS rate for six more** - about a dozen more corrections of
exactly this shape, with nowhere to put them.

### The fix

A small audited correction service + role-gated endpoint, following the
`partners.py` / `insurers.py` pattern already in the codebase:

- `partners.update_partner_commercials(partner, actor, **fields)` - LOUD-at-
  entry validation (unknown field, bad enum member, non-boolean GST token
  refused not coerced, `gstin` never truncated), reusing the same validators
  `create_partner` already has rather than redeclaring them.
- Gated on the existing `PARTNER_EDIT_ROLES` single source.
- **One AuditLog row per change with before -> after** - this is the whole
  point; the old admin route wrote none.
- A `PATCH /api/partners/<pk>/` endpoint, deny-before-write.
- Add the derived capability row to `users.permission_matrix`.

**Gotcha - the money-snapshot question:** editing `tds_basis` does NOT re-reach
records already calculated (a known finding: the batch pays the OLD rate while
the advice prints the NEW label). Do NOT try to fix that here - it is a money
-path change needing sign-off. But the refusal/warning surface is cheap: if
the partner has CALCULATED-or-later records in an open cycle, say so in the
response so the human knows a recompute is owed.

**UI:** out of scope for this sprint unless it is trivial - the endpoint plus
the audited service is what unblocks the client answers. Note it as a
follow-on.

### Proof (RED -> GREEN)

`tests_partners.py` (or a new module): each field individually corrected and
audited with before/after; a VIEWER refused with nothing written; anonymous
refused; unknown enum member refused naming the valid ones; a non-boolean GST
token refused; the permission-matrix row present.

---

## 5. After the build: MMPL (SEPARATE, GATED)

Once Slice 4 exists, correcting `MMPL - Naman Pansari` to `gst_registered=False`
is a one-call act - **but it writes real partner data (seam (c)) and needs its
own explicit sign-off in the session that does it.** Do not fold it into the
build session.

Note when it happens: it changes document PRESENTATION only. MMPL cannot price
today regardless (no slab assignment + its June policies are motor, deferred).
The still-open half of that client answer - is MMPL a current partner, and
which slab - is what actually blocks it.

---

## 6. End-of-sprint checklist

```
[ ] Each slice: RED -> GREEN test shown, committed after green
[ ] python scripts/preship.py (full) exit 0 - summary pasted
[ ] Full suite green - paste the count
[ ] No seam touched: engine.py zero-line diff (prove it), nothing sent,
    no real-DB write, no --apply
[ ] Large-file edits done by SCRIPT, brace/NUL/md5/py_compile verified
[ ] Design decisions surfaced to Tanish, not silently made: the refuse-vs-
    supplementary-run call (Slice 1), whether an EDIT should refuse or
    require un-staging (Slice 2)
[ ] WORKLOG.md session entry appended
[ ] This brief stamped DONE with the outcome
```

---

## 7. The one-line standard

> Every slice here exists because money could change after it was already
> paid. A guard with no test that fails without it is not a guard.
