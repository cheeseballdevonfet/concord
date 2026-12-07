# Pooja, two mails - cannot withdraw October's upload; Export does nothing

Source: two email screenshots, transcribed by Claude on 2026-12-07, shared
by Tanish ("whats wrong here!!! i need fix for this.."). The screenshots
show no date or subject; logged on the day Tanish shared them. Both are
from Pooja Shedge to Tanish, Tanish's mailbox, Rashi and Srinivas. They
are about production (BeyondSure's own server). Nothing was sent by the
platform.

## Mail 1

> Hi Tanish,
> Production issues I am currently facing
> 1. Not able to withdraw the current data to upload the updated file
> [screenshot: Business Closure, October 2026, the Withdraw this upload
> dialog, seen by Pooja (Admin): "Uploaded by Priya Nair. 261 policies and
> 375 staged rows would be removed." Box: "It cannot be withdrawn - work
> has already been done on its policies:" - commission record(s) exist on
> 00000001000472242, 00000001000476673, 00000001000479170,
> 00000001000487304, 00000001000490920 ...; insurer MIS row(s) are matched
> to D305349891, D279998652, D280200128, D280605313, D304645585 - that FK
> is SET_NULL ... Batch "Tanish test Master Payout October 2026 raw fil...",
> 375 rows, 261 ok, 0 issues, 114 in-house.]
> 2. Not able to export the Master Payout
> [screenshot: Master Payout, October 2026, seen by Priya Nair (Admin):
> All 261, Reconciled 6, On Hold 76, Mismatch 29, Pending 8; the Export
> button circled.]
> Please let me know when I can expect this to be fixed to move forward.
> Regards,

## Mail 2

> Hi Tanish,
> Earlier, I was able to withdraw the uploaded data. However, when I tried
> to flush the existing data and re-upload it, I was unable to upload the
> data again. Could you please look into this issue and resolve it on
> priority so that we can proceed with the reupload?
> Please check and update me at the earliest.
> [screenshot: the same Withdraw dialog, "You uploaded this file.", the
> same two blockers.]

## Read (checked against the code, 2026-12-07; production not read)

1. WITHDRAW. Working as built, and the build was wrong for this case.
   `batch_retire.blockers` refused any upload with a commission record on
   it, so once Run calculation had been pressed a month's file could never
   be replaced from the screen. The second blocker's words were
   developer-speak ("that FK is SET_NULL"). Mail 2 reads as the same
   stop: withdrawing worked before the calculation, not after. Fixed as
   UPLOAD-WITHDRAW-2 (see the ledger).
2. EXPORT. Never wired. The Master Payout button was a disabled
   placeholder ("Export - coming in a later sprint") while the same file
   was already built for the Reports screen (Reports > "Master Payout
   (A1b)", `/api/reports/master-payout/export/`). Until the fix is on
   production, that Reports button gives the same file. Fixed as
   EXPORT-MP-1.
