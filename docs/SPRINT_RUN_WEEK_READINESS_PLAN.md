# SPRINT - RUN-WEEK READINESS (authored 2026-08-09, session 71 top-up 4)

> Executor brief. Authored off a six-lens adversarial audit (12 agents, 72 raw
> findings, 71 survived the refute pass - a survival rate that says the
> SKEPTICS were soft, not that all 71 are real). Every item below was then
> re-verified FIRST-HAND by the author against the cited file:line or against
> the proven hosted backup. Findings that did not survive that vet are NOT
> here. The audit's remaining ~50 low/medium items are deliberately left in
> the workflow output at
> `<scratchpad>/tasks/waoi4iqlr.output` - they are post-15th material.

**The calendar is the constraint.** Today is SUNDAY 2026-08-09.
Mon 10 the client's July closure book is expected. Tue 11 / Wed 12 ingest,
calculate, triage. Wed 12 / Thu 13 four humans approve and documents are
generated. **THU 13 EOD IS THE HARD STOP** (Sat 15 is the client deadline and
Tanish is not available on it). The free hosted Postgres self-deletes ~19 Aug.

**What this sprint is NOT:** no engine change (frozen, seam (a)), no dispatch
path (seam (b) stays closed), no new money-write surface invented under
deadline pressure. Where the safe behaviour is already "it holds", holding is
the answer.

---

## R-0 - PORTABILITY PAYS ZERO IN THE BLESSED GRID  [BLOCKER, added s71 top-up 7]

**The find, verified first-hand 2026-08-10.** EVERY portability cell in every
ACTIVE grid version is ZERO: 29 per slab, 58 total, and the count of non-zero
portability cells anywhere ACTIVE is **0**.

**It disagrees with what the client actually pays.** Their own June payout
workbook (`client_data/June Master Payout _V2_after red delete.xlsx`), read
directly, prices policy `B4842729` (HEALTH / Portability / Care / XLNC,
premium 67,943) at **rate 0.1** -> gross 5757.88, GST 1036.42, TDS 115.16,
**NET PAYABLE 6679.14**. Our grid pays **Rs 0.00** for the same row.

**Not a loader bug.** The rate books carry a hardcoded literal `0` in the
Portability column for every insurer row in all four books; `grid_loader`
treats a dash/blank as ABSENT -> HOLD but an explicit 0 as a real 0.00 payout,
which is correct behaviour applied to wrong data. This is a BLESSED-DATA
defect - seam (a) - and it is the ONLY finding that can silently UNDERPAY.

**Why it was invisible.** A zero rate produces status CALCULATED with a full
money set and no hold. The W-1 zero-payout sweep (s71 top-up 6) is the only
mechanism that surfaces it - run `manage.py zero_sweep <cycle>` before any
approval.

**Do:** ask finance one question in writing - *"the July grid shows 0% for
portability across every insurer; your June sheet paid 10% on the Care
portability policies. Which is correct?"* Then load the answer as a corrected
grid version under a fresh seam-(a) sign-off.

> **STATUS 2026-08-10:** the question was ALREADY on mail before this
> finding was written up - it is Q2 of
> `correspondence/2026-08-08-june-test-questions-SENT.md`, sent 2026-08-08
> and unanswered. It is chased as item 4 of the 2026-08-10 one-message
> draft, marked as amount-changing. Both halves of the find were
> re-verified first-hand on 2026-08-10 (58/58 active portability cells
> zero; their June sheet's row for that policy read directly: rate 0.1,
> net payable 6679.142372881356). **Do NOT send it a third time** - chase,
> do not re-ask.

**Do NOT guess 10%**: that value
was hand-entered in their sheet (the sheet's own rate chart has no entry for
that key), and 10% is the Regular/70% Care rate while the partner in question
is SAAS/85%, whose Care fresh rate is 12%.

**Until it is answered:** every health portability policy in the July book
pays nothing. **Seams:** (a). **Effort:** minutes to ask, hours to load.

---

## R-1 - CLEAN THE JULY CYCLE BEFORE ANY REAL UPLOAD  [BLOCKER]

**The find.** Hosted carries ingestion batch 6 - a TEST upload, 384 staged
rows, of which 5 became Policies - and it is stamped `cycle_month =
2026-07-01`. `calc_runs.scope_for_cycle` (calc_runs.py:129-140) selects
`Policy.objects.filter(ingestion_batch__cycle_month=cycle_month)`, and
`payouts` scopes the Master Payout sheet the same way (payouts.py:267-279).

