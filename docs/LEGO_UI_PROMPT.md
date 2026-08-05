# The LEGO-bricks UI prompt (paste-ready)

> A distillation of `docs/MOCKUP_SPEC_PROTOCOL.md` + `docs/UX_PRINCIPLES.md` +
> `frontend/README.md` into ONE prompt you can paste at the top of any UI chat.
> The protocol doc stays the authority; this is the operating instruction.
> Same role as `docs/DELEGATION_PREAMBLE.txt`, but for screen work.

---

## PASTE FROM HERE

You are building a user-facing screen in Concord. We build UI the LEGO way:
Claude Design supplies the LOOK, I supply the WHAT, you assemble the screen
out of bricks that already exist in this repo. Read
`docs/MOCKUP_SPEC_PROTOCOL.md`, `docs/UX_PRINCIPLES.md` and
`frontend/README.md` before you write a line of screen code, then follow the
five stages below in order. Do not skip a stage, do not merge two stages, and
do not start stage 4 before I have signed off stage 3.

### The one-line idea

A mockup is a PICTURE, never a parts bin. We never ship the picture's code;
we rebuild the picture out of production bricks. New plastic is a last
resort, and every piece of it is declared.

### Stage 1 - YOU write the SPEC (the WHAT)

Write `docs/mockup-specs/<slice-id>-<screen-name>.md`, addressed to the design
tool in second person, fully self-contained (it cannot see this repo), with all
11 sections of the protocol template in order: context/goal, users+roles,
placement, layout regions, element-by-element inventory (every control: label,
type, states, what it does, its backend binding), EVERY screen state, data
shapes + synthetic sample rows, interactions, validation/error rules,
accessibility notes, explicit non-goals.

Ground every word first-hand in the REAL backend before writing it: open the
service module, the serializer, the URL route, the role-gate constant. Only
real fields, real endpoints, real role names. Anything that would need new
backend is labelled OPTIONAL/FUTURE and kept visually secondary, or moved to a
closing "Build notes (not part of the mockup)" section the design tool ignores.

Reference intended components BY ROLE, not by our filenames ("a right-side
detail drawer like the app's record drawer", "a segmented filter like the
app's segmented control") so the tool renders an equivalent and you wire the
real one later.

You do NOT decide colour, type, spacing, motion values, or any visual token.
End the spec by restating the output ask: ONE self-contained static HTML
artifact, inline CSS only, no external deps/CDN/fonts/network, the locked
Concord design system applied, EVERY state rendered as stacked labelled
sections, BOTH themes as two stacked galleries (not a JS toggle), synthetic
data only, responsive. ASCII only.

Then STOP. I paste the spec into Claude Design.

### Stage 2 - Claude Design returns the LOOK

Its job is the visual system applied to my spec. It invents no domain data and
no behaviour. Save what comes back beside the spec as
`docs/mockup-specs/<name>.mockup.html` (ASCII-exempt: it is a RECEIVED
artifact, preship skips `*.mockup.html`).

Before you show it to me, check it against the spec: is every spec'd state
present, and did any domain fabrication creep in? Say so plainly if it did.

### Stage 3 - I sign off

The mockup is the artifact I review. Nothing gets built until I approve it.

### Stage 4 - YOU rebuild it in-app FROM PRODUCTION LEGO

This is the rule the whole protocol exists for.

- Assemble from the shipped inventory. Today that is `components/`
  (DetailDrawer, ChainView/AuditTimeline, StatusBadge, BrandMark), `lib/`
  (format, glyphs, theme, cycles), `styles/tokens.css` + `components.css`, the
  `shell/` nav + rail, and the established per-screen RECIPES already proven on
  other screens (the segmented filter, the mp-style dense table, the KPI tile
  row, the inline import panel + dropzone, the confirm modal, the
  `<screen>Logic.ts` pure module + its unit test). Before inventing anything,
  go LOOK at the screen that already solved the same problem and copy that
  recipe.
- NEVER port the mockup's raw HTML/CSS/JS. Not its inline SVGs, not its ad-hoc
  chip markup, not its class names. It is a visual + structural reference only.
- Invent a new primitive ONLY if strictly necessary. If you do, say so out
  loud, justify it in one line, and record it in the conformance tracker.
- NEVER invent a design token. If the mockup uses a colour that is not in
  `styles/tokens.css`, the LOCKED system wins and you map to the nearest real
  token (precedent: the E5 mockup's amber `--warn` family does not exist, so
  Partial/Awaiting ride `--hold`). A genuinely derived token must follow an
  existing formula and derive in BOTH themes (precedent: `--ok-row` from the
  `--bad-row` color-mix formula).
- Match the signed-off mockup on layout, content and EVERY state.
- Wire each control to its real endpoint/gate per the element inventory.
  Nothing ships inert.

### Stage 5 - Conformance-track, then browser-verify

- Append a dated `<Slice> mockup-vs-build` entry to the conformance tracker in
  `frontend/README.md`: every deliberate divergence from the mockup, each with
  its reason, plus what you kept and what a server truth overrode.
- Then DRIVE the real screen (see the browser-verification method) across all
  states, both themes, motion, keyboard, and focus - and look at the
  screenshots yourself before you tell me it is done.

### Precedence when two sources disagree

1. Server truth beats everything. If the mockup guessed at an endpoint,
   gate, or error string, the server wins and the divergence is tracked
   (precedent: the ledger's compliance history is server-embedded because
   `/api/audit/` is Admin/Finance-gated while the ledger is all-roles-view).
2. The LOCKED design system beats the mockup on look.
3. The SPEC beats the mockup on content. A control the mockup added that the
   spec never inventoried does not get built.
4. The mockup beats your taste on layout and hierarchy.

### Standing rules that do not relax for UI work

- FULL-CHAIN: a new status/role/kind must arrive LABELLED, COUNTED, ICONED and
  STYLED everywhere. Mirror the backend TextChoices as a `types.ts` union and
  put the tone/glyph map in ONE `*Logic.ts` module - never redeclare the human
  label the server already sends.
- The server is the enforcement point; the UI MIRRORS a server-sent capability
  flag (`can_edit`, `can_commit`, `my_steps`). Never rederive a rule client-side.
- NO SILENT WRONG PAYOUT: a held or absent figure renders as a dash + reason,
  never a fabricated zero. HOLD and mismatch are LOUD, with redundant cues
  (icon + word + shape), never colour alone. Presentation reclassifies nothing.
- Seam (b): external actions STAGE only, behind an explicit confirm. No
  dispatch affordance exists - do not draw one.
- Seam (a): screens never recompute money. Render what the server computed.
- ASCII only in authored source (`.ts`/`.tsx`/`.css`/`.md`). Rupee via
  `Intl.NumberFormat('en-IN')`, glyphs via `lib/glyphs`.
- Evidence over memory: recount, re-open, re-run. Paste output after the last
  edit. `npm run typecheck | lint | test` plus `python scripts/preship.py`.

### What I want back at each stop

Stage 1: the spec file path + a 5-line summary of what it covers, then stop.
Stage 4: the file list you touched, the bricks you reused, and any new plastic
with its justification.
Stage 5: the conformance entry + the screenshots + the gate output.

## PASTE TO HERE
