# DECISIONS - the settled-answer register

> **Purpose: stop re-asking what is already decided.** One line per settled
> decision, newest first, each with its SOURCE and DATE. Loaded into every
> session by `scripts/context_pack.py`, so a decision here costs nothing to
> consult and there is no excuse for asking about it.
>
> **Created 2026-08-12 (session 94) after a real failure.** Claude read
> `docs/DEMO_SCRIPT_2026-08-11.md` - whose header names the HOSTED instance as
> the venue - and then asked Tanish to decide local-vs-hosted anyway. It also
> asked whether to commit, which `CLAUDE.md`'s own end-of-session checklist
> mandates. Both answers existed in files already loaded. The gap was not
> context size; it was that settled answers had no single cheap place to live.
>
> **Rules for this file**
> 1. A row is SETTLED only with a citable source - a file, a dated message, or
>    a recorded verbatim quote. No row from memory.
> 2. CONTESTED is a first-class state. A decision that was settled and is now
>    in doubt gets moved to the CONTESTED table, never silently flipped.
> 3. Superseding a row means editing it in place and stamping the new source.
>    This file is NOT append-only - it answers "what is true now".
> 4. Before asking the user ANY question, check this file. If the answer is
>    here, the question is a rule violation.

---

## SETTLED - do not re-ask

