# The payout-half audit (phase P) - 2026-08-12, session 96

**Scope:** the six money-bearing steps the 2026-08 audit closed while
recording that they had run on nothing real (AUD-H3-001) - approvals ->
batch generation -> partner documents -> reconciliation -> staging ->
ledger. Everything upstream of the calc run was audited in phases B/C/H
and is not re-opened here.

**Why now:** phases B-H closed 2026-08-11. Since then s86-s95 shipped the
security fixes, the payability switch, the zero flag, the hosted deploy and
the first real calc run on both instances - none of which any audit has
seen - and the July book now carries real money (Rs 97,062.10 stored,
Rs 85,906.35 payable this cycle). The half that has never been exercised is
the half that hands a number to a partner.

**Method, and the safety rule it rests on:** every write in this audit ran
against a byte-identical THROWAWAY COPY of the local database outside the
repo (`audit_sandbox.sqlite3`, md5 `69BD7C9EC2823EA59C6E176BEEE92F17` at
copy time). Nothing was written to `backend/db.sqlite3` and nothing touched
the hosted instance. Every probe asserted the sandbox path before its first
write and refused otherwise. Seam (b) was never approached: nothing was
sent, and phase P's own AUD-P5-002 proves the platform could not send if
asked.

**Records:** 20, in `FINDINGS.jsonl` under phase `P` (18 from the audit
itself, 2 more from its adversarial pass). Read them with
`python scripts/audit_log.py --report --phase P` - never from this file,
which is a narrative and will age.

---

## The one-paragraph verdict

The payout half WORKS and its arithmetic is trustworthy: 12 real batches
generated, 24 documents stored, and the money footed to the paise against
two independent aggregations that were computed by different modules
(AUD-P2-003). What it lacks is SEQUENCE and SIGN-OFF. Nothing makes
reconciliation happen before generation, nothing makes approval happen
before either, and one cosmetic character in the client's own export breaks
reconciliation for 20 of the 35 payable records. Run in the wrong order -
which nothing prevents - the platform records a payment of Rs 62,436.51
against a partner whose reconciled entitlement is Rs 3,405.92.

## What would hurt a partner, in order

| # | Finding | The number |
|---|---------|------------|
| 1 | `AUD-P1-002` generate-then-reconcile: the batch, the frozen document and the ledger keep the pre-reconciliation figure while the screen drops to the reconciled one | Rs 59,030.59 gap on ONE partner |
| 2 | `AUD-P1-001` the leading backtick makes 20 of 35 payable records unreconcilable - every NOT_FOUND row is a ticked row | Rs 60,349.68 of correct money holds |
| 3 | `AUD-P3-003` a Rs 0.00 payout advice + MIS generated and stored for a real partner, with no marker on either document | Rs 94,409 of premium on the 3 zero-rate rows |
| 4 | `AUD-P1-003` the approval chain signed that same zero record to APPROVED - four sign-offs, and APPROVED then freezes it against recompute | Rs 0.00 moves; the sign-off record is the damage |
| 5 | `AUD-P3-002` every document prints BeyondSure, not SHRIGODA INSURANCE BROKERS LIMITED (D-14) | 72 partners, no amount changes |
| 6 | `AUD-P3-001` every partner workbook says "synthetic/dev export (internal)" - unconditionally, on real data | presentation, total credibility |
| 7 | `AUD-P2-001` all 12 batches generated with ZERO approvals; the only guard is a printed note | Rs 85,906.35 of unapproved money in document form |

## What held (recorded so nobody re-derives it)

- **`AUD-P2-003` the money survives the trip.** 12 generated batches sum to
  Rs 85,906.35 - identical to the dashboard cycle view, and identical to the
  stored record total Rs 97,062.10 less the Rs 11,155.75 the renewal hold
  withholds. Three routes, three modules, one number.
