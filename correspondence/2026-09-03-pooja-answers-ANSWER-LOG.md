# Pooja's answers, 2026-09-03 17:53 - what they close, what they open, and the April book measured

> **RECEIVED 2026-09-03 17:53 IST**, to Tanish, cc Rashi, Deepak, Kunal,
> Srinivas - an item-by-item reply to the five asks of
> `2026-08-31-progress-and-asks-DRAFT.md`. Raw transcript:
> `2026-09-03-pooja-answers-RAW.md`.
>
> **THE MAIL WENT OUT.** It was scheduled in Gmail for 2026-09-03 08:00 IST
> and no send screenshot was seen; her reply IS the evidence - answers 1, 2
> and 3 quote our own ask headings back verbatim ("Two statements need a
> re-export", "Four insurers have July business but no statement", "The six
> motor columns"), and 4 and 5 answer our numbering. All five asks are
> answered. Recorded SENT in WORKLOG section 2 on that basis.
>
> **ATTACHMENT:** `client_data/Referral Grids AMJ for Health, Motor, Life,
> SME , Travel 2026_07.xlsx` - 50,661 bytes, md5
> `79fb61724cc5a4d4716cd83ffe4c5ef6`. Opened and measured below, against the
> pinned books on disk and through the platform's own parser.
>
> **NOTHING IS APPLIED.** No grid version, no membership row, no config, no
> re-calculation. Every act this mail unlocks is listed at the foot and each
> needs its own go.

## The five answers

| # | Ask | Her answer, verbatim | Verdict | What it does |
|---|-----|----------------------|---------|--------------|
| 1 | The two statements that need a re-export (Shriram `.xls`, Go Digit `.xlsb`) | *"I will get these from Rashi Ma'am. However, most probably, we have received these files in the same format from the insurance company. So, can we figure out a way to use the existing files, or can we convert them into an Excel file or CSV and then use them for reconciliation? Please let me know if this can be done."* | **A QUESTION BACK - we owe the answer** | Her second option is exactly the ask: opening each in Excel and saving as `.xlsx` is a one-minute change on her side and needs nothing from us. The first option (parse them as they are) needs `xlrd` for the Shriram OLE2 file and `pyxlsb` for the Go Digit workbook, neither installed, and the recorded position stands: two fewer binary parsers on the money path is worth more than two files. Tanish replies. |
| 2 | Statements missing for Manipal Cigna (8), Raheja QBE (5), Universal Sompo (2), Bajaj Allianz (1) | *"We have not received the commission statements from these insurers yet, which is why we have not shared them. Once we receive the statements, we will share them with you."* | **ANSWERED - not owed by them** | The gap is upstream at the insurer, not in what Rashi has. 16 July policies stay unreconciled and that is now a known, explained gap rather than an open ask. Nothing to chase; nothing to build. |
| 3 | When the five missing motor columns start arriving | *"As of now, we have integrated these fields into our offline data. I will discuss the same with Srinivas for the online data. These fields will start coming from the September data onwards."* | **ANSWERED - a date** | The columns arrive with the SEPTEMBER book. MOTOR-PARAMS-1 already mapped all six ahead of arrival (s107 follow-on 6), so nothing is owed on our side. Note the split she draws: offline data is done, the ONLINE (API) side is still a conversation with Srinivas, so the two sources may not carry the columns in the same month. |
| 4 | Which motor category for Bajaj Allianz (7 July motor policies), Zuno (5), IndusInd (2), Universal Sompo (1) | *"We take them in Cat A."* | **ANSWERED - and it is a MONEY answer** | The last client-blocked item on motor. All four go to `CAT_A`. This is the 15-record block inside July's 34 motor holds (D-03). It is NOT in the book: the July grid's own Cat A string names seven insurers and none of these four, so this is a declared membership addition carried by her mail as provenance, not a re-read of the grid. New act **MOTORCAT-1** - seam (a) and (c), its own go. |
| 5.1 | The April grid | *"The April grid is attached. Please note that at that time we had only regular partners(70%) grid"* | **DELIVERED - and it is a DIFFERENT BOOK** | Measured below. Life, Travel and SME are cell-identical to May-June; Health and Motor are not, and the platform's own parser refuses the book against both declared shapes. |
| 5.2 | Whether a PA policy always carries the `Health-PA` segment | *"PA policy in health will always come as health -PA as a segment"* | **CLOSED - unblocks PA-1** | The remaining half of her 26-Aug answer 4 (D-47 was PARTIAL on exactly this). A health PA policy is identified by its SEGMENT, always - so the guard keys on the segment and does not need a vocabulary of marketing plan names. Read WITH D-37: group PA sits under segment SME, individual PA under segment Health-PA. |
| 5.3 | Whether the 50% renewal-only hold applied in May and June | *"I have applied a 50% hold in May, June, and this July as well."* | **ANSWERED - a config gap, not a code gap** | The rule ran from May, not July. Our `RENEWAL_HOLD_PCT` row is effective 2026-07-01 and there is nothing before it (`seed_dev_data.RENEWAL_HOLD_MONTH = date(2026, 7, 1)`), and `payout_holds.resolve_hold_pct` returns None for an unconfigured cycle - so a May or June payout run would find no percent and could not apply the rule. One audited config row effective 2026-05-01 closes it, whenever a May or June payout is actually run. |
| 5.4 | The issue date for `0239877316` (KGM Corporation, Tata AIG) | *"Apologies, the policy start date for KGM is 10/06/2026."* | **CLOSED - confirms our read-back** | She confirms the date we read back off her own policy schedule; her earlier 09/06/2027 was the policy END date. The row can take its audited pre-ingest correction; nothing was applied on a guess in the meantime. |

## The attachment, measured

**It is a real book, and it is NOT the May-June book with a new name.**

| | AMJ (attached) | May-June 70% (pinned) |
|---|---|---|
| bytes / md5 | 50,661 / `79fb6172...` | 53,459 / `1a5c103d...` |
| sheets | the same six | the same six |
| `Health_Regular` used range | 30 x 37 | 39 x 54 |
| `Motor_ Grids` used range | 28 x 12 | 33 x 18 |

Parsed through the platform's own loader (`grid_loader.parse_book`) against
each declared shape, read-only, nothing staged:

```
AMJ as MAYJUN_70 : health_main  BLOCKING anchor_mismatch  Health_Regular!G5
                   travel_main  1 cell    life_main 216 cells   sme_main 36 cells
AMJ as JULY_70   : health_main  BLOCKING anchor_mismatch  Health_Regular!G5
                   motor_main   BLOCKING anchor_mismatch  Motor_ Grids!B16
```

**Life, Travel and SME are identical to May-June to the cell** - 216 + 1 +
36 parsed cells, **0 rate differences and 0 membership differences**. So
whatever April's health and motor rates were, its life, travel and SME
rates are the ones already loaded and blessed for May and June.

**Health differs structurally and in at least one rate.**

- There is **no Portability column at all**. April is `Fresh / Renewal` per
  sum-assured band; May-June and July are `Fresh / Portability / Renewal`.
  An April portability case therefore has no cell to resolve to, and under
  NO SILENT WRONG PAYOUT must HOLD rather than take the later books' 0.
- `Manipal Cigna, Iffco Tokio` is **one row** (below 10L Fresh **18%**). By
  May-June they are split, and Manipal's below-10L Fresh is **22%**. That
  is a 4-point difference on a real insurer.
- **No Bajaj Allianze row, and no HDFC rows at all** - the four HDFC rows
  of the later books (Optima Secure, Other-than-OS, and two Non-Preferred)
  do not exist in April.
- The Tata AIG row is labelled `Tata AIG (removed care)`.
- The PA block carries Fresh 12% only (no Renewal cell). The later books
  carry 12% / 10% on TYPE_1.

**Motor differs in its category lists and in a rate.**

| | AMJ | May-June and July (identical to each other) |
|---|---|---|
| Cat A | `Go Digit, Tata,Kotak, Reliance` | `Go Digit, Tata,Kotak, Reliance,HDFC,ICICI,Royal` |
| Cat B | `Iffco Tokio,New India,United,Chola` | `Iffco Tokio,New India,United,Chola,Magma,Future Genarali, National` |
| 4W-PVT (only TP), Cat A | **32%** | **30%** |
| rows absent in AMJ | - | `PCV - 3 Wheeler - Royal Sundaram` 15%, `CV - GCV - Royal Sundaram` 22%, `CV - GCV - HDFC` 21% |

So in April, HDFC, ICICI and Royal were in NEITHER motor category, and
four-wheeler TP-only paid two points more.

**One thing her sentence and the filename disagree about.** She calls it
"the April grid"; the file is named **AMJ** - April, May, June. It cannot
be both: the May-June book on disk differs from it in the rates above, and
an 85% May-June book exists on disk too, which her "at that time we had
only regular partners (70%) grid" would rule out for those months. The
reading that fits the files is that this is the April-era book and the
May-June book supersedes it from May. **That is an inference, not her
words, and it decides real rates** - so it needs one confirming line before
any April version is loaded. Nothing April is loaded today, so nothing is
blocked by asking.

**What April is worth.** Two travel policies, both dated 2026-04-23, are
held today for want of an April grid version (measured s104). Travel is one
of the three blocks that parse identically to May-June, so those two rows
would price at a rate that two independent books agree on.

## What this unlocks - each its own act, none run

1. **MOTORCAT-1 (new, P0, seam (a) + (c)).** Bajaj Allianz, Zuno, IndusInd
   and Universal Sompo -> `CAT_A` on motor, as declared membership entries
   with her mail as the source, plus a July re-calculation. 15 July motor
   records hold on this today. The payable figure it releases is NOT
   measured yet - measure on a sandbox first, then Tanish's own hand on
   each instance, the way the motor release ran.
2. **GRID-1, the April half (P1).** The book is here but does not fit
   either declared shape: April's health block has no Portability column
   and its motor block has a different row set, so `APRIL_70` has to be
   declared as its own shape before a load can be staged. Then the seam-(a)
   bless. Blocked behind the one confirming line about which months the
   book governs.
3. **PA-1 (P1) is unblocked** by 5.2 - the guard can key on the `Health-PA`
   segment, and the `Health-PA -> TRAVEL` front-door override (C-06 / D-47)
   goes with it.
4. **The 50% hold from May (P2, with REL-1).** One `RENEWAL_HOLD_PCT` row
   effective 2026-05-01. Only bites when a May or June payout is run.
5. **The KGM date correction (P2).** `0239877316` takes 10/06/2026 as its
   audited pre-ingest correction.
6. **Tanish replies to her question in item 1** - "save each as .xlsx and
   send, that is all we need".

## What is still owed by the client after this mail

1. **Which months the AMJ book governs** - April only, or April-May-June.
   One line. Everything else about April waits behind it.
2. Commission statements for Manipal Cigna, Raheja QBE, Universal Sompo and
   Bajaj Allianz, when the insurers send them (answered, not owed by her).
3. The two `.xlsx` re-exports (Shriram, Go Digit), after Tanish confirms
   that converting them is what we need.
4. Everything already on the older registers that this mail does not touch:
   REL-1's threshold detail, the recovery amount (D-35), SERNET's policy
   number.
