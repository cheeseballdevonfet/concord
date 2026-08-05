# Sprint plan - ADVICE FOOT: the outbound documents add up (presentation, no seam)

> STATUS: DONE session 65 (2026-08-05) - HISTORICAL. Every checklist item
> landed + evidence pasted in the s65 WORKLOG entry (RED->GREEN, the
> rounding_adjustment line full-chain, net-anchor + ledger proof, bound
> ValueError -> LOUD 400 on the document endpoints, browser-verified both
> themes, suite 1114 green / preship 5-0). Grandfathered pre-change frozen
> artifacts lack the line until re-generated (the E2 live-preview boundary).
> (Original brief below, unchanged.)
>
> STATUS AT AUTHORING: PLAN (authored session 61, 2026-08-03, off Pooja's
> answer mail item 5 - `correspondence/2026-08-03-monday-mail-answers-RECEIVED.md`).
> Executor brief for the document-footing slice. Crosses NO seam by
> existing; the build itself touches NO seam either (presentation layer:
> engine.py + every stored figure byte-identical; nothing dispatched).
> One sprint per chat. Read WORKLOG section 0 + the newest session entry +
> `git log -3` FIRST. File:line refs verified 2026-08-03 at HEAD 3220c78 -
> re-verify at session start.

## 0. The decision + the mechanics (both pinned; do not re-derive)

- FINANCE DECISION (Pooja 2026-08-03, closing the s57 question): "We would
  prefer the payout advice columns to add up exactly to the printed total.
  A small rounding adjustment of one paisa, wherever required, is perfectly
  fine."
- WHAT ACTUALLY DRIFTS (s57 diagnosis + s61 re-verification): every printed
  COLUMN already foots to its own printed total by construction - the
  totals are Python sums of the exact printed row Decimals
  (invoices._sum/_totals, invoices.py:112-116 + 151-160; xlsx writes the
  payload sum verbatim, never an Excel formula). What CAN drift is the
  CROSS-COLUMN identity `net = gross + GST - TDS`: under D-1 round-at-END
  (s55, seam-(a) applied) each stored figure is quantized INDEPENDENTLY
  from full precision, so the identity can be off by one paisa per row
  (proven: 6449/20000 rows = 32.24%, max |delta| 0.01, worked row
  245.85 + 44.25 - 4.92 = 285.18 vs stored net 285.19 -
  docs/UPLOAD_DIAGNOSIS_2026-07-30.md). On the PAYOUT ADVICE the failing
  identity IS the printed vertical arithmetic (taxable_value + GST - TDS =
  Net payable, invoices.py:624-635); on the MIS it is the totals-row
  cross-foot (and latently each row).
- D-1 IS NOT REOPENED. Stored figures stay round-at-END (engine.py:36-49).
  This slice changes what a DOCUMENT PRINTS, nothing the platform stores
  or pays.

## 1. Scope decision (state it in the session, then hold it)

- IN: the PAYOUT ADVICE vertical identity (the decided item) and the
  Partner MIS TOTALS ROW cross-foot (same mechanism, same document family,
  same fix - a reader footing the totals row must not find a paise gap).
- OUT (deliberate, scope-honest): the MIS PER-ROW cross-foot. Adjusting a
  per-row printed figure would alter figures finance checks PER-FIGURE
  against their sheet - the exact property D-1 chose. Pooja's decision
  names the advice columns, not row arithmetic. If finance ever asks about
  a one-paisa row, the answer is D-1's basis; a per-row presentation rule
  would be a NEW finance decision.
- OUT: the rate-label identities (e.g. "GST @18%" of the printed taxable
  can be off by paise against the printed GST total - the labels describe
  the basis, the figures are sums of exact stored values). Not covered by
  the decision; do not touch.

## 2. The build (RED first)

1. **RED:** a fixture with engine-shaped figures that do NOT foot
   (gross 245.85 / gst 44.25 / tds 4.92 / net 285.19 - the real worked
   row). Today tests_invoices._payable constructs net = g + x - t BY
   CONSTRUCTION (tests_invoices.py:47-54), so no existing test can see the
   drift; the new fixture makes the footing assertions (tests_invoices.py:
   369-373 advice identity, 199-202 MIS totals) actually bite. Suite goes
   RED on the new assertions.
