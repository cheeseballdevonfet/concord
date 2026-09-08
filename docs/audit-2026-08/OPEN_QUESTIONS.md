# The open-questions register (audit phase G, G3) - HISTORICAL, frozen 2026-08-10

> **A SNAPSHOT, NOT A LIVE REGISTER.** Built 2026-08-10 during audit
> phase G; every row states what was true THAT DAY and has not moved
> since. The rows are deliberately NOT rewritten - 35 findings records
> cite this file and four cite LINE NUMBERS, so the table is frozen and
> the retirement note is at the FOOT. **Do not read a row as current.**
> Live: `docs/DECISIONS.md` + `docs/CLIENT_ANSWER_INDEX.jsonl`.

**Read this with one caveat established by the same phase (AUD-G4-001):**
the two 2026-08-10 SEND files carry NO recorded send-state anywhere, so
every row below whose ask rides SEND-1 is marked ASK-STATE-UNRECORDED -
prepared and revised to send, but whether it is actually with the client
is not in the record.

**ANSWERED same day (AUD-G4-002):** Tanish, verbatim - "i havent sent
anything". Every ASK-STATE-UNRECORDED row below therefore reads as
**NOT YET ASKED**: the client has none of the run-week asks, and no
lead-time clock has started. Sends are deliberately held until the audit
gives grounds to trust the content.

**UPDATE 2026-08-10 evening (s77 + follow-on) - the clock has started:**
Pooja's filled name-mapping sheet arrived 16:40 (row 18 below: ANSWERED -
all 24 partner + 14 company fills in; her fill also answers row 28,
Kotak Mahindra = Zurich Kotak). Tanish then asked her for the July closure
file himself (row 17: ASKED), and the demo-week mail
`correspondence/2026-08-10-remaining-asks-mail-SENT.md` WENT the same
evening (recorded in-session, "mail sent just now"). It supersedes SEND-1
and carries: rows 15 (portability rule), 16 (HDFC axes), 19 (entity
name/GSTIN), 20 (HSN/SAC + terms), 21 (partner GSTINs/states, now 8 named
partners), 23 (30-July cleanup), 24 (SIBL), 25 (Rollover), 26
(IndusInd/Shriram), 27 (Fresh Multi Year), plus NEW asks: details for the
10 new partners off her sheet, the Tirupati/Mega confirms, Manipal Cigna
10.5-vs-10 (phase B find), the 50/50 pct confirm, and a Rashi line on row
29 (RELEASE). Every row named here is ASKED as of 2026-08-10; row 22
(Saturday handover) was dropped as overtaken by the 08-13 launch plan.
Row 30 (paid DB) rides Tanish's own act "tomorrow".

Status vocabulary:
- **ANSWERED** - a written/recorded answer exists; source cited.
- **PARTIAL** - answered narrowly, a stated remainder is open.
- **OPEN** - asked (or prepared to ask), no answer on record.
- **OVERTAKEN** - never sent / superseded before an answer was needed.
- **ASK-STATE-UNRECORDED** - the ask rides SEND-1/SEND-2 (send-state absent).

---

## 1. Settled money rules (the engine rides these)

