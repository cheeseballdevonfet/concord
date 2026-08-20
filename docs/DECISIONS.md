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
| D-15 | **SME Fire prices on the Preferred/Referred row by default** - `Fire (Preferred/Referred)` (grid row 7), NOT `Fire (Decline)` (row 8). Applies unless the exception is flagged on the policy. **APPLIED 2026-08-14 on BOTH instances** (`scripts/sme_subline_apply.py`): `sme_sub_line_map` maps `Fire Insurance` -> `FIRE_PREFERRED_REFERRED` for all three SME insurers. Re-verified 2026-08-15 by reading the database: the July Fire policy `NI5130007328` prices at 12.0000%. The Decline exception still cannot be READ - D-22 / F-4. | Pooja, 2026-08-14 mail, verbatim "go for Preferred unless specifically mentioned in the remarks column" | 2026-08-14 |
| D-16 | **Tata AIG group health prices on the `Tata AIG GMC` row (row 20), not the combined `GMC/GPA/GTLI` row (19).** Covers the two Group Mediclaim policies outright. **The Group Personal Accident half of this row was an INFERENCE and it was WRONG - see D-23**, which supersedes it: a PA policy prices on the HEALTH grid's PA row, not on any SME line. Leaving it unapplied on 2026-08-14 is what stopped Rs 30,508.47 pricing on the wrong grid. **APPLIED 2026-08-14 FOR GROUP MEDICLAIM ONLY** - both July GMC policies price (`0239921479` at 5%, `0239922157` at 6%). The Group Personal Accident row is DELIBERATELY absent from `sme_sub_line_map`, so `0239922493` (Rs 30,508.47) still HOLDs - now pending the D-23 act, not a client answer. Re-verified 2026-08-15. | Pooja, 2026-08-14 mail, verbatim "For Tata AIG, it will be the Tata AIG line." | 2026-08-14 |
| D-17 | **Policy `B6366274` (Care Health, "Asia") is TRAVEL, not SME.** It leaves the SME grid entirely; a travel route is a separate question. **FRONT DOOR DONE 2026-08-15, THE EXISTING ROW IS NOT** - `ingestion.TYPE_OF_POLICY_PRODUCT_OVERRIDES` re-points `Type Of Policy` = 'Asia' to TRAVEL, so the next book classifies it with no human in the loop (7 tests, RED/GREEN proven by emptying the table). That table cannot reach a policy ingested before it existed, so the single row already in the database is corrected by `scripts/s98_travel_reclassify.py` - **APPLIED ON BOTH INSTANCES 2026-08-15 - D-17 IS CLOSED.** Local first, then hosted through `.\scripts\hosted_apply.ps1 -Act s98_travel_reclassify.py` (proven backup 4010 rows -> apply -> proven backup 4012 rows; the +2 delta is exactly the two audit rows, so nothing extra was created). Hosted read back independently afterwards: `product=TRAVEL`, `status=CALCULATED`, `rate_used=12.0000`, `net_payable=98.38`, `hold_reason` empty, with `POLICY_PRODUCT_RECLASSIFIED` at 10:09 UTC and `calc_run_executed` (`scope=142 held=102`) at 10:22. The cycle now reads 40 priced / Rs 1,40,967.90 / 15 partners / 102 held. | Pooja, 2026-08-14 mail, verbatim "It's Travel" | 2026-08-14 |
| D-18 | **IndusInd General Insurance and Care Health Insurance Ltd are SME Category A.** These are exactly the two insurers `grid_name_maps.py` records as having no category, and the reason their policies HOLD. Two `sme_insurer_category` entries (the table already holds 18). She adds them to the grid itself going forward. **APPLIED 2026-08-14 on BOTH instances**: `sme_insurer_category` now carries 20 entries including `IndusInd General Insurance -> CAT_A` and `Care Health Insurance Ltd -> CAT_A`. Re-verified 2026-08-15: both July IndusInd SME policies price (11% Burglary, 12% Fire). | Pooja, 2026-08-14 mail, verbatim "It will come under Cat A. (will be added in Grid going forward)" | 2026-08-14 |
| D-19 | **`Type of Policy` is the column to rely on for segment classification, in every file, going forward.** Confirms the field the SME sub-line mapping must read: `segment` is EMPTY on all ten July SME policies while `product_attributes['type_of_policy']` is populated on all of them. | Pooja, 2026-08-14 mail, verbatim "Yes it will be in every file" | 2026-08-14 |
| D-20 | **PAY-12 SETTLED 2026-08-15, and the answer is an ASYMMETRY, not a flag flip. GENERATE stays open; STAGE refuses.** Generating builds a working document - ops must SEE what is owed before chasing a signature, and nothing leaves the building from GENERATED, so refusing it buys nothing. Staging is the platform telling a human READY TO SEND, and because seam (b) means Concord dispatches nothing itself, that handoff is the LAST machine-checkable moment before money leaves. So `REQUIRE_APPROVAL_TO_GENERATE` stays **False** and the new `REQUIRE_APPROVAL_TO_STAGE` is **True**: `stage_batch` raises before any write, and `can_stage` / `stage_blocked_reason` withdraw the action with the reason attached (drift reports first - it is the harder stop). Measured on the live database before flipping: 0 of 14 July batches would be refused. 8 tests pin the asymmetry; 19 fixtures that staged unsigned packages were corrected to sign first, and the gate was not relaxed anywhere. | Tanish, 2026-08-15, verbatim "i dunno what to do.. decide for me.." (D-20's own "l8r we specify how thats dealt" discharged) | 2026-08-15 |
| D-21 | **A rehearsal must never leave a PAID claim on the live ledger.** The 2026-08-14 e2e run recorded batch 6 as PAID Rs 3,964.18 on 2026-07-31; no partner was paid. Reset to PENDING with NULL amount/date via `scripts/clear_rehearsal_ledger.py`, audited, reason written into the row. Other rehearsal traces (e2e.* approvals, the SYNTHETIC recon run and the holds it opened, XLNC's STALE batch) are KEPT and stamped, per D-E3. | Tanish, 2026-08-14, verbatim "yes fix that... they werent paid obv" | 2026-08-14 |
| D-22 | **The Fire Preferred-vs-Decline flag lives in the `Remark` column** - this SETTLES C-03, which was contested between `Remark` and `Type of Policy`. Nothing in July is affected: 0 of 142 policies carry any remark. **BUT the mapping applied 2026-08-14 cannot READ it** - see F-4; a Decline arriving next month would price Preferred (12% vs 4%, 3x too high) unless the gap is closed first. | Pooja, WhatsApp 2026-08-14 17:00, verbatim "Let's keep it as a column 'Remark '; it will be convenient for the operations team." | 2026-08-14 |
| D-23 | **A Personal Accident policy prices on the HEALTH grid's PA row** (the block at the foot of the grid), NOT on an SME line - this SUPERSEDES the GPA half of D-16, which was our inference and was wrong. The row exists on both books: TYPE_1 `ROW_PA` FRESH 12.0000 / RENEWAL 10.0000 (the cell she circled), TYPE_2 15.0000 / 12.0000. `0239922493` (Money2me, TYPE_2, `plan_type` Fresh, Rs 30,508.47) is `product=SME` today and must move to HEALTH - the D-17 travel shape (front-door override + a one-row correction), NOT an SME mapping. **BUILT s99 (Tanish's go, 2026-08-19); THE ACT IS PREPARED AND DRY-RUN PROVEN, NOT YET APPLIED.** Applying it needed TWO changes, because moving the policy alone would have been a SILENT WRONG RATE: `health_rate_row` maps every insurer to its own row unconditionally, so a PA policy on HEALTH would have priced on `ROW_TATA_AIG`. (1) `rate_resolver._membership_lookup` now prefers the MOST SPECIFIC matching entry - measured first: 0 of the source keys across all 6 live tables carry both a generic and a conditioned entry, so no existing lookup can change; ties at equal specificity still HOLD. (2) `ingestion.TYPE_OF_POLICY_PRODUCT_OVERRIDES` re-points `Group Personal Accident` -> HEALTH at the front door. The act is `scripts/s99_pa_reclassify.py`, which adds a PA-conditioned entry for EVERY insurer in the table (the client grid carries PA as a standalone block with no insurer column, and a per-insurer entry would let another insurer's PA price silently on its ordinary row). LOCAL DRY RUN: rate **15.0000** off the loaded TYPE_2 `ROW_PA` cell - no rate invented - net payable **Rs 4,498.71**, calculated 40 -> 41, held 103 -> 102 (local), and EXACTLY ONE record moved. Partners stays 15, as predicted (Money2me already has a priced record, `0239922157`). 9 tests, RED/GREEN proven by reverting the resolver. **CORRECTED 2026-08-20, before anything was applied, after Tanish asked whether the fix survived new data - it did not, in two places. (i) SPECIFICITY WAS A COUNT** (`len(match_attrs)`), which let an entry carrying MORE attributes outrank one whose conditions are about something else entirely: two rivals, silently ranked, one of them priced. It is now a strict REFINEMENT test - an entry wins only if it states everything the other states AND more; rivals TIE and a tie HOLDs. The undecidable filter that shipped beside it was deleted, not adjusted: under refinement it is provably unreachable (an entry the winner refines names only attributes the winner also names, all of which are present, so it cannot have been undecidable), and every entry that IS undecidable names something the winner does not - a possible rival, which must keep blocking. **(ii) `match_attrs` compared strings VERBATIM** while the front door reads the same `Type of Policy` through `normalize.normalize_name` - so 'GROUP  personal Accident' would have been re-pointed onto the health grid and then MISSED its PA entry, matched the insurer's generic one, and priced on the ordinary health row: a plausible number, no hold, nothing to look at. Proven RED on the test rig at 10.0000 where 15.0000 is owed. Strings now compare casefolded + whitespace-collapsed; bools stay type-strict and 'GPA' stays a different token from 'Group Personal Accident'. 1659 tests green; the dry run is UNCHANGED - still exactly one record moved, still 15.0000 / Rs 4,498.71. See U-06 for the one thing this does NOT close. | Pooja, 2026-08-19 message + circled grid screenshot, verbatim "PA policy will take health Grid PA section in the end of the Grid" | 2026-08-19 |
| D-24 | **Policy `7700057776`'s zero premium is CORRECT** - a multi-year RENEWAL whose payout was already taken in an earlier year, so nothing is due now. It holds today on a TDS-config reason (issue date 2025-07-03 sits before any configured TDS row), not on the SME mapping, so it needs a disposition that records the confirmed zero. Does NOT reach `2800000046893900 000`, a multi-year in its FIRST year - whose RULE is settled by D-25; only its TENURE is missing. | Pooja, 2026-08-19, verbatim "Correct its a Multi year renewal policy whose payout already. So 0 given" | 2026-08-19 |
| D-25 | **A multi-year policy is FRESH, and the net premium is DIVIDED BY THE TENURE.** Registered late: she answered this on 2026-08-11 and it was re-asked twice afterwards (2026-08-15 mail, and revision 1 of the 2026-08-19 mail) because it lived in `correspondence/11jul2026_mail.md`, whose FILENAME says July while the mail is 2026-08-11 21:29. **What is still open is the TENURE NUMBER** for `2800000046893900 000` (Rs 62,221): `PT` and `PPT` are empty on all 252 rows and the promised remark column is not in our copy. Shipping the Fresh half WITHOUT the divide is a straight OVERPAYMENT, so the policy stays held until the tenure lands. | Pooja, 2026-08-11 mail item 21, verbatim "will come under Fresh. And the net premium will be divided by the tenure of the policy(e.g Tenure). Will be provided to you under the remark" | 2026-08-11 |
| D-26 | **Portability pays ZERO by rule**; a special case is handled partner-to-partner. The DISPOSITION is the 2026-08-12 line: hold for review for now, and it can be made zero once management confirms. So the three July zero-rate portability policies (Rs 94,409) are correctly held, and the ONLY thing outstanding is management's confirmation - not the rate, which must never be re-asked. | Pooja, 2026-08-11 mail item 17, verbatim "Portability. As I mentioned in earlier mails, it was a special case. By rule it will be 0 only. Special case will be handled partner to partner basis." | 2026-08-11 |
| D-27 | **Policy `B6894857`, which arrived twice with two different customer names, is KEPT SEPARATE for now** - an INTERIM handling, not the resolution. On 2026-08-12 she added that her team is reviewing the policy numbers and she will revert, so a status chase is legitimate but re-asking "one policy or two" is not. Authorship of the interim line was uncertain when mined (it carries none of the `---` reply markers she used on the items around it) and was RESOLVED by comparing our own sent mail, `2026-08-11-consolidated-open-asks-SENT.md:170-172`, which ends at "Is that one policy or two?" and contains no such sentence - so the words are hers. | Pooja, 2026-08-11 mail item 13, verbatim "Keep it separate for now." | 2026-08-11 |

---

## CONTESTED - answered twice, differently. Do NOT apply either side without a confirming line.

| # | Question | The conflict | Blocks |
|---|----------|--------------|--------|
| C-01 | **Which GST registration do payout documents print - `19` (Kolkata/WB) or `27` (Mumbai/MH)?** | Pooja 2026-08-05 21:25 sent "kolkatta GST" + certificate `19ABHCS7367M1ZF`. Pooja 2026-08-12 (WhatsApp) said payouts are raised from "shrigoda insurance brokers limited mumbai gst `27ABHCS7367M1ZI`". **THIRD data point, 2026-08-12 mail item 13, siding with Kolkata: "We are currently taking all payout under Shrigoda GST which i shared with you earlier. Which is in Kolkata, so IGST will be applicable."** Same PAN `ABHCS7367M`, two live registrations. Both instances carry `19` today, so nothing is mis-set - but 2 of 3 answers say Kolkata and one says Mumbai, and the two same-day answers disagree. NOT closed without Tanish's confirming line. | The printed GST split on **30 of 51 known-state partners**. No amount changes; the attribution does. Measured s94. |
| C-02 | **Who answered item 14 - Deepak or Pooja?** | The nudge is recorded as sent to Deepak (s93 follow-on 6, Tanish verbatim "to deepak"); Tanish later said of the same thread "it was answered by pooja". | Provenance on an audited outbound record (AUD-G4-001), and whether C-01 is one person contradicting themselves. |

---

## STILL OPEN WITH THE CLIENT

Tracked in full at `correspondence/2026-08-12-consolidated-open-asks-2-ANSWER-LOG.md`.
Do not duplicate that table here - this file records only what is SETTLED or
CONTESTED. Check the answer log before asking the client anything.

---

## THE ANSWER INDEX - check it with a command, not from memory

`docs/CLIENT_ANSWER_INDEX.jsonl` holds **375 answers** mined from all 32
correspondence files on 2026-08-19 (202 FULL, 82 PARTIAL, 68 DEFERRED, 23
AMBIGUOUS), each with the client's words VERBATIM, who said them, the date and
the `file:line`. It exists because four separate times we put a question to the
client that they had already answered - their answers were scattered, one file
is saved under a date that contradicts the mail inside it, and every check was
done by hand with a different scope.

**Before ANY question goes to the client:**

```
python scripts/ask_check.py correspondence/<the-draft>.md
```

It scores every numbered ask against the index, prints the quote and the source
line for anything that looks answered, and EXITS NON-ZERO. It does not decide -
a `DEFERRED` row ("management will confirm", "my team is reviewing") is a
legitimate reason to ask again, and an `AMBIGUOUS` row means quote their
sentence back rather than re-ask it. Open every cited line before sending, and
if an ask survives, write down in the draft why.

**The index is a record, not an oracle.** Each row is a claim: re-open the
`file:line` before acting on one. And answers given on WhatsApp or a call that
were never written into `correspondence/` cannot be in it - that gap needs a
human.

---

## LIVE RISKS - money about to move on an unconfirmed input

Found 2026-08-19 by an adversarial sweep over the correspondence record, each
then re-verified first-hand against the live data. None is a defect in the
platform; each is an INPUT we hold that the client has not confirmed, on
figures that are already priced and ready to pay. All four are asked in
`correspondence/2026-08-19-consolidated-queries-DRAFT.md`. **Do not apply any
of them without an answer - and do not let them fall off this list.**

| # | Risk | Measured exposure | Asked as |
|---|------|-------------------|----------|
| R-1 | **We may have run July off the wrong sheet.** `Master Final Sheet` (252 rows) is what we loaded; `final Sheet` holds 266 - 14 policies we never ingested, Rs 3,81,830.19. Ten are Tirupati, but FOUR are paying partners (Panam Capital x2, Bonvista, Abchlor). `final Sheet` is also the only sheet carrying `Policy Start Date`. | **Rs 47,728.19** of payable-partner premium possibly absent from July | ask 3 |
| R-2 | **Health renewals for insureds aged 60+ price at the wrong rate.** Both July grid books carry "Note: Renewals for Ages 60 and above = 6%" and the health grid has a live `age_sa_band` dimension, but NO policy carries a customer age (0 of 143). Seven health renewals price at 8.0-10.5% today. The note's SCOPE was answered AMBIGUOUSLY on 2026-07-11 - "Unless explicitly mentioned otherwise, it will remain 6% for all insurers. (where categories are not mentioned in the grid)" - the trailing parenthesis reading either as an aside or as a restriction; the mail quotes it back and asks which, rather than re-asking. | 7 policies, Rs 2,57,976 premium, 6 partners - all inside the 40 ready to pay; overpayment if any insured is 60+ | ask 8 |
| R-3 | **We may be adding GST to a partner that is not registered.** `GNC Online Services Private Limited` is `gst_registered=True` in our master and its July record `35018302202600` carries Rs 926.94 of GST. Her 2026-08-11 answer names GNC among the partners whose GST status is unconfirmed, and their own 7-Aug API showed Non-GST. | **Rs 926.94** of GST on one live record | ask 9 |
| R-4 | **We may be deducting the wrong TDS.** She wrote "Until then, we will be giving them 1%" for six named partners; we hold all six at 2%. `Clement Rosario` is live in July at `tds_pct 2.00` (TDS Rs 36.19). | Rs 36.19 today, but it scales with every cycle | ask 10 |

---

## OPEN AND OWED BY US

| # | Item | Note |
|---|------|------|
| U-01 | ~~`HSN_SAC_CODE` and~~ `PAYMENT_TERMS` unset. **HSN CLOSED s95** - set to `9983` effective 2026-07-01 on BOTH instances, audited, resolving. | `PAYMENT_TERMS` remains unset and unanswered by the client; it renders a LOUD "not on record" rather than an invented line. Still owed. |
| U-02 | ~~The July book exists only on LOCAL. Hosted has 0 commission records.~~ **CLOSED s95 (2026-08-12).** | Hosted now carries the real July cycle: 142 policies, 35 priced, Rs 97,062.10, 12 partners - identical to local per partner. |
| U-03 | Render dashboard **Export** - **INITIATED by Tanish 2026-08-12** (his word, in chat). | Confirm it shows Complete in the dashboard's Recovery panel. Three restore-proven `db_backup.py` copies also exist off-host. |
| U-04 | ~~An EMPTY `DATABASE_URL` silently falls back to LOCAL SQLite instead of refusing.~~ **CLOSED s97 (PAY-8).** | `settings.py` now raises `ImproperlyConfigured` on a present-but-empty value, `db_backup.py` refuses it too, and every destructive command prints its ENGINE / NAME / HOST first (`core/db_target.py`). |
| U-05 | ~~`is_payable` / `non_payable_reason` are absent from every serializer and the whole frontend.~~ **CLOSED s97 (PAY-7).** | On `PartnerList`/`PartnerDetail`, on the Master Payout row (`non_payable`, quoting `partners.non_payable_note` verbatim), on the payout index row + drawer; NON-PAYABLE / NOT PAYABLE chips in both tables; added to `docs/PROPAGATION_MAP.md`. |
| U-06 | **A month rollover drops a membership REFINEMENT, and for `health_rate_row` that is now a WRONG RATE rather than a hold.** MembershipTables are per (product, name, effective_month) and the resolver reads exactly one - the latest on-or-before the policy date. `grid_membership` documents the non-carry as deliberate ("aliases do NOT carry into a new month's table - re-run the mapping command per month"), and that was fail-safe while a missing entry meant NO entry and therefore a HOLD. It is not fail-safe any more: after the D-23 act `health_rate_row` carries a generic entry AND a PA refinement for all 39 insurers, so the August book creates a fresh table holding the generic entries ONLY, and an August PA policy then matches the generic entry and prices on the insurer's ordinary health row, silently. NOT triggered by the D-23 act - the trigger is the NEXT grid load, a deliberate human act. Verified 2026-08-20: `grid_loader.persist_draft` only ever writes entries whose signature has EMPTY match_attrs and never deletes, so re-loading THIS month is safe; it is the new month that starts bare. **Needs a decision before the August book is loaded** - refuse the load when a superseded table carried refinements, or carry refinements forward (non-empty `match_attrs` ONLY, never plain aliases) under their own audit action. |