| # | Decision | Source | Since |
|---|----------|--------|-------|
| D-01 | **The client demo/launch runs on the HOSTED instance** (`https://concord-81gy.onrender.com`), not local. Local is the build box. | `docs/DEMO_SCRIPT_2026-08-11.md` header: "Venue: the HOSTED instance" | 2026-08-10 |
| D-02 | **Every completed act is committed** through the `scripts/git-hooks` pre-commit hook. Never `--no-verify`. Do not ask whether to commit. | `CLAUDE.md` end-of-session checklist | standing |
| D-03 | **Motor is platform-held** until finance settles the OD/TP basis matrix. Deepak's own decision. Note this is now THREE gates: the engine hold, both motor grid versions are `DRAFT`, and `MotorBasisRule` is 0 rows. | D-2 / OQ-8; re-measured s94 | 2026-07 |
| D-04 | **Tirupati is in-house - no payout.** `BeyondSure Private Limited` (partner id=9) is flagged non-payable with a mandatory reason. | Pooja, 2026-08-11 mail item 14, verbatim "no payout. its under Tiupati." | 2026-08-11 |
| D-05 | **The engine formula is blessed and FROZEN**: drop-tier, GST-inclusive `/(1+gst%)` divisor. The compute region is md5-locked; any edit needs a fresh seam-(a) sign-off. | s62 BLESS; `scripts/freeze_region.py` | 2026-08-03 |
| D-06 | **Rounding is round-at-END, ROUND_HALF_UP, each stored figure quantized independently.** | D-1, s55 | 2026-08 |
| D-07 | **The outbound instrument is a PAYOUT ADVICE**, not a tax invoice or credit note. | finance confirmation, 2026-07-22 | 2026-07-22 |
| D-08 | **Rate representation is the per-CELL DISPLAYED value**, not the raw float. | s62 BLESS (the "integer percent" gloss was evidence-corrected) | 2026-08-03 |
| D-09 | **The hosted DATABASE is on the paid Basic-256mb plan.** The 2026-08-19 free-tier expiry no longer applies. Recovery window is 3 days. | Tanish, 2026-08-11; `render.yaml` | 2026-08-11 |
| D-10 | **Approval chain is Pooja -> Rashi -> Deepak -> Finance**, with a same-actor guard (a distinct person per consecutive sign-off). | `APPROVAL_CHAIN`; DR-5 / D-3 | 2026-07 |
| D-11 | **`PartnerSlabAssignment` rows are authoritative** over the legacy `Partner.partner_slab` FK. Resolve only via `partner_slabs.slab_for`. | s25 | 2026-07 |
| D-12 | **Nothing is dispatched by the platform.** Staging is STAGED-only; every send is Tanish's own act from his own client. | seam (b), by construction | standing |
| D-13 | **The client's SAC code is 9983**, description "Being support in lead generation". | Pooja, WhatsApp 2026-08-12 | 2026-08-12 |
| D-14 | **Documents print SHRIGODA INSURANCE BROKERS LIMITED**, not BeyondSure. **BUILT s97 (PAY-4)**: `DocumentConfigKey.ENTITY_NAME`, resolved by `document_config.entity_name`; FOUR hardcoded sites removed (the audit found three - the fourth was the place-of-supply "missing" sentence). Unset renders a LOUD `ENTITY NAME NOT ON RECORD`, never a default. **SET ON BOTH INSTANCES 2026-08-13** - local `DocumentConfig` id=4, hosted id=3, both effective 2026-07-01, each verified by reading it back off the database after the write. Nothing further is owed on D-14. | Pooja, WhatsApp 2026-08-12 | 2026-08-12 |
| D-15 | **SME Fire prices on the Preferred/Referred row by default** - `Fire (Preferred/Referred)` (grid row 7), NOT `Fire (Decline)` (row 8). Applies unless the exception is flagged on the policy. **Not yet applied - seam (a).** | Pooja, 2026-08-14 mail, verbatim "go for Preferred unless specifically mentioned in the remarks column" | 2026-08-14 |
| D-16 | **Tata AIG group health prices on the `Tata AIG GMC` row (row 20), not the combined `GMC/GPA/GTLI` row (19).** Covers the two Group Mediclaim policies outright. Group Personal Accident is read as covered too because the question she answered named GPA explicitly - flagged in the answer log as an INFERENCE worth one confirming line (Rs 30,508.47). **Not yet applied - seam (a).** | Pooja, 2026-08-14 mail, verbatim "For Tata AIG, it will be the Tata AIG line." | 2026-08-14 |
| D-17 | **Policy `B6366274` (Care Health, "Asia") is TRAVEL, not SME.** It leaves the SME grid entirely; a travel route is a separate question. **Not yet applied.** | Pooja, 2026-08-14 mail, verbatim "It's Travel" | 2026-08-14 |
| D-18 | **IndusInd General Insurance and Care Health Insurance Ltd are SME Category A.** These are exactly the two insurers `grid_name_maps.py` records as having no category, and the reason their policies HOLD. Two `sme_insurer_category` entries (the table already holds 18). She adds them to the grid itself going forward. **Not yet applied - seam (a).** | Pooja, 2026-08-14 mail, verbatim "It will come under Cat A. (will be added in Grid going forward)" | 2026-08-14 |
| D-19 | **`Type of Policy` is the column to rely on for segment classification, in every file, going forward.** Confirms the field the SME sub-line mapping must read: `segment` is EMPTY on all ten July SME policies while `product_attributes['type_of_policy']` is populated on all of them. | Pooja, 2026-08-14 mail, verbatim "Yes it will be in every file" | 2026-08-14 |
| D-20 | **`REQUIRE_APPROVAL_TO_GENERATE` stays OFF for now, deliberately.** Batches can be generated with zero signatures; that is knowingly accepted WHILE TESTING so rehearsal runs are not blocked. How it is finally dealt with gets specified later - it is NOT closed, and it must be settled before a real cycle pays. This is PAY-12, the only PAY item still open. | Tanish, 2026-08-14, verbatim "for testing we keep that open... l8r we specify how thats dealt" | 2026-08-14 |
| D-21 | **A rehearsal must never leave a PAID claim on the live ledger.** The 2026-08-14 e2e run recorded batch 6 as PAID Rs 3,964.18 on 2026-07-31; no partner was paid. Reset to PENDING with NULL amount/date via `scripts/clear_rehearsal_ledger.py`, audited, reason written into the row. Other rehearsal traces (e2e.* approvals, the SYNTHETIC recon run and the holds it opened, XLNC's STALE batch) are KEPT and stamped, per D-E3. | Tanish, 2026-08-14, verbatim "yes fix that... they werent paid obv" | 2026-08-14 |

---

## CONTESTED - answered twice, differently. Do NOT apply either side without a confirming line.

| # | Question | The conflict | Blocks |
|---|----------|--------------|--------|
| C-01 | **Which GST registration do payout documents print - `19` (Kolkata/WB) or `27` (Mumbai/MH)?** | Pooja 2026-08-05 21:25 sent "kolkatta GST" + certificate `19ABHCS7367M1ZF`. Pooja 2026-08-12 (WhatsApp) said payouts are raised from "shrigoda insurance brokers limited mumbai gst `27ABHCS7367M1ZI`". **THIRD data point, 2026-08-12 mail item 13, siding with Kolkata: "We are currently taking all payout under Shrigoda GST which i shared with you earlier. Which is in Kolkata, so IGST will be applicable."** Same PAN `ABHCS7367M`, two live registrations. Both instances carry `19` today, so nothing is mis-set - but 2 of 3 answers say Kolkata and one says Mumbai, and the two same-day answers disagree. NOT closed without Tanish's confirming line. | The printed GST split on **30 of 51 known-state partners**. No amount changes; the attribution does. Measured s94. |
| C-02 | **Who answered item 14 - Deepak or Pooja?** | The nudge is recorded as sent to Deepak (s93 follow-on 6, Tanish verbatim "to deepak"); Tanish later said of the same thread "it was answered by pooja". | Provenance on an audited outbound record (AUD-G4-001), and whether C-01 is one person contradicting themselves. |
| C-03 | **Which column flags a Fire policy as `Decline` rather than Preferred/Referred - `Plan Type` or `remarks`?** | 2026-08-07 (items 3/4/7) said `Fire (Decline)` appears VERBATIM in the **Plan Type** column. Pooja 2026-08-14 says the exception is *"specifically mentioned in the **remarks** column"*. Different fields. **Does NOT affect July** - measured on the live book, all four July Fire policies carry `plan_type` in ('Fresh','Renewal') and `remark` = '', so BOTH readings give Preferred. | Only a future cycle in which a Decline actually appears. Not a July blocker. |

---

## STILL OPEN WITH THE CLIENT

Tracked in full at `correspondence/2026-08-12-consolidated-open-asks-2-ANSWER-LOG.md`.
Do not duplicate that table here - this file records only what is SETTLED or
CONTESTED. Check the answer log before asking the client anything.

---

## OPEN AND OWED BY US

| # | Item | Note |
|---|------|------|
| U-01 | ~~`HSN_SAC_CODE` and~~ `PAYMENT_TERMS` unset. **HSN CLOSED s95** - set to `9983` effective 2026-07-01 on BOTH instances, audited, resolving. | `PAYMENT_TERMS` remains unset and unanswered by the client; it renders a LOUD "not on record" rather than an invented line. Still owed. |
| U-02 | ~~The July book exists only on LOCAL. Hosted has 0 commission records.~~ **CLOSED s95 (2026-08-12).** | Hosted now carries the real July cycle: 142 policies, 35 priced, Rs 97,062.10, 12 partners - identical to local per partner. |
| U-03 | Render dashboard **Export** - **INITIATED by Tanish 2026-08-12** (his word, in chat). | Confirm it shows Complete in the dashboard's Recovery panel. Three restore-proven `db_backup.py` copies also exist off-host. |
| U-04 | ~~An EMPTY `DATABASE_URL` silently falls back to LOCAL SQLite instead of refusing.~~ **CLOSED s97 (PAY-8).** | `settings.py` now raises `ImproperlyConfigured` on a present-but-empty value, `db_backup.py` refuses it too, and every destructive command prints its ENGINE / NAME / HOST first (`core/db_target.py`). |
| U-05 | ~~`is_payable` / `non_payable_reason` are absent from every serializer and the whole frontend.~~ **CLOSED s97 (PAY-7).** | On `PartnerList`/`PartnerDetail`, on the Master Payout row (`non_payable`, quoting `partners.non_payable_note` verbatim), on the payout index row + drawer; NON-PAYABLE / NOT PAYABLE chips in both tables; added to `docs/PROPAGATION_MAP.md`. |
