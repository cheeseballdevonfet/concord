# SPRINT: DEMO-READY (executor brief)

> **Authored 2026-08-10 (session 77) at Tanish's instruction.** The client
> wants a production-ready demo on 2026-08-11 for management and a launch on
> 2026-08-13. Pooja's filled name-mapping sheet arrived 2026-08-10 16:40
> (`client_data/name-mapping-for-pooja-2026-08-08 filled.xlsx` - protected,
> read-only). Tanish read the audit findings digest (all 40 records) and gave
> the go ON THE RECORD, verbatim:
> "I think you can apply the name mappings ... So, yes, apply the name
> mappings. So plan a sprint for that and all the things that can be fixed
> right now." and "paid database thing can be done tomorrow".
> HIS CHOSEN ORDER, explicit: apply the mappings BEFORE the remaining audit
> phases, test, and let the audit verify the applied state ("we could
> surface any issues that are there").
>
> **This brief enumerates the ONLY writes permitted.** Anything not listed:
> STOP and ask. The system audit (docs/SPRINT_SYSTEM_AUDIT_PLAN.md) stays
> ACTIVE and interleaves per section 6; audit slices remain read-only and
> fix nothing.

---

## 0. Session discipline (every slice, fresh chat each)

- Seams: (a) blessed calc logic - NOT touched by any slice here (no frozen-
  region edit, no motor activation, no rate change); (b) external sends -
  NOTHING dispatched, documents shown STAGED only, the mail draft is
  Tanish's own send; (c) real commission data - the s77 go covers ONLY the
  acts enumerated below. The July-run `--apply` and any hosted write beyond
  slice 4 need their own fresh recorded go.
- Evidence protocol per `DEFINITION_OF_DONE.md`: every claim with pasted
  output produced AFTER the last edit. Full preship before commit.
- The mapping source of truth is Pooja's filled sheet, read-only. Never
  edit anything under `client_data/`.
- Verbatim spellings matter everywhere (resolver matching is byte-exact
  after normalisation); copy names from the sheet/master, never retype.

## 1. SLICE 1 - LOCAL MAPPING APPLY (tonight, fresh chat)

> **DONE s78 (2026-08-10, WORKLOG s78):** Acts 1/2/4/5 executed as
> enumerated (13 insurers + 14 aliases, 12 partner aliases, 7 health grid
> pairs, June dry-run pasted). Act 3 REFUSED as built - batch 6 is
> CONSOLIDATED since the 08-07 test pass; the held rows only move via a
> fresh June re-ingest, which is UNENUMERATED and awaits Tanish's word.
> (s78 follow-ons: his OK is recorded verbatim; the ASSL alias landed
> under it; Tanish then ran the re-ingest HIMSELF - batch 7 staged
> 114 VALID / 97 DUPLICATE / 163 HELD / 9 ERROR exactly as predicted,
> consolidated to 114 policies, June dry-run scope now 210, engine
> untouched. Slice 1 is COMPLETE incl. the re-check; the June --apply
> stays its own gated act.)
> The read-only master-level probe stands in as the test: 113 of 277 held
> rows would resolve; 4 partner spellings surfaced that no list had. Act 6
> not triggered (no July file yet).

**Act 1 - insurer master onboarding (13 creates + aliases).** All 13
company fills are absent from the 10-row insurer master (verified s77,
mode=ro). Per the s59 service semantics (`insurers.create_insurer` +
`add_alias`, audited; a create can never mint a rate):
canonical = the long spelling as the closure file carries it (matches the
master's existing convention), alias = Pooja's short fill. The two
plan-name rows map to their insurers: 'HDFC Life Smart Pension Plus' ->
HDFC Life; 'ICICI Pru iProtect Smart Plus' -> ICICI Pru Life. Kotak
Mahindra and Zurich Kotak are ONE company per her own fill (both ->
Zurich Kotak; one insurer row, both long spellings aliased to it).

**Act 2 - partner aliases (12).** The 11 fills matching EXISTING master
rows byte-exact (Prithvi Money IMF Pvt. Ltd / Abchlor Technology Solutions
LLP / Bonvista Financial Services Private Limited / Panam Capital Market
LLP / Ashika Stock Services Limited / Bluegrid Financial Services LLP /
MMPL - Naman Pansari / Sampat Investment / Jericho Ventures Private
Limited / Marfatia Investments / Purple Finch) + Mega Financial Services ->
'Sandeep Indrakant Gandhi Huf' (her D9 instruction names that HUF; the
one-line confirm rides the mail, mail item 3b). Via `partners.add_alias`
(audited).
**NOT done, by design:** Tirupati and Biki Banerjee (in-house per her own
notes; the `inhouse_entities` guardrail refuses the partner - rows stay
held pending mail item 3a), and the 10 NEW people/firms (LKP, Leaz9,
Vishal Jain, Mona Aswin Jain, Birla Building, Chirag Thakker - Moneybhai,
Law Accumen, Navjeet Venture, Sharmistha Guha, Vishal Arora) - creating a
partner without type/GST/TDS/slab prices nothing and REQUIRED_FOR_CREATE
blocks it anyway; their fields ride mail item 2.

**Act 3 - revalidate batch 6** (CLOSURE_ROLES act, the s59 route). Paste
the HELD/VALID/ERROR split BEFORE and AFTER. Expected movement: rows behind
the 12 partner aliases and 13 insurer names resolve at the MASTER level.
Master resolution is not pricing - rates still need Act 4.

**Act 4 - grid membership aliases, byte-obvious pairs ONLY.** Extend
`grid_name_maps.py` with the now-confirmed pairs and run `map_grid_names`
dry-run -> `--apply` (abort-whole on any refusal, as built): Royal
Sundaram / Raheja QBE / Niva Bupa / Manipal Cigna / Liberty / Future
Generali onto their short book-row tokens, and Universal Sompo -> the
book's own 'Universal Sampo' spelling. **EXCLUDED, with reasons stated in
the module as always:** HDFC ERGO health (five-row split unanswered - mail
4c), Zurich Kotak -> Kotak book row (a RATE decision - mail 4h), National /
IndusInd / Shriram (no grid rows - mail 4f/4g), the LIFE plan names (LIFE
chart shape unresolved, only 2 rows), motor (D-2 client hold).

**Act 5 - local dry-run** `run_calc_cycle` (DRY-RUN default, NO as_of
forcing). Paste the honest classification. EXPECTED: June-dated rows still
hold on [VERSION] (June slab/grid dating - settled behaviour, not failure);
the real pricing test arrives with the July book.

**Act 6 (conditional - the July closure file arrives).** Ingest LOCAL ->
consolidate -> revalidate -> dry-run; paste the split. The REAL run
(`--apply`) is NOT part of this slice - it needs its own fresh go and comes
after phases C and F.

Wrap: every write has its AuditLog row (paste counts per action), full
preship, WORKLOG entry, commit through the hook.

## 2. SLICE 2 - AUDIT PHASE C (tonight, fresh chat, after slice 1)

Run phase C whole per `docs/SPRINT_SYSTEM_AUDIT_PLAN.md` - Tanish's chosen
order means C now audits the APPLIED state: C3 adjudicates the two open
duplicate pairs (AUD-G1-006, AUD-B3-002); C4 audits the fresh aliases for
false positives (the expensive direction) as hard as for misses; C5 masters
vs client sources now includes Pooja's sheet as a source. Read-only, fixes
nothing, findings to the log.

## 3. SLICE 3 - AUDIT PHASE F (the 11th, morning, fresh chat)

F1 local-vs-hosted diff / F2 durability + backup / F3 secrets / F4 boot
path. **No hosted write happens before F1 establishes what is actually
there.** Ask Tanish before connecting DATABASE_URL, unset it after (the
plan's own method note). The paid-DB act with Srinivas runs the same day
(Tanish's call: "tomorrow"); free-DB expiry 2026-08-19 stands until proven
otherwise.

## 4. SLICE 4 - HOSTED APPLY + DEMO (the 11th, fresh chat, after F)

> **DONE s81 (2026-08-10, WORKLOG s81):** push+deploy landed (25 commits,
> live build == HEAD 7ff19cf, the s71+ guardrails now on the client's
> instance); pre-write dump PROVEN then the apply: 11 insurer creates +
> 14 aliases (the AUD-F1-004 Royal Sundaram MERGE branch - alias to
> Pooja's row, never a twin create; Raheja already hers byte-exact) +
> 11 partner aliases (Purple Finch HELD BACK as the demo's live beat;
> MMPL excluded per AUD-C5-002) + 8 grid pairs hosted / 1 local twin.
> The two hosted write commands held at the HARNESS guard and Tanish ran
> them himself (the s78 pattern). Post-write dump diffed to the row:
> +88 = exactly the plan + his own last_login, nothing else. Batch 6
> KEPT on Tanish's word (act-5 retire CANCELLED; the retire-or-ride
> decision returns before any July --apply). Demo scripted
> (docs/DEMO_SCRIPT_2026-08-11.md) + 16/16 screens verified twice, zero
> errors. Paid-DB stays Tanish's dashboard act; DB-URL + password
> rotation + handout delete queue up after testing.

Repeat acts 1-4 (+6 if the July file is in) against hosted per
`docs/HOSTED_REAL_RUNBOOK.md` discipline. Then the demo: script the
walkthrough (dashboard -> closure upload -> names resolving, apply ONE
mapping live -> dry-run classification -> Master Payout provenance ->
approvals -> reports -> payout-advice preview), browser-verify every screen
first-hand (the standing browser-verification method). STAGED documents
only; the seam-(b) "nothing dispatched" line is said in the demo, not
hidden.

## 5. SLICE 5 - FIX-NOW HARDENING (the 12th, fresh chat)

All outside the frozen region; RED->GREEN tests each; engine byte-identical.

- H-1 Gate the bare-admin doors (AUD-B7-001): Partner money fields
  (tds_basis / gst_registered / gstin / state_code / partner_type) and every
  CommissionRecord money snapshot become read-only in Django admin (edits go
  through the gated, audited app routes only).
- H-2 zero_sweep grows teeth (AUD-B4-001): exit non-zero on unexplained
  zeros; runbook makes it a MANDATORY pre-generate step; stretch -
  `invoices.generate_batch` refuses unexplained zero-payable records LOUDLY.
- H-3 Local HOME_STATE_CODE -> '19' via `set_document_config`
  (AUD-G1-010; hosted already correct).
- H-4 Snapshot belt (AUD-B7-002): at generate time, compare the record's
  tds/gst snapshot against the live partner basis - mismatch = LOUD refusal
  naming both, never a silent old-rate payout.
- H-5 Policy-no prefix normalisation (the backtick class) - ONLY as C3's
  verdict directs (slice 2 dependency).
- H-6 RENEWAL_HOLD_PCT appended the moment finance confirms (mail item 5) -
  a config act, Finance/Admin, LOUD-at-entry validation as built.
- H-7 (optional) repeated-header detection in ingestion (the row-311 class).

## 6. AUDIT SEQUENCE AND THE LAUNCH GATE

| When | What |
|---|---|
| tonight | slice 1 (local apply) -> slice 2 (phase C) |
| 11th am | slice 3 (phase F) -> slice 4 (hosted + demo) |
| 11th pm | THE DEMO |
| 12th | slice 5 (hardening) + audit phases D and E |
| 13th am | phase H + the mandatory second pass = the launch go/no-go |
| 13th | launch acts, each under its own fresh sign-off |

## 7. WHAT THIS SPRINT MUST NOT DO

- No engine / frozen-region edit; no motor activation; no rate or grid CELL
  change of any kind.
- No partner create without its commercial fields; no Tirupati partner ever
  (guardrail stands until the client says otherwise in writing).
- No `--apply` calc run, no payout generate on real data, no external send -
  each is its own act with its own fresh recorded go.
- No fix outside the section-5 list; audit slices fix nothing at all.
- If any act refuses, holds, or surprises: STOP, paste it, ask. Never work
  around a refusal - the refusals are the product working.
