# WhatsApp to Pooja - partner details the payout advice still prints as "Not on record" - DRAFT

> **FOLDED 2026-10-30 into `2026-10-30-mail-feature-requests-5-8-reply-DRAFT.md` as ask 7 - send that one, not this.
> Its asks 1 and 2 only; ask 3 ("same partner?") dropped to keep the mail short.
> Re-checked 2026-10-30 on local and hosted: all 16 unchanged.**

> **STATUS: DRAFT. Tanish sends it himself on WhatsApp (seam (b) - the
> platform sends nothing).** Written 2026-10-15 when Tanish asked whether
> the partner invoices are ready.
>
> **WHY EACH LINE IS THERE, measured 2026-10-15 (read-only, the local
> database, which was loaded from the same partner sheet as hosted on
> 2026-10-12).** 32 partners have July records, all payable. The advice
> prints "Not on record" for a missing PAN, address, state or GSTIN
> (`DocumentModal.tsx` AdviceBody; PARTNER-DOC-FMT-1), and a GST-registered
> partner with no GSTIN gets one GST total with the CGST / SGST / IGST
> split withheld.
> - Ask 1, the 11: none is in `client_data/Sub_broker List.xlsx` - checked
>   by short code (they have none in the master), by organisation name,
>   and by a search of the name, contact and code columns. Their July
>   rows came from her closure file (Partner Type / GST / TDS per row,
>   2026-08-25), which carries no PAN or address. Earlier asks about them
>   (2026-07 to 2026-08) were for type, GST status and TDS, never PAN or
>   address. GST-registered among them: Leaz9, LKP, Vishal Jain, Law
>   Accumen.
> - Ask 2, the 5: each is in the sheet by its short code with the Company
>   PAN cell EMPTY (read cell by cell; the PAN values of other rows were
>   not printed). GNC's GSTIN cell is empty too, and it has no state.
>   Clement Rosario (an 11-character PAN in the sheet) is left out - she
>   was told on 2026-10-14.
> - Ask 3: two master partners have no code and one July policy each, and
>   the sheet has a business whose short code points at the same name
>   (`acumen` on JVL Infrastructure Development Private Limited; `FNOGLOBN`
>   on Swapnil Pradeep Shah HUF), each also a master partner with no
>   policies. If they are the same, the PAN / address come from that row
>   and the two master rows should be one. Not assumed - a wrong PAN on a
>   tax document is worse than "Not on record".
> - Nothing in the sheet was left unloaded: every partner the sheet could
>   fill was filled on 2026-10-12, and no GSTIN in the master disagrees with
>   the sheet's.

> **ask_check, 2026-10-15:** `python scripts/ask_check.py` flagged all
> three (rc=1). Each match was opened and read; all three survive:
> - Asks 1 and 3 matched her "refer to Sheet 'Partner Naming'" (2026-08-11),
>   "these partners are present in the sheet named 'Partner naming'"
>   (2026-08-12) and the July file of 2026-08-25. That sheet exists in her
>   August files (`Testing File August Concord Testing_12oct2026.xlsx`,
>   sheet `Partner Naming`) and the June workbook has a `Partner Data`
>   sheet; both were read row by row for these names on 2026-10-15. They
>   carry Partner Type, GST Status, TDS (and RM / e-mail in June) - no PAN,
>   no address, no GSTIN, no state, and no link to JVL Infrastructure or
>   Swapnil Pradeep Shah HUF. The index row of 2026-08-25 itself still
>   lists "no GSTIN or state for the GST-registered unknowns (Leaz9, LKP,
>   Vishal Jain, Law Accumen)" as open.
> - Ask 2 matched answers about mapping Sandeep Indrakant Gandhi HUF and
>   about July sheet data - aliases, not the PAN. Not answered.

## The message (copy from the next line to the end)

Hi Pooja, the partner invoice is ready. For these partners it will print "Not on record" until we have their details:

**1. PAN, registered address and state.** Not in your partner sheet: MMPL - Naman Pansari, Leaz9 - Examinous, LKP, Vishal Jain, Law Accumen, Mona Aswin Jain, Vishal Arora, SOUTH POINT, Finoglobin Financial Services, Amar Goenka, Rajesh Thadani. Leaz9, LKP, Vishal Jain and Law Accumen are GST-registered, so their GSTIN too.

**2. PAN.** Blank in your sheet: Purple Finch, Sampat Investment, Sandeep Indrakant Gandhi HUF, Kalpavruksh Financial Services, GNC Online Services. GNC also needs its GSTIN and state.

**3. Same partner?** Is Law Accumen the same as JVL Infrastructure Development Pvt Ltd (code acumen)? Is Finoglobin Financial Services the same as Swapnil Pradeep Shah HUF (code FNOGLOBN)?

You can type them on Partners > On the documents, or send one sheet and we load it.
