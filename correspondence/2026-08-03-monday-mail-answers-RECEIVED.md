# Monday-mail answers - RECEIVED (OQ-10 CLOSED; partner money fields DELIVERED; foot question DECIDED)

**Status: RECEIVED 2026-08-03, 2:38 PM.** Inbound mail from Pooja Shedge (to
Tanish; Rashi, Deepak, Kunal, Srinivas copied), with 3 attachments. This
answers `2026-08-03-upload-test-result-and-demo-update-DRAFT.md` (the Monday
mail - its send is thereby CONFIRMED: this is a same-day reply to it).
Logging is not a code change and crosses no seam. Attachments were saved by
Tanish 2026-08-03 14:41 into `client_data/` (the protected drop; read-only
evidence from here on).

**Net effect: every engine+grid bless gate is now CLOSED for the non-motor
scope (OQ-10 was the last), the partner money-fields blocker is resolved IN
DATA (all 72 partners now carry type / GST status / TDS basis), and the s57
document-foot question is DECIDED (columns must add up exactly; a one-paisa
adjustment is fine).**

---

## Ask-by-ask resolution

| Asked | Was | Now |
|-------|-----|-----|
| Ask 1: the three partner money fields | OPEN since 2026-07-23 | **ANSWERED + DELIVERED** - three new Excel columns (GST Registered / Partner Type / Status for TDS), verified populated for all 72 rows; same fields to arrive via the API |
| Ask 2: cleaned columns / insurer mapping | OPEN | **CONFIRMED** - health-brand -> General mapping correct; canonical names = IT nomenclature (Care Health Insurance Ltd / HDFC ERGO General Insurance Company Limited) |
| Ask 3: Health-Travel / Health-PA segments | OPEN | **CLOSED -> Travel Grid** for the sheet's three variants |
| Ask 4: the 10 genuine file rows | OPEN | **NOT ANSWERED** (unaddressed) |
| OQ-10 grid file (carry-over) | PARTIAL since 2026-07-29 | **CLOSED -> the two ATTACHED July books**; 70% book verified value-identical to the May-June book, 85% differs only in margin-note cleanup + removed (held) motor cells |
| s57 document-foot (closing question) | OPEN (asked in this mail) | **DECIDED -> columns add up exactly to the printed total; a one-paisa adjustment wherever required is fine** |
| Master-ledger one-line note (closing ask) | ASKED | **NOT ANSWERED** |
| "the 15th" - what falls due | ASKED 2026-07-29 | **NOT ANSWERED** (still only "testing data will be for the July cycle") |

---

## 1. Partner master - the three money fields (ask 1)

- **Nomenclature:** partner and insurer names will follow the API going
  forward; payout files they generate will use the same names. Pooja will
  verify names during testing.
- **GST status:** a new explicit `GST Registered` column - no more inferring
  from a blank GSTIN (Deepak's blank=Non-GST clarification stands but is
  superseded by the explicit flag). "This details are used in the API so you
  will receive this info through API only."
- **Partner type:** the old Business Category nomenclature (General / Silver /
  Gold / Platinum) is NO LONGER USED. New `Partner Type` column: **Regular**
  and **SaaS** for now; more types may come. This matches the s24-pinned
  OQ-10 mapping vocabulary exactly (Regular = Type 1 = 70% slab; SAAS =
  Type 2 = 85% slab) and confirms our PARTNER_DETAILS_API.md note that
  `business_category` was CRM tier, never the rating type.
- **TDS basis:** new `Status for TDS` column (header carries trailing spaces
  in the file: `'Status for TDS  '`).

**Verified first-hand** (read-only probe, 2026-08-03, over
`client_data/Sub_Brokers_List_23-07-2026_1784794714 (1) (1).xlsx`):

```
NEW sheet 'Sub-Broker List': 72 data rows
new columns vs the 23-07 file: 'GST Registered', 'Status for TDS  ', 'Partner Type'
column 'GST Registered': {'GST Registered': 57, 'Non-GST': 15}
column 'Status for TDS':  {'Organisation': 63, 'Individual': 9}
column 'Partner Type':    {'Regular': 56, 'SAAS': 16}
cross-tab GSTIN vs GST Registered:
  ('GSTIN blank',   'Non-GST')        15
  ('GSTIN present', 'GST Registered') 57
```

