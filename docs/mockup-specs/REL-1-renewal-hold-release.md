# REL-1 - Renewal holds: see who meets the 30%, release the held half

> **STATUS: SIGNED OFF AND BUILT (s112 follow-on 39, 2026-10-08).** Tanish
> ran this spec through Claude Design and handed the export over
> (`frontend/design-reference/prototypes/Renewal Holds (standalone).html`,
> untracked); the screen was rebuilt in-app from production components
> (`frontend/src/screens/renewal-holds/`), the read and the release in
> `core/hold_release.py`. Divergences from this text are recorded in
> `frontend/README.md` (REL-1); the one that matters: a release is paid as
> ONE adjustment line on the partner's next payout, not as a separate
> "run 2" payout - the payout pipeline holds one batch per partner and
> month. The build notes at the foot are kept as written.
>
> **The rule this screen serves (all client-settled, `docs/DECISIONS.md`):**
> a partner whose health business in a month is only renewals has HALF of
> its gross referral held (E7). The held half is released when the
> partner's FRESH health business is 30% of its TOTAL health business by
> net premium - over the quarter, or over the financial year so far,
> whichever is met first (D-81). A fresh policy counts only at a sum
> insured of 5,00,000 or more (D-77); a portability case and a Top Up count
> as fresh (D-36, D-78). Met by the quarter, that quarter's held money is
> released; met by the year so far, the WHOLE year's held money is
> released, earlier quarters included (D-83).

## 1. Context / Goal

This is a mockup request. You cannot see the codebase; everything you need
is in this document.

Concord pays insurance partners a referral fee each month. For some
partners half of the fee is held back. Today nothing on any screen says
who has earned the held half back, and there is no way to pay it. This
screen does both: it shows, per partner, the test and its result, and it
lets Finance release the held half - which creates a supplementary payout
for that partner.

Goal: at the end of a quarter, a Finance user can see in one look which
partners meet the 30%, open one, read exactly why and how much, and release
it in under a minute. Nothing is released without that person's decision
and a note.

## 2. Users + roles

- **Finance, Admin**: see everything and may release.
- **Operations**: see everything, cannot release (the Release button is
  absent; a line says "Finance releases held payouts").
- **Viewer**: read only, same as Operations.
- Partners never see this screen.

## 3. Placement

Left rail, PAYOUT group, directly after "Invoices": a new destination
labelled **Renewal holds**, route `/renewal-holds`. It follows the month
chosen in the top bar, like every other screen ("as of <Month Year>").

## 4. Layout regions & hierarchy

Top to bottom:

1. **Page header** - title "Renewal holds - as of August 2026", one
   sentence of the rule in plain words, and the two periods being measured
   ("Quarter: Jul-Sep 2026. Year so far: Apr-Aug 2026.").
2. **Summary strip** - four figures: partners with held money; held in
   all; partners that meet the 30% now; amount that could be released now.
3. **Filter** - a segmented control: All / Meets 30% / Does not meet /
   Released / Cannot be tested, each with its count.
4. **The table** (primary region) - one row per partner that has held
   money this financial year or any health business in it.
