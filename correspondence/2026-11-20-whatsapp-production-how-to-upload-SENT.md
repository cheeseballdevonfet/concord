# WhatsApp to the group - statement uploads and admin access - SENT

> **STATUS: SENT by Tanish in the group, 2026-11-20 3:40 pm (his
> screenshot). As sent it opened "Hi Team" in place of "Hi Rashi,
> Pooja" and the three points carried no numbers; the rest as below.
> Srinivas answered at 3:53 pm:
> `2026-11-20-srinivas-whatsapp-superadmin-RAW.md`. Since this went, D-91
> (XLS-XLSB-1) has made point 3 unnecessary once the new build is on the
> server; until then it stands. The platform sent nothing.**
>
> **What each line rests on:**
> `2026-11-20-group-whatsapp-production-first-use-RAW.md`, read against the
> code 2026-11-20. Layout names in the list carry the insurer's name
> (`ImportPanel.tsx`). Go Digit is .xlsb, Shriram and Manipal Cigna old .xls
> (`docs/INSURER_MIS_FORMATS.md`); saved as .xlsx they read (the standing
> answer, DECISIONS). ABHI.xlsx shows "Nothing read". An Admin can switch
> logins on and change roles on the Users screen and may act at every
> approval step. The role statement is standard SQL on the package's own
> table and column; NOT run on MySQL here.
>
> It asks nothing, so no ask_check.

## The message

Hi Rashi, Pooja, nothing is broken. For every statement upload on Reconcile, three things:

1. Month: pick the month at the top right first.

2. Insurer layout: pick that insurer's own layout from the list, the one with its name in it. Never leave it on Generic. One insurer per upload.

3. File type: Go Digit, Shriram and Manipal send old Excel files. Open the file in Excel, File > Save As > Excel Workbook (.xlsx), and upload the saved file.

The ABHI file went in without its layout, so nothing was read. Please withdraw that upload and upload it again with the ABHI layout.

@Srinivas, for Pooja's admin access please run this on the production database, with her user name:

UPDATE core_user SET role = 'ADMIN' WHERE username = 'her user name';

After she signs in again, the Users screen lets her switch logins on and change roles.
