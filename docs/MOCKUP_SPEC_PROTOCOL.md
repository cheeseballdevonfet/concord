# Mockup Spec Protocol

> Repo rule for every user-facing screen: how we go from "we need a screen"
> to "the screen is built and verified" WITHOUT guessing at the look and
> WITHOUT porting throwaway code. Keep this doc thin - it states the PROCESS,
> never any one screen's content.

This operationalizes the standing charter rule (`docs/UX_PRINCIPLES.md`):
research first, get a high-fidelity mockup SIGNED OFF by the user BEFORE
coding, then build by composing existing production components. It names the
actors, fixes the hand-off shape, and gives a repeatable spec template so
every screen passes the same gate.

The finished mockup specs live under `docs/mockup-specs/`.

---

## 1. When this protocol triggers

Run it BEFORE writing any screen code whenever you are about to add or
materially change a user-facing surface:

- a brand-new screen or route;
- a new major region on an existing screen (a new tab, drawer, editor pane,
  bulk-action bar);
- a change that alters layout, information hierarchy, or the set of STATES a
  user sees.

It does NOT trigger for: pure backend work, a text/label fix, a token/palette
tweak inside the locked system, or a defect fix that leaves the design
unchanged.

This is the UX-first sign-off gate. Design is a review gate, like the calc
engine's golden tests. No screen code lands before its mockup is signed off.

---

## 2. Division of labor (who owns the WHAT vs the LOOK)

Three actors, three non-overlapping jobs:

1. **Claude Code (the assistant) writes the SPEC - the WHAT.** Feature,
   structure, every region, every element, every state, the data shapes with
   realistic SYNTHETIC content, the interactions, the validation + error
   rules, accessibility notes, and the explicit non-goals. Grounded in the
   REAL backend contract (real fields, real endpoints, real role gates) and
   the existing component inventory. It does NOT decide colors, type,
   spacing, or motion values.

2. **Claude Code builds the MOCKUP here, from the LOCKED look.** Claude
   Design is discontinued (Tanish, 2026-12-14, D-95): there is no outside
   design tool. The assistant renders the spec as a single self-contained
   static HTML mockup with the locked Concord ("Meadow") design system
   applied - the tokens, icon set and prototypes in
   `frontend/design-reference/` are the authority for the look, never
   taste - renders every state the spec enumerates, checks it in a browser
   in both themes, and sends the file to the user. It invents no domain
   data and no behavior beyond what the spec describes. The spec still
   comes FIRST: the mockup is drawn from it, and sign-off is against it.

3. **The user signs off the mockup.** The mockup is the artifact reviewed -
   the visual + structural result, against the spec. Nothing is built until
   the user approves.

Then Claude Code **rebuilds the screen in-app from existing production
components** (the LEGO rule): match the signed-off layout, content, and
states, but assemble from the shipped component inventory. The mockup's raw
HTML/CSS/JS is a VISUAL + STRUCTURAL reference only and is NEVER ported into
the React source (see `frontend/README.md`).

Boundary restated: the assistant owns the WHAT, the mockup and the
wire-up; the locked design-reference owns the LOOK; the user owns the
go/no-go. The design-reference's
authority is the LOOK; its domain/data assumptions are corrected to the
proposal-built system, never the reverse.

---

## 3. The spec template (every mockup spec has these sections, in order)

The spec is SELF-CONTAINED: a reader who cannot see the repo can follow it
(the user reads it beside the mockup). It mirrors the repo's per-
screen facets (PURPOSE / LAYOUT / COMPONENTS / DATA / INTERACTIONS / STATES,
`docs/UI_STRUCTURE.md`) expanded into:

1. **Context / Goal** - what the screen is for, who needs it, the single job
   it does.
2. **Users + roles** - who uses it; which roles view vs edit; what a
   role-locked user sees. Name the exact roles.
3. **Placement** - nav group, rail label, route path; new destination or a
   sub-view.
