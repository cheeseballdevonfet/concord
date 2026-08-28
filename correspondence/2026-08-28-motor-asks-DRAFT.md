# Motor - the four insurers with no category

> **STATUS: DRAFT, NOT SENT.** For Tanish's own send from his own mail
> (seam (b) - the platform sends nothing). `ask_check` result stamped at the
> bottom.
>
> **REWRITTEN 2026-08-28 after a re-check.** The first version of this draft
> carried TWO asks and a wrong premise. Both were caught by measuring rather
> than by anyone reading it. What changed is in "What the re-check killed"
> below - read that before trusting any earlier version of this file.

## The one ask, and why it is valid

Four insurers carrying July motor policies are on **neither** the Cat A nor
the Cat B list in the Motor sheet. Verified against the book's own row 4,
read in full:

- **Cat A (C4):** `Go Digit, Tata,Kotak, Reliance,HDFC,ICICI,Royal,Sriram`
- **Cat B (D4):** `Iffco Tokio,New India,United,Chola,Magma,Future Genarali, National`

Bajaj Allianz (7 July policies), Zuno (5), IndusInd (2) and Universal Sompo
(1) appear in neither string. Our `motor_insurer_category` table holds
exactly those 15 book entries and nothing else, so it transcribes the book
faithfully - **the gap is in the book, not in our copy of it.** That is what
makes this a real question for her rather than a mapping job for us.

## What the re-check killed (2026-08-28)

**1. The second ask was WRONG and is removed.** It asked about three
"unreadable" Motor-sheet cells. Measured against both books:

| Cell | What I claimed | What is actually true |
|---|---|---|
| `CV - GCV - HDFC` Cat B | "computes 25% but the note says 26%" | **Wrong - I compared two different columns.** "HDFC - 26%" is the **Cat A** cell (text). In the JULY book the Cat B cell for that row is **blank**. The parser read the Cat A text correctly and stored `CV_GCV_HDFC / CAT_A = 26.0000`. No discrepancy exists. |
| `PCV - 3 Wheeler - Royal Sundaram` Cat B | "reads 0%" | **Blank in the July book** (absent -> holds, which is correct). The 0 exists only in the May-June book's Cat B column, which `_MAYJUN_MOTOR_SKIP` deliberately never parses, so it is never stored. `PCV_3W_ROYAL_SUNDARAM / CAT_A = 18.0000` is stored fine. |
| `2W-PVT only-TP 'Motor Bike' (Go Digit)` Cat B | "reads 0%" | True - and stored at rate 0. But **unreachable**: the row is Go-Digit-specific and Go Digit is a **Cat A** insurer, so no policy reaches the Cat B cell. Its Cat A twin is correctly stored at 27.0000. Not worth her time. |

**2. The "15 of 116 hold, the other 101 can price" claim was WRONG.** It is
in the s105 plan and in `DECISIONS.md` D-03, and both are corrected.
Measured: **no motor policy can price today**, for two reasons that are ours
and have nothing to do with her:

- The `vehicle_row` dimension (`RateDimension`, product MOTOR) has **no
  `source_ref`**, and nothing anywhere derives a `vehicle_row` token from a
  policy - it appears only in `grid_parse_specs.py`, which BUILDS cells from
  the book. All **120** motor cells key on it, so no cell can match.
- `motor_insurer_category` resolves for **0 of the 107 July motor policies**.
  Its `source_key`s are book shorthand ("Go Digit", "Tata") while policies
  carry canonical names ("Go Digit General Insurance Limited"), and
  `grid_name_maps.PAIRS` has 25 entries and **none for motor** - the alias
  act was never authored for it. (Mechanism corrected after an independent
  re-check: it is the exact-match at `rate_resolver.py:288`, NOT "empty
  `alternatives`" - the SME table's entries are also `alternatives=[]` and
  resolve fine. CONTROL: SME resolves `CAT_A` for 12 of 13 SME policies.)
- Two further gates sit BEFORE those: `rate_resolver`'s own motor refusal
  and the engine's, and there is no ACTIVE motor grid version at all.

So the four-insurer answer is necessary but nowhere near sufficient. It is
still worth asking now because it is genuinely hers and has lead time.

---

## The mail body (this is what gets pasted and sent)

**Subject:** Motor - four insurers are not on either category list

