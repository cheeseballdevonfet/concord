# PORTAL-1 - the Partner Portal (spec + build record)

**Status: BUILT 2026-09-22 (s110 item 7) on Tanish's recorded GO** (chat,
2026-09-22: "GO: Partner portal (SSO, partner dashboard, adjustment
tickets)", following his 2026-09-21 demo feedback and the standing "you
have got all my sign-offs"). That GO stands as the sign-off for this
build; the screens are assembled ONLY from the app's production tokens and
components (no new look was invented), so a Claude Design pass remains
available for a later partner-facing THEME without rework.

## What it is

A partner-facing login that sees ITS OWN data and nothing else.

- **Fence (the design's spine):** every endpoint is INTERNAL by default
  (`core.permissions.InternalSurface`, the DRF project default); a partner
  login reaches only `/api/portal/*` + auth. The belt runs both ways: any
  partner-LINKED account is refused internally whatever its role, and a
  staff role is refused on the portal. `tests_portal` sweeps EVERY
  registered route as a partner login.
- **Money rule:** a partner sees their own book facts (policies, premiums
  - data they supplied), the PERSISTED figures of GENERATED payout batches,
  and the FROZEN documents prepared for them (MIS / advice / their signed
  copy). Never a live computed figure nobody signed; a cycle without a
  prepared batch says "statement not prepared yet", never a zero.
- **Screens:** `/portal` Overview (partner header, per-cycle cards: policy
  count, premium, product chips, statement block with paid status +
  document downloads) and `/portal/adjustments` (released adjustment
  lines; raise a REQUEST in words; read the answers verbatim).
- **Tickets:** the one partner WRITE. No money field anywhere on it; ops
  answers on the Adjustments screen (the answer is mandatory and the
  partner reads it verbatim); an amount actually owed rides the
  AdjustmentEntry chain as ever. Audited both ways.
- **Accounts:** platform logins with Role.PARTNER, linked to their Partner
  by an Admin on Users & Roles (link/unlink confirm-gated + audited).
  External-IdP SSO deliberately NOT in v1 (D-71).

## Divergences / later

- A partner-facing brand theme (colors, wordmark) can go through Claude
  Design later; the build reuses the app tokens today.
- Statement PREVIEW on-screen (rendering the MIS payload) is deliberately
  out: the partner gets the FROZEN files, the exact bytes prepared.
