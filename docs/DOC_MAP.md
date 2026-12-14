<!-- GENERATED FILE - DO NOT EDIT BY HAND.
     Produced from docs/DOC_REGISTRY.jsonl by
     `python scripts/doc_consistency.py --write-map`, and verified on every
     preship run. Edit the REGISTRY, then regenerate. Hand-editing this file
     is pointless: the next check will report it as stale. -->

# The documentation map

Every doc in this repo, by what it is FOR. Status is data, not prose:
it lives in `docs/DOC_REGISTRY.jsonl` and is enforced by
`scripts/doc_consistency.py`.

- **GOVERNS** - obey it now.
- **REFERENCE** - consult when relevant. Factual, not directive.
- **HISTORICAL** - a record of finished work. NEVER orient on it. Each one
  says what closed it.
- **UNCLASSIFIED** - nobody has decided yet. This count may only shrink.

Nothing here is deleted or moved. 51 source files carry provenance
pointers to these docs by path (measured 2026-08-29); moving them would
turn every one of those into a dead end, so status is carried as DATA
instead of by folder.


## GOVERNS (14)

| Doc | What it is | Notes |
|---|---|---|
| `CLAUDE.md` | Root context: seams, read order, non-negotiable rules, environment, commands. |  |
| `DEFINITION_OF_DONE.md` | The 5-step evidence protocol every "done" claim must satisfy. |  |
| `PROPOSAL.md` | The approved spec - WHAT to build. Protected source drop, never edited. |  |
| `docs/CONFIG_BOUNDARY.md` | The written test for what must be versioned config rather than code. |  |
| `docs/DECISIONS.md` | The settled-answer register. Check before asking the user or the client anything. |  |
| `docs/FAILURE_MODES.md` | The failure-mode catalog and what is machine-enforced vs convention. |  |
| `docs/FIX_DOSSIER.md` | Append-only reasoning behind every money-path fix. Gate-enforced by scripts/fix_proof.py. |  |
| `docs/MOCKUP_SPEC_PROTOCOL.md` | The fixed route for any new screen: spec -> mockup built here from the locked look -> sign-off -> rebuild from production components. |  |
| `docs/PROPAGATION_MAP.md` | Every single-source choice set and the surfaces derived from it. Read before adding a member to any of them. |  |
| `docs/RULES.md` | Standing working rules for this repo. |  |
| `docs/RUNBOOK_MONTHLY.md` | How to close one payout cycle, screen by screen, with who does what and what to do when something holds. |  |
| `docs/SPRINT_TRUST_AND_FIX_PLAN.md` | THE CURRENT SPRINT. Three gates per item: prove it is real, fix it, prove it is fixed. |  |
| `docs/UX_PRINCIPLES.md` | The UI/UX charter. Read before touching any user-facing surface. |  |
| `docs/WORKLOG.md` | THE live ledger: working model, seams, backlog, append-only session log. Supersedes every other doc. Sections 0-5 are LIVE and updated in place; section 6 onward is append-only history and is never rewritten. |  |

## REFERENCE (27)

