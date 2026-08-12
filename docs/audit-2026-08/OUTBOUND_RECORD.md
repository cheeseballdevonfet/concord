# The outbound record, as it actually is (audit phase G, G4)

Built 2026-08-10. Every `correspondence/` file classified by THREE
independent signals: its FILENAME suffix, its HEADER stamp, and the
EVIDENCE of an actual send (a rename commit, a ledger sentence, or an
inbound RECEIVED file answering it). Where the three disagree, the
disagreement is stated - that disagreement is the finding (AUD-G4-001).

**The one-line conclusion: the filename suffix is NOT a reliable
send-state signal in this repo, and for the two newest send files there
is no send-state signal at all.**

## A. Actually SENT, all three signals agree

| File | Sent | Evidence |
|---|---|---|
| 2026-07-06-finance-rate-and-motor-signoff.md | 2026-07-06 | header SENT; answered 07-08/07-10 |
| 2026-07-21-project-progress-update-DRAFT.md (name says DRAFT) | 2026-07-21 | header "SENT by Tanish" |
| 2026-07-23-grid-blocker-followup-reply-DRAFT.md (name says DRAFT) | 2026-07-23 | header SENT; rounding decision RECEIVED 07-24 |
| 2026-07-23-subbroker-list-fields-team-DRAFT.md (name says DRAFT) | 2026-07-23 | header SENT; fields delivered 08-03 |
| 2026-07-29-grid-version-confirm-DRAFT.md (name says DRAFT) | 2026-07-29 | header SENT; OQ-10 closed 08-03 |
| 2026-08-03-upload-test-result-and-demo-update-DRAFT.md (name says DRAFT) | 2026-08-03 | header SENT; answers RECEIVED 08-03 14:38 |
| 2026-08-05-gst-state-whatsapp-DRAFT.md (name says DRAFT) | 2026-08-05 | header SENT; answer RECEIVED 08-05 21:25 |
| 2026-08-07-api-check-reply-DRAFT.md (name says DRAFT) | 2026-08-07 | header SENT (channel split) |
| 2026-08-08-june-test-questions-SENT.md | 2026-08-08 (Saturday) | header SENT; money answers RECEIVED 08-10 11:00 |
| 2026-08-06-pending-items-whatsapp-DRAFT.md msg 1+2 | 08-06 / 08-07 | receipts in paid-db-goahead + nudge-answers files |
| name-mapping sheet (artifact, not a .md) | 2026-08-08 WhatsApp | s69 follow-on ledger entry ("SENT 2026-08-08 by Tanish") |
| 2026-08-10-remaining-asks-mail-SENT.md | 2026-08-10 (evening) | header SENT + rename SAME commit + Tanish in-session "mail sent just now" (WORKLOG s77 follow-on) - all three signals set together; send RE-CONFIRMED by Tanish 2026-08-11 (s86 follow-on) |
| 2026-08-10-name-followup-mail-SENT.md | 2026-08-10 (late evening) | header SENT + rename SAME commit + Tanish in-session "mail sent" (WORKLOG s78 second follow-on) - all three signals set together; send RE-CONFIRMED by Tanish 2026-08-11 (s86 follow-on) |
| 2026-08-11-consolidated-open-asks-SENT.md | 2026-08-11 | header SENT + rename SAME commit + Tanish in-session "mail sent.." (WORKLOG s86 second follow-on) - all signals set together. The ONE consolidated list; REPLACES the two 08-10 mails' lists (stated to Pooja in the body) |

| 2026-08-12-consolidated-open-asks-2-SENT.md | 2026-08-12 | header SENT + rename SAME commit + Tanish in-session "May is sent right now" (WORKLOG s93) - all signals set together. The 13 remaining asks, ordered by money; receiving file is the -2-ANSWER-LOG |
| 2026-08-12-document-fields-whatsapp-SENT.md | 2026-08-12 | WhatsApp, direct to DEEPAK SIR. header SENT + rename SAME commit + Tanish in-session "the whatsapp msg is sent" / "to deepak" (WORKLOG s93 follow-on 6). NARROWS item 14 of the mail above: asks ONLY for HSN/SAC + payment terms + the entity-name question, and states the GST state is already settled so it is not re-asked a third time |

**s78 addition, CLOSED same night:** the name-followup mail was authored
DRAFT, sent by Tanish within the session, and moved to section A with all
three signals set in one commit.

## B. Evidently sent, but the header stamp still says otherwise (stale stamps)

