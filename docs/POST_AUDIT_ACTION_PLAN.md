# Post-audit action plan - what happens next, in order

> **Written 2026-08-11 (session 85), right after the system audit finished.**
> Plain-language, for agreeing the ORDER before anyone touches anything.
> Every item names an OWNER (you = Tanish, me = the build, client = Pooja/
> finance) and points back to the audit finding it comes from
> (`python scripts/audit_log.py --report` for the full evidence, or the
> local plain-English page at `C:/Users/tanix/concord-audit-report/`).
>
> Nothing here is executed yet. This is the map. Once you okay the order,
> each track becomes its own sprint, and the money-moving / client-facing
> / real-data steps still take their own fresh sign-off when we reach them.

---

## Where we are, in one paragraph

The audit is complete and the findings survived a second adversarial pass
(nothing overturned). The honest readiness number is **zero**: on the real
June data the calculator prices **nothing** today, and the money-producing
steps have never run on real data. That is a *readiness gap, not a wrong
payout* - the system refuses rather than guesses. Almost everything that
moves us toward a real run is blocked on **client answers** (mostly already
asked) and on a few **decisions + sign-offs**. Meanwhile there is a batch of
**safe fixes** that need nobody. This plan sequences all of it.

---

## TRACK 0 - This week only, and one has a deadline (OWNER: you)

These are yours; I cannot do them. Do them regardless of everything below.

- [ ] **Pay for the hosted database - before 2026-08-19 (8 days).** The free
      tier expires that day and it holds the ONLY live copy of the real
      data. This is a dashboard action, not a code change.
      *(Finding AUD-F2-003.)*
- [ ] **Delete the passwords handout file.** It is still on disk, past its
      delete-by, carrying the current live logins for all five accounts.
      *(Finding AUD-F3-001.)*
- [x] **Confirm the Aug-10 "remaining asks" mail actually reached Pooja.**
      DONE 2026-08-11: Tanish confirmed both Aug-10 mails were sent.
      No reply yet; the s86 consolidated mail
      (`correspondence/2026-08-11-consolidated-open-asks-DRAFT.md`)
      follows them and replaces their lists. *(Finding AUD-G4-001.)*

---

## TRACK 1 - Client answers (OWNER: client; we mostly WAIT)

The big open list is **already in the Aug-10 mail** - do NOT re-ask it
(re-asking settled items is the exact mistake the questions register exists
to stop). We wait on: the portability rule, HDFC health rates, the entity
name/GSTIN and HSN/SAC for documents, the partner GSTINs/states, clearing
the 30-July test upload, the SIBL / Rollover / IndusInd-Shriram / Fresh-
Multi-Year holds, the Tirupati and Mega confirmations, Manipal Cigna
10.5-vs-10, and the 50/50 percentage. Full list + state:
`docs/audit-2026-08/OPEN_QUESTIONS.md`.

**The audit changed two asks - worth one short correction mail (OWNER: me to
draft, you to send):**

- [ ] **Zurich Kotak was asked about wrongly.** We told the client it "has
      no rate" - it does; it is a name mismatch we can fix with an alias.
      The insurer that genuinely has no rate is **National**. Correct the
      ask. *(Finding AUD-2ND-005.)*
- [ ] **28 partners disagree with the client's own Aug-7 data feed** (GST
      flags, TDS rates, missing states). Ask the client to confirm which
      side is current, from the 28-row list. *(Finding AUD-C5-001.)*

There is nothing else to send the client right now. When answers arrive,
they feed Track 3.

---

## TRACK 2 - Safe fixes we can do NOW (OWNER: me; no client, no sign-off)

> **Sprint brief written: `docs/SPRINT_POST_AUDIT_SAFE_FIXES_PLAN.md`** -
> a self-contained, ordered executor brief (7 slices + a Track 2b follow-on),
> ready to run in a fresh chat.

None of these touch the money engine, move a rupee, or need the client.
They close real control/quality findings. I would do them as one sprint,
cheapest-and-highest-value first, all behind the existing test gates.

**Do first (cheap, high value):**
- [x] **Close the activity-log tamper hole.** DONE 2026-08-11 (s87 slice 1):
      `base_manager_name` locks the back-way manager; tamper attempts now
      raise on every ORM path. *(AUD-2ND-007.)*
- [x] **Sanity-check manual payout edits.** DONE s87 slice 2: overrides must
      be finite, within Rs 1 crore, TDS % within 0..100. Negative stays
      allowed on purpose (clawback) - CONFIRMED by Tanish 2026-08-11, so
      that bound is signed off, not provisional. *(AUD-E4-002.)*
- [x] **Add the database-password file to gitignore.** DONE s87 slice 3
      (plus renamed-copy glob + backups folder). *(AUD-F3-002.)*

**Do next (small, before any real run):**
- [x] **Lock down the admin back-door.** DONE s87 slice 4: all 13 enumerated
      money/state models are view-only in admin even for a superuser.
      CalcConfig (audited) and User stay writable BY DESIGN - the User
      carve-out CONFIRMED by Tanish 2026-08-11 (it is the emergency route
      back in, and auth hardening waits until real runs work).
      *(AUD-E2-001, AUD-B7-001.)*
- [x] **Gate three open endpoints.** DONE s87 slice 5 for the vendor import
      (Ops/Finance/Admin, UI mirrors). "Mark all read" stays platform-wide -
      CONFIRMED by Tanish 2026-08-11 as by-design (the ops team shares one
      feed); per-user feeds are not on the backlog. *(AUD-E3-002.)*