- All 72 rows populated on all three columns; the vocabularies are clean
  binaries mapping 1:1 onto `PartnerType` (Regular/SAAS) and `TdsBasis`
  (Organisation 2% / Individual 1%, the A3b entity test).
- The GSTIN column is now INTERNALLY CONSISTENT with the flag: every
  registered partner has a GSTIN, every blank is explicitly Non-GST. The
  Monday mail's "21 of the 72 are blank" concern is resolved in this file -
  6 previously blank GSTINs have been filled since the 23-07 export.
- The sheet also carries bank details / PAN - sensitive; `client_data/` is
  gitignored, nothing from it is committed.
- **Still to verify separately:** the API actually carrying these three keys.
  Our 2026-07-23 `/api/vendors/list` sample does NOT (the
  PARTNER_DETAILS_API.md GAP). A fresh sample is needed before
  `vendor_sync`'s REQUIRED_FOR_CREATE commit-block can pass for new
  partners; until then the block stands (NO SILENT WRONG PAYOUT).
- **OQ-11 residual survives:** the existing-SAAS-at-0% population question
  (pay 0 / 70 / 85 for partners historically labelled SAAS with rate 0) is
  NOT answered by this mail; 16 partners are SAAS in this sheet. Their slab
  binding stays a pre-load confirm.

## 2. Insurer mapping + canonical names (ask 2)

- Tata AIG Health, Zuno Health, Go Digit Health, Liberty Health -> their
  respective General Insurance companies **CONFIRMED correct for commission**.
- Canonical naming = **their IT systems' nomenclature**, explicitly:
  `Care Health Insurance Ltd` and
  `HDFC ERGO General Insurance Company Limited`.
- They are actively mapping ALL insurer names to the IT convention; future
  data will arrive with those names.
- Consequence: the demo batch #6 held insurer names can now be alias-mapped
  (the s59/s60 resolve-and-recheck route) to IT-canonical insurers - a
  deliberate human act on screen, still never auto-created.

## 3. Segment mapping (ask 3)

Verbatim: "All three segment variations mentioned in the sheet -- Health,
Health - Travel, and Health - PA -- should use the Travel Grid."

- Reading: the three variants ASKED about (`Health-Travel` 21 rows,
  `Health - Travel` 8 rows, `Health-PA` 1 row) all take the **Travel Grid**.
- RESIDUAL (small): her list nominally starts "Health", which we read as a
  clipped transcription of the hyphenated pair - a plain `Health` segment
  routing to the Travel grid would contradict the grid structure itself.
  One-line read-back queued for the next outbound mail; until confirmed, a
  bare `Health` token keeps taking the Health grid.

## 4. Grid files (the OQ-10 carry-over) - CLOSED

"Deepak Sir had already responded ... However, I have attached the current
grid files again for your reference. ... These are the applicable grids for
July, as the upcoming testing data will also be for the July cycle."

Attachments as saved (md5 = first-hand, 2026-08-03):

```
Referral Grids July for Health, Motor, Life, SME , Travel 2026_07 _ 70% concod Tanish.xlsx
  md5=0e6de6ee9b02de67cb9aa7b12234ab38  (the mail calls this "75% (Regular Partner) Grid")
Referral Grids July for Health, Motor, Life, SME , Travel  85% _concod Tanish.xlsx
  md5=f21131e5ac7ca8c2a23f586212da87fc  ("85% Grid")
Sub_Brokers_List_23-07-2026_1784794714 (1) (1).xlsx  (the partner Excel, section 1)
```

**Value-diff vs the May-June books on disk (read-only, all 6 sheets each):**

