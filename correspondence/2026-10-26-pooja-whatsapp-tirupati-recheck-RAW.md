# Pooja, WhatsApp, 2026-10-26 12:36-12:39 - can't map Tirupati; no Re-check

Source: WhatsApp, relayed by Tanish as screenshots on 2026-10-26
(transcribed from screenshot), with three screenshots of hosted's Business
Closure screen. Logged the same session. Nothing was sent by the platform.

## The messages, verbatim

> Pooja (12:36): Can't map Tirupati to Beyond Sure
>
> Tanish (12:38): Whats the issue?
>
> Pooja (12:39): not able to see recheck option to recheck other mappings
>
> Tanish (12:39): Ok I'll see what can be done

## What the screenshots show (hosted)

1. The "Map to existing partner" dialog: "Tirupati" (81 staged rows) ->
   "BeyondSure Private Limited (SIBL)", refused with the in-house guard's
   sentence (core/inhouse_entities.py): Tirupati is BeyondSure's own
   in-house business, not paid commission; "These rows are MEANT to hold".
2. Batch #29 "Sept file.xlsx" is now **Consolidated** (273 rows, 165 ok,
   108 issues). The names panel says "Consolidated - the rows are already
   policies; upload a new batch instead" where the Re-check button was.

## Read

Neither is a defect; both are the designed answers.
- Tirupati: settled - D-04 / D-42 (no payout; held at staging, no alias
  written). The guide video says "leave these rows held".
- Re-check: a consolidated batch is closed. September was consolidated
  before the remaining names were mapped, so the rows still held (the
  names not mapped yet, and Tirupati) wait for a new upload: map the
  names, upload the same file again under September - rows already in
  Concord come back as duplicates and are skipped, the newly mapped rows
  come back valid - then Consolidate that batch.

It asks no question of us. The reply drafted for Tanish is below - it
tells, it asks nothing.

## Reply - SUPERSEDED, NEVER SENT

(Replaced by `2026-10-26-whatsapp-recheck-after-consolidate-DRAFT.md`:
Re-check now works after Consolidate, so no re-upload is needed.)

Both are by design, not errors:
1. Tirupati: leave those 81 rows held. It is in-house business with no payout, so Concord will not map it.
2. Re-check: September is already consolidated, so that batch is closed. Map the remaining names, then upload the same September file again. Rows already in Concord show as duplicates and are skipped; the newly mapped rows come in as valid. Then Consolidate.