| Doc | What it is | Notes |
|---|---|---|
| `docs/BRD_PARTNER_INTEGRATION_FEASIBILITY.md` | Feasibility of the partner integration BRD (2026-10-30): what fits Concord, who builds what, the gates, what we take off their team, the API contract. |  |
| `docs/CLOSURE_FILE_SPEC.md` | The business closure file: columns and how they are read. |  |
| `docs/CODEBASE_MAP.md` | Per-module map, including what each module must NEVER do. |  |
| `docs/DEMO_SCRIPT_2026-09-16.md` | The client demo script: what is new since 11-Aug, the step order, and what a live upload can and cannot show. Venue is the HOSTED instance (D-01). |  |
| `docs/DEVELOPMENT_NOTES.md` | Working notes on the development environment. |  |
| `docs/DOC_INDEX.md` | Human narrative of what every doc is. Generated from this registry. |  |
| `docs/DOC_MAP.md` | GENERATED from DOC_REGISTRY.jsonl - every doc by what it is for. Never hand-edited; preship verifies it matches the registry. |  |
| `docs/GRID_API_1_BUILD_PLAN.md` | GRID-API-1 build plan (2026-12-09, BUILT 2026-12-14, D-94): live commission estimate for the Beyond platform - the engine-parity design, gates, build order, seams, and what was built. |  |
| `docs/GRID_API_DEMO_RUNBOOK.md` | How to demo the Grid API and put it on a server (GRID-API-1): start, the demo order, push, token, key. |  |
| `docs/GRID_API_SPEC.md` | The Grid API as a caller sees it (GRID-API-1, D-94): the call, fields, the three answers, reason codes. The page handed to the Beyond platform's developer. |  |
| `docs/HIER_1_BUILD_PLAN.md` | HIER-1 build plan (2026-12-09): the hierarchical commission split after D-92 - gates, how it fits, build order, seams. |  |
| `docs/HOSTED_REAL_RUNBOOK.md` | The runbook for acts against the hosted instance. |  |
| `docs/INSURER_MIS_FORMATS.md` | What each insurer MIS file actually looks like on disk. |  |
| `docs/LEGO_UI_PROMPT.md` | The prompt used to assemble UI from existing production components. |  |
| `docs/LEGO_UI_PROMPT_PORTABLE.md` | Portable variant of the LEGO UI prompt. |  |
| `docs/LESSONS_FROM_SHIPS.md` | Lessons carried from previous shipped systems. |  |
| `docs/PARTNER_DETAILS_API.md` | The real partner master API: fields, auth, sample shapes. |  |
| `docs/SPRINT_DEMO_READY_PLAN.md` | ENUMERATES the acts the s77 recorded go covers. CLAUDE.md still cites it as that authority, so it is not history. |  |
| `docs/SPRINT_OPERABILITY_BRIEF.md` | OPERABILITY-1 sprint brief - the measured gap map and slice plan (s107 follow-on 18). |  |
| `docs/SPRINT_UNBLOCKED_QUEUE.md` | Partly superseded. Still the best detail on RECON-1 columns, motor gates and operability. Section 8 lists what it got wrong. |  |
| `docs/UI_STRUCTURE.md` | Screens and per-screen content/state spec - the WHAT of the UI. |  |
| `docs/USER_GUIDE.md` | What each screen is for, in plain words, for the people who will run the platform. |  |
| `docs/VOLUME_GRIDS_1_BUILD_PLAN.md` | VOLUME-GRIDS-1 build plan (2026-12-14): the volume-based and partner-specific grids of 2026-12-10 - what the books say, what it changes, gates, what is not reviewed yet. |  |
| `docs/audit-2026-08/` | The 2026-08 system-wide audit: append-only findings log + narrative. Read it with scripts/audit_log.py --report, never from memory. |  |
| `docs/handover/` | The handover documents for the client: the technology stack; the technical and functional documentation for their IT and Finance teams; and the developer reference, a map of the code for whoever fixes or extends it. Written for readers who did not build Concord; kept true to the code. |  |
| `docs/mockup-specs/` | Authored mockup SPECS plus the mockups drawn from them (Claude Design exports before 2026-12-14, built here after). |  |
| `docs/probes/` | Executable probes. A probe is re-run, never believed from prose. Each names the claim it tests. |  |

## HISTORICAL (43)

