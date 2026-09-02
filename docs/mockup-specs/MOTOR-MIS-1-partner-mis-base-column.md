# MOTOR-MIS-1 - Partner Payout MIS: the calculation-base column pair

> SPEC status: DRAFT, awaiting the Claude Design round + Tanish's
> sign-off (mockup protocol). Backlog: MOTOR-MIS-1 (opened s107
> follow-on 13). NOT built; nothing ships before the mockup is signed
> off. This is a MATERIAL CHANGE to an existing client-visible document
> layout, not a new screen.

You are a design tool rendering a mockup. You cannot see the codebase;
everything you need is in this spec. Do not invent domain data,
columns, or behavior beyond what is described.

## 1. Context / Goal

Concord is an insurance-commission platform. Its "Partner Payout MIS"
is a monthly statement document a partner receives: one table, one row
per policy, money columns, a totals row. Today every row reads as
"Net premium x Rate = Gross referral". That stopped being true when
motor policies went live: a motor row whose finance-approved basis is
"OD" is actually paid as "OD premium x Rate", and the OD premium is a
smaller number that appears NOWHERE on the document. A partner
recomputing their own statement would call it wrong. The goal: every
row shows the amount its rate was ACTUALLY applied to, and names which
basis that is - without cluttering the non-motor majority.

This is a mockup request for the DOCUMENT layout (as previewed
on-screen in the app's Documents area; the same layout is exported to
a spreadsheet).

## 2. Users + roles

The document is generated for a PARTNER (an external business partner)
and previewed internally by Operations, Finance, and Admin roles before
send. Viewer role can preview, never generate. There are no interactive
controls on the document itself - roles gate the surrounding screen,
not this layout.

## 3. Placement

Not a new route. This changes the "Partner Payout MIS" document layout
rendered inside the existing Documents preview panel, and its
spreadsheet export mirrors the same columns.

## 4. Layout regions & hierarchy

Top to bottom, unchanged except where marked NEW:

1. Document header: title "Partner Payout MIS", cycle label (e.g.
   "July 2026"), partner name + code, the partner's TDS basis label,
   GST registration line.
2. THE TABLE (primary region). Columns, left to right:
   - Policy no. (text)
   - Customer (text)
   - Insurer / product (text)
   - Net premium (money, right-aligned)
   - **NEW: Calc base** (money, right-aligned) - the amount the rate
     was applied to.
   - **NEW: Base** (short tag, centered) - which basis that amount is:
     "Net" or "OD". A held row shows a dash.
   - Rate (percent, right-aligned)
   - Gross referral (money)
   - GST 18% (money; the header carries the resolved percentage)
   - TDS (money)
   - Net payable (money)
3. Totals row: "Total (N paid)" spanning the text columns; money
   totals under Gross/GST/TDS/Net payable. Calc base and Base show
   NOTHING in the totals row (a sum across two different bases would
   be a meaningless figure - do not total them).
4. **NEW: a one-line footnote directly under the table**, small muted
   text: "Motor policies are paid on the OD premium or the net premium
   per the finance-approved OD/TP basis matrix (item 1.3); the Base
   column names the amount each rate was applied to."
5. Existing footer blocks, unchanged and below the footnote: the
   rounding-adjustment line (when present), the renewal-hold block
   (when present), the zero-payout verdict block (when present).

Visual weight: the two NEW columns are ordinary table columns, no
highlight. The Base tag is a small neutral chip/badge (like the app's
status chips but non-status, monochrome) - it must NOT read as a
warning or an error.

## 5. Element-by-element inventory

No interactive controls exist on the document. The two new columns are
static cells:

- calc-base-cell: money text, right-aligned, same typography as Net
  premium. For a NET-based row its value EQUALS the Net premium cell.
  For an OD-based motor row it is a different (smaller) amount.
- base-tag-cell: a 2-3 character tag, "Net" or "OD", monochrome chip.
  Held row: an em-dash, no chip.

## 6. Every screen state

Render the DOCUMENT in these states, stacked and labeled:

1. POPULATED, MIXED BOOK (the primary state): at least - one health
   row (Base "Net", Calc base == Net premium), one motor OD row (Base
   "OD", Calc base < Net premium), one motor net-based row (Base
   "Net"), one HELD row (all money cells em-dash + the hold marker the
   document already uses; Calc base and Base are em-dashes too), and
   one zero-paid row carrying the document's existing "paid Rs 0"
   marker.
2. POPULATED, NO MOTOR: all rows Base "Net" - shows the layout is calm
   when nothing is special.