- **`AUD-P5-002` the platform cannot send.** No `smtplib`, `send_mail`,
  `EmailMessage`, `requests.post`, `urlopen` or `boto3` anywhere in
  `backend/core`. Seam (b) holds by construction, not by discipline.
- **`AUD-P2-002` the s88 re-generate guard fires on real data** and a failed
  generate rolls back to zero rows, zero documents, zero linked records.
- **The approval chain's own guards are real:** a HOLD record is refused
  entry, a VIEWER is refused, the same person cannot sign two consecutive
  steps, and approval moves no money field (verified field-by-field).
- **`AUD-P2-004` the 50/50 renewal hold is live and correct** on 6 real
  partners, and the withheld total is printed in words on the partner MIS.

## Three findings that CORRECT the earlier audit

The 2026-08 log records what was true when each record was written. Three of
its records are no longer true and are superseded, not quietly dropped:

- `AUD-E4-002` -> **`AUD-P1-004`**: the money-override sanity belt now
  refuses absurd magnitudes, NaN/Infinity and out-of-range TDS. A NEGATIVE
  net_payable still persists by design (the clawback exemption) - for a
  clawback flow that does not exist yet (GAP-S5a).
- `AUD-B8-001` -> **`AUD-P2-004`**: `RENEWAL_HOLD_PCT` now exists locally
  (50, effective 2026-07-01). The "first real generate 400s" truth is gone;
  the RELEASE-has-no-writer half survives.
- `AUD-D3-001` -> **`AUD-P3-004`**: `HSN_SAC_CODE` = 9983 on both instances
  and prints; the local home state is corrected to 19. `PAYMENT_TERMS` is
  the only unanswered document field left, and it fails safe ("Not on
  record").

## The four carried-over items from session 96's status review

Recorded here because they were stated to the user before they were logged:

- `AUD-P6-001` the payability switch is enforced and INVISIBLE - `is_payable`
  and `non_payable_reason` appear in no serializer, view or frontend file.
- `AUD-P6-002` an EMPTY `DATABASE_URL` silently targets the LOCAL database
  (`settings.py:181`) - the inverse of the documented hazard, and the
  mechanism behind the s95 near-miss that nearly deleted 96 real June
  policies.
- `AUD-P6-003` the M2 rate-preview screen answers HOLD for all 35 policies
  the engine prices, because it reads the superseded flat grid.
- `AUD-P5-001` a PAID ledger row can carry no payment date.

## What the adversarial pass added

Two records that changed the shape of the fixes above:

- **`AUD-P1-005`** - the backtick is **160 policies across BOTH cycles**
  (74 June + 86 July), not the 86 the July framing implied, and `dedup_key`
  is built from the policy number in two writers. Measured over all 353
  policies: stripping the tick produces **0 dedup_key collisions**, so the
  migration is safe today - and must re-measure that and abort rather than
  silently collapse two policies into one.
- **`AUD-P3-005`** - the entity name is redeclared in the React document
  preview (`DocumentModal.tsx:45` falls back to the literal `'BeyondSure'`).
  Fixing only `invoices.py` would leave one surface able to render the old
  name - the exact full-chain miss `docs/PROPAGATION_MAP.md` exists to
  prevent, and the document brand is not in it.

## What this audit did NOT cover

- **Hosted.** Every probe ran against a copy of the LOCAL database. Hosted
  carries the same July money (proven to the paise in s95) but its own
  master data and config rows; a hosted generate has never been run by
  anyone.
- **The insurer MIS as a real artifact.** No real insurer MIS file exists in
  `client_data/`. The reconciliation probe built its MIS from the platform's
  own figures with the policy numbers cleaned - which is precisely what
  isolated the backtick, but it means premium-variance and margin behaviour
  were exercised only on synthetic values.
- **Concurrency.** `select_for_update` is a silent no-op on SQLite
  (AUD-E5-003); every probe was single-threaded.
- **The second cycle.** Carry-forward, supplementary runs and the
  release-the-withheld-half path have no real data to run against yet.