| # | Question | Asked | State | Answer (verbatim, trimmed) + source |
|---|---|---|---|---|
| 1 | Referral formula + rates confirmation | 2026-07-06 mail (`2026-07-06-finance-rate-and-motor-signoff.md`) | ANSWERED | grids + rules over the 07-08..07-15 chain; formula core CONFIRMED in the domain review (`2026-07-15-domain-review-ANSWER-LOG.md`) |
| 2 | Partner-tier % - separate tier or baked in? | 2026-07-06 (`2026-07-06-finance-tier-clarification.md`) | ANSWERED | per-type grids carry the tier; separate tier retired (`2026-07-08-pooja-referral-grids-reply.md`; engine re-bless s20) |
| 3 | Rounding rule (D-1 conflict) | opened 07-15; re-asked 07-20 item 1, 07-23 reply | ANSWERED 2026-07-24 | round-at-END, ROUND_HALF_UP to paise, each figure independently (`2026-07-24-rounding-decision-RECEIVED.md`, closes D-1) |
| 4 | Exact cell values or displayed percentages (OQ-15(d)) | 2026-07-13 item 4 (`...grid-excel-scope-followup-DRAFT.md`) | ANSWERED 2026-07-29 | rate exactly as the grid cell DISPLAYS (`2026-07-29-bless-answers-RECEIVED.md`; s62 evidence-corrected per-CELL rendering) |
| 5 | Motor: activate or hold? (D-2) | 07-06 onward | ANSWERED 2026-07-29 | Deepak: "Let's keep Motor on hold for now until we discuss the final grid..." (`2026-07-29-bless-answers-RECEIVED.md:79-80`) - hold BY CLIENT DECISION; "the final grid" discussion itself still OPEN |
| 6 | Which grid files govern July (OQ-10) | 2026-07-29 (`2026-07-29-grid-version-confirm-DRAFT.md`, stamped SENT) | ANSWERED 2026-08-03 | the two re-attached books (`2026-08-03-monday-mail-answers-RECEIVED.md`) |
| 7 | Engine-lock sign-offs (3 of 3) | package prepared s62 (BLESS-FILLED, itself never sent) | ANSWERED | Deepak 08-04 12:37, Rashi 08-04 12:40 (`2026-08-04-engine-lock-signoffs-RECEIVED.md`); Pooja 08-07 13:32 (`2026-08-07-engine-lock-pooja-approved-RECEIVED.md`) |
| 8 | Top-up / Super Top-up handling | 2026-08-05 numbered reply | ANSWERED 2026-08-07 | "If the cell contains the word 'Top-up', the payout should be considered under the Fresh category" + Super Top-up arrives as Renewal -> renewal rates (`2026-08-07-grid-numbered-answers-RECEIVED.md:18-26`). Applying it (incl. 'Top Up' spelled without hyphen) = OUR seam-(a) act, untaken |
| 9 | Life PPT 1-4 treated as PPT 5 - July too? | 2026-08-05 | ANSWERED 2026-08-07 | "It applies to all months, including July." (`...grid-numbered-answers-RECEIVED.md:29-31`) |
| 10 | TDS rate per partner | 2026-08-08 Q1 (`2026-08-08-june-test-questions-SENT.md`) | ANSWERED 2026-08-10 (pointer) | "Per partner rates, as Discussed earlier" (`2026-08-10-money-answers-RECEIVED.md`) - points at the 07-11 rule + the 08-03 per-partner column; no new fact |
| 11 | Policies issued before 1 July | 2026-08-08 Q4 | ANSWERED 2026-08-10 | "...pending from June and the policy start date is in June ... paid by the June rule only." - the June-effective SLAB+grid loading that implements it is OURS, untaken (s72 correction: slab dating is the first barrier) |
| 12 | ICICI Elevate 21.5 vs 26 | 2026-08-08 Q3 | ANSWERED 2026-08-10 | "You go by the rule (as per the grid)" (`2026-08-10-money-answers-RECEIVED.md`) |
| 13 | E7 50/50 health-renewal hold (4 asks) | 2026-08-05 chat | ANSWERED 2026-08-05 | composition/derivation settled (`2026-08-05-e7-5050-chat-answers-RECEIVED.md`); RELEASE stays open (section 3) |
| 14 | Recon premium tolerance (D-4) | 2026-07-20 item 3 | OPEN (safe default 0 in force) | no recorded answer; `recon_config` ships code default 0 = exact until finance sets a value |

## 2. Genuinely OPEN with the client (run-week critical first)

