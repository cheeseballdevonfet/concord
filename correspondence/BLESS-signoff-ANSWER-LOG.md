# BLESS sign-off ANSWER LOG (the seam-(a) authority for the bless commits)

**SIGN-OFFS RECEIVED 2026-08-04 (addendum):** Deepak (12:37 PM) confirmed
all three package parameters in writing - rounding round-at-END
ROUND_HALF_UP to paise, referral rate exactly as the grid cell displays it,
motor held "under Phase 2" - and approved *"locking the engine based on
these parameters"*; Rashi (12:40 PM) approved. **Pooja's countersign is
still open** (Deepak requested it explicitly). No code follows - the s62
freeze already implements exactly what was signed. Verbatim transcriptions +
full reading: `2026-08-04-engine-lock-signoffs-RECEIVED.md`.

**SIGN-OFF COMPLETE 2026-08-07 (second addendum): 3 of 3.** Pooja
approved via WhatsApp 1:32 PM, quoting the package mail's subject line
("Sign-off to lock the commission engine - one page, three
confirmations") and answering "approved" - the countersign Deepak
requested is delivered. Screenshot-sourced verbatim transcript + channel
note: `2026-08-07-engine-lock-pooja-approved-RECEIVED.md`. No code
follows; the freeze already implements what was signed.

**Status: COMPILED 2026-08-03 (BLESS sprint session), per SPRINT_BLESS_PLAN
step 1.** This log restates, in one place, the WRITTEN finance decisions the
bless-sprint commits execute, each with its source (who / when / where
logged). Compiling it is not a code change. The session seam sign-offs
(Tanish, this session, in the sprint kickoff message): seam (a) GRANTED for
the brief's named engine edits; seam (c) GRANTED scoped to loading +
activating the two JULY grid books into the LOCAL dev DB only (md5 pins
verified before load); seam (b) NOT granted - nothing leaves the platform.

---

## D-1 ROUNDING - option (a) round-at-END, ROUND_HALF_UP to paise

- **Decision:** all intermediates carry FULL precision; each finalized /
  stored / displayed money figure is quantized ROUND_HALF_UP to 2dp (paise)
  INDEPENDENTLY from its own full-precision value.
- **Who/when:** Pooja mail 2026-07-24, Deepak concurring, citing "Concord
  Logic Validation and Spec - Domain Review" Section 15(B). Verbatim
  conclusion: *"Deepak Sir and I are in agreement that rounding should be
  performed only at the end of the calculation. You can proceed with this
  approach."* SUPERSEDES Pooja's 2026-07-13 option-(b) approval.
- **Source log:** `2026-07-24-rounding-decision-RECEIVED.md`.
- **State:** APPLIED session 55 (commit 1a0fa3b) under that day's seam-(a)
  go-ahead; engine + oracle + goldens moved RED->GREEN in one commit. This
  sprint FREEZES it (the `_q` quantizer is inside the pinned region).

## OQ-15(d) RATE REPRESENTATION - DISPLAYED percent, used as-is

- **Decision:** the referral rate enters the money math as the percent
  DISPLAYED by the grid, not the full-precision workbook fraction.
- **Who/when:** answered THREE times consistently - domain review 2026-07-15
  ("currently whole-number percents (e.g. 29%), used directly"); Pooja
  2026-07-28 verbatim: *"ans - % which appears. e.g 29% not 29.4%"*; Deepak
  2026-07-29 verbatim: *"Please use the [round-off option guided by Pooja]
  for the referral rate."* The opposite option-line pasted UNTICKED in
  Pooja's reply is quoted residue (read-back sent 2026-07-29; silence =
  confirmed).
- **Source log:** `2026-07-29-bless-answers-RECEIVED.md`.
- **EXECUTOR FINDING (this session, 2026-08-03) - "displayed" is the CELL'S
  OWN display format, not a blanket integer.** First-hand probe of the two
  July books (every parsed cell's `number_format`): the books format rate
  cells as `0%` (integer), `0.0%` (one decimal) and `0.00%` (two decimals).
  98 cells across the two books RENDER a non-integer percent (the Life
  renewal column renders 0.75% / 1.50%; Life fresh cells 11.5 / 22.5; 70-book
  Health cells 10.5 / 2.8 / 21.5; one SME cell 7.5). The client's own July
  PDF rate cards print exactly those values (tracked transcription
  `2026-07-08-pooja-referral-grids-reply.md`: "Ren 0.75", "11.5", "22.5",
  "21.5%", "10.5"). A blanket integer quantize would therefore load ~98 rates
  finance never displays anywhere (0.75% -> 1% is a +33% payout error) -
  directly contradicting the written rule "% which appears". The bless
  therefore implements DISPLAYED as: **each cell's rate rendered under its
  own number format, ROUND_HALF_UP at that format's decimal places** (a
  text-extracted rate like "Go Digit - 27%" IS its own display). Every
  displayed rate fits the 4dp rate column; no widening. The earlier
  "integer percent" phrasing in the plan/oracle was a gloss from the
  integer-formatted example cells (29 / 15 / 12 - all of which render
  identically under this rule). Restated in the sign-off package so finance
  signs the precise rule.

