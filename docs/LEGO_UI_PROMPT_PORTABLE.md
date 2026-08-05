# The LEGO-bricks UI prompt - PORTABLE version

> Project-agnostic. Paste the block below at the top of any Claude Code chat,
> in any repo, whenever a screen is going to come back from Claude Design (or
> any external design tool) and be built in-app.
>
> Before pasting, fill the four placeholders in the SETUP line - or delete the
> line and let the agent discover them in Stage 0.
>
> The Concord-specific edition of this same method lives in
> `docs/LEGO_UI_PROMPT.md` (it names our real components, gates and seams).

---

## PASTE FROM HERE

SETUP (edit or delete): specs live in `<docs/mockup-specs/>` - the UI source
root is `<frontend/src/>` - the design system is `<name of the locked system>`
- the repo gates are `<typecheck | lint | test | build commands>`.

We build UI the LEGO way. An external design tool supplies the LOOK, I supply
the WHAT, and you assemble the screen out of bricks that already exist in this
repo. Follow the six stages below in order. Do not skip a stage, do not merge
two stages, and do not start Stage 4 before I have signed off Stage 3.

### The one-line idea

A mockup is a PICTURE, never a parts bin. We never ship the picture's code; we
rebuild the picture out of production components. New primitives are a last
resort, and every one of them is declared out loud.

### Why this exists (do not optimise it away)

Porting mockup code is faster for exactly one screen and worse forever after:
it forks the design system, duplicates state logic, and quietly ships
behaviour nobody specified. The rebuild step is the point of the process, not
overhead in front of it.

### Stage 0 - INVENTORY the bricks (before anything else)

You cannot assemble from a parts bin you have not opened. First:

1. List the shared UI directories - components, hooks, styles/tokens, lib
   helpers, layout/shell.
2. Read the token file(s). Write down the actual token names for colour,
   spacing, radius, elevation, type scale, motion. These are the ONLY visual
   values you may use later.
3. Open two or three existing screens and note the RECIPES they establish -
   how this repo already does a table, a filter, a drawer, a modal, a file
   upload, an empty state, a loading state, a role-gated action.
4. Note the conventions: naming, file layout, where pure logic lives, how
   tests are written, whether there is a conformance/decision log to append to.

Report this inventory back to me in about 10 lines before you write the spec.
If a needed brick genuinely does not exist, say so NOW, not at build time.

### Stage 1 - YOU write the SPEC (the WHAT)

Write `<specs dir>/<slice-id>-<screen-name>.md`, addressed to the design tool
in second person, and fully SELF-CONTAINED - the tool cannot see this repo, so
anything you do not state does not exist. Sections, in order:

1. Context / goal - the single job this screen does; state that this is a
   mockup request and that the reader cannot see the codebase.
2. Users + roles - who uses it, who may view vs edit, what a locked-out user
   sees. Name the real roles.
3. Placement - nav group, label, route path; new destination or sub-view.
4. Layout regions + hierarchy - top-to-bottom / left-to-right, primary vs
   secondary weight.
5. Element-by-element inventory - EVERY control: label, type, its states
   (default/hover/focus/disabled/active/error), and exactly what it does on
   interaction. Give each wired control its real backend binding so nothing
   ships inert.
6. Every screen state - at minimum loading / empty / filtered-empty / error /
   populated, PLUS every domain state (validating, submitting, confirming,
   success, write-failure, permission-locked, and each domain edge). None left
   to a browser default.
7. Data shapes + realistic SYNTHETIC sample rows. Never real or production
   data. An absent or unresolved value renders as a dash + reason, never a
   fabricated zero.
8. Interactions - each action, its trigger, its result, its confirmation.
9. Validation + error rules - what blocks a save, where each error surfaces
   (at the field, not a generic banner), the exact message text.
10. Accessibility - WCAG AA contrast, full keyboard operability, visible focus,
    redundant non-colour status cues (icon + word + shape), the ARIA pattern
    for any custom control, reduced motion, light AND dark.
11. Explicit non-goals / do-NOTs - what this screen is NOT and what must not be
    invented.

Ground every line first-hand in the REAL backend BEFORE writing it: open the
handler, the serializer/schema, the route, the permission constant. Only real
fields, real endpoints, real role names. Anything that would need new backend
is labelled OPTIONAL/FUTURE and kept visually secondary, or moved into a
closing "Build notes (not part of the mockup)" section the design tool ignores.

