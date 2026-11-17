# WhatsApp to the group - moving the data to production - DRAFT

> **STATUS: DRAFT, NOT SENT.** Tanish sends it in the group (seam (b)).
>
> **What each line rests on:**
> `2026-11-17-group-whatsapp-production-formats-RAW.md`. Upload layouts, rate
> grids, statement layouts, partners and logins are rows in the current
> Concord's database, so one move brings them all; the move is section 4 of
> the MySQL guide (dump, load, row-by-row check), rehearsed 2026-11-04 on
> sample data with an exact match. It loads into an EMPTY, migrated database,
> so whatever is on production now (the "System Admin" login included) is
> replaced. The latest commit on their repository is 902bf4d. Rashhi's photo
> shows `SHRIRAM.xls` refused as an old binary .xls.
>
> **ask_check, run 2026-11-17: 4 asks vs 501 recorded answers, 1 flagged
> (ask 4), exit 1. Both cited lines were read and the ask kept:**
> - 2026-11-17-group-whatsapp-production-formats-RAW.md:21 is Pooja telling
>   Rashhi to use the current link for now. It does not say whether anything
>   was entered on production, and both of them tried uploads there.
> - 2026-09-03-pooja-answers-RAW.md:30 is her question back on the Shriram
>   .xls (use as is, or convert?). It matched on the Rashhi line, not ask 4,
>   and agrees with it: DECISIONS records the reply as "save each as .xlsx".
> Asks 1 to 3 matched nothing.

## The message (copy from the next line to the end)

Hi Pooja, noted. The formats are not separate files: the layouts, grids, statement formats, partners and logins all sit in the current Concord's data. So I will move that data to production in one go and check it row by row after.

**1. What to move:** Pooja, I suggest moving everything, not only the formats. July to September, the payouts, approvals and audit trail come across as they are, and nothing needs uploading again. Is that fine?

**2. Database access:** @Srinivas, can you give me access to the production MySQL database from my machine: host, port, database name and a user that can write? Please send the password to me directly, not in the group.

**3. Code:** is production on the latest commit (902bf4d), with migrate run?

**4. What is there now:** has anyone entered anything on production that must be kept? The move replaces what is there, including the System Admin login. After it, everyone signs in with their current Concord login.

On the day of the move, nobody should work on the current link until I say it is done.

@Rashhi, your error is the file type, not the formats: SHRIRAM.xls is an old Excel format. Open it in Excel, Save As "Excel Workbook (.xlsx)", and upload that.