```
70%: 0 differing cells in ALL sheets (Health_Regular / Travel_Grids /
     Life_Grids / Life_Regular / Motor_ Grids / SME Grids) - the July 70%
     book is VALUE-IDENTICAL to the May-June 70% book (md5 differs =
     metadata-only resave).
85%: Health_Regular 7 diffs - six DELETED margin scratch-notes in far-right
     cells (AT5/AT7/AT8/AT9/AT10/AT22: 'Combine all these together', 'Mani',
     'iffco', 'tata', 'raheja', 'Niva bupa  here ') + one label cell
     BM2 '=>' -> '5lakh'. Motor_ Grids 5 diffs - cells D18/D23/D24/D25/D26
     REMOVED (were 0 / 0.21857... / 0.30357... / 0.26714... / 0.255).
     Travel / Life / Life_Regular / SME: 0 diffs. NO rate change anywhere in
     the non-motor scope.
```

- **OQ-10 is CLOSED in the strongest possible way:** finance re-attached the
  in-force files themselves, and for the entire non-motor bless scope they
  carry the SAME values as the books our parse specs, dry-run lint, and
  proof-oracle anchors were built against. Sheet structure is identical
  (same names, same dimensions). The removed motor cells sit in the book
  motor is already platform-HELD for (D-2) - consistent with "keep Motor on
  hold".