Hi Pooja,

We are getting motor ready to calculate, and one thing needs your input.

**1. Four insurers are on neither motor category list.**

The Motor sheet splits insurers into Cat A and Cat B. These four have July
policies but are on neither list, so we cannot pick a rate for them:

| Insurer | July policies |
|---|---|
| Bajaj Allianz | 7 |
| Zuno | 5 |
| IndusInd | 2 |
| Universal Sompo | 1 |

Which category does each fall under on motor?

Three of them are already Cat A on the SME grid, but since the categories
are set per grid we did not want to assume that carries to motor. Zuno is
not on either grid.

If these are coming in the next monthly grid instead, just say so and we
will pick them up from there.

Thanks,
Tanish

---

## ask_check result - RUN, exit 1, every flag opened

> **STAMP CORRECTED 2026-08-28** after an independent re-check: this list
> carries FIVE sources, inherited from the deleted two-ask version. The
> CURRENT single-ask draft raises **THREE** flags - items 1, 2 and 3 below
> (`2026-07-11-finance-reply-blockers-ANSWER-LOG.md:85`,
> `11jul2026_mail.md:61`, `14aug2026_pooja_answers_mail.md:15`). Items 4 and
> 5 were raised against the earlier draft; they are kept because they were
> genuinely opened and because item 4 is why the mail's wording changed - but
> they are NOT flags on the text being sent. Do not read this stamp as
> clearing five live flags.

Command: `python scripts/ask_check.py
correspondence/2026-08-28-motor-asks-DRAFT.md`

Every flag raised was about the **SME** grid, never motor. Each was opened
and read:

1. `correspondence/2026-07-11-finance-reply-blockers-ANSWER-LOG.md:85`
   (item 2.5) - "All the categories in the grid that have different names are
   insurance companies", plus **"Please follow the grids and assign the
   categories only as per the grids."** This is the reason FOR the ask, not
   an answer to it: membership comes only from each grid's explicit lists and
   is never derived, and these four are on no motor list.
2. `correspondence/11jul2026_mail.md:61` (mail dated 2026-08-11) - item 23,
   "IndusInd and Shriram **on SME** ... Cat A. added in new grid attached."
   Explicitly SME.
3. `correspondence/14aug2026_pooja_answers_mail.md:15` - item 4, which names
   its own scope: "**the SME grid** splits insurers into Category A and
   Category B ... It will come under Cat A."  Explicitly SME.
4. `correspondence/2026-07-11-pooja-blocker-answers-reply.md:200` - we
   already put the Chola / IFFCO Tokio / Magma divergence to her in July and
   she answered "Yes. We will have the categories in the monthly grids." The
   PRINCIPLE is settled and this draft relies on it. **This flag improved the
   mail:** explaining that divergence back to her re-tells her own answer,
   which is teaching, not asking - cut to one clause, and a line added
   offering the answer she may prefer ("if these are coming in the next
   monthly grid, say so").
5. `correspondence/2026-07-10-finance-reply-grid-calc-rules-ANSWER-LOG.md:185`
   (item E3) - "It changes based on the insurance companies' rates. It can
   change on month on month basis as well." The log's own status on that row
   is **"NEW (membership NOT confirmed)"**. Confirms the ask.

**Why the ask survives, measured:** three insurers carry a DIFFERENT category
on motor than on SME - Magma, IFFCO Tokio and Chola are each motor `CAT_B`
but SME `CAT_A` - so an SME category cannot be transferred to motor as a
matter of fact. And the four asked about appear in neither of the book's own
two list strings, read in full and quoted above.

**Deliberately NOT asked - the motor OD/TP basis matrix is ANSWERED.**
Verified at the PRIMARY source this time, not a ledger summary:
`correspondence/2026-07-11-pooja-blocker-answers-reply.md:87` carries her own
words - "Don't get confused over this. Motor grids are sometimes tricky. I am
sharing the figures again here." - followed by the full 4x4 table (Private
Car: OD / OD / OD / Net Premium; Two Wheeler, Commercial Vehicle and
MISD/PCV: Net Premium for all four policy types). Indexed at
`docs/CLIENT_ANSWER_INDEX.jsonl:72` with `completeness: FULL`. Also not
asked: the May/June motor grids, and the five asks still outstanding from
2026-08-26.