5. **Right-side detail drawer** (like the app's record drawer) - opens on
   a row: the measurement, the held records, what a release would pay, and
   the release action.
6. **Release confirmation dialog** (like the app's other confirm dialogs)
   - opens from the drawer.

## 5. Element-by-element inventory

**Table columns**
- Partner - name; second line "Type 1" or "Type 2".
- Quarter - "31.9% fresh" over "65,511 total"; a dash + "no health
  business" when empty.
- Year so far - same shape.
- Result - one chip, word plus icon plus shape, never colour alone:
  "Meets 30% - quarter", "Meets 30% - year so far", "Does not meet",
  "Cannot be tested", "Released".
- Held now - rupees held and not yet released, for the period the result
  refers to (the quarter, or the year so far).
- Would be paid - what a release would pay net (after GST and TDS on the
  released half); a dash when it does not meet.
- Chevron - opens the drawer (`rel-row-<partner id>`).

**Drawer** (`rel-drawer`)
- Header: partner name, the result chip, "as of August 2026".
- Block "The test": two small tables side by side, Quarter and Year so
  far. Rows: Total health premium; Fresh premium counted; of which
  portability; of which Top Up; Fresh left out, under 5 lakh sum insured
  (count and premium); Share; Needed: 30.00%; Result. The period that met
  the test is marked "this is what releases".
- Block "Held": a list of the held records for the releasing period -
  policy number, month, insurer, held gross - with a total. Earlier
  quarters are grouped under their own sub-heading when the year so far is
  what releases.
- Block "What a release pays": Held gross; GST on it; TDS on it; Net to
  pay. One line under it: "Paid as a supplementary payout for <Partner>,
  which then appears on Invoices to be staged and recorded in the Ledger."
- Primary button "Release <amount>" (`rel-release`) - Finance/Admin only,
  present only when the result is "Meets 30%".
- When it does not meet: no button; a sentence says what is short, e.g.
  "Fresh is 12.4% of the quarter and 18.0% of the year so far - 30% is
  needed."
- When already released: who, when, the note, and a link "Open the
  supplementary payout".

**Confirm dialog** (`rel-confirm`)
- Title "Release the held half for <Partner>".
- Body: the amount, the period that met the test, the number of held
  records, and "This cannot be undone on the screen."
- Field "Note *" (text, required, max 500) - hint: "Why now, or who
  approved it. Kept on the audit record."
- Buttons: Cancel; "Release <amount>". While saving the dialog shows a
  progress line and both buttons are disabled.

## 6. Every screen state

Render each as its own labelled section, in light and in dark:

1. **Loading** - skeleton header, strip and six table rows.
2. **Nothing held** - "No renewal payout is held for FY 2026-27. A hold is
   made when a partner's health business in a month is only renewals."
3. **Populated** - the table of section 7.
4. **Filtered-empty** - e.g. "No partner meets the 30% as of August 2026."
5. **Drawer: meets by the quarter** - button present.
6. **Drawer: meets by the year so far** - earlier quarters' held records
   grouped and included; the Quarter table reads "Does not meet", the Year
   table "this is what releases".
7. **Drawer: does not meet** - no button, the shortfall sentence.
8. **Drawer: cannot be tested** - the reason verbatim, e.g. "2 of 9
   policies carry a negative net premium, so a share cannot be taken."
9. **Drawer: role-locked** (Operations) - all blocks, no button, the line
   "Finance releases held payouts."
10. **Confirm dialog: empty note attempted** - the field error "Say why
    this is released."
11. **Confirm dialog: saving.**
12. **Success** - a confirmation line at the top: "Released 6,527.42 for
    <Partner>. A supplementary payout was generated - open Invoices to
    stage it." The row's chip is now "Released".
13. **Refused by the server** - the server's sentence verbatim inside the
    dialog, e.g. "The figures moved since this page was loaded. Reload and
    review again." Nothing is released.
14. **Page error** - "Could not load renewal holds", with the reason.

## 7. Data shapes + realistic synthetic sample content

Real cardinalities, measured on the July 2026 book: 20 partners with
health business; 9 meet 30% and 11 do not (all 11 are 0% fresh); about 8
carry held money in a month, about 11,000 held in all, the largest single
partner about 3,400. Partner names run to 45 characters. Use SYNTHETIC
names and figures of that shape - never real ones:

| Partner | Quarter | Year so far | Result | Held now | Would be paid |
|---------|---------|-------------|--------|----------|---------------|
| Northwind Advisory Services LLP (Type 1) | 35.1% of 76,046 | 35.1% of 76,046 | Meets 30% - quarter | 1,842.37 | 2,137.15 |
| Harbourline Financial Services Private Limited (Type 2) | 12.4% of 1,26,819 | 31.6% of 4,02,300 | Meets 30% - year so far | 5,627.09 | 6,527.42 |
| Ravi Menon (Type 1) | 0.0% of 49,150 | 0.0% of 49,150 | Does not meet | 1,204.66 | - |
| Cedar Grove Consultancy LLP (Type 1) | 0.0% of 60,212 | 8.2% of 1,90,400 | Does not meet | 3,388.10 | - |
| Lakeshore Wealth (Type 1) | - no health business | 100.0% of 34,489 | Meets 30% - year so far | 0.00 | - |
| Meridian Fintech Private Limited (Type 2) | cannot be tested | cannot be tested | Cannot be tested | 912.40 | - |
| Sunrise Investments (Type 1) | 41.0% of 88,000 | 41.0% of 88,000 | Released | 0.00 | paid 2,960.11 |

Add 13 more rows of the "Does not meet" and "Meets 30% - quarter" kinds so
the table shows a real 20. Summary strip for this sample: 6 partners with
held money; 12,974.62 held; 2 meet the 30% now; 8,664.57 could be released.

Drawer sample (Harbourline, meets by the year so far): Quarter - total
1,26,819.00, fresh counted 15,725.00, portability 0.00, Top Up 15,725.00,
left out under 5 lakh 1 policy / 22,000.00, share 12.40%, does not meet.
Year so far - total 4,02,300.00, fresh counted 1,27,127.00, share 31.60%,
meets. Held: Apr-Jun 2 records 2,410.55; Jul-Sep 3 records 3,216.54; total
5,627.09. Pays: held gross 5,627.09, GST 1,012.88, TDS 112.55, net
6,527.42.

A value that is absent is a dash with its reason, never 0.00.

## 8. Interactions / behavior

- Changing the month in the top bar re-measures "as of" that month.
- A row opens the drawer; Escape or the close control closes it.
- "Release" opens the confirm dialog; nothing is released until the dialog
  is confirmed with a note. One click never releases.
- On success the drawer stays open on the now-released state and the table
  and strip refresh.
- Releasing one partner never touches another. There is no bulk release.

## 9. Validation & error rules

- Note: required, up to 500 characters; the error shows at the field on a
  submit attempt.
- The server re-tests the 30% and re-reads the held records at the moment
  of release; if either moved, it refuses with a sentence and releases
  nothing.
- A partner whose result is not "Meets 30%" cannot be released - there is
  no button, and the server refuses a forged request.

## 10. Accessibility notes

WCAG AA contrast in both themes; every chip is word plus icon plus shape;
the table is keyboard-navigable and a row opens with Enter; the drawer and
the dialog trap focus and return it to the row or button on close; Escape
closes only the top surface; no motion is required to understand a state.

## 11. Explicit non-goals / do-NOTs

- No editing of any figure, threshold or sum-insured floor here - those
  are configuration.
- No bulk release, no automatic release, no scheduling.
- No reversal of a release on this screen.
- Do not invent a status beyond the five named chips.
- Do not show the 50% hold rule's history or any partner's policies beyond
  the held records listed.

## Output format

A SINGLE self-contained static HTML artifact, inline CSS only, no external
dependencies or network calls; the locked Concord ("Meadow") design system
applied - one icon set, one token scheme, status-only colour; ALL states
of section 6 rendered as stacked, clearly labelled sections; both themes
as two stacked galleries (light, then dark); the synthetic data of section
7, never real data; responsive. Keyboard behaviours are shown as annotated
notes and focus snapshots, not working interactions.

## Build notes (not part of the mockup)

- Measurement: `partner_period.assess_release(partner_id, month)` -
  BUILT. The table is that, per partner, plus the HELD `CommissionHold`
  rows of the releasing period.
- To build: `GET /api/payouts/renewal-holds/?month=YYYY-MM`; `POST
  /api/payouts/renewal-holds/release/` {partner_id, month, note} -
  Finance/Admin, re-tests under a lock, marks the period's holds RELEASED
  (`released_at`, `released_trigger` = the qualifying fresh policy with
  the largest premium, `notes`), and generates the partner's supplementary
  payout (run 2) with GST and TDS computed on the released half; one audit
  row. The supplementary batch then stages and is recorded like any other.
- The releasing period is the server's decision (quarter when the quarter
  meets it, else the year so far - D-81 / D-83), never a field the screen
  sends.
