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

## Decisions log

STATUS: v1 design language REJECTED by the user (2026-07-05, "didn't like the
design"). Visual identity is now produced EXTERNALLY (a separate design pass)
from the structure-only brief docs/UI_STRUCTURE.md; Concord's code owns none
of the look yet, and there is NO locked palette/typography/motion.

- DROPPED (record of what was tried in v1, NOT binding - do not resurrect
  without the user): the slate + single-blue-accent palette, the Newsreader/
  Hanken font pairing, the Lucide icon set, the specific motion timings, and
  the exact spacing/type-scale token values listed below.
- SURVIVES (design-agnostic, still BINDING - restated at the top of this file
  and in docs/UI_STRUCTURE.md; any incoming design must honour these):
  HOLD/mismatch loud via REDUNDANT cues (icon + word + shape, never
  colour-alone); the provenance/derivation panel (every figure explainable);
  never render a fabricated number (held = dash + reason); INR en-IN
  formatting (full 2-dp precision in ledger/provenance/invoices, L/Cr only in
  summary tiles/axes; negatives in parentheses); dense, scannable tables
  (sticky header, frozen key columns, sort/filter); bulk/external actions
  STAGE only (seam b); both light+dark themes; WCAG AA + keyboard + visible
  focus + reduced-motion.

The bullets below are the v1 attempt, retained as a record only:

- Fonts (user directive - evoke Claude's site, keep Concord's own identity;
  embedded as base64 @font-face data URIs since the front-end CSP blocks
  font CDNs): DISPLAY = Newsreader (warm editorial serif) for wordmark,
  view/section titles, the one hero KPI figure; UI = Hanken Grotesk
  (humanist grotesque) for all dense UI + data; ui-monospace for policy
  numbers/IDs. Figures use `font-variant-numeric: tabular-nums`.
- Icon family: Lucide (ISC), ONE family, 2px stroke, 16px in dense UI,
  `stroke:currentColor`. Amber/red tint reserved for HOLD/mismatch only.
- Colour tokens (light + dark, all WCAG-AA verified): neutral = Tailwind
  slate ramp (50..950); accent = blue #2563eb (light) / #60a5fa (dark),
  focus #3b82f6, used ONLY for actions / active nav / focus ring / selection
  / the one hero figure; status = emerald #047857/#34d399 (reconciled),
  amber #b45309/#fbbf24 (hold), red #dc2626/#f87171 (mismatch) - always with
  icon + word, never colour-alone. Both themes hand-built at token level.
- Type scale (compact, px): 11 label/header, 12 meta, 13 table body, 14 base,
  16-22 titles, 24-29 KPI. Weights 400/500/600.
- Spacing / radius / borders: 4px spacing base; radii 2/4/6/8 (data-first,
  never past 8px on structural surfaces); hairline 1px borders do the
  separation; shadows ONLY for true overlays (drawer/menu/toast).
- Motion: Carbon "productive" tier - 70ms hover, 110ms controls, 150ms
  view/filter, 240ms drawer; easings standard/entrance/exit; animate only
  transform+opacity; NO per-row stagger / count-ups; the one louder moment =
  a brief flash when a HOLD/mismatch row appears; `prefers-reduced-motion`
  swaps transform for opacity.
- Grid (the core surface): 32px compact rows (40px comfortable toggle),
  sticky header, frozen identity + status columns, exception rows = 3px left
  bar + icon+word chip + no full-row fill; 420px right PUSH provenance drawer
  showing the full derivation (premium -> rate -> tier -> gross -> +GST ->
  -TDS -> net) + grid version + HOLD reason; bulk toolbar STAGES only (never
  auto-fires a seam-(b) send).
- Charts: bar-first; single accent + neutral slate bars + status; direct
  value labels (no rainbow categorical set, so CVD is a non-issue); validated
  with the dataviz validator.
- INR: `Intl.NumberFormat('en-IN')` - full grouped 2-dp precision in ledger/
  provenance/invoices; L/Cr abbreviation ONLY in KPI tiles / chart axes;
  negatives in parentheses, neutral slate (red is reserved).
- Component library / data-grid: React + TS + AG Grid (stack-locked); the
  mockup defines the visual language the wrapper components implement.
- Reference: v1 mockup artifact (published session 5); full researched spec
  synthesized session 5 (dense-grid UX + palette + motion + icons + INR +
  dashboard).
