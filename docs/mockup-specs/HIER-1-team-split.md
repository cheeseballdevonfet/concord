# HIER-1 - Team Split: a partner's team, its split rules, the split and the member logins

> **STATUS: BUILT IN-APP, NOT SIGNED OFF (2026-12-14).** No separate
> mockup was drawn. Tanish's instruction that day was to build everything
> that needs no one and not to stop for sign-offs, so the mockup step was
> folded into the built screens. This spec records what was built. The
> look is his to accept or change; a change is a normal edit.
>
> **Source:** BRD v1.0 (`correspondence/2026-11-19-brd-hierarchical-v1-RECEIVED.md`),
> D-92, D-93, `docs/HIER_1_BUILD_PLAN.md`. Design choices: D-96.

## 1. What it is

BeyondSure pays a partner. The partner pays its own people. These screens
hold the partner's team, the rule that shares its commission down the
team, the split worked out per policy, and a login for each member.
Nothing here changes what BeyondSure pays the partner.

## 2. Who sees what

| Login | Where | Can |
|-------|-------|-----|
| Admin | Team Split (rail, CONFIG) | everything; approves a rule they neither wrote nor sent; makes member logins |
| Operations | Team Split | team, rules (write and send), work out the split |
| Finance, Viewer | Team Split | read and download |
| Partner | Portal, "My team" tab | own team and rules (write and send), own split; no approval, no run, no logins |
| Member | `/me`, `/me/team` | own lines; lines of the people under them. Never a sibling, a senior or the partner |

## 3. Screens

**Team Split (staff index).** Rules waiting for an Admin on top, each with
its shares and Approve / Reject. Below, one row per partner with the split
switched on: model, people, approved rules, waiting. "Switch on for a
partner" picks the partner and the model.

**A partner's workspace.** Five tabs.

- **Team.** The tree as a table: member, code, level, reports to, since,
  status. Add member, Move, Switch off / on, Details, History. Upload team
  list: pick the Excel and a start date, Check the file, then Save. Nothing
  saves unless every row is clean. Empty template and Download team.
- **Rules.** One card per rule: scope, version, start date, a share bar,
  status. Draft: Edit, Discard, Send for approval. Approved: New version.
  The rule dialog shows a live total and will not send unless it is
  exactly 100, and asks who gets an empty level's share (no default).
- **Split.** Month picker. Four tiles: shared this month, the partner
  keeps, the team gets, held. A loud panel lists why policies are held. By
  policy: each row opens to the chain and the lines. By person: one row
  per member. Work out the split (staff). Downloads.
- **Logins** (staff). Each member, username, on / off, last sign-in. Make
  logins, New password, Switch off. A new password shows once, with Copy.
- **Changes.** Who changed what and when. Download has all of it.

**Member.** "My statement": total, final, estimated, taken back, then one
row per policy. "My team": the people under them and their lines.

## 4. States designed

Loading, empty (no team, no rule, no business, nobody under you), error
with the server's own sentence, refusal inside the dialog, hold (loud,
with the reason), estimated vs final vs reversed chips, a take-back that
lands in a later month, the one-time password card.

## 5. Not built

Member-level overrides, the recursive method, a partial-recovery
take-back (it is flagged, not reversed), a member changing their own
password.