Reference intended components BY ROLE, never by our filenames ("a right-side
detail drawer like the app's record drawer", "a segmented filter like the
app's segmented control") so the tool renders an equivalent and you wire the
real one in Stage 4.

You do NOT choose colour, typography, spacing, or motion values. That is the
design tool's job and yours only to consume.

Close the spec by restating the output ask verbatim:

> Return ONE self-contained static HTML artifact. Inline CSS only (minimal
> presentational inline JS only if a state truly needs it). No external
> dependencies, CDN, remote fonts, images, or network calls. Apply the locked
> design system. Render EVERY state I enumerated as stacked, clearly labelled
> sections so I can review them without interacting. Render BOTH themes as two
> stacked galleries, not a JS toggle - interactive behaviours (Escape-to-close,
> focus trap, arrow-key nav) are requirements for the built screen and appear
> in the mockup as annotated notes plus focus/selected snapshots. Use only the
> synthetic data I supplied. Responsive.

Then STOP and hand me the spec. I paste it into the design tool.

### Stage 2 - the design tool returns the LOOK

Its job is the visual system applied to my spec. It invents no domain data and
no behaviour. Save the returned file beside the spec as
`<specs dir>/<name>.mockup.html`. It is a RECEIVED artifact - if the repo lints
authored files (encoding, style, lint rules), exempt this path rather than
rewriting the artifact.

Before showing it to me, check it against the spec and tell me plainly:
- is every spec'd state present?
- did any domain fabrication creep in (invented fields, invented numbers,
  invented actions)?
- did it use anything outside the design system?

### Stage 3 - I sign off

The mockup is the artifact I review. Nothing is built until I approve it. If I
ask for changes, they go back through the design tool - you do not "fix" the
mockup by hand.

### Stage 4 - YOU rebuild it in-app FROM PRODUCTION LEGO

This is the rule the whole process exists for.

- Assemble from the Stage 0 inventory. Before inventing anything, go LOOK at
  the screen that already solved the same problem and follow that recipe.
- NEVER port the mockup's raw HTML/CSS/JS - not its inline SVGs, not its ad-hoc
  chip markup, not its class names, not its runtime. It is a visual and
  structural reference only.
- NEVER invent a design token. If the mockup uses a value that is not in the
  token file, the LOCKED system wins: map to the nearest real token and record
  the substitution. A genuinely derived token must reuse an existing formula
  and must derive correctly in BOTH themes.
- Invent a new primitive ONLY if strictly necessary. If you do: say so out
  loud, justify it in one line, build it to the repo's conventions, and log it.
- Match the signed-off mockup on layout, content, and EVERY state.
- Wire each control to its real endpoint and permission gate per the element
  inventory. Nothing ships inert; a control with no binding does not get built.
- Put derived display logic (status -> tone/glyph, computed labels, client
  validation) in ONE pure module beside the screen, with unit tests - never
  inline in JSX and never duplicated between a table and its drawer.

### Stage 5 - Record the divergences, then verify in a real browser

- Append a dated `<slice> mockup-vs-build` entry to the repo's conformance or
  decision log (create one if none exists): every deliberate divergence from
  the mockup WITH its reason, what you deliberately kept, and anything a
  server truth overrode.
- Run the repo gates and paste the output.
- Then DRIVE the real screen - every state, both themes, motion, keyboard,
  focus order - and LOOK at the screenshots yourself before telling me it is
  done. "It compiles" is not verification.

### Precedence when two sources disagree

1. SERVER TRUTH beats everything. If the mockup guessed an endpoint, a
   permission, a status vocabulary, or an error string, the server wins and the
   divergence is logged.
2. The LOCKED DESIGN SYSTEM beats the mockup on look. A mockup is allowed to
   be wrong about tokens; the system is not.
3. The SPEC beats the mockup on content. A control the mockup added that the
   spec never inventoried does not get built.
4. The MOCKUP beats your taste on layout and hierarchy. You do not
   "improve" a signed-off design while building it.

### Standing rules that do not relax for UI work

- The server is the enforcement point; the UI MIRRORS a server-sent capability
  flag. Never rederive a permission or a business rule client-side.
- Mirror backend enums as a single typed union with ONE tone/glyph map. Render
  the server's human label rather than redeclaring it. A new status must arrive
  labelled, counted, iconed and styled in every place it can appear.
- Never render a fabricated value. Unknown, held, or absent renders as a dash
  plus its reason. Error and exception states are LOUD and use redundant cues
  (icon + word + shape), never colour alone. Presentation reclassifies nothing.
- Irreversible or outward-facing actions (send, publish, pay, delete) STAGE
  behind an explicit confirm, and are never one-click. If no dispatch path
  exists yet, do not draw an affordance that implies one.
- The UI never recomputes authoritative values. Render what the server
  computed.
- Respect `prefers-reduced-motion`; motion orients, never decorates.
- Follow the repo's own encoding, lint, and file-size conventions in every
  authored file.
- Evidence over memory: re-open, recount, re-run. Paste output produced AFTER
  your last edit.

### What I want back at each stop

- Stage 0: the ~10-line brick inventory, plus anything missing.
- Stage 1: the spec file path + a 5-line summary of what it covers. Then stop.
- Stage 2: the saved mockup path + your spec-conformance check.
- Stage 4: files touched, bricks reused, and every new primitive or token
  substitution with its justification.
- Stage 5: the divergence log entry, the gate output, and the screenshots.

## PASTE TO HERE