4. **Layout regions & hierarchy** - regions top-to-bottom / left-to-right,
   their weight, primary vs secondary. Reference intended in-app components BY
   ROLE ("a right-side detail drawer like the app's record drawer", "a
   segmented filter like the app's segmented control") so the mockup draws an
   equivalent and the build wires the real one.
5. **Element-by-element inventory** - every control: label, type
   (button/input/select/toggle/row/chip/tab), states (default/hover/focus/
   disabled/active/error), affordance, and exactly what it does on
   interaction. Give each wired control a stable ID and its backend binding so
   nothing ships inert.
6. **Every screen state** - name each and describe what it shows. At minimum:
   loading (skeleton) / empty / filtered-empty / error / populated, plus every
   domain state (HOLD/mismatch, validating, submitting/saving, confirming,
   success, write-failure, role-locked, and any "master data empty" edge).
   None left as a browser default.
7. **Data shapes + realistic synthetic sample content** - the exact fields +
   columns, and concrete SYNTHETIC rows to render them. Never real data.
   Held/absent values render as a dash + reason, never a fabricated zero.
8. **Interactions / behavior** - each action, its trigger, its result, its
   staging/confirmation. Irreversible or external actions STAGE only and go
   behind an explicit confirm, never one-click.
9. **Validation & error rules** - required vs optional, what blocks a save,
   where each error surfaces (at the field, not a generic banner), the exact
   message. Client-side for instant feedback; the server re-enforces.
10. **Accessibility notes** - WCAG AA contrast, keyboard operability
    (tables/rows/dialogs), visible focus, redundant non-color status cues
    (icon + word + shape), the ARIA pattern for any custom control, reduced
    motion, light AND dark.
11. **Explicit non-goals / do-NOTs** - what this screen is NOT, what must not
    be invented, and any feature that would need new backend (label it
    OPTIONAL/FUTURE and keep it visually secondary).

Optionally close with **Build notes (not part of the mockup)** - backend
prerequisites the WIRE-BACK needs (a missing endpoint, an exact machine key to
bind) that the mockup does not draw.

Keep every figure explainable: the UI renders each value and its provenance;
presentation reclassifies nothing.

---

## 4. Output format of the mockup

Every mockup is built to this exact shape:

- **A SINGLE self-contained static HTML artifact.** Inline CSS only (and only
  minimal, presentational inline JS if a state truly needs it); NO external
  dependencies, CDN, remote fonts/scripts/images, real logic, or network
  calls.
- **The locked Concord design system applied** - one icon set, one token
  scheme (color/type/spacing/radius/elevation/motion), status-only color.
- **ALL states rendered** as stacked, clearly labeled sections (a states
  gallery), so the reviewer sees every state without interacting.
- **Both themes as two stacked galleries** (a light section and a dark
  section) rather than a JS toggle. Interactive behaviors (Escape-to-close,
  focus-trap, arrow-key nav) are requirements for the BUILT screen, shown in
  the static mockup as annotated notes + the relevant focus/selected
  snapshots, not as working interactions.
- **Realistic synthetic data** from the spec, never real data. Responsive.

The artifact is a visual + structural reference for sign-off, not shippable
code.

---

## 4b. Sample content carries the REAL cardinalities (rule, s107 follow-on 23)

Section 7 of a spec states the real volumes, MEASURED, not invented: how
many findings a real book raises per block, how many rows the list holds,
how long the real strings are. The OPS-C spec drew "0 / 2" warnings per
batch; the real July book raises 148-156 (one `rate_exceeds_4dp` per cell),
which the mockup's layout could not have shown and the build only found by
staging the real books in a sandbox. A mockup drawn at toy volume signs off
a layout that the real data breaks.

## 5. Wire-back step (after sign-off)

The signed-off mockup is saved next to its spec as
`docs/mockup-specs/<name>.mockup.html`. It is a sign-off artifact - a
visual/structural reference we rebuild FROM, never ship-source - so it is
ASCII-exempt (preship `GENERATED_PATTERNS` skips `*.mockup.html`, like the
`design-reference/` dir). The authored `.md` spec beside it stays scanned. It
may stay untracked (a build chat still reads it from disk); commit it only if a
durable record is wanted.

1. **Rebuild in-app from production LEGO.** Assemble from existing shared
   components + CSS-class conventions; invent a new primitive only if strictly
   necessary, and note any such deviation. Do NOT port the mockup's raw code.
2. **Match the signed-off mockup** on layout, content, and every state.
3. **Wire each control to its real endpoint/gate** per the element inventory;
   mirror the server role gate in the UI (the server stays the enforcement
   point).
4. **Conformance-track** any divergence from the mockup or design-reference in
   the running conformance ledger (`frontend/README.md`), with the reason.
5. **Browser-verify** the finished screen across all states, motion,
   accessibility, and BOTH themes before calling it done.

---

## 6. Checklists

**Before building the mockup from the spec:**

- [ ] Every template section (1-11) is filled; none stubbed.
- [ ] Grounded in the REAL backend: only real fields, endpoints, role gates;
      no invented API surface (anything missing is a labeled Build note).
- [ ] Every state named, including loading / empty / filtered-empty / error /
      submitting / write-failure and every domain edge.
- [ ] Synthetic data only; held/absent values shown as dash + reason.
- [ ] Anything needing new backend is labeled OPTIONAL/FUTURE and secondary.
- [ ] The mockup follows section 4 (single self-contained static HTML, all
      states, both themes stacked) and uses only the locked tokens and icons.
- [ ] Spec is self-contained; the mockup was opened in a browser, both themes.
- [ ] ASCII only.

**After the user has seen the mockup / before building the screen:**

- [ ] User has signed off the mockup.
- [ ] Every spec'd state is present in the artifact.
- [ ] No domain fabrication crept in from any prototype.
- [ ] Build plan uses existing components; new primitives justified and few.
- [ ] Post-build: conformance-tracked + browser-verified in light AND dark.