- **"75%" is a prose mislabel:** the attached regular-partner file names
  itself 70% and is value-identical to the May-June 70% book; no cell in
  either July book self-describes as 75% (the only '75' strings are Life
  sum-assured band labels). One-line read-back queued ("taking the
  regular-partner grid as the 70% book you attached").
- Cycle: these govern JULY; the upcoming testing data will be the July cycle.
- Offer on record: "let me know over a call if you would like anything to be
  added, modified, or removed" (grid contents).

## 5. Rounding preference - the s57 document-foot question DECIDED

Verbatim: "We would prefer the payout advice columns to add up exactly to
the printed total. A small rounding adjustment of one paisa, wherever
required, is perfectly fine."

- **Decision:** on the PAYOUT ADVICE (and by extension partner-facing
  outbound documents), printed columns must FOOT exactly to the printed
  total; a bounded one-paisa presentation adjustment is authorised.
- **This does NOT reopen D-1.** Stored/engine figures stay round-at-END,
  each quantized independently (applied s55, unchanged). This is a
  DOCUMENT-LAYER footing rule: where the independently-rounded figures
  disagree with the total by a paisa, the document absorbs it explicitly.
- **Build = a future slice** (invoices.py document payloads + exports),
  red-green, with the adjustment surfaced/derivable - never silent
  (NO SILENT WRONG PAYOUT applies to presentation too). Nothing coded in the
  intake session.

## Not answered / still awaiting

1. Ask 4 (the 10 genuine file rows: 8 missing policy numbers, the
   Excel-truncated policy number, the header-as-data row 312, the duplicate
   of row 222) - unaddressed; likely settles in her testing pass.
2. The master-ledger ONE-LINE written note (columns / period) - still owed.
3. What falls due on "the 15th" - still unexplained (only "testing data will
   be for the July cycle").
4. A fresh /api/vendors/list sample proving the three new fields ride the
   API (her mail asserts it; our 23-07 sample predates the change).

## What this unblocks

- **The BLESS sprint is no longer gated on finance for the non-motor
  engine+grid scope:** D-1 done+applied, OQ-15(d) closed, D-2 closed (motor
  held), OQ-10 now closed. What remains before rates go live is OURS +
  Tanish's: the seam-(a)/(c) session sign-off, the load/proof/freeze steps,
  and the sign-off package back to finance.
- **Real-partner load is now data-complete:** the 72-partner sheet carries
  identity + the three money fields. [CORRECTED s61 same-day: an earlier
  draft of this line said "identity + state" - WRONG; the sheet has NO
  State column ('Status' is an active flag). State comes from the API's
  `state` field or the GSTIN's statutory first-two-digits - see
  docs/SPRINT_PARTNER_LOAD_PLAN.md S-1.] Loading real partners stays a
  seam-(c) act needing its own session sign-off, and the OQ-11
  SAAS-at-0% residual + API re-sample stay named pre-conditions.
- **Demo batch #6 (her real file, 344 rows held on names)** can now be
  resolved on screen: insurer aliases to the IT-canonical names; partners
  once the partner load lands (their money fields are now known).

## Inbound mail (verbatim; transcribed ASCII - em-dashes rendered as `--`)

> Hi Tanish,
>
> Thank you for resolving the issue. Please find my responses below:
>
> 1. Standardization of Partner and Insurer Names
>
> Going forward, we will follow the partner and insurer names received from
> the API. This will ensure that the payout files we generate use the same
> nomenclature as the API. I will also verify the names during testing and
> let you know if I encounter any challenges.
>
> GSTIN / GST Status
>
> Deepak Sir had clarified that a blank GSTIN should be treated as Non-GST.
> However, to avoid any assumptions, I have now added a new column named
> "GST Registered" in the Excel shared with the IT team. This column will
> explicitly specify the GST status for every partner, so there will be no
> need to infer it from the GSTIN field. This details are used in the API so
> you will receive this info through API only.
>
> Business Category
>
> We are no longer using the previous Business Category nomenclature
> (General / Silver / Gold / Platinum). Instead, I have added a new column
> named "Partner Type" in the Excel. For now, the available partner types
> are Regular and SaaS. Additional partner types may be introduced in the
> future.
>
> TDS Basis
>
> I have also added a new column named "Status for TDS" in the Excel shared
> for the API integration. This should provide the required TDS information
> for every partner. Please review it and let me know if anything else is
> required. I am adding the excel that was shared with the IT team in the
> mail for reference.
>
> 2. Insurer Mapping
>
> Mapping Tata AIG Health, Zuno Health, Go Digit Health, and Liberty Health
> to their respective General Insurance companies for commission purposes is
> correct.
> For the insurer naming convention, we would like to follow the
> nomenclature used by our IT systems. Accordingly, please use:
> Care Health Insurance Ltd
> HDFC ERGO General Insurance Company Limited
> We are actively mapping all insurer names to match our IT team's naming
> convention, and the same names will be used in future data.
>
> 3. Segment Mapping
>
> All three segment variations mentioned in the sheet -- Health, Health -
> Travel, and Health - PA -- should use the Travel Grid.
>
> 4. Grid Files
>
> Deepak Sir had already responded to this point in his previous email.
> However, I have attached the current grid files again for your reference.
>
> The attached files are:
>
> 85% Grid
> 75% (Regular Partner) Grid
> These are the applicable grids for July, as the upcoming testing data will
> also be for the July cycle.
>
> Please let me know over a call if you would like anything to be added,
> modified, or removed.
>
> 5. Rounding Preference
>
> We would prefer the payout advice columns to add up exactly to the printed
> total. A small rounding adjustment of one paisa, wherever required, is
> perfectly fine.
>
> Thanks again for your support.
>
> Regards,

## Follow-on bookkeeping

Done in the intake session (s61):
- [x] This RECEIVED log.
- [x] WORKLOG section 2 send-state block (Monday mail SENT + this answer).
- [x] WORKLOG section 3 standing decisions (the five settlements).
- [x] `SPRINT_BLESS_PLAN.md` gates: OQ-10 -> CLOSED; seam-c partner-data row
      updated (sheet now complete; API sample + OQ-11 residual named).
- [x] `PARTNER_DETAILS_API.md`: the GAP is answered-in-principle (fields
      promised via API; Excel in hand); re-sample still required.
- [x] Draft stamps: the 2026-08-03 Monday draft -> SENT+ANSWERED; the
      2026-07-29 grid-version-confirm draft -> ANSWERED (files re-attached).

Queued (separate sprints; NOT this session):
- [ ] The BLESS sprint itself (seam (a)+(c) sign-off; July books as source).
- [ ] Real-partner load slice (seam (c); OQ-11 residual + API re-sample
      preconditions).
- [ ] The advice-foot build slice (document-layer footing, red-green).
- [ ] Demo batch #6 name resolution via the resolve-and-recheck UI.
- [ ] Next outbound mail: the two one-line read-backs (70-vs-75; plain
      "Health" stays on the Health grid) + re-ask master-ledger note +
      ask-4 rows if still needed + what the 15th is.