2. **GREEN - the adjustment, computed once in the payload builders:** in
   `partner_payout_advice` (invoices.py:578-644) and
   `partner_mis_document`'s totals block (invoices.py:425-431): compute
   `delta = net - (gross + gst - tds)` over the payable totals and emit it
   as an EXPLICIT payload line - `rounding_adjustment` (signed, string
   money, omitted/zero when clean) - so the printed arithmetic foots:
   taxable + GST - TDS + adjustment = net. The paisa is absorbed
   EXPLICITLY, never silently folded into a component (folding into GST
   would desync the advice GST from the MIS GST column; folding into gross
   desyncs the per-figure accuracy D-1 bought). LOUD bound-assert:
   `|delta| <= payable_row_count` paise - a larger delta means a real
   defect upstream, raise, never absorb.
3. **NEVER on the net line.** `PayoutBatch.total_net_payable` is persisted
   at generate from the same sum the advice prints (invoices.py:749-762;
   GAP-S5b constraint models.py:1182-1189), and
   `ledger.record_payment` refuses PAID != that exact net
   (ledger.py:391-404). Net is the anchor; the adjustment line rides the
   non-net side. (Also fix the STALE docstring on `_totals`
   invoices.py:151-154 - "foots exactly at the batch level" is false since
   s55; s57 logged it.)
4. **Renderers (full-chain):** the adjustment line renders in the xlsx
   exports (invoices_export.py advice ~181-205 + MIS totals ~108-120), the
   on-screen DocumentModal (advice block + MIS totals row), and types.ts
   (PayoutAdviceDocument / MisDocument gain the optional field). A
   non-zero line is VISIBLE and labelled ("Rounding adjustment"); zero =
   line absent. Frozen-vs-preview consistency is automatic FOR BATCHES
   GENERATED AFTER THIS CHANGE - frozen artifact, preview and export all
   render from the SAME payload builders (invoices.py:683-699, views.py
   preview/export paths).
5. **Grandfathering + the E2 preview boundary (verify-pass find):**
   artifacts frozen BEFORE this change keep the old presentation until
   re-generated (supersede-on-regenerate) - AND for exactly those batches
   the on-screen preview (which re-derives LIVE, views.py:1184-1191) will
   show the new adjustment line while the frozen download lacks it. That
   divergence is the known E2 live-preview boundary, not a defect of this
   slice; do not paste "consistency automatic" as evidence for a
   grandfathered batch. Do NOT mass re-generate to converge them:
   re-generating a batch with recorded payment facts is the s60 warn/flag
   decision's territory (its build is a separate slice) - note it, leave
   old frozen documents as-is.

## 3. Evidence checklist

```
[ ] RED: the non-footing fixture makes the advice + MIS-totals assertions fail (pasted)
[ ] GREEN: rounding_adjustment emitted; advice foots; MIS totals row foots
[ ] bound-assert test: delta beyond N-paise raises LOUDLY
[ ] net untouched: batch.total_net_payable byte-identical before/after (test);
    ledger PAID==net still passes
[ ] _totals docstring corrected (the false "foots exactly" claim)
[ ] xlsx load-back test shows the adjustment cell; DocumentModal renders it
    (vitest) in both themes (browser-verify)
[ ] grandfathered-batch note recorded: pre-change frozen exports lack the line
    while the live preview shows it (E2 boundary) - claim scoped accordingly
[ ] engine.py NOT in the diff (seam (a) byte-identical); nothing dispatched
[ ] full suite OK; preship 5 checks 0 failed
```

## 4. Sizing + dependencies

Small (~0.5 sprint). No seam, no migration expected, no external input
owed. Independent of BLESS + PARTNER LOAD (works on synthetic figures);
lands best BEFORE the first real advice is generated so no real partner
ever sees a non-footing document.
