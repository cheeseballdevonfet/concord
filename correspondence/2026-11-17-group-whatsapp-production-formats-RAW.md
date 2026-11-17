# WhatsApp group, 2026-11-17 - production: "migrate the formats"

Source: WhatsApp screenshots of the group "Commission Automation Project"
(Pooja, Rashhi, Srinivas, Tanish), transcribed by Claude on 2026-11-17,
shared by Tanish. "Today" on the screenshots is taken as 2026-11-17. Nothing
was sent by the platform.

The screenshots also show Tanish's reply of the day before went at 7:41 pm
(`2026-11-16-whatsapp-layouts-not-loading-reply-SENT.md`).

## The messages, verbatim

> **Pooja Shedge**, 11:22 am (replying to Tanish's "please don't add your Excel" message): This was for production.
>
> **Rashhi Choudhary**, 11:23 am (photo of a screen): Error
>
> **Rashhi Choudhary**, 11:23 am: While uploading the files
>
> **Pooja Shedge**, 11:27 am (replying to the same message of Tanish's): @TANISH The error for this is resolved. Now need to migrate the formats for all Excel files: business closure, Grids, and Insurer MIS. So that we can upload them. Please do this so that we can proceed with uploading the data.
>
> **Pooja Shedge**, 11:30 am (replying to Rashhi's "Error"): yes ma'am. formats data is not been migrated; maybe thats why there is an error. Please share me the files. Once Tanish migrates the format, I will upload those files. on prod. for now please use this link https://concord-81gy.onrender.com/login to upload we will run on this link till then.
>
> **Rashhi Choudhary**, 12:14 pm: Ok

## Rashhi's photo

The Reconciliation screen, "Import insurer MIS", July 2026, file
`SHRIRAM.xls`. The error on it: "Could not process the insurer MIS: this is a
legacy binary Excel file (OLE2 .xls), which is not supported - re-export the
statement as .xlsx or as CSV / tab-separated text. (HDFC-style ".xls"
statements are really tab-separated..." (cut off). Below it: "No statement
uploaded for July 2026 yet".

## Read

- The screens of 2026-11-16 were the PRODUCTION server (the new one), and its
  sign-in error is resolved, on Pooja's word. How (https or otherwise) is not
  said.
- "Migrate the formats": production's database is empty. The upload layouts
  (business closure), the rate grids and the statement layouts (insurer MIS)
  are rows in the current Concord's database, not files in the code, so a
  new server has none until the data is moved.
- Rashhi's error is NOT that. It is the file type: `SHRIRAM.xls` is an old
  binary .xls, which Concord refuses on any server; saved as .xlsx it reads.
  Which server her photo is of is not shown; "No statement uploaded for July
  2026 yet" fits the empty production one.
- Until the move, the team works on the current link (Pooja's own line).
