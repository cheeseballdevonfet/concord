# WhatsApp group, 2026-11-20 - first use of production

Source: WhatsApp screenshots and two photos of a screen, transcribed by
Claude on 2026-11-20, shared by Tanish. Nothing was sent by the platform.

## The messages, verbatim

> **Pooja Shedge**, 12:02 pm: Sign in done, with forget password , through srinivas
>
> **Pooja Shedge**, 12:03 pm (replying to Tanish's "to get every login working on production, please run this once" message): @Srinivas Mahindrakar please let me know if any changes are made according to Tanish's msg
>
> **Srinivas Mahindrakar**, 12:04 pm: No, I have added forgot password you can login and active the user which required
>
> **Pooja Shedge**, 12:08 pm (replying to Srinivas): for me there is no option for adding new users as I am not the admin. I have given operations level authority only
>
> **Pooja Shedge**, 12:10 pm: Please give me Super Admin access
>
> **Rashhi Choudhary**, 1:50 pm (photo of a screen): Error
>
> **Rashhi Choudhary**, 1:50 pm: Also reconciliation month showing july 2026
>
> **Pooja Shedge**, 1:53 pm (her own screenshot, the Reconcile item marked 1 and the month selector marked 2): Ma'am Choose Reconcile in point 1, and then october in point 2
>
> **Rashhi Choudhary**, 1:54 pm: Done
>
> **Rashhi Choudhary**, 1:54 pm: Still error is the same
>
> **Rashhi Choudhary**, 1:55 pm (two more photos): How to proceed
>
> **Rashhi Choudhary**, 1:56 pm: Ok
>
> **Pooja Shedge**, 1:56 pm (replying to Rashhi's photo): Please choose insurer layout --- if its care then care like that
>
> **Rashhi Choudhary**, 1:56 pm: Done
>
> **Rashhi Choudhary**, 1:57 pm: Go digit file type not accepted
>
> **Rashhi Choudhary**, 2:19 pm: Shriram
>
> **Rashhi Choudhary**, 2:19 pm: Manipal
>
> **Pooja Shedge**, 2:34 pm: @TANISH please check the same
>
> **Tanish**, 2:42 pm: @all did the video tutorials help? Or you need a tutorial for some specific task?
>
> **Rashhi Choudhary**, 2:57 pm: I need for changing the xl as required for reconciliation for specific insurance company
>
> **Rashhi Choudhary**, 2:57 pm: As mentioned earlier

## The screens

Rashhi's 1:50 pm photo: Reconciliation, July 2026, "Import insurer MIS", file
`care.xlsx`, Insurer layout left on "Generic (auto-detect headers)". Error:
"Could not process the insurer MIS: no policy number column found (its
columns: Broker ID, Broker Name, Premium, Total Amount, GST, Bill Amount /
Commission Payable, Care's State, To Be Print on Invoice, ...) - pick the
insurer's layout." Below, "Statement uploads - July 2026": `ABHI.xlsx`,
insurer "none read", "20 Nov, 08:17", Rashi, result "Nothing read", "2 read,
2 not read", "no record checked".

Pooja's 1:53 pm screenshot: signed in as Pooja Shedge, Operations;
Reconciliation, October 2026, "No reconciliation run for October 2026 yet".

## Read (checked against the code and their repository, 2026-11-20)

Tanish's reply of this morning went out: Pooja quotes it at 12:03 pm. The
statement in it was NOT run (Srinivas: "No").

1. SIGN-IN: solved their own way. Srinivas added a forgot-password feature to
   THEIR repository (commit c75bd4f, 2026-11-19 21:50, 11 files, +706 lines;
   main is now 84d27d4, past our 902bf4d). Read here, not run: emailed
   one-time link by Django's token generator, one hour, 5 a minute, the same
   answer whether or not an account exists, audited, active logins with an
   email only. It also adds outbound email (SMTP settings) to their copy.
2. POOJA'S ADMIN ACCESS: her login is Operations. The Users screen (Admin
   only) can switch a login on or off and change its role; nothing in the app
   ADDS a login. An Admin may act at every approval step (`approvals.can_act`).
3. care.xlsx: the layout was left on Generic. The message on screen says so.
   Pooja's advice (pick the insurer's layout) is right.
4. ABHI.xlsx: uploaded without its layout, so nothing was read. It needs
   withdrawing and uploading again under the ABHI layout.
5. Go Digit, Shriram, Manipal "file type not accepted": Go Digit sends .xlsb,
   Shriram and Manipal Cigna old binary .xls (`docs/INSURER_MIS_FORMATS.md`,
   `misfile.py`). Concord refuses both by design; saved as .xlsx they read.
   OURS: this is the third time it has stopped them (Sep, 17 Nov, today).
6. "Month showing July 2026": the app opens on July 2026 on every visit -
   `DEFAULT_CYCLE = '2026-07'` in `frontend/src/lib/cycles.ts`, pinned on
   purpose while the question was parked (AUD-E2E-008). OURS: it now costs
   them a click on every screen and has confused a user.
7. "20 Nov, 08:17" on the upload is 13:47 IST: the upload list prints the
   stored UTC time as it is (`statement_rows.py` hands over `created_at`,
   `format.ts` `dateTimeShort` slices the text). OURS: a display bug, on the
   current Concord too.