- [x] **Stop printing internal codes on client-facing pages.** DONE s87
      slice 6: report/document/dashboard cells render plain words
      (Regular/SAAS, Health...); stored reasons + the drawer's provenance
      view stay verbatim. *(AUD-D1-004.)*
- [x] **Harden the file reader.** DONE s87 slice 7: NaN/Infinity and
      ambiguous decimal commas refuse; a present-but-unreadable issue date
      is a loud ERROR row. *(AUD-E1-003.)*

**Nice to have (lower priority): ALL THREE DONE s93 (2026-08-12).**
- [x] **Put real checks into the "audit gate".** DONE s93: five checks, each
      enshrining a bug this project actually shipped, and each scoped to what
      the behaviour suite structurally cannot catch - a cross-file parallel
      list, an invisible rounding-mode default, a row lock SQLite cannot
      enforce, an unimported stylesheet (lint + typecheck + vitest all stay
      green on one), and a correspondence file whose name and header disagree.
      Every check proven load-bearing by neutering it. Wiring them found 6
      live instances nobody had looked for: 1 bare quantize in the dev seed
      (fixed) and 5 more send-state disagreements (1 fixed, 4 baselined - they
      are referenced from the append-only ledger, so renaming them would mean
      rewriting it). *(AUD-A1-002.)*
- [x] **Align the GST rounding note with the actual behaviour.** DONE s93 -
      and it was the CODE that was wrong, not the note: a bare `.quantize()`
      inherits ROUND_HALF_EVEN, contradicting both the docstring and D-1, the
      platform's own blessed ROUND_HALF_UP. Free to correct today because no
      payout advice has ever been generated on real data (0 Document rows,
      re-verified). No rupee moves - the two halves always summed exactly, and
      the test proving that passed before the fix too. *(AUD-D1-005.)*
- [x] **Add a concurrency lock on approvals.** DONE s93, and it was more than
      a lock: `enqueue` and `decide` were reading the record the VIEW fetched
      outside the transaction, so a stale copy beat the guards with no
      concurrency at all. Observed shape - a record REJECTED after the caller
      read it still passed the CALCULATED check, and APPROVE then wrote a
      non-empty step onto it, putting a terminal record back in the queue.
      Both now lock and re-read first. *(AUD-E5-003.)*

---

## TRACK 3 - Money-logic work (OWNER: finance decision + your sign-off)

These change how money is calculated or which data prices it. Each needs a
decision first, then a blessed change with sign-off. **This track is what
turns the readiness number from zero to something.**

- [ ] **Load June-dated rate tables - the reason nothing prices today.**
      Every rate table and partner slab is dated 1-July, while the June
      policies are dated earlier, so they all hold. The client already
      confirmed June policies "pay by the June rule." We need to (a) confirm
      June uses the same rate books as July or get the June books, then
      (b) load them June-dated. This is a real-data + blessed act - its own
      sign-off. *(Findings AUD-C6-001, AUD-H1-002; client Q11.)*
- [ ] **Decide: a zero rate = a valid Rs 0 payout, or a HOLD?** Today a 0%
      rate produces a finished-looking Rs 0 with no warning; the June data
      itself paid 4 such (portability) rows. Finance decides the rule, then
      we make the engine HOLD or mark it. *(AUD-B4-001, AUD-E1-002,
      AUD-D1-008.)*
- [ ] **Re-check tax snapshots.** If a partner's TDS/GST setting is fixed
      after a commission is calculated, the old figure is still paid
      silently. Add a check that refuses when the snapshot no longer
      matches. *(AUD-B7-002.)*
- [ ] **Motor (deferred by the client).** 77 of 96 June policies wait on the
      motor "final grid" discussion. Client's call to lift; then a matrix
      load + a blessed change. *(AUD-B9-001, client Q31.)*

---

## TRACK 4 - The first real run (OWNER: you sign off each step; AFTER 1-3)

Only meaningful once Track 3's June tables are loaded and the client answers
are in. Each step is a fresh, gated act on real data - none is automatic.

1. [ ] Run the calculation on the real June cycle (the `--apply`). *(Own
       sign-off - real data.)*
2. [ ] Review what holds, fix any name/rate mappings, re-run until the holds
       are only the genuinely-open ones.
3. [ ] Route through the approvals chain (Pooja -> Rashi -> Deepak ->
       Finance).
4. [ ] Reconcile against the insurer MIS statements.
5. [ ] Generate the payout documents (MIS + advice). *(Own sign-off.)*
6. [ ] Send to partners / the client. *(External send - its own sign-off.)*

---

## The recommended order (what unblocks what)

1. **Now:** you do Track 0 (the DB deadline is the hard constraint). In
   parallel, I do Track 2 (safe fixes) - they need nobody.
2. **This week:** I draft the Track 1 correction; you send it. We wait on the
   client's open answers.
3. **When answers land:** Track 3 - the June-dated tables first (that is the
   single biggest unlock), then the zero-rate rule, then the rest. Each with
   sign-off.
4. **Then:** Track 4 - the first real run, one gated step at a time.

The one thing with a clock is Track 0's database payment (Aug 19).
Everything else can move at the pace the client answers.

---

## What this plan deliberately does NOT do

- It does not re-ask the client anything already asked (only the two
  corrections in Track 1).
- It does not touch the money engine or move real data without a fresh
  sign-off at that step.
- It does not assume the readiness number changes until Track 3's June
  tables are loaded - today it is honestly zero.
