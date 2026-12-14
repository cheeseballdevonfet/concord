# HIER-1 - hierarchical commission split: build plan

**STATUS 2026-12-14: BUILT on synthetic data (slices 1 to 6), ours.
Not run on real data, not signed off by finance, not on the client's
server. What was built and the choices made: D-96 and
`docs/mockup-specs/HIER-1-team-split.md`. Still needed from the client:
the team Excel, the policy-file column that carries the seller code, how
the 70% divides, and finance's hand-worked sheet (slice 4's proof and
slice 7). The text below is the plan as written 2026-12-09.**

**2026-12-15:** in the client's repository since be7628a (their MySQL
tests green); production takes it when Srinivas pulls and migrates. The
file-to-split path is proven end to end (`tests_hier_e2e`): a team list
uploaded as Excel, a policy file whose own column carries the seller
code, the layout that maps it, stage and consolidate, the split run,
amounts checked by hand. The seller column needs NO code change: Ops
maps it to `seller_code` in the upload layout. How the 70% divides is
answered (D-99, D-100: set per partner, same share per level for now;
an empty level goes to the partner). Still from the client: the team
Excel, the column's name, the hand-worked sheet. A blank team list
template to forward: `client_data/xlnc_team_split/XLNC team list
template.xlsx`.

Date: 2026-12-09. Source: BRD v1.0
(`correspondence/2026-11-19-brd-hierarchical-v1-RECEIVED.md`), Pooja's
answers (D-92), and the earlier feasibility check
(`docs/BRD_PARTNER_INTEGRATION_FEASIBILITY.md`). Checked against main at
3a99af8. No timelines or cost here: cost is Kunal's.

## What it is

Concord already works out what BeyondSure pays each partner. HIER-1 adds
a second step after that: split the partner's commission down its own
team (sub-brokers, members, POSPs), and show each person their share.
BeyondSure still pays the partner only (D-92). The partner pays its team.

## Settled (D-92)

- BeyondSure pays the partner only. Concord calculates and reports the
  split; it pays no member.
- Each level's share is taken on the partner's commission before GST and TDS.
- Logins for every level, member and POSP.
- Two models: Generic (one setup per partner) and XLNC (one setup per
  insurer and product).

## Gates - close before build starts

| # | Gate | Owner | Our recommendation |
|---|------|-------|--------------------|
| G1 | Compliance: not a gate (Tanish 2026-12-09). Pooja said "Yes" (D-92); the feature carries a short disclaimer note | - | - |
| G2 | Cost agreed | Kunal | - |
| G3 | How level percentages work (BRD OQ-01, 02, 03) | Pooja / XLNC | ANSWERED 2026-12-10 (D-93): default 30% to the partner, 70% shared across the levels; the partner can change it. 2026-12-14 (D-99): "This should be flexible" - no fixed division, set per partner, as built. D-100: the same share at each level for now; an empty level's share goes to the partner (pick Partner on the rule) |
| G4 | Who sets it up, who approves (OQ-07) | Pooja | Partner admin sets; BeyondSure admin approves (maker-checker) |
| G5 | Where the team list comes from: members, parents, levels | Srinivas | ANSWERED 2026-12-10 (D-93): an Excel, "they will share" it. Not on file yet. 2026-12-14 (D-99): ask Srinivas by mail, Pooja in cc. The worked sheet goes in the same mail (D-100). SENT 2026-12-14, three asks; not answered yet |
| G6 | Which member sold each policy | Srinivas / Pooja | ANSWERED 2026-12-10 (D-93): yes, every policy row will carry the seller's code. No code = split holds. The column name is asked of Srinivas in the same mail (D-99) |
| G7 | Which figure is "before GST and TDS" | Finance | `gross_referral`: before GST is added and before TDS, the same base TDS is taken on (`engine.py` lines 11-18). Confirm against one worked policy |

G6 is the one that blocks everything: without the seller on the policy
there is nothing to split.

## How it fits Concord

- **After the calculation.** The frozen engine (D-05) is not touched. The
  partner's own figure and payout do not change, and a split problem never
  holds the partner's payout.
- **Team = dated data.** New `Member` table: code, name, partner, parent,
  level, active from/to. No cycles, one parent each. A change takes effect
  from its date.
- **Chain frozen on the policy** the first time Concord reads it, so a
  later team change moves no old money (BRD 6, OQ-13).
- **Split rules = versioned config**, dated like the grids: per partner
  (Generic) or per partner + insurer + product (XLNC), with clone. Shares
  must total 100% or the rule will not save.
- **Split lines.** One row per policy per member: level, share %, amount,
  rule version. Rounded to the paisa; any remainder goes to the partner.
- **Holds, never guesses:** no member code, member not found or inactive,
  no rule, broken chain. Each holds that policy's split with the reason.
- **Estimated until final.** A split is "Estimated" until the partner's
  payout is generated, then "Final".
- **Cancellation** reverses the split, the same way it recovers the
  partner's figures (D-61).
- **Logins.** A new `MEMBER` role, linked to one `Member`, inside the
  same portal fence as partners (D-71). A member sees their own lines and
  their team's below them, never a sibling's. The partner's own login gets
  the setup and team screens. Accounts made in bulk from the team list.
  New Role member = a `docs/PROPAGATION_MAP.md` change: read it first.
- **Reports, no dashboards** (BRD 11): member statement, team statement,
  policy split, setup change history. Downloads as Excel.
- **Audit:** every team and rule change goes to the audit log with old and
  new values, who, when and the approver.

## Build order

Each slice ships with tests that `fix_proof` proves red without the fix.

0. **Gates closed. Mockups signed off** by the fixed route
   (`docs/MOCKUP_SPEC_PROTOCOL.md`): setup screen, My Team, member
   statement.
1. **Team.** `Member` model, Excel upload with checks (cycles, missing
   parent, duplicate code), audit. API reader when G5's API exists.
2. **Seller on the policy.** Member code field, the Business Closure
   mapping, chain frozen on first read.
3. **Split rules.** Model, setup screen for the partner, approval step.
4. **Split calculation.** Split lines, holds, rounding, Estimated/Final,
   cancellation reversal. Proved line by line against a sheet worked by
   hand and signed by finance (seam a).
5. **Logins.** `MEMBER` role, portal views, statements.
6. **Reports and exports** across every surface the propagation map lists.
7. **Shadow month with XLNC.** Run beside their own split sheet for one
   month; go live only when the two match.

## Seams

- **(a)** The split formula is new money logic. Finance signs it off after
  slice 4's proof. The engine stays frozen.
- **(b)** Turning member logins on shows figures to people outside
  BeyondSure. Go-live is a per-act sign-off.
- **(c)** Loading the real team list and running splits on real data each
  need a go.

## Next step

G6, G5 and G3 answered 2026-12-10 (D-93,
`correspondence/2026-12-10-pooja-whatsapp-xlnc-answers-RAW.md`).
G4 and G7 take the defaults above. G2 is Kunal's. Still needed before
the build: the team Excel, and how the 70% divides between levels.