**Therefore, with nothing changed:** those 5 test policies get real
CommissionRecords in the first real run, appear on the Master Payout sheet,
can be sent for approval, get signed by four humans, and land inside a
per-partner payout batch and a FROZEN partner document. Test data inside the
client's first real payout package. If any of it prices, it is money.

**Worse, and the reason this is first:** ingestion de-dups against EXISTING
Policy rows globally by `dedup_key` (ingestion.py:498-516). If the real July
book contains those same policies, they come back DUPLICATE or HELD-conflict -
so the test-parsed rows would stand IN PLACE OF the real ones. And batch 6 was
parsed with the WRONG template ('Master Payout Sheet'), whose column B holds
CUSTOMER names where the closure export puts the insurer - so their stored
values may be mis-columned.

**There is no delete route.** urls.py:18-32 exposes upload / list / detail /
consolidate / revalidate only; the detail view is GET-only (views.py:154-156).
Django admin exists but `bootstrap_users` never grants `is_staff`, so no real
hosted account can reach it. A guarded DB act is the only route.

**Do:** a dry-run-first, abort-whole DB act that asserts the batch identity
(pk 6, its filename, `CommissionRecord` count == 0) before deleting its 5
Policies and the batch. Re-check
`Policy.objects.filter(ingestion_batch__cycle_month='2026-07-01').count() == 0`
afterwards. Take a backup immediately before and after.

**Alternative if that feels too sharp:** upload the real book under a
different `cycle_month` and record why - but then every downstream screen must
be driven on that cycle, which is a footgun of its own. Prefer the clean-up.

**Ask the client first (one line, Monday):** "was that 30-July upload July
data or a test?" We have never asked. **Seams:** (c). **Effort:** hours.

---

## R-2 - THE ZERO-RATE SWEEP HAS NO TOOL  [HIGH]

Queue S7 calls the zero-rate sweep **mandatory**, because the June pass found
a Care portability cell resolving to an explicit `0.0000` -> status
CALCULATED with a ZERO payout, where the client actually paid 10%.

**A zero rate is the one shape that pays nothing WITHOUT raising a hold.**
Every other failure routes to HOLD and is loud. This one is silent and looks
finished.

**Verified: no mechanism exists.** No report, no filter, no run-summary count
(`grep` over reports.py / payouts.py / calc_runs.py finds only an unrelated
`ZERO` Decimal constant). Today the sweep is a human remembering to look, with
no screen that would show it.

**Do:** the smallest honest thing - a read-only management command (and, if
time allows, a Reports entry) listing every CALCULATED record in the cycle
whose computed commission is zero, or whose resolved rate is zero, while net
premium is greater than zero. Columns: policy no, partner, insurer, product,
premium, rate, payout, provenance. It reads computed records; it recomputes
nothing and imports no engine internals.

**Gate:** this list is shown to finance BEFORE any approval. A zero that
finance confirms is fine; a zero nobody looked at is the failure mode.
**Seams:** none (read-only). **Effort:** hours.

---

## R-3 - THE NAME-MAPPING ROUND TRIP  [HIGH - this is where the rupees are]

Names were the ONLY hold class at validation in June (368 of 383 rows).

### R-3a - the client artifact does not exist

