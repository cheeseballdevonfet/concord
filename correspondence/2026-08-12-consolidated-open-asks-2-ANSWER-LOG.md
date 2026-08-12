# The 13 remaining asks (2026-08-12 mail) - RUNNING ANSWER LOG

**Status: MOSTLY ANSWERED 2026-08-12** (the reply mail + two WhatsApp
messages - see `## Answers` below). Still open: item 3 (a call), item 4 (no
action owed), item 13, and the half of items 6/8 that needs the NEW file and
NEW grid she says she has shared but which are not in `client_data/`.
This logs answers as they arrive against
`2026-08-12-consolidated-open-asks-2-SENT.md` (sent to Pooja, Cc Rashi and
Deepak, on 2026-08-12). Tanish expects answers shortly. Answers have
historically arrived piecemeal over WhatsApp and mail rather than as one
reply, so this file is the running record - the convention used by
`2026-08-11-consolidated-open-asks-ANSWER-LOG.md`,
`2026-07-15-domain-review-ANSWER-LOG.md` and `BLESS-signoff-ANSWER-LOG.md`.

Logging is not a code change and crosses no seam. **Recording an answer here
does NOT apply it** - every master-data correction and every grid/name
mapping is a separate, explicitly signed-off act (seam (c), real partner
data; seam (a) where a rate is involved).

---

## The tracker

Nothing received yet. Update the State column IN PLACE as answers land, and
append a dated `## Answer N` section below carrying the verbatim text and
what it settles.

| # | Ask | Blocks | State |
|---|-----|--------|-------|
| 1 | Commercial details (type / GST / TDS / slab) for 10 new partners | ~Rs 2.80L July premium | **ANSWERED 08-12 - BUT THE SHEET IS NOT IN OUR COPY (verified s96).** `Tanish_July_test Files.xlsx` on disk has no `Partner naming` sheet, so this rides the same missing file as item 6 |
| 2 | SME sub-category mapping (segment -> grid row) | Rs 7,06,400.94 - largest single line | **ANSWERED + RE-ASKED NARROWLY 08-12.** Her answer (`Type of policy`) was right and we already read that column. The 9-policy list went to her by mail (`2026-08-12-sme-nine-policies-SENT.md`); only 4 narrow asks remain - fire split (Rs 91,000), Tata AIG GMC line (Rs 5,84,007.62), one travel-looking row, IndusInd/Care category |
| 3 | HDFC ERGO health five-row split rule (call offered) | Rs 1,50,274.00 | OPEN - she wants a CALL; Tanish to book it |
| 4 | Motor - held by Deepak's own decision | ~Rs 8.38L | OPEN (no action owed by us) |
| 5 | Zero rate on portability - pay zero, or HOLD the policy? | 3 July rows, Rs 94,409 premium | **ANSWERED 08-12 - HOLD** (matches current behaviour; zero only if management confirms later) |
| 6 | Multi-year policy tenure - one number for `2800000046893900 000` | 1 policy, Rs 62,221 | **ANSWERED 08-12** - a Description + Remark column were added to a NEW file we do not hold. VERIFIED s96 by opening ours: 4 sheets (`Master Final Sheet`, `final Sheet`, `Sheet1 (2)`, `Sheet1`), 29-32 columns, NO Description/Remark header and NO `Partner naming` sheet. This file IS genuinely missing |
| 7 | Customer age for the PSU health policies (SBI / New India / United) | the PSU health block | **ANSWERED 08-12** - age column comes in FUTURE files; July stays held |
| 8 | National Insurance - which grid row? | National Insurance policies | **ANSWERED 08-12 - AND WE ALREADY HOLD THE GRID (corrected s96, see below).** Do NOT re-ask |
| 9 | "Up to 10 Cr" - is exactly 10 Cr included? | boundary rows only | **ANSWERED 08-12 - YES, inclusive** |
| 10 | GSTIN + registered state for Arya Chanakya and Clement Rosario; the other four unconfirmed | document presentation, not amounts | **PARTIAL 08-12** - Clement `27AHTPR5511P1ZG` Maharashtra; Arya Chanakya pending; rest via API |
| 11 | `Kalparuksha (GM Finance)` = `Kalpavruksh Financial Services`? | 1 partner spelling | **ANSWERED 08-12 - same**; canonical is `Kalpavruksh Financial Services (GM Finance)` |
| 12 | Policy B6894857 carries two customer names - one policy or two? | AUD-C3-002 | **OWNED 08-12** - her team is reviewing the policy numbers, will revert |
| 13 | `Flexasst` - still unidentified | none (no July business) | OPEN - waits on the API |
| 14 | Our own: HSN/SAC + payment terms + which entity name to print | **blocks generating any July payout document** | OPEN - NARROWED + CHASED (see below) |

### 2026-08-12 - Pooja pushed back on items 2 and 3, and on item 2 she was right

Verbatim (WhatsApp, 12:22 + 12:26): *"from this 'Could you send the mapping -
which segment value corresponds to which SME grid row? ...' what do you
actually want"* and *"The grid splits HDFC ERGO across five rows ... Let me
know what info you wnat from me so that we can close this asap"*.