| Doc | What it is | Closed by |
|---|---|---|
| `docs/DEMO_SCRIPT_2026-08-11.md` | The 2026-08-11 client demo script. | SUPERSEDED 2026-09-16 by docs/DEMO_SCRIPT_2026-09-16.md - reconciliation, motor, adjustments, recoveries, the payout documents and the payment ledger all landed after it was written. |
| `docs/GRID_DRYRUN_LINT_2026-07-14.md` | Grid dry-run lint report, 2026-07-14. | a dated report of one run |
| `docs/GRID_DRYRUN_LINT_2026-08-03.md` | Grid dry-run lint report, 2026-08-03. | a dated report of one run |
| `docs/GRID_DRYRUN_LINT_2026-08-06.md` | Grid dry-run lint report, 2026-08-06. | a dated report of one run |
| `docs/JUNE_TEST_PASS_2026-08-07.md` | June test-pass record, 2026-08-07. | a dated report of one run |
| `docs/POST_AUDIT_ACTION_PLAN.md` | What happens after the audit, in order. | executed; the open findings are the queue, per audit_log.py --report |
| `docs/RATE_GRID_MODEL_DESIGN.md` | The D2 rate-grid design study. | design adopted; the live shape is in models.py + grid_parse_specs.py |
| `docs/SPRINT_1_PLAN.md` | Executor brief for S1, the calculation engine. | S1 DONE session 6 |
| `docs/SPRINT_ADVICE_FOOT_PLAN.md` | The outbound documents foot. | DONE session 65 |
| `docs/SPRINT_APPROVALS_UI_PLAN.md` | S6 UI slice 4: Approvals screen. | DONE |
| `docs/SPRINT_AUDIT_UI_PLAN.md` | S6 UI slice 6: Audit Log screen. | S6 UI slices shipped |
| `docs/SPRINT_BLESS_PLAN.md` | Grid load + engine bless + freeze. | DONE session 62 |
| `docs/SPRINT_BUILDABLE_NOW_PLAN.md` | What was buildable at session 71. | EXECUTED session 71 |
| `docs/SPRINT_CLOSURE_RESOLVE_UI_PLAN.md` | The resolve-and-recheck loop UI. | DONE session 60 |
| `docs/SPRINT_E2E_PLAN.md` | The end-to-end run of the real July cycle on hosted, planned and then executed. Phases 1-7 all ran. | WORKLOG session 98, 2026-08-13: "docs/SPRINT_E2E_PLAN.md phases 1-7 are now all done." The narrative of what the run actually did is docs/e2e-2026-08/E2E_REPORT.md; its harnesses are scripts/e2e_run.py and scripts/parity_check.py, which stay usable. The file's own "STATUS: PLAN ... nothing in here has run" header was 16 days stale when this was filed. |
| `docs/SPRINT_E2_PLAN.md` | Document / object-storage substrate. | E2 shipped; documents.py is live |
| `docs/SPRINT_E5_LEDGER_PLAN.md` | Accounting ledger (payment / TDS / GST tracking). | backend data layer done; stamped HISTORICAL in the file |
| `docs/SPRINT_E7_5050_PLAN.md` | The 50/50 HEALTH renewal hold. | hold side DONE session 66 |
| `docs/SPRINT_ENGINE_REBLESS_PLAN.md` | Engine re-bless phase 1, design-first. | DONE session 20; engine blessed + frozen s62 (D-05) |
| `docs/SPRINT_GRID1_MAY_JUNE_PLAN.md` | GRID-1: load the May-June grids. | APPLIED s104 on both instances |
| `docs/SPRINT_HOSTED_REAL_PLAN.md` | Real July data on the hosted instance. | build slices DONE session 67 |
| `docs/SPRINT_JULY_CYCLE_PLAN.md` | The July cycle runbook act 6. | sequencing SUPERSEDED 2026-08-08 |
| `docs/SPRINT_JULY_PREP_PLAN.md` | The six July-prep acts that were ours alone. | EXECUTED IN FULL session 90 |
| `docs/SPRINT_LAUNCH_BLOCKERS_PLAN.md` | The six things that would break the July run. | EXECUTED session 71 |
| `docs/SPRINT_MASTER_ONBOARDING_PLAN.md` | Master-data onboarding loop. | DONE session 59 |
| `docs/SPRINT_PARTNER_LOAD_PLAN.md` | The real 72-partner master + segments. | DONE session 6x |
| `docs/SPRINT_PAYOUT_GUARDS_PLAN.md` | Payout lifecycle guards + the partner correction route. | DONE session 88 |
| `docs/SPRINT_POST_AUDIT_SAFE_FIXES_PLAN.md` | Post-audit safe fixes, track 2. | DONE session 87 |
| `docs/SPRINT_PREBLESS_GROUNDWORK_PLAN.md` | Pre-bless groundwork. | DONE session 25 |
| `docs/SPRINT_QUEUE_2026-08-08.md` | Sequencing for the nine sprints leading to the 2026-08-13 payout deadline. That deadline passed and the cycle ran. | Overtaken in three steps: S1 was superseded the same evening by docs/SPRINT_LAUNCH_BLOCKERS_PLAN.md (which absorbed it plus five more), the 2026-08-13 deadline it sequenced passed, and the run itself happened (E2E phases 1-7, WORKLOG s98). Its section-3 deferred pile was swept 2026-08-29 before filing: all but one item is either built (the non-payable mechanism is Partner.is_payable + non_payable_reason + its CheckConstraint; the alias loader is map_grid_names), moot (the 19-Aug database deletion - D-09 paid plan), or already in the WORKLOG backlog (insurer-MIS recon = RECON-1, E7 release side = GAP-S1b). PDF export is not owed - invoices.py:48 records that every real artifact is an xlsx and the ".pdf" doc_ref was a phantom. The one genuinely open item, the Life PPT 1-4 widen and the BandScheme supersede path it needs, was lifted into the backlog as LIFE-PPT-1 first. |
| `docs/SPRINT_RECON_UI_PLAN.md` | S6 UI slice 5: Reconciliation screen. | DONE session 17 |
| `docs/SPRINT_ROADMAP_POST_DOMAIN_REVIEW.md` | Sprint roadmap sequenced off the 2026-07-15 domain review. | the sprints it sequenced are complete |
| `docs/SPRINT_RUN_SITE_PLAN.md` | The production calc run + the name->grid-token mapping data. | EXECUTED session 64 |
| `docs/SPRINT_RUN_WEEK_READINESS_PLAN.md` | Run-week readiness, authored session 71. | the run week happened |
| `docs/SPRINT_S4_APPROVALS_PLAN.md` | S4 approval workflow + audit. | DONE session 12 |
| `docs/SPRINT_S6_UI_PLAN.md` | S6 UI build brief. | the React UI is built and live |
| `docs/SPRINT_SETTLED_BUILD_PLAN.md` | Settled-build brief, session 101. | done; s102 followed on |
| `docs/SPRINT_SYSTEM_AUDIT_PLAN.md` | The system-wide audit brief. | audit CLOSED s72-s85; CLAUDE.md stamps this HISTORICAL |
| `docs/SPRINT_UNBLOCKED_OMNIBUS_PLAN.md` | The unblocked omnibus brief. | DOC_INDEX stamps it HISTORICAL |
| `docs/SPRINT_VENDOR_RESYNC_PLAN.md` | Re-firm the intake to the real partner API. | DONE session 49 |
| `docs/UPLOAD_DIAGNOSIS_2026-07-30.md` | Upload diagnosis, 2026-07-30. | a dated diagnosis, since fixed |
| `docs/audit-2026-08/OPEN_QUESTIONS.md` | The 2026-08-10 phase-G snapshot of every question put to the client. A record of that day, NOT a live register - the rows are frozen because 35 findings records cite them. | docs/CLIENT_ANSWER_INDEX.jsonl (read by the mandatory ask_check.py) + docs/DECISIONS.md, which hold the live answer state; retired s107 follow-on 62 |
| `docs/e2e-2026-08/` | Artifacts from the 2026-08 end-to-end run. | a dated set of run artifacts |

## UNCLASSIFIED (0)

| Doc | What it is | Notes |
|---|---|---|