3. HELD-ONLY (no payable rows): the table renders held rows, no totals
   row; the document's existing "nothing payable" presentation.
4. WITH RENEWAL-HOLD BLOCK: state 1 plus the existing renewal-hold
   footer block, to prove the footnote and footer blocks stack cleanly.
5. EMPTY (no rows at all): the document's existing empty presentation.

No loading/error states - the surrounding screen owns those; the
document is rendered whole.

## 7. Data shapes + realistic synthetic sample content

Synthetic rows for state 1 (never real data):

| Policy no. | Customer | Insurer / product | Net premium | Calc base | Base | Rate | Gross | GST 18% | TDS | Net payable |
|---|---|---|---|---|---|---|---|---|---|---|
| HX-2201 | A. Kulkarni | Aster Health - Health | 24,500.00 | 24,500.00 | Net | 12.00% | 2,491.53 | 448.48 | 49.83 | 2,890.18 |
| MT-8874 | R. Shaikh | Vega General - Motor | 18,200.00 | 5,600.00 | OD | 16.00% | 759.32 | 136.68 | 15.19 | 880.81 |
| MT-9031 | S. Iyer | Vega General - Motor | 9,750.00 | 9,750.00 | Net | 14.00% | 1,156.78 | 208.22 | 23.14 | 1,341.86 |
| HX-2287 | D. Rao | Aster Health - Health | 31,000.00 | - | - | - | - | - | - | - |
| TR-1140 | P. Nair | Globe Travel - Travel | 2,100.00 | 2,100.00 | Net | 0.00% | 0.00 | 0.00 | 0.00 | 0.00 |

Row 4 is the HELD row (em-dashes, with the existing "held - reason"
marker). Row 5 is the zero-paid row with the existing zero marker.
Totals row: "Total (4 paid)", Gross 4,407.63 / GST 793.38 / TDS 88.16
/ Net payable 5,112.85; Calc base and Base cells empty in totals.

## 8. Interactions / behavior

None on the document. It is a static rendered statement.

## 9. Validation & error rules

None client-side; the document is server-rendered from computed
figures. A row whose base cannot be attributed renders em-dashes (it
would be a held row upstream) - the document NEVER guesses a base.

## 10. Accessibility notes

WCAG AA contrast in both themes; the Base tag must carry its meaning
as TEXT ("Net"/"OD"), never color alone; table headers are real
headers (screen-reader navigable); money cells right-aligned with
tabular figures; the footnote is regular text, not a tooltip. Render
both themes as two stacked galleries (light, then dark). Respect
reduced motion trivially (nothing animates).

## 11. Explicit non-goals / do-NOTs

- Do NOT total the Calc base column.
- Do NOT color-code OD vs Net (not a status).
- Do NOT invent a per-row basis explanation popover - the footnote
  carries the provenance.
- Do NOT change any existing column, block, or the header/footer
  content beyond the two columns + footnote described here.
- Do NOT render real partner or policy data.

## Build notes (not part of the mockup - the design tool ignores this)

- Payload: `invoices.partner_mis_document` gains two columns after
  `net_premium`: `calc_base` (MONEY) and `base_tag` (TEXT). Values:
  the engine's own provenance `record.applied_rules['motor_basis']`
  read through `payouts.calc_basis_label` - OD rows use
  `policy.od_amount`, everything else `policy.net_premium`. Never
  recomputed at render time (seam (a): a document derives labels from
  the same snapshot as the money; where they can disagree, the pay
  point refuses - the AUD-B7-002 rule).
- Export: `invoices_export.build_partner_mis_xlsx` renders whatever
  columns the payload declares - verify column-width/format handling
  for the new pair.
- The footnote text lives with the payload, next to the existing
  rounding/renewal blocks.
- Tests: golden row for an OD motor record (calc_base == od_amount,
  base_tag 'OD'), a net motor record, a non-motor record, a held row
  (dashes), totals-row emptiness, and the existing document tests
  recalibrated for the two new columns.

## Output format requested

A SINGLE self-contained static HTML artifact; inline CSS only, no
external dependencies, no network calls, no real logic. The locked
Concord ("Meadow") design system applied - one icon set, one token
scheme, status-only color. ALL states from section 6 rendered as
stacked, clearly labeled sections; BOTH themes as two stacked galleries
(light section, then dark section). Realistic synthetic data from
section 7 only. Responsive. The artifact is a visual + structural
reference for sign-off, not shippable code.
