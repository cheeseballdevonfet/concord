# <PROJECT> Worklog - THE live ledger

> This file is THE single source of truth for live project state: rules,
> setup provenance, external-comms state, backlog, and the session log.
> Every other doc (including CLAUDE.md) defers to it or is stamped
> HISTORICAL. Append new session entries at the TOP of section 6 (the
> session log is the last section of the file; newest entry first inside
> it). Update statuses in sections 2/4/5 in place, always stamped with the
> date + the session-entry label that carries the evidence.
>
> STRUCTURE IS LOAD-BEARING: scripts/context_pack.py and
> scripts/state_line.py parse the '## 0.' and '## 6. Session log' headings
> by regex. Do not renumber or rename them.

## 0. Working model

1. (Optional) Protected trees/paths: <list any directory that is
   permanently read-only, e.g. an original source drop, client data>.
   Never modify, move, or delete anything under them.
2. Full edit/run/test freedom EXCEPT the sign-off seams - explicit user
   approval required EVERY session before touching:
   (a) <highest-blast-radius thing #1 - e.g. a frozen code region pinned by
       md5+anchor via scripts/freeze_region.py>;
   (b) <e.g. ANY client/external-facing send: email, deploy, publish>;
   (c) <e.g. any change that moves the project's headline metric>.
   Pick 2-4 seams: the actions that are irreversible or client-visible.
3. Evidence over memory: every "done/fixed/passes/verified" claim must be
   followed by pasted command output or a file diff, produced AFTER the
   last edit. No evidence = violation.
4. Static gates (`python scripts/preship.py`) are the always-on proof
   layer. Dynamic verification (build / run / metric re-derivation) must be
   RUN and its output pasted - never claimed unrun, never faked, never
   silently skipped.
5. The harness must not protect the bug: hash freezes are hard correctness
   freezes; numeric count/metric baselines are anti-drift TRIPWIRES that
   may be KNOWN-WRONG and stay sign-off-adjustable. Recalibrating a
   baseline lands in the SAME commit as the fix it acknowledges.
6. If a gate fails or anything is unclear: STOP and say so. Never work
   around a failing check. One sprint per chat.
7. Subagent delegation: subagents skip CLAUDE.md entirely. EVERY delegation
   prompt must restate the constraints that matter (see
   DELEGATION_PREAMBLE.txt), and subagent output is a CLAIM until
   re-verified. Vet protocol: re-open every cited file:line YOURSELF;
   hunt by-design-as-bug, mis-attributed evidence, and duplicates.
8. State moves under the chat: before answering ANY "where are we" question,
   re-read the NEWEST session-log entry below plus `git log --oneline -3`
   FIRST - never answer from the session-start pack (a snapshot) or from
   remembered file contents.

## 1. Setup record (one-time provenance)

- <date>: repo created / mirrored / inherited from <where>.
- Environment facts VERIFIED on <date>: <python/node/compiler versions,
  what works in this terminal, required PATH setup, console encoding>.
- Git: core.autocrlf=false + `.gitattributes` `* -text` set BEFORE the
  first commit (protects any byte-level hash checks). core.hooksPath set
  to scripts/git-hooks.
- Gate birth-certificate: each gate proven to CATCH a seeded violation
  before being trusted (see README deployment step 6). Evidence: <paste>.

## 2. External-comms / send state (SINGLE HOME - no other doc asserts this)

<Chronological blocks per external interaction. Each block records: what
was sent (exact file paths of body + attachments), when, BY WHOM, the
pre-send verification chain, and a NOW-AWAITING list. Drafts are labeled
"DRAFT, NOT SENT". Every session entry's headline also re-asserts
NOTHING SENT when true, so absence of a send is positively recorded.>

## 3. Standing decisions / answers (settled - never re-ask)

<Decisions the user or client has already made, folded in here so they are
never re-litigated. Include the date and where the decision was recorded.>

## 4. Backlog (P0/P1, stable IDs)

<One line per item with a stable ID (BUG-001, F-A1, ...) coined at
discovery. Update in place: append "[DONE <date> + entry label]" when
closed. Every bug follows the lifecycle: REPORTED -> ROOT CAUSE FOUND ->
FIX PLANNED (user approval) -> FIX IMPLEMENTED (diff shown) -> TESTED
(full-corpus before/after) -> CLOSED (docs updated + its class added to
scripts/audit.py). GATE-TRAP note: before fixing a bug the gates enshrine,
list which baselines/sentinels currently lock the WRONG behavior and plan
their recalibration into the same commit.>

## 5. TODO (parked - not this sprint)

<Items deliberately deferred, annotated DONE-in-place when they land.>

## 6. Session log (append-only, newest first)

### <date> (session 1) - <ALL-CAPS ONE-LINE SUMMARY>

Entry anatomy (copy this shape; the headline packs the audit trail):
- HEADLINE: seam classification (no seam / seam-(x) with sign-off) +
  baseline deltas or "ALL HELD" (distinguish "HELD BY CONSTRUCTION" - the
  session couldn't have moved it - from "HELD, PROVEN" by a real run) +
  gate scores ("preship N/N exit 0") + the send assertion (NOTHING SENT).
- SIGN-OFF RECORD: every explicit user decision taken this session,
  numbered.
- WORK ITEMS: what changed, mechanism, file/function names.
- GATES: which checks ran, new sentinels added, red-green proof for any
  bugfix (RED must be PROVEN on pre-fix code/data, not asserted).
- HONESTY NOTE: harness bugs or misses found this session, self-reported.
- VETTED + DROPPED: delegated findings that were killed during the vet,
  with the evidence that killed each (so they are not rediscovered).
- FOLLOW-UP FLAGGED: known-stale downstream artifacts or queued next steps.