**Item 2 as sent was unanswerable.** It asked which *segment value* maps to
which SME row. Verified first-hand against the loaded July cycle this
session: `Policy.segment` is the EMPTY STRING on all 9 SME rows, so there
were no segment values to map. She looked at her own file and could not see
what we meant. The re-ask is per-policy (which SME line is each of the 9)
plus one forward-looking question (which column will carry it next month).

**Part of item 2 was never hers.** The `sme_insurer_category` membership
table (16 entries) is keyed on the rate book's SHORT spellings ('Tata Aig',
'ICICI', 'Hdfc') while policies carry the master's canonical long names - a
name-spelling gap we close ourselves via `grid_membership.add_alias` /
`map_grid_names`, exactly the s64/s90 class. Only **IndusInd** and **Care
Health** are genuinely absent from that table; those two are the only
category question put to her.

**Item 3 narrowed.** The five HDFC ERGO rows split on three axes; `plan_name`
in the closure file already gives us Optima-Secure-or-not. Only *preferred*
and *deductible* are unknown. Re-asked as those two axes, with the option of
just naming the row for the 3 July policies. Rate spread 8-21 percent, so it
stays HELD until answered - never guessed.

Re-ask sent to Pooja 2026-08-12:
`correspondence/2026-08-12-sme-hdfc-clarification-SENT.md`.

### ATTRIBUTION - UNRESOLVED, do not harden

Item 14's answers (SAC 9983; *"Insurance payout will be from shrigoda
insurance brokers limited mumbai gst 27ABHCS7367M1ZI"*) came back on
WhatsApp the same morning. The item-14 NUDGE is recorded as sent to **Deepak**
(WORKLOG s93 follow-on 6, Tanish verbatim "to deepak"), but Tanish has since
said of the SME/HDFC messages "it was answered by pooja". Whether item 14 was
answered by Deepak or by Pooja is **NOT established** and is deliberately not
recorded either way here. It matters because:

- the answer is a finance answer whose provenance rides an audited outbound
  record (AUD-G4-001), and
- if it was Pooja, then the SAME person gave two contradictory GST answers
  five days apart: `19ABHCS7367M1ZF` Kolkata (2026-08-05 21:25, with the
  certificate) and `27ABHCS7367M1ZI` Mumbai (2026-08-12). Same PAN
  `ABHCS7367M`, two live registrations.

Either way the config is NOT changed on this yet - see item 14 below.

### Reading the tracker

- **Item 14 is the one that blocks US**, not the client's figures - and it
  was NARROWED on 2026-08-12, because as sent it re-asked a settled answer.

  **The GST STATE was already answered** (Pooja, WhatsApp 2026-08-05 21:25
  "kolkatta GST" + the certificate the same minute; GSTIN
  `19ABHCS7367M1ZF`, prefix 19 = West Bengal). It should never have been in
  the mail. Do NOT ask it again - and note the nudge below says so
  explicitly, so nobody hunts for an answer they already gave.
  Hosted has carried `HOME_STATE_CODE=19` since runbook act 5; **local was
  corrected from the dev-fixture `27` on 2026-08-12** (s93 follow-on 5,
  audited id=1947), so both instances now agree.

  **What is genuinely still owed** - unset on BOTH instances since
  2026-07-22 (AUD-D3-001):
  1. `HSN_SAC_CODE`
  2. `PAYMENT_TERMS`
  3. Which entity name the documents print. The certificate's legal name is
     **SHRIGODA INSURANCE BROKERS LIMITED**, not BeyondSure - a question
     never put to them until now, and one worth settling before 72 partners
     receive a document carrying the wrong entity.

  **CHASED 2026-08-12** by WhatsApp direct to Deepak Sir:
  `correspondence/2026-08-12-document-fields-whatsapp-SENT.md`.
- **Item 5 is the one that changes platform behaviour.** The zero rows
  compute and display correctly today and are now flagged loudly on the
  payout sheet and the approval screen (s92, AUD-B4-001). What is open is
  the RULE: whether such a row should pay zero or route to HOLD. Until she
  answers, the platform informs and does not decide.
- **Items 2 and 3 are the two worth a call** - both were offered as calls in
  the mail.

---

## Answers

### Answer 1 - the reply mail, 2026-08-12 ~12:59, mail (Cc Rashi, Deepak, Kunal, Srinivas)

Source: `correspondence/12jul2026__pooja_mail.md` (Tanish's saved copy; the
FILENAME reads `12jul2026` but the content is the 2026-08-12 reply to
`2026-08-12-consolidated-open-asks-2-SENT.md` - not renamed, it is his file).
Pooja's own numbering diverges from our tracker after item 11: her 12 is
Flexasst (our 13) and her 13 is a GST-state answer we did not number.

**LOGGED, NOT APPLIED.** Every one of these is a separate signed-off act.

