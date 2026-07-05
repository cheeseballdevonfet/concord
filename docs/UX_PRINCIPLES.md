# UX principles - the end-user finish bar (charter)

> WHY THIS DOC EXISTS: the end user cares about the finish and visual feel
> of Concord, not only that the numbers are right. UI/UX is a FIRST-CLASS
> deliverable here, held to the same bar as calculation correctness. This
> charter is authored ahead of the UI sprints (S5/S6) so the bar is binding
> the day front-end work starts - it is read at the top of every
> user-facing build task. It GROWS: as the design language is decided,
> record the concrete tokens/decisions here (this is their single home).
> User directive: 2026-07-05 (session 4).

## The bar (non-negotiable, user's words distilled)

Every end-user-facing surface must be:

- HIGH-FIDELITY + visually rich + aesthetic - production finish, not a
  wireframe that "works".
- MOTION: clean, smooth, PURPOSEFUL animations + transitions - motion that
  orients and gives feedback, never decoration that slows a finance user
  down. Respect `prefers-reduced-motion`.
- CONSISTENT ICONOGRAPHY: exactly ONE icon family across the whole app
  (never mix sets). Pick it at S6 and record it below.
- ONE DESIGN-TOKEN SYSTEM: a single crafted scheme for colour, typography
  scale, spacing, radius, elevation, and motion durations/easings - defined
  once, imported everywhere (the UI analogue of the model-layer
  single-source choice sets; no parallel hardcoded style lists).
- CAREFULLY CRAFTED UI/UX SCHEMES: considered layouts, states (loading,
  empty, error, HOLD), and flows - every state designed, none left as a
  raw browser default.

## Where the bar applies

- S5 outputs/dashboards: the 4 dashboards + 6 BRD reports are user-facing;
  partner MIS + insurer invoices are PARTNER-facing (external - also seam
  (b) once sent).
- S6 React UI: the AG-Grid review/edit surfaces, approval workflow screens,
  RBAC-gated navigation, notification centre. PRIMARY home of the bar.
- Any pixel a human sees. Internal admin (django admin) is exempt - it is an
  inspection tool, explicitly not the product UI.

## How we build UI (the protocol)

1. RESEARCH FIRST: before building screens, research current best practice
   for the surface at hand (data-grid-heavy finance UX, dashboard/reporting
   patterns, motion systems, accessible colour). Do not design from memory.
   (Skills available in this environment: `dataviz` for any chart/dashboard/
   stat-tile work; `artifact-design` for high-fidelity HTML mockups.)
2. DESIGN LANGUAGE, SIGNED OFF: produce a high-fidelity mockup / prototype
   of the key screens (review grid, a dashboard, a report) as an artifact,
   and get explicit USER SIGN-OFF on the visual language BEFORE coding it.
   Design is a review gate, like the calc engine's golden tests.
3. TOKENISE, THEN BUILD: lock the token system + component library from the
   approved mockup; build screens by composing those, never bespoke
   one-off styles.
4. VERIFY THE FINISH: drive the real UI (not just unit tests) and confirm it
   matches the approved design - states, motion, responsive behaviour,
   light/dark, keyboard + contrast accessibility (finance users, long
   sessions). Add visual-regression coverage where feasible.

## Guardrails (where finish meets the domain rules)

- POLISH SERVES CLARITY, NEVER OBSCURES. The UI must render every figure
  AND its provenance (rate_used, tier_pct_used, tds_pct, rate_grid, and for
  a HOLD its hold_reason). A beautiful screen that hides WHY a number is
  what it is fails the "every figure explainable/defensible" mandate.
- PRESENTATION RECLASSIFIES NOTHING. A HOLD, a mismatch, an `out > in` case
  must be visually LOUD and unmissable - never softened, greyed into
  invisibility, or auto-resolved by the UI. The visual layer is exempt from
  the Rule-10 core-change gate precisely because it must not change results;
  do not let styling smuggle in a reclassification. (Ties to the
  NO SILENT WRONG PAYOUT rule.)
- FULL-CHAIN: a new product line / role / status / approval step must land
  correctly LABELLED, COUNTED, ICONED and STYLED across every dashboard,
  report, filter, and legend - not as an unstyled row at the bottom of a
  list. (CLAUDE.md FULL-CHAIN PROPAGATION, applied to the visual layer.)

## Decisions log (fill in as the design language is locked - S5/S6)

- Icon family: <undecided - pick ONE at S6>
- Colour tokens (light + dark): <undecided>
- Type scale + font: <undecided>
- Spacing / radius / elevation scale: <undecided>
- Motion: durations + easings + reduced-motion policy: <undecided>
- Component library / data-grid: React + TS + AG Grid (stack-locked); wrapper
  component set: <undecided>
- Charts: <undecided - run the `dataviz` skill when first chart is built>
