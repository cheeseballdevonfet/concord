# Lessons from ships

Append, don't rewrite - the value is the accumulation. Newest lesson at the
TOP (freshest lesson read first). When the same incident re-teaches, add an
**Addendum** block to the existing lesson rather than rewriting it.

EVERY lesson follows this anatomy:

- **The incident** - concrete, with the user's/client's verbatim words when
  they landed hard.
- **Why the existing gates couldn't catch it** - name exactly which layer
  was untested.
- **The fix** - a new artifact or gate. NEVER "a resolution to be careful"
  ("A promise to be careful next sprint is not a fix. A programmatic gate
  that runs every time is.")
- **The rule, hard** - a non-negotiable phrased as a shippable condition
  with an exit code.
- **What this changes about how I work** - the behavioral delta.

## The graduation ladder (how bug classes mature)

1. INSTANCE: the shipped bug gets one red-green regression assertion that
   MUST fail on the unfixed code (prove red by actually reverting the fix,
   not by asserting it would fail).
2. INVARIANT: the class gets a rule scanned over ALL data/surfaces (catches
   latent siblings the reported instance didn't cover).
3. STRUCTURE: the duplicated logic that allowed N sibling code paths is
   collapsed to one source of truth (the same display concept computed in
   4 places is 4 bugs waiting).

Remember: a green harness proves only what it asserts. An un-asserted
surface is an untested surface. When a "CLOSED" bug is re-reported, the
contradiction is the signal - trace the code; trust neither side.

---

<!-- Lessons accumulate below, newest first. Seed checklist from the source
     project's most portable lesson: -->

## Lesson 0 (seed): full-chain propagation

**Pre-ship question, run mentally on EVERY ship:** "If a user opens the
freshly built output and looks at the new file / new status / new field I
just added - will they see it correctly labelled, counted, and styled? Or
did I leave it as an unstyled row at the bottom of a sorted list?"

Root cause of the class: the core layer is the source of truth, so the
work FEELS done when it compiles. The checklist exists to defeat that
feeling.

Triggers + actions (fill in your project's own consumer sites):
- Touched a file/route/entity list -> grep for the known names across all
  layers to find PARALLEL HARDCODED LISTS: <enumerate yours here>.
- Added/changed an output enum value or meta field -> grep every consumer:
  <style classes, counters, labels, filters, sort comparators>.
- Then verify EVERY named consumer site: <list them>.