## D-2 MOTOR - stays ON HOLD (deferral confirmed)

- **Decision:** motor is NOT activated; all other products proceed.
- **Who/when:** Deepak 2026-07-29 verbatim: *"Let's keep Motor on hold for
  now until we discuss the final grid. Please proceed with the other
  products so we can stay on track for the 15th."* Pooja same thread: grids
  differ and change over time.
- **Source log:** `2026-07-29-bless-answers-RECEIVED.md`.
- **Consequence:** motor blocks load as DRAFT only (data preserved, audited)
  and are NEVER activated; the engine + resolver keep their motor
  platform-HOLD. The July 85% book itself REMOVED 5 motor D-column cells -
  consistent with the deferral.

## OQ-10 GRID IN FORCE - the two re-attached JULY books

- **Decision:** the in-force grids for the July cycle are the two files
  Pooja re-attached 2026-08-03 (*"These are the applicable grids for July,
  as the upcoming testing data will also be for the July cycle"*).
- **Files + md5 (verified first-hand again at this session's start):**
  - `client_data/Referral Grids July for Health, Motor, Life, SME , Travel
    2026_07 _ 70% concod Tanish.xlsx` md5
    `0e6de6ee9b02de67cb9aa7b12234ab38` -> slab TYPE_1 (Regular).
  - `client_data/Referral Grids July for Health, Motor, Life, SME , Travel
    85% _concod Tanish.xlsx` (DOUBLE space before `85%`) md5
    `f21131e5ac7ca8c2a23f586212da87fc` -> slab TYPE_2 (SAAS).
- **Value-diff proof (first-hand, s61):** the July 70% book is
  VALUE-IDENTICAL to the May-June 70% book (0 differing cells, all 6
  sheets); the July 85% book differs ONLY in 6 deleted margin scratch-notes
  + 1 label cell (BM2) + 5 REMOVED motor cells (motor D-2-held). The
  non-motor load therefore uses the SAME values the s25 parse specs /
  dry-run / proof anchors were built against.
- **Mislabel note:** the mail prose calls the 70% file "75% (Regular
  Partner) Grid". The FILE is authoritative: it names itself 70%, is
  value-identical to the May-June 70% book, and nothing inside either July
  book self-describes as 75. Read-back queued (non-blocking).
- **Source log:** `2026-08-03-monday-mail-answers-RECEIVED.md`. Supersedes
  the PARTIAL 2026-07-29 record ("latest June", no version stamp).

## Slab mapping restated (load inputs)

- Regular = Type 1 = the 70% book; SAAS = Type 2 = the 85% book (the
  s24-pinned OQ-10 mapping, re-confirmed by the 2026-08-03 Partner Type
  vocabulary: Regular / SaaS). `effective_month = 2026-07-01` (the July
  cycle finance named). One line restating SAAS = Type 2 = the 85% book
  goes in the sign-off package (SPRINT_BLESS_PLAN step 10).

## Boundary facts this load relies on (already answered in writing)

- SA exactly 10 lakh falls in ">= 10 Lakhs & More" (domain review C1,
  2026-07-15 answer log) -> the sa_band scheme loads [10L, inf) GTE /
  [0, 10L) LT.
- Life PPT 1-4 deliberately bin NOWHERE (finance 2.1: 0-4 all bin to the
  "0" band was the QUESTION; the ANSWER pinned integral PPT with the 0
  column its own band and 1-4 a gap -> a PPT 1-4 policy HOLDs, never
  binned to a neighbour; the model docstring records the same).
- 'code change' pays NIL in its first year for ANY product (finance C6 +
  s24-2.9, approved 2026-07-13) - the GAP-S1h transaction-type gate wired
  this sprint, BEFORE the freeze.
