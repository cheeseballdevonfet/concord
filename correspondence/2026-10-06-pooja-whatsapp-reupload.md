# Pooja, WhatsApp, 2026-10-06 (evening) - "not able to reupload the data"

Source: WhatsApp to Tanish, relayed in chat with one screenshot.
Logged the same session. Nothing was sent by the platform.

## Her words, verbatim

> I think I am not able to reupload the data. Am I correct?

## The screenshot

The Business Closure screen, "Upload closure data" panel:

- sub-heading "Bring July 2026's business into staging" - the month
  selector is on July 2026;
- Source template: "Pick the file layout..." - no layout chosen;
- file chosen: `Pooja Testing file august.xlsx`;
- the "Upload & validate" button is shown switched off.

## What was found (read first-hand from a proven copy of hosted, 18:54 IST)

1. The button is off because no layout is chosen. The panel needs a file
   AND a layout (`frontend/src/screens/closure/UploadPanel.tsx`).
2. She had already uploaded this file once: ingestion batch 23, created
   2026-10-06 11:27 UTC (16:57 IST) by `pooja.shedge`, layout "Client
   closure export (25-Aug 2026 July book)", re-checked at 11:28 and
   consolidated at 11:29. 350 rows: 152 loaded, 153 held, 37 duplicates,
   8 errors.
3. **The upload went into July 2026, not August.** The screen opens on
   July and the selector was not moved. All 152 loaded policies are
   issued in August 2026 (net premium 18,76,643.10). Hosted then held 342
   July policies and 0 August policies. No commission record exists on any
   of the 152 - no calculation has run since.
4. So a second upload of the same file loads nothing new: Concord never
   loads one policy twice, and the 152 come back as duplicates whichever
   month is chosen. That part is by design, not a defect.
5. Two of the 152 (`B8394714`, `VPC2053604000100`) are July policies
   listed again with a later issue date. They loaded as new because her
   upload was about 80 minutes before the re-list guard (RELIST-GUARD-1)
   went live.
6. Why 153 rows were held: 148 on a partner name the master does not
   know - 124 of them "Tirupati" (in-house, no payout, D-04), 24 across 13
   other names; 4 on three insurer names (Life Insurance Corporation of
   India 2, United India 1, HDFC Life 1); 1 same-number question.
7. The 8 errors: 3 rows with no policy number, 3 adjustment lines that are
   not policies ("Adjustment for July", "Adjustment for GST", "Adjustments
   for renewal"), 2 policy numbers Excel had already rounded (longer than
   15 digits, stored as a number).
8. The same afternoon she approved two July records at her own step
   (records 21 and 75, 11:32 and 11:33 UTC). Real work; left as it is.

## What we do

- Remove batch 23 from hosted: `scripts/s112_retire_misfiled_upload.py`,
  through `scripts/hosted_apply.ps1`. Rehearsed on a copy of hosted: 152
  policies out, July back to 190, every July figure unchanged. **Applied
  2026-10-06 20:11 IST by Tanish's own run**; verified from the closing
  backup: 190 July policies, the 190 commission records identical.
- After that she switches the month to August 2026 and uploads again.

## Reply for Tanish to send (his own act; no question in it)

> You can upload again, but two things first.
> 1. Your upload at 4:57 PM went into July 2026 - the month at the top of
>    the screen was on July. I am removing that upload and will tell you
>    when it is done.
> 2. Before you upload the August file, change the month at the top to
>    August 2026. Then pick the layout "Client closure export (25-Aug
>    2026 July book)", choose the file, and press Upload & validate. The
>    button stays off until a layout is picked.
> A policy that is already loaded shows as Duplicate. That is expected.
