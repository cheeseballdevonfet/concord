# Reply to Pooja - withdraw and Export - SENT

> **STATUS: SENT by Tanish by mail, 2026-12-07 (his word in chat: "mail
> sent"; no screenshot, so the wording as sent is not confirmed).
> The platform sent nothing.**
>
> **What each line rests on:** `2026-12-07-pooja-mail-withdraw-and-export-RAW.md`
> (both causes read in the code); the Reports button is on the `mysql-copy`
> branch their repository carries (Reports.tsx, `exportMaster`); the new
> withdraw rule and its steps are UPLOAD-WITHDRAW-2, tested and tried in
> the app on fake data. The Srinivas line: 566e8fb pushed to their repository
> 2026-12-07 and read back; it carries no new package and no migration (the
> push entry in the ledger). Added on Tanish's "Yes, add it". It asks him to
> deploy, not a question, so no ask_check.

## The message

Hi Pooja,

1. Export: for now use Reports > "Master Payout (A1b)". It is the same file. The Export button on Master Payout is fixed in the next update.

2. Withdraw: it refused because the calculation had already run on October. That is fixed in the next update. Once Srinivas deploys it, to replace October:
   a. Reconcile > Statement uploads: withdraw October's statement uploads. The withdraw box names each one.
   b. Business Closure: Withdraw this upload.
   c. Upload the updated file, Run calculation, then upload the statements again.

Anything already sent for approval or put on a payout advice still stops the withdraw.

Srinivas: the update is in your repository (commit 566e8fb). Please pull it, rebuild the front end and restart the server. No new packages and no database change.

Regards,
Tanish