Nothing in the product produces the list a non-technical person can answer,
and the rupee-value lever the fallback plan explicitly depends on ("tell Pooja
the row count AND THE RUPEE VALUE her sheet is blocking") is **computed
nowhere**. `ingestion.unresolved_masters` (ingestion.py:642) returns names and
row counts to the Closure screen; there is no export and no money attached.

**Measured from the proven backup (author, first-hand):** after today's ten
aliases, **42 distinct spellings still block 148 rows carrying ~Rs 39.8 lakh
of net premium** - 25 insurer spellings (77 rows, Rs 26.7L) and 17 partner
spellings (71 rows, Rs 13.1L). Plus 40 rows that are file defects, not names.

### R-3b - AND THAT 42 IS A LOWER BOUND

A row reports ONE reason. Where the insurer fails first, the partner name is
never even reported. **Re-derived first-hand: 192 further rows are held on an
insurer whose PARTNER name would ALSO fail, across 30 more distinct partner
spellings** - `Tirupati` (102 rows), `XLNC` (32), `Bonvista`, `Prithvi
Money`, `Abchlor`, `LEAZ9`, `ASHIKA`, `Jericho Ventures`, `MMPL` and others.
So the true partner list is ~30+, not 17, and fixing insurers alone will
UNCOVER a second wave rather than clear the queue. Anyone planning Tuesday off
the 42 figure will be wrong by a factor of two.

**Do:** one read-only command that walks a staged batch and emits BOTH layers
of unresolved names - partner and insurer, each with row count and summed net
premium, and each partner spelling that is currently MASKED behind an insurer
hold. Output as .xlsx (the K-2 internal-artifact pattern already used by
reports_export). That is the sheet Pooja fills in.

### R-3c - two mapping layers, and only one has a UI

Resolving a name at INGESTION does not make a row payable. The rate layer
matches `MembershipEntry.source_key` BYTE-EXACT, and `grid_membership` has
**no API route, no serializer and no screen** (verified: zero hits across
views.py, urls.py, serializers.py and frontend/src) - it is reachable only
through the `map_grid_names` command, and its aliases are month-scoped so they
do not carry into a new month.

**Consequence to state out loud in the run plan:** a row can resolve its
partner and insurer cleanly at ingestion and STILL hold at rate resolution.
Expect it, and budget a second mapping pass on the grid side.

### R-3d - the applying side

Partner and insurer differ: `partners.py` has add_alias AND remove_alias;
`insurers.py` has add_alias ONLY (verified: `grep -c "def remove_alias"` =
1 and 0). **A wrong insurer alias cannot be undone through any route in the
product.** Given ~25 insurer spellings to map under time pressure, review each
pair before applying - the dry-run table is the belt.

**Seams:** (c) for the applies. **Effort:** hours for the export; the applies
are minutes each but there are dozens.

---

## R-4 - THE DOCUMENTS WILL PRINT WRONG  [HIGH]

Verified against the proven hosted backup and the code:

1. **HSN/SAC and PAYMENT_TERMS are ABSENT on hosted.** Only `HOME_STATE_CODE`
   = '19' is set. `document_config` has NO safe default by design, so every
   partner payout advice prints **"Not on record"** for both. Fix is a
   `set_document_config` append per key - minutes - but needs the values.
2. **Six GST-registered partners have no `state_code`** (Clement Rosario,
   Arya Chanakya Securities And Commodities, Dhan Ensure IMF Private Limited,
   Cap2H Technology Ltd, Insurance Mantri, GNC Online Services Private
   Limited). Their advice prints the LOUD "GST split withheld" banner rather
   than a CGST/SGST or IGST split. That refusal is CORRECT behaviour - never
   silence it - but it is six visibly incomplete documents unless the states
   are supplied. (21 partners in total have no state_code; only these six are
   GST-registered, so only these six print the banner.)
3. **The issuer name is a hardcoded literal that disagrees with the client's
   own GST certificate.** invoices.py:589 and :888 print 'BeyondSure' /
   'BeyondSure Insurance Brokers'; the certificate names **SHRIGODA INSURANCE
   BROKERS LIMITED**, GSTIN 19ABHCS7367M1ZF. There is also no field anywhere
   for BeyondSure's own GSTIN. The ask is drafted
   (`correspondence/2026-08-09-entity-name-and-nudge-DRAFT.md`) and UNSENT.

**Mitigating fact, worth keeping in view:** seam (b) is closed - documents
freeze to the store and are dispatched by nobody - so a wrong name is caught
before any partner sees it and is fixed by a constant change plus regenerate.
It is not a catastrophe; it is a Tuesday deliverable.

**Seams:** (c) for the config appends. **Effort:** minutes each, once answered.

---

## R-5 - THE TIRUPATI GUARDRAIL IS CONVENTION, NOT A CONTROL  [HIGH]

Queue S6 says, in bold, **never create the in-house entity "Tirupati"** -
creating it would attach a slab and MINT payouts on the client's own direct
business. Tirupati is the single largest masked name in R-3b: **102 rows**.

**But `PARTNER_EDIT_ROLES` = (OPERATIONS, FINANCE, ADMIN)** (partners.py:23),
and the Closure screen's create-master modal is exactly where an Operations
user lands when working the unresolved-names rollup. The person most likely to
create Tirupati is the person the screen invites to do it, at the moment the
screen says 12 names are blocking her file.

**Do:** the cheapest real control - a named refusal at the create-partner
entry point for the in-house entity spellings, with the reason printed
("this is BeyondSure's own direct business; its rows are recognised but not
payable - they hold on purpose"). Plus: the audit reports that nothing in the
create flow says a newly created partner has **no slab and therefore cannot be
rated**, so a well-meant creation produces rows that hold anyway, confusingly.
Say it in the modal.

**Seams:** none (a refusal narrows what can be written). **Effort:** minutes.

---

## R-6 - THE CLIENT ASKS, AS ONE MESSAGE, MONDAY MORNING  [BLOCKER on lead time]

> **DRAFTED 2026-08-10 (session 71 top-up 8):
> `correspondence/2026-08-10-run-week-asks-DRAFT.md`** - all seven items
> below plus the document-config values, the six missing partner GSTINs,
> the BeyondSure-Private-Limited question and five smaller rate questions,
> as ONE message with a stated cut-off. It also folds in and supersedes the
> unsent 2026-08-09 entity-name draft. **AWAITING TANISH'S SEND** - nothing
> has gone out. The two drafts flagged as factually wrong at the bottom of
> this section were re-read before drafting; the successor does not repeat
> their claims.

These are all lead-time items: started late they cannot be recovered, because
they are other people's hours, not ours.

1. **The filled name sheet** - the single biggest lever, no reply, and **no
   cut-off has ever been stated to her.** State one: answers by Tue 11 EOD or
   the unmapped rows hold and are reported.
2. **The TDS rate question (mail Q1)** - unanswered, and it DOUBLE-gates: it
   sets every partner's TDS AND it is the missing third required field
   blocking creation of the partners Pooja already green-lit.
3. **The entity name + BeyondSure's GSTIN** (R-4.3) - the answer is a code
   change, so it must land before the Thursday generate.
4. **Thursday 13 has never been put to the client.** Every outbound still says
   "the 15th", and no signer has been asked to be free Wed/Thu. Confirm the
   handover date explicitly.
5. **Was the 30-July upload July data or a test?** (R-1.)
6. **Policies issued before 1 July (mail Q4)** - unanswered; everything we
   loaded is effective 2026-07-01, so those rows hold. Measured June tail was
   25 of 383. Report the count either way.
7. **The two open rate adjudications** (zero-rate portability, ICICI Elevate)
   - one of them pays NOTHING silently, which is exactly R-2.

**Also:** two drafts sitting on disk are now factually WRONG (they tell Pooja
the live portal lacks mapping work that was applied today). Re-read before
sending anything. **Effort:** needs another human - that is the point.

---

## R-7 - DURABILITY AND HYGIENE  [MEDIUM, but dated]

- **The paid DB upgrade is still untaken.** Deepak approved and funded it
  2026-08-06. The free instance self-deletes ~19 Aug and holds the ONLY copy
  of the frozen payout documents (`CONCORD_DOCUMENT_STORAGE` defaults to DB).
  Two proven backups now exist, so this is no longer an emergency - but the
  upgrade is still the fix, and it is with the client's IT unconfirmed.
- **Move a backup copy off this laptop.** Both proven dumps live in one place.
- **Re-run `db_backup.py` after every figure-producing step** during the run
  week, not once.
- **Credential hygiene, all still open:** the plaintext account handout is
  still on disk past its runbook delete step; the Render dashboard credential
  is held by a client contact and has not been rotated; 2FA is not on.

---

## Operating rules for the run week (write these into the day plan)

1. **Consolidate is a one-way door.** `revalidate_batch` LOUD-refuses a
   CONSOLIDATED batch (ingestion.py:731-736), and the Consolidate button has
   NO confirmation and does not say how many HELD rows it will strand
   (Closure.tsx:624-655). It has already stranded 339 rows once on hosted.
   **Resolve every name and Re-check until the rollup stops shrinking;
   consolidate ONCE, last.** Recovery is a re-upload as a fresh batch, not a
   client round trip - but it costs hours we do not have.
2. **Back up before and after every act that writes.**
3. **Rehearse the approval chain inside the run.** Nobody has ever clicked
   Approve on this platform and hosted has nothing to practise on. After the
   calculation, walk all four through ONE OR TWO records together and watch
   the same-actor guard behave, THEN bulk-approve. Budget 15 minutes.
4. **Step 3 and step 4 must be different people.** If the finance-executor
   account is not a separate human, Deepak signs step 3 and Tanish (Admin)
   signs step 4. That works on the 13th because Tanish is there. It would not
   work on the 15th.
5. **A zero payout is not a finished payout** until finance has seen it (R-2).

## Suggested order

Tonight/Sunday, no one else needed: R-2 (zero-rate tool), R-3a/R-3b (the
export), R-5 (the guardrail).
Monday first thing: R-6 (the single client message), then R-1 once she
answers what batch 6 is.
Tuesday as answers land: R-4 config appends, the name applies, R-7 upgrade.
