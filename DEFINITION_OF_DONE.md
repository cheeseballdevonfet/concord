# Definition of Done - the 5-step evidence protocol

No task in this tree is done, fixed, verified, or complete until ALL five
steps below have been executed and their evidence is in the chat (and, for
anything that outlives the chat, in `docs/WORKLOG.md`). A claim without
evidence is a rule violation. Verify against the actual files/outputs -
never against the memory of having written them.

## The five steps

(a) RESTATE the original ask as a checklist. Every separately verifiable
    requirement gets its own line. If scope was narrowed or interpreted,
    say so explicitly ON THAT LINE.

(b) VERIFY each checklist item against the real files/outputs - fresh
    reads/greps/hashes/runs performed AFTER the last edit; cite file:line
    or paste command output PER ITEM. "I wrote it above" is not
    verification.

(c) RUN `python scripts/preship.py` (full, not --fast) and PASTE the
    summary. Exit must be 0, or the failure must be explained and the task
    is NOT done. Preship covers only STATIC gates - anything that needs a
    build / run / regenerated artifact / metric comparison must ALSO be run
    and its output pasted. A claim that depends on a dynamic step without
    the pasted run is still a violation.

(d) ADVERSARIAL SELF-REVIEW ("are you sure?" x2) - one pass actively
    hunting for what is MISSING or WRONG, not re-admiring what is present.
    Minimum three sub-checks:
    - a BROADER search than the one used to do the work (different
      pattern, different scope) looking for missed instances - the grep
      that missed them the first time will miss them again;
    - the downstream-consumer walk: parallel lists, style classes, status
      labels, doc references (the full-chain checklist lives in
      docs/LESSONS_FROM_SHIPS.md);
    - an honest "what would break first in production / on the other
      machine?" question.
    Anything found goes back to (a) or onto the WORKLOG backlog - never
    dropped silently.

(e) STATE REMAINING RISK explicitly even when everything passes: what is
    NOT proven by static gates, what assumption could be false, which
    sign-off seam the next step is gated on. "No remaining risk" is almost
    always wrong.

## What voids a claim

- No evidence pasted.
- Verification done from memory instead of fresh post-edit reads.
- Static gate nonzero without explanation.
- A dynamic-dependent claim without the dynamic run pasted.

## Standing constraints (duplicated here BY DESIGN)

These duplicate the seams in CLAUDE.md so the constraints survive even if
only this one doc is read (redundancy against context loss):

- Sign-off seams needing explicit user approval EVERY session:
  (a) <frozen region>; (b) <external sends>; (c) <headline-metric changes>.
- <Protected read-only trees, if any.>
- ASCII-only in authored files; the baseline is grandfathered history, not
  a license (shrink-only).
- If a gate fails: STOP, report, never work around it. If context is long
  enough that rules are slipping: stop and say so.

## First real execution

2026-07-05 (session 4, Sprint 0): first full run of this protocol against
real app code - the Django+DRF walking skeleton. Evidence in the chat +
docs/WORKLOG.md session-4 entry: restated checklist, per-item verification
(44-test suite + live /api/health/ 200 probe), preship FULL = 5 checks /
0 failed, adversarial review (5-dimension workflow under the FM-9 vet
protocol) with RED/GREEN proof for the two subtle fixes, and remaining
risk stated (GAP-* backlog for later sprints).