| Her # | Verbatim answer (condensed) | What it settles | State |
|-------|------------------------------|-----------------|-------|
| 1 | "these partners are present in the sheet named 'Partner naming' in Tanish test file v sheet" | Points at a sheet we have not read yet | **ACTIONABLE - read the sheet** |
| 2 | "We refer to the column 'Type of policy'... all segments will be mentioned in the 'Type of Policy'" | Names the column that carries the SME line | **ACTIONABLE - but see below** |
| 3 | "Yes call me when you are available for the call" | A call, not a written rule | **OPEN - call to book** |
| 5 | "Hold policy for review for now, in future, we can make it zero if management confirms" | Zero-rate portability HOLDS | **ANSWERED - matches current behaviour** |
| 6 | "I have added a description and a Remark Column for the same. Now check and let me know" | A NEW file version exists | **ACTIONABLE - new file needed** |
| 7 | "Going forward we will have age column added in the file I have shared with you" | Age arrives in future files, not this one | **ANSWERED - July stays held** |
| 8 | "New grid I have shared with you, have this insurance company in the same slab" | National joins the PSU row - in a NEW grid | **ACTIONABLE - new grid needed** |
| 9 | "yes" | Exactly 10 Cr IS included | **ANSWERED - settled** |
| 10 | Clement: `27AHTPR5511P1ZG`, Maharashtra. Arya Chanakya: pending the partner. "Rest will be through API" | One GSTIN in hand | **PARTIAL** |
| 11 | "Yes all are same. we will go with 'Kalpavruksh Financial Services (GM Finance)'" | Kalparuksha = Kalpavruksh | **ANSWERED - settled** |
| 12 | "once details comes form API we will be sure" | Flexasst waits on the API | **OPEN - no July business** |
| 13 | "We are currently taking all payout under Shrigoda GST which i shared with you earlier. Which is in Kolkata, so IGST will be applicable" | THIRD data point on the GST registration | **FEEDS C-01 - see below** |

**ITEM 13 vs C-01 - do not close this silently.** This is the third answer on
which registration payout documents print, and the second one that says
**Kolkata** (`19ABHCS7367M1ZF`) - against the same-day WhatsApp that said Mumbai
`27ABHCS7367M1ZI`. Both instances carry `19` today, so nothing is mis-set and no
amount moves; the attribution on 30 of 51 known-state partners is what rides on
it. `docs/DECISIONS.md` C-01 updated with the third data point and left
CONTESTED pending Tanish's one confirming line.

### CORRECTION s96 (2026-08-12) - ITEM 8 NEEDS NOTHING FROM POOJA. THE GRID IS ALREADY HERE, AND ALREADY BLESSED.

This row said "a NEW grid we do not hold yet" and I repeated it to Tanish as a
client ask. That was written off her wording and the FILENAMES; nobody opened
the workbooks. Opened s96:

- The two July grid books on disk (Tanish's own `_recieved_11aug2026` renames -
  HIS copies of what Pooja sent HIM) are the SAME books the bless loaded:
  85pct md5 `f21131e5ac7c...`, 70pct md5 `0e6de6ee9b02...`, both named verbatim
  in `RateGridVersion.source_ref` on all 8 ACTIVE versions.
- The 70pct pair is byte-identical across both copies. The 85pct pair differs
  ONLY on the `Motor_ Grids` sheet - 13 rows, cells reading `0` vs `-`, one row
  fewer. Health / Travel / Life / SME are identical row-for-row. Motor is
  platform-held (D-03), so nothing priceable changes.
- **National Insurance is already IN the loaded book**: `Health_Regular` carries
  "National, SBI, New India, Unit..." and `SME Grids` carries "United India,
  National, Orient" - which is exactly her "same slab" answer.
- And it is moot for July anyway: the loaded July cycle has **0** policies with
  a National insurer.

So the ask list loses one item. What remains genuinely missing is ONE file -
her updated July test file (items 1 and 6): Description + Remark columns and
the `Partner naming` sheet, neither of which exists in our copy.

**ITEM 6 CHANGES THE INPUTS, so it is deliberately NOT folded into the
s95 hosted run.** Both name a NEW artifact ("I have added a... Remark Column",
"New grid I have shared with you"). The s95 act's whole purpose was hosted-local
parity on the CURRENT book (md5 `797364752b9b07768ad4d1b08ccab81a`); ingesting a
different file or loading a different grid mid-act would have made the numbers
unverifiable. They are the next sprint, and the new artifacts have to be located
first - neither was attached to the mail we hold.

### Answer 2 - WhatsApp, 2026-08-12 13:02

Verbatim: *"For one policy, the names are different but the policy number is
the same. I have asked my team to review the policy numbers. Once they update
me, I will update you accordingly."*

Answers **item 12 of our tracker** (policy `B6894857` carrying two customer
names, AUD-C3-002): not resolved, but OWNED - her team is reviewing and will
come back. Also at 12:59 she acknowledged the SME/HDFC re-ask: *"Okay i will
look into above and reply shortly."*

**OWED BY US from that thread:** the list of the **9 July SME policies**
(policy number, insurer, premium) so she can write the SME line against each -
Tanish promised it in the 12:34 message. That list can be produced from the
loaded July cycle whenever he wants it.
