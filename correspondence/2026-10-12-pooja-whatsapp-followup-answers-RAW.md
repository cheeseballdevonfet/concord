# Pooja, WhatsApp, relayed 2026-10-12 - her answers to the 2026-10-08 follow-up, two files, two questions

Source: WhatsApp. Tanish shared two screenshots of the thread and the two
files on 2026-10-12. Transcribed and logged the same session. Nothing was
sent by the platform.

Dates: her answers are stamped 3:58 pm and the files 3:59 pm, above the
thread's "Today" divider - so before 2026-10-12; the screenshot does not
show the day. The two questions under "Today" are 2026-10-12, 10:10 am and
10:12 am.

## What she was answering

Tanish's WhatsApp of 2026-10-08
(`2026-10-08-whatsapp-august-followup-SENT.md`). She replied inline, her
words after each of ours.

## Her reply, verbatim (3:58 pm)

> Hi Tanish,
> Queries resolution ----
> Upload it with the layout "Client closure export (August 2026 file)". --Sure
>
> 3005/404471821/01/000 (multi-year) --- Policy Motor - Tenure 3 year.
>
> 1. August grids. You wrote "added in new grids". Are there August referral grids (70% and 85%)? We used July's. Please send them. ----they are same rate wise.
>
> 2. National renewals. July's grid gives 2.5% (150100502610007127) and 6% (150100502610007128). Your sheet has 10.5% and 14.5%. Which is right? -- for these cases follow my rates
>
> 3. 261975643400. Net premium is still 0 in the new file (OD is 4,420.28, type TP). What is the net premium? --added
>
> 4. N8374660. OD is still 0 in the new file. What is the OD? --added 3416.1 -- its a motor component Own Damage.
>
> 5. Not on the partner API. Pritam Jajodia, Navjeet Venture, Nikolai Kirtikar, Payal Edge Financial Services, Interiors More, Liquiloans. Can they be added there? -- yes i will get these added.
>
> 6. BS Finance (BSFIN). The API says Regular with TDS 0. Your file says SAAS, 2%. Which is right? -- its saas. I will get this corrected in API.
>
> 7. Partner PAN and registered address. Not in the partner API. Type them on Partners > On the documents, or send one sheet and we load it. --We have downloaded the excel which is from the API export only ---H column in the excel - address. K --- Company PAN. adding that excel again.

## The attachments (3:59 pm)

- `Sub_broker List.xlsx` (32 kB). Saved as `client_data/Sub_broker
  List.xlsx` (gitignored; md5 2aca90e3037b9cd198cf6865be4f91f6). One sheet,
  `Sub-Broker List`, 89 partners, 23 columns. Address (H) is filled on all
  89, Company PAN (K) on 70, GSTIN (L) on 60. It also carries contact and
  bank columns; none of those is read or copied anywhere.
- `Testing File August Concord Testing.xlsx` (183 kB). Saved as
  `client_data/Testing File August Concord Testing_12oct2026.xlsx`
  (gitignored; md5 3a195c3def0ec3cf4842732287524e39). Same three sheets
  and the same 44 headings on `For use` as the file of 2026-10-08.

## Her two questions, 2026-10-12

> Above things in place?

(10:10 am)

> Client closure export (August 2026 file) - yacha layout last August ji share keli hoti tasach ahe na?

(10:12 am. Marathi; Tanish's reading: is the layout "Client closure export
(August 2026 file)" the same as the August file she shared.)

## Read, each line measured the same day

| # | Her words | What it settles | What it leaves |
|---|-----------|-----------------|----------------|
| layout | "Sure" | She uploads August with the tracked August layout. | Nothing. |
| multi-year | "Policy Motor - Tenure 3 year." | `3005/404471821/01/000` runs 3 years. D-40 then says: net premium divided by 3, held for review, released after it. | The division is not built (MY-1). The file carries no term for it (`PT` is blank); the 3 is her word here. |
| 1 | "they are same rate wise." | No August grid file is coming: August prices on July's grids. | Nothing. |
| 2 | "for these cases follow my rates" | The two National renewals pay at her sheet's 10.5% and 14.5% - these two policies only; the grid stays the rule (D-44). | They price at the grid's 2.5% and 6% on upload; her rates go on as an audited edit at review (the D-38 route). |
| 3 | "added" | `261975643400`: net premium is 4,420.28 in the new file. | Nothing. |
| 4 | "added 3416.1 -- its a motor component Own Damage." | `N8374660`: OD is 3,416.10 in the new file. | Nothing. |
| 5 | "yes i will get these added." | The six partners will come through the partner API (D-67). | Not there yet: the pull of 2026-10-12 has none of the six. |
| 6 | "its saas. I will get this corrected in API." | BS Finance is SAAS. | The pull of 2026-10-12 still reads Regular, TDS 0; it is not in the master and its one August row holds at upload until the API is corrected. |
| 7 | "H column in the excel - address. K --- Company PAN." | Each partner's registered address and PAN are read from her list. | 19 of the 89 have no Company PAN in the list. |

OUR MISTAKE, found while reading her answer to 7: we wrote "Not in the
partner API". The address IS in the API (`address`, on every record - it
is listed in `docs/PARTNER_DETAILS_API.md`); only the PAN is not. Her list
was needed for the PAN either way.

MEASURED on a throwaway copy of the local book (copy deleted): the new
file loads 167 rows with the tracked layout, 166 price, 1 holds
(`3005/404471821/01/000`, plan type "MultiYear"); net 5,68,928.65. July is
unchanged (188 priced, 2 held, 3,27,609.53). `261975643400` prices at 36%
on net 4,420.28; `N8374660` at 11% on OD 3,416.10; the two National
renewals at 2.5% and 6%.

The reply Tanish was given for her two questions:
`2026-10-12-whatsapp-status-reply-DRAFT.md`.