| File | Header says | The evidence it went |
|---|---|---|
| 2026-07-06-finance-tier-clarification.md | "SCHEDULED ... NOT yet sent" | answered by the 07-08 grids reply, which names itself the reply to this mail |
| 2026-07-09-finance-grid-modelling-questions-DRAFT.md | DRAFT NOT SENT | finance reply received 07-10 answers these questions |
| 2026-07-10-finance-blockers-and-clarifications-DRAFT.md | DRAFT NOT SENT | consolidated blocker answers received 07-11 |
| 2026-07-29-demo-followup-three-asks-DRAFT.md | "SCHEDULED 2026-07-30 08:00, not yet sent as of 07-29" | answers RECEIVED 07-30 ~13:08 |
| 2026-08-05-grid-holds-text-reply-DRAFT.md | DRAFT | the 08-07 numbered answers reply to exactly this numbered mail |
| 2026-08-08-paid-db-mail-SENT.md | header "STATUS: DRAFT" | RENAMED -DRAFT -> -SENT in commit 673acca ("paid-DB mail marked SENT"); header never updated |

## C. Never sent - and correctly stamped so

| File | State |
|---|---|
| 2026-07-13-finance-grid-excel-scope-followup-DRAFT.md | DRAFT; its items were closed indirectly over 07-22..07-29 |
| 2026-07-20-open-inputs-DRAFT.md | DRAFT; items closed via 07-22 asks, 07-24 rounding, 08-03 files |
| 2026-07-23-rounding-concurrence-pooja-DRAFT.md | DRAFT; overtaken by the 07-24 decision |
| 2026-07-24-bless-rate-and-grid-chase-up-DRAFT.md | DRAFT; overtaken by the 07-28/29 answers |
| 2026-07-24-bless-unblock-chase-up-DRAFT.md | DRAFT; same |
| 2026-07-30-upload-test-result-DRAFT.md | SUPERSEDED 2026-08-03 (stamped) |
| 2026-08-04-grid-row-mapping-questions-DRAFT.md | DRAFT; items 1-3 partially answered 08-05/08-07 (HDFC axes still open); Jewellers Block unanswered |
| 2026-08-08-two-copies-clarification-DRAFT.md | DRAFT; s86: its orientation purpose is OVERTAKEN (the s81 hosted apply loaded the mappings the message existed to explain away) |
| ~~2026-08-11-consolidated-open-asks-DRAFT.md~~ | MOVED to section A same day: SENT 2026-08-11, renamed -SENT with header+record+ledger in one commit (s86 second follow-on) |
| 2026-08-09-entity-name-and-nudge-DRAFT.md | SUPERSEDED 2026-08-10 into run-week-asks (stamped) |
| BLESS-finance-signoff-package-FILLED.md (untracked) | "DRAFT - NOT SENT"; the package itself never went - the engine-lock sign-offs arrived anyway via the 08-04 mails + 08-07 WhatsApp, so it is OVERTAKEN |

## D. Send-state UNRECORDED - the gap

**RESOLVED same day (AUD-G4-002): Tanish, verbatim - "i havent sent
anything". Both SEND files and every run-week ask are UNSENT, held back
deliberately pending the audit. The rows below describe why the record
alone could not say so.**

| File | The problem |
|---|---|
| 2026-08-10-SEND-1-mail-to-pooja.md | The Monday mail, revised twice (commits b2308c0, 3cae83d, 183fe63). ZERO ledger mentions, no stamp, no rename. Whether it went is not in the record. |
| 2026-08-10-SEND-2-whatsapp.md | Messages A (Pooja), B (Deepak), C (Srinivas). Same: no send-state anywhere. |
| 2026-08-10-run-week-asks-DRAFT.md | Stamped "DRAFT, NOT SENT", supersedes the 08-09 draft - but nothing links it to SEND-1, and SEND-1 never names it. TWO parallel "the Monday message" files with no supersession chain between them. **s77: now stamped SUPERSEDED into `2026-08-10-remaining-asks-mail-SENT.md` (two-way link), which WENT - the still-open asks are with the client as of 2026-08-10 evening.** |

## E. Inbound record (RECEIVED / ANSWER-LOG / INTAKE) - consistent

All 19 inbound files (07-08 through 08-10 money answers) carry dated,
sourced, verbatim-quoting headers; the four ANSWER-LOGs pair every answer
to its ask. No inconsistencies found in the inbound direction.