| # | Question | First asked | Where it stands |
|---|---|---|---|
| 15 | Portability paying 0 in the grid vs their own June sheet paying it (B4842729 @10%) | 2026-08-08 Q2 | PARTIAL: "10% was for the specific case." (2026-08-10 11:00) settles ONE policy; the general rule re-asked as SEND-1 item 1 - ASK-STATE-UNRECORDED. Their own `Rate Chart Health` pays SAAS_a>10L 0.05 / Large_a>10L 0.13 / reads `n` for the Care case (SEND-1 rev-2 note) - phase B6 material |
| 16 | HDFC health five-row split: preferred + deductible axes | 2026-08-04 draft (unsent); pinned UNANSWERED in `2026-08-07-grid-numbered-answers-RECEIVED.md:187-189` | OPEN with Pooja - blocks every HDFC ERGO health policy (name-mapping deliberately excluded, `grid_name_maps.py:72-77`) |
| 17 | July closure file (the run's input) | SEND-1 item 3 | ASK-STATE-UNRECORDED; no file on record |
| 18 | Name sheet fill-ins (28 partner + 14 company spellings) | sheet SENT on WhatsApp 2026-08-08 (s69 follow-on); refreshed sheet rides SEND-1 item 4 | OPEN - no fills on record |
| 19 | Entity name + GSTIN to print on payout documents | 2026-08-09 draft (SUPERSEDED, unsent) -> SEND-1 item 5 | ASK-STATE-UNRECORDED. Certificate legal name SHRIGODA INSURANCE BROKERS LIMITED on record (`2026-08-06-gst-state-answer-RECEIVED.md`); branding unconfirmed |
| 20 | HSN/SAC code + payment terms for documents | Deepak asks 7/8 answered 2026-07-22 created the config; values never supplied; re-asked SEND-1 item 6 | OPEN - hosted prints "Not on record" for both (t4, backup-verified) |
| 21 | The six GST-registered partners with no GSTIN/state | 2026-08-04 (Deepak replied 12:37 re GSTINs); re-asked SEND-1 item 7 | PARTIAL/OPEN - the six still have no state_code; their advices print the withheld banner |
| 22 | Handover: the 15th is a Saturday | SEND-1 item 8 | ASK-STATE-UNRECORDED |
| 23 | Clear the 30-July test upload off the July cycle | SEND-1 item 9 (the t4 "July cycle is not clean" finding) | ASK-STATE-UNRECORDED; the guarded DB act waits on the answer |
| 24 | BeyondSure Private Limited (SIBL): payable partner or in-house? | surfaced t6 ("IT NEEDS ONE LINE FROM POOJA"); SEND-1 item 10 | ASK-STATE-UNRECORDED - 17 June policies price to it if unanswered-and-run |
| 25 | SME "Rollover" (6 rows, Rs 5,56,772.49) | SEND-1 item 11 | ASK-STATE-UNRECORDED - not in the transaction vocabulary, rows HOLD |
| 26 | IndusInd + Shriram on SME (insurers absent from grid) | SEND-1 item 12 | ASK-STATE-UNRECORDED (Shriram row Rs 4,22,281.36) |
| 27 | "Fresh Multi Year" (1 health row, Rs 66,542) | SEND-1 item 13 | ASK-STATE-UNRECORDED - resolver holds DIMENSION today (observed this phase) |
| 28 | Zurich Kotak = Kotak's grid row? | SEND-1 item 14 | ASK-STATE-UNRECORDED |
| 29 | E7 RELEASE composition (Q2) | 2026-08-05 (`2026-08-05-e7-release-rashi-input-RECEIVED.md` adds input, section "STILL NOT settled") | OPEN with Rashi - RELEASE deliberately unbuilt |
| 30 | Paid database instance (Srinivas to act) | go-ahead RECEIVED 2026-08-06; mail SENT 2026-08-08 (rename commit 673acca); SEND-2 message C nudges | OPEN - free DB expiry 2026-08-19; completion unverified (phase F2) |
| 31 | Motor "final grid" discussion (lifts D-2) | deferred by Deepak 2026-07-29 | OPEN by client's choice - 77 of 96 consolidated June policies wait on it |
| 32 | Partner Data / Sub-broker list follow-ups (3 field questions) | 2026-07-23 (`...subbroker-list-fields-team-DRAFT.md`, stamped SENT) | ANSWERED IN SUBSTANCE 2026-08-03 (the 72-row sheet with money fields); residual gaps are rows 21 above |

## 3. Questions asked more than once (the cost this register exists to stop)

- **Rounding**: opened 07-15, re-asked 07-20 and 07-23 before the 07-24 close.
- **Partner Data sheet**: requested 07-10, re-requested 07-20 item 4, delivered 08-03.
- **The six GSTINs**: asked 08-04 (answered for GSTIN status), re-asked in SEND-1 item 7 (state still missing).
- **Top-up**: answered in writing 08-07; top-up 8 caught itself about to re-ask it and pulled the item ("asking again would be re-asking a settled answer").
- **TDS**: answered 07-11 (rule), 08-03 (per-partner column), 08-07 (API fields); a fourth ask was drafted into revision 1 of SEND-1 and removed by the adversarial pass ("answered three times").
- **June rate chart**: revision 1 of SEND-1 asked for a file already in `client_data/` (she sent it 2026-07-11); removed in revision 2.

The last three rows are the direct evidence for this register's reason to
exist: without one table of what has been asked and answered, settled
answers were re-drafted as new questions and were caught only by ad-hoc
adversarial passes.

---

## Retired 2026-09-08 (s107 follow-on 62) - HISTORICAL

**What this register was for, and what replaced it.** It was built to stop
settled answers being re-drafted as new questions - section 3 above is the
evidence that was really happening. That job now belongs to two live sources
with mechanisms behind them, which this table never had:

- **`docs/CLIENT_ANSWER_INDEX.jsonl`** - 421 rows of the client's own words,
  verbatim, each with `file:line`. `scripts/ask_check.py` reads it and is
  MANDATORY before any question goes to the client; it scores a draft against
  every recorded answer and exits non-zero on anything that looks answered.
  That is the enforcement this register asked for in prose.
- **`docs/DECISIONS.md`** - the settled-answer register. It held the 14 rules
  in section 1 above when this file was written; it holds **60** today.

**Why it was not refreshed.** Its own fix_sketch asked for it to be kept
current at each RECEIVED/SENT event. Nothing did, because nothing could - it
is a hand-written table with no gate behind it, and a third hand-maintained
copy of "what has been answered" is a parallel list with no way to keep it
honest. Refreshing it today would buy a correct table that starts rotting the
same afternoon.

**Rows overtaken since 2026-08-10** (spot-checked first-hand against today's
live sources - not exhaustive, and that is the point: a row here is evidence
of what was true in August, never a statement about today):

| # | What this file says | What is true now |
|---|---|---|
| 5, 31 | motor on hold by the client's decision | **D-03**: motor RELEASED 2026-08-31 and live on both instances; 82 of 116 July motor policies price |
| 11 | the June-effective grid loading "is OURS, untaken" | **D-49**: GRID-1 built and applied 2026-08-27; a May or June policy prices on its own month's grid (**D-43**) |
| 15 | portability rule re-asked, ASK-STATE-UNRECORDED | **D-26**: portability pays ZERO by rule; the special case is handled partner-to-partner |
| 17 | "July closure file ... no file on record" | **D-28**: the July book is named, md5-pinned, 280 rows |
| 18, 28 | name fills "OPEN - no fills on record"; Zurich Kotak unasked | both answered 2026-08-10 - and the header of this very file said so while the rows still read OPEN |
| 19 | entity name unconfirmed | **D-14**: documents print SHRIGODA INSURANCE BROKERS LIMITED |
| 20 | HSN/SAC + payment terms "never supplied" | **D-13** (SAC 9983) and **D-30** ("Payable within 30 days of receipt") |
| 24 | SIBL payable-or-in-house, unanswered | **D-04**: Tirupati is in-house, no payout; partner id=9 flagged non-payable |
| 25 | SME "Rollover" not in the vocabulary | answered: "all comes under fresh" (`CLIENT_ANSWER_INDEX.jsonl`) |
| 26 | IndusInd + Shriram absent from the SME grid | **D-18**: both are SME Category A |
| 27 | "Fresh Multi Year" holds on DIMENSION | **D-25** / **D-40**: a multi-year policy is FRESH, net premium divided by the tenure |
| 30 | paid database "completion unverified" | **D-09**: hosted is on the paid Basic-256mb plan |

**Still sound, and still cited.** Row 29 (E7 RELEASE) is cited by AUD-P2-005
for the claim that RELEASE is deliberately unbuilt, and that is still true -
`payout_holds.py` says so itself. D-41 has since settled the THRESHOLD (grid
note 9: fresh business must reach 7.5% of total quarterly business); what
remains open is note-5 vs note-9, premium-vs-count and the 5-lakh sum
insured, tracked as backlog REL-1. Read row 29 for what it was, and REL-1 for
what is left.
