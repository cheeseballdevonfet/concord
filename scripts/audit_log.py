#!/usr/bin/env python
"""audit_log.py - findings-log harness for the 2026-08 system-wide audit.

Phase 0 of docs/SPRINT_SYSTEM_AUDIT_PLAN.md (section 2.4). This is the ONLY
code that sprint permits, plus its preship wiring. The log it guards is
docs/audit-2026-08/FINDINGS.jsonl: one JSON object per line, APPEND-ONLY.

CONTRACT:
- --validate  reads the log and exits NON-ZERO if any record is missing a
              required field, has confidence REPORTED, has an empty
              evidence or repro, has a severity/verdict outside the
              vocabulary, or breaks any structural rule below. This is the
              forcing function: a finding that does not carry its evidence
              cannot enter the log.
- --report --open  lists ONLY what still needs action: every current
              record that is not REFUTED/UNVERIFIABLE and whose optional
              `remediation` is missing, OPEN, PARTIAL or CLIENT. A record
              with NO remediation is listed as NO REMEDIATION RECORDED -
              "nobody wrote it down" never reads as "nothing to do".
- --report    renders a human summary grouped by severity, with counts.
              It VALIDATES FIRST and REFUSES (exit 1) to summarise an
              invalid log - a summary of a corrupt log is a fake number.
              --phase X limits the listing to one phase. Superseded
              records are retired from the counts but ALWAYS listed in a
              supersede trail, so a retired finding can never silently
              vanish from the one report people read.
- --file P    validate/report a different jsonl (self-test probes under
              docs/audit-2026-08/probes/). Default is the real log.
- READ-ONLY:  this script NEVER writes, edits, or deletes anything.

STRUCTURAL RULES ENFORCED (hardened 2026-08-10 by an adversarial pass that
bypassed the first version six ways; every rule below is exercised by
docs/audit-2026-08/probes/phase0_bad_records.jsonl):
- every line is a JSON OBJECT with NO duplicate keys (last-wins parsing
  would let a line whose raw text reads REPORTED validate as OBSERVED),
  parseable, split on \\n only (a form feed cannot smuggle a second
  record onto one visible line); blank lines are skipped.
- the file is pure ASCII BYTES and every string VALUE is printable ASCII
  plus newline/tab/CR - an escaped \\u200b zero-width 'evidence' or a
  \\u2192 arrow that a cp1252 console mangles is rejected at entry. This
  covers EXTRA keys and their values too, not only REQUIRED_FIELDS
  (2026-08 second pass, AUD-2ND-001: the first version scanned only the
  required fields, so a non-ASCII value smuggled into an unknown key
  validated clean while the file stayed pure-ASCII bytes).
- id is unique, shaped 'AUD-<AREA>-NNN' (UPPERCASE area token, exactly
  three ASCII digits, full-string match - a trailing \\n twin of an
  existing id is a shape violation, not a new record).
- the id's area token must START with the record's phase ('AUD-B3-*' in
  phase B), so per-phase reports cannot misattribute a record.
- claim_under_test and supersedes are the ONLY nullable fields; everything
  else must be a non-empty string (whitespace-only counts as empty).
- evidence/repro placeholders are rejected: a value that is ONLY a trim
  marker '[...trimmed N lines...]' carries no output, and 'n/a'/'see
  above'/'-' is not a copy-pasteable command (plan section 1.5).
- confidence REPORTED is rejected BY NAME (a doc/ledger/agent claim is a
  lead, not a finding). DERIVED requires 'cannot be observed ... because'
  - the phrase AND its reason, inside ONE field of
  method/evidence/second_derivation/finding/production_path (plan 1.1).
- supersedes must point at an id that appears EARLIER in the file, is not
  the record itself, and is not ALREADY superseded (chains stay linear:
  supersede the latest record, keep history walkable).

NOT machine-checkable, still the auditor's duty: evidence QUALITY (prose
that pastes nothing), a negated phrase gamed around the DERIVED rule, and
truncation of the whole log to zero bytes (git history is the guard there
- the log is tracked; a shrinking diff on an append-only file is the
loudest possible alarm in review).

Exit codes: 0 = valid / report printed; 1 = invalid log or a missing/
unreadable file; 2 = bad usage (argparse's convention - no flags, both
modes, or --phase with --validate). The preship wiring only ever passes
valid usage, so its gate sees 0 or 1.
"""
import argparse
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_LOG = os.path.join(ROOT, 'docs', 'audit-2026-08', 'FINDINGS.jsonl')

REQUIRED_FIELDS = (
    'id', 'phase', 'area', 'title', 'severity', 'verdict', 'confidence',
    'claim_under_test', 'method', 'evidence', 'second_derivation',
    'finding', 'impact', 'money_at_risk', 'production_path', 'repro',
    'owner', 'fix_sketch', 'supersedes', 'session',
)
NULLABLE_FIELDS = {'claim_under_test', 'supersedes'}
SEVERITIES = ('BLOCKER', 'MONEY', 'CORRECTNESS', 'CONTROL', 'HYGIENE',
              'INFO')
VERDICTS = ('CONFIRMED', 'REFUTED', 'UNVERIFIABLE', 'OPEN')
CONFIDENCES = ('OBSERVED', 'DERIVED')   # REPORTED is rejected by name
OWNERS = ('us', 'client', 'undecided')
# 'P' = the 2026-08-12 PAYOUT-HALF audit (session 96): the second, narrow
# round over approvals -> generate -> documents -> reconcile -> stage/ledger,
# the half the 2026-08 audit closed while recording that it had run on nothing
# real (AUD-H3-001). A new round gets its own phase token so its records can
# never be mistaken for the closed lettered phases.
# 'E2E' = the 2026-08-14/15 END-TO-END run (session 98): the whole pipeline
# driven once on the REAL July book against the live database - ingest ->
# calculate -> approve -> generate -> stage -> documents -> ledger - plus the
# screens that render it. Its own phase token so its records can never be
# mistaken for lettered phase 'E' (note the id rule below still holds: an
# 'AUD-E2E-NNN' area token starts with 'E2E', and phase-'E' records keep
# their own 'AUD-E<n>-NNN' shape).
PHASES = ('0', 'A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', '2nd', 'P', 'E2E')

# AUDITFIX-1 (2026-08-29). The register could state that a finding was REAL
# and never that it had been DEALT WITH: AUD-B7-002 still read a bare
# CONFIRMED an hour after its fix shipped with a red-proof and a dossier,
# and no view anywhere could sort a fixed finding from an untouched one.
# So the action queue was "read 126 records and remember", which is the
# failure this whole repo keeps paying for.
#
# OPTIONAL, deliberately: adding it to REQUIRED_FIELDS would invalidate all
# 139 existing records at a stroke and force a fake backfill. Absent means
# NOT RECORDED, which --open reports as needing attention rather than
# quietly treating as done.
#
# FIXED/PARTIAL/ACCEPTED REQUIRE A REFERENCE, and that is the forcing
# function - the same one every other field here carries. A bare 'FIXED' is
# a tracker row, and this file's whole premise is that a tracker row is not
# evidence.
REMEDIATIONS = ('OPEN', 'CLIENT', 'FIXED', 'PARTIAL', 'ACCEPTED')
NEEDS_REF = ('FIXED', 'PARTIAL', 'ACCEPTED')
REMEDIATION_RE = re.compile(
    r'^(OPEN|CLIENT|(?:FIXED|PARTIAL|ACCEPTED) \S.*)$')
# Verdicts that describe a finding nobody has to act on.
SETTLED_VERDICTS = ('REFUTED', 'UNVERIFIABLE')
ID_RE = re.compile(r'AUD-[A-Z0-9]+-[0-9]{3}')          # via .fullmatch
DERIVED_RE = re.compile(r'cannot\s+be\s+observed\b.{0,300}?\bbecause\b',
                        re.IGNORECASE | re.DOTALL)
DERIVED_PHRASE_FIELDS = ('method', 'evidence', 'second_derivation',
                         'finding', 'production_path')
TRIM_MARKER_RE = re.compile(r'\[\.\.\.[^\]]*\]')
PLACEHOLDER_VALUES = {'n/a', 'na', 'none', '-', '--', 'tbd', 'todo',
                      'see above', 'same as above', 'as above', 'ditto',
                      '.', 'x', 'nil'}


def _is_empty(value):
    return not isinstance(value, str) or not value.strip()


def _first_bad_char(value):
    """First character outside printable-ASCII + newline/tab/CR, or None."""
    for ch in value:
        if ch in '\n\t\r':
            continue
        if not 0x20 <= ord(ch) <= 0x7E:
            return ch
    return None


def _reject_dup_keys(pairs):
    seen = set()
    for key, _ in pairs:
        if key in seen:
            raise ValueError(
                'duplicate key %r - last-wins parsing would validate a '
                'value the raw line visibly contradicts' % key)
        seen.add(key)
    return dict(pairs)


def parse_and_validate(path):
    """Return (records, violations). records = every parseable dict, in
    file order, each with '_line' added; violations = list of strings."""
    violations = []
    records = []
    if not os.path.isfile(path):
        return records, ['log file not found (or not a regular file): %s'
                         % path]
    try:
        with open(path, 'rb') as f:
            raw = f.read()
    except OSError as e:
        return records, ['log file unreadable: %s' % e]
    try:
        text = raw.decode('ascii')
    except UnicodeDecodeError as e:
        # Name the first offending byte, then keep going where possible so
        # one bad byte does not hide every other violation.
        violations.append('log is not pure ASCII: %s' % e)
        text = raw.decode('utf-8', errors='replace')
    seen_ids = {}
    superseded_by = {}
    # Split on \n ONLY: splitlines() also breaks on \x0c etc., letting one
    # visible line validate as two records with drifting line numbers.
    for lineno, line in enumerate(text.split('\n'), 1):
        line = line.rstrip('\r')
        if not line.strip():
            continue
        where = 'line %d' % lineno
        try:
            rec = json.loads(line, object_pairs_hook=_reject_dup_keys)
        except (ValueError, RecursionError) as e:
            violations.append('%s: not a valid single JSON object (%s)'
                              % (where, str(e)[:200]))
            continue
        if not isinstance(rec, dict):
            violations.append('%s: not a JSON object' % where)
            continue
        rec_id = rec.get('id')
        if isinstance(rec_id, str) and rec_id.strip():
            where = 'line %d (%s)' % (lineno, rec_id)
        rec['_line'] = lineno
        records.append(rec)

        for field in REQUIRED_FIELDS:
            if field not in rec:
                violations.append('%s: missing required field %r'
                                  % (where, field))
                continue
            value = rec[field]
            if field in NULLABLE_FIELDS:
                if value is not None and _is_empty(value):
                    violations.append(
                        '%s: %r must be null or a non-empty string'
                        % (where, field))
            elif _is_empty(value):
                violations.append('%s: %r is empty or not a string '
                                  '(evidence-free findings cannot enter '
                                  'the log)' % (where, field))
            if isinstance(value, str):
                bad = _first_bad_char(value)
                if bad is not None:
                    violations.append(
                        '%s: %r contains U+%04X - every value must be '
                        'printable ASCII (plus newline/tab) so the log '
                        'greps and prints faithfully on a cp1252 console'
                        % (where, field, ord(bad)))

        # The printable-ASCII contract covers EVERY string in the record,
        # not only REQUIRED_FIELDS: a JSON-escaped \\u2192 hidden in an
        # extra key or value keeps the file pure-ASCII bytes (so the
        # whole-file decode above cannot catch it) yet decodes to a glyph
        # a cp1252 console mangles. The 2026-08 second pass observed this
        # gap (AUD-2ND-001). Keys are checked too - an extra key is itself
        # a string in the log. _line is our own int, never a file key.
        for key, value in rec.items():
            if key == '_line':
                continue
            if key in REQUIRED_FIELDS:
                continue  # value already checked above
            bad_k = _first_bad_char(key) if isinstance(key, str) else None
            if bad_k is not None:
                violations.append(
                    '%s: field name %r contains U+%04X - every string in '
                    'the record must be printable ASCII (plus newline/tab)'
                    % (where, key, ord(bad_k)))
            if isinstance(value, str):
                bad_v = _first_bad_char(value)
                if bad_v is not None:
                    violations.append(
                        '%s: %r contains U+%04X - every value must be '
                        'printable ASCII (plus newline/tab) so the log '
                        'greps and prints faithfully on a cp1252 console'
                        % (where, key, ord(bad_v)))

        for field in ('evidence', 'repro'):
            value = rec.get(field)
            if isinstance(value, str) and value.strip():
                if not TRIM_MARKER_RE.sub('', value).strip():
                    violations.append(
                        '%s: %r is ONLY a trim marker - a trim MARKS '
                        'omitted output, it cannot BE the output'
                        % (where, field))
                elif value.strip().lower() in PLACEHOLDER_VALUES:
                    violations.append(
                        '%s: %r is a placeholder (%r), not %s'
                        % (where, field, value.strip(),
                           'a copy-pasteable command (plan 1.5)'
                           if field == 'repro' else 'pasted evidence'))

        sev = rec.get('severity')
        if isinstance(sev, str) and sev not in SEVERITIES:
            violations.append('%s: severity %r not in %s'
                              % (where, sev, '|'.join(SEVERITIES)))
        ver = rec.get('verdict')
        rem = rec.get('remediation')
        if rem is not None:
            if not isinstance(rem, str) or not rem.strip():
                violations.append('%s: remediation is present but empty - '
                                  'omit the field or say something.' % where)
            elif not REMEDIATION_RE.match(rem.strip()):
                head = rem.strip().split(' ', 1)[0]
                if head in NEEDS_REF:
                    violations.append(
                        '%s: remediation %r gives no reference. %s must name '
                        'one (a commit sha, a decision, a client mail) - a '
                        'bare state is a tracker row, not evidence.'
                        % (where, rem.strip(), head))
                else:
                    violations.append(
                        '%s: remediation %r is outside the vocabulary '
                        '(%s; the last three take a reference).'
                        % (where, rem.strip(), '|'.join(REMEDIATIONS)))
        if isinstance(ver, str) and ver not in VERDICTS:
            violations.append('%s: verdict %r not in %s'
                              % (where, ver, '|'.join(VERDICTS)))
        conf = rec.get('confidence')
        if conf == 'REPORTED':
            violations.append('%s: confidence REPORTED is not allowed - a '
                              'doc, ledger entry, comment or agent claim '
                              'is a LEAD, not a finding. Observe it or '
                              'drop it.' % where)
        elif isinstance(conf, str) and conf not in CONFIDENCES:
            violations.append('%s: confidence %r not in %s'
                              % (where, conf, '|'.join(CONFIDENCES)))
        if conf == 'DERIVED':
            if not any(isinstance(rec.get(f), str)
                       and DERIVED_RE.search(rec[f])
                       for f in DERIVED_PHRASE_FIELDS):
                violations.append(
                    '%s: DERIVED requires an explicit "cannot be observed '
                    'because X" - the phrase AND its reason inside ONE '
                    'field of %s (plan section 1.1)'
                    % (where, '/'.join(DERIVED_PHRASE_FIELDS)))
        own = rec.get('owner')
        if isinstance(own, str) and own not in OWNERS:
            violations.append('%s: owner %r not in %s'
                              % (where, own, '|'.join(OWNERS)))
        ph = rec.get('phase')
        if isinstance(ph, str) and ph.strip() and ph not in PHASES:
            violations.append('%s: phase %r not in %s'
                              % (where, ph, '|'.join(PHASES)))

        id_shape_ok = isinstance(rec_id, str) \
            and ID_RE.fullmatch(rec_id) is not None
        if isinstance(rec_id, str) and rec_id.strip():
            if not id_shape_ok:
                violations.append(
                    "%s: id %r does not match 'AUD-<AREA>-NNN' (UPPERCASE "
                    "area token, exactly three ASCII digits, nothing "
                    "before or after)" % (where, rec_id))
            if rec_id in seen_ids:
                violations.append('%s: duplicate id (first at line %d) - '
                                  'the log is append-only; a changed '
                                  'verdict is a NEW id with supersedes set'
                                  % (where, seen_ids[rec_id]))
        if id_shape_ok and isinstance(ph, str) and ph in PHASES:
            token = rec_id.split('-')[1]
            if not token.startswith(ph.upper()):
                violations.append(
                    '%s: id area token %r does not belong to phase %r - '
                    'it must start with %r so per-phase reports and the '
                    'README table cannot misattribute a record'
                    % (where, token, ph, ph.upper()))
        sup = rec.get('supersedes')
        if isinstance(sup, str) and sup.strip():
            if sup == rec_id:
                violations.append('%s: record supersedes itself' % where)
            elif sup not in seen_ids:
                violations.append('%s: supersedes %r which does not appear '
                                  'EARLIER in the log' % (where, sup))
            elif sup in superseded_by:
                violations.append(
                    '%s: supersedes %r which is ALREADY superseded by %s '
                    '(line %d) - supersede the LATEST record so the chain '
                    'stays linear and walkable'
                    % (where, sup, superseded_by[sup][0],
                       superseded_by[sup][1]))
            else:
                superseded_by[sup] = (rec_id if isinstance(rec_id, str)
                                      else '?', lineno)
        if isinstance(rec_id, str) and rec_id.strip() \
                and rec_id not in seen_ids:
            seen_ids[rec_id] = lineno
    return records, violations


def cmd_validate(path):
    records, violations = parse_and_validate(path)
    if violations:
        print('AUDIT LOG INVALID: %s' % path)
        for v in violations:
            print('  ' + v)
        print('%d violation(s) across %d parsed record(s). Fix the NEW '
              'record; never edit an existing line.'
              % (len(violations), len(records)))
        return 1
    print('audit log VALID: %d record(s), 0 violations (%s)'
          % (len(records), path))
    return 0


def needs_action(record):
    """Does this CURRENT record still ask something of somebody?

    A REFUTED or UNVERIFIABLE finding asks nothing. Anything else does,
    unless its remediation says it was dealt with. A record with NO
    remediation counts as needing action: 'nobody wrote it down' must never
    read the same as 'nothing to do' - the distinction this field exists to
    make.
    """
    if record['verdict'] in SETTLED_VERDICTS:
        return False
    rem = (record.get('remediation') or '').strip()
    if not rem:
        return True
    return rem == 'OPEN' or rem.startswith('PARTIAL') or rem == 'CLIENT'


def cmd_report(path, phase, only_open=False):
    records, violations = parse_and_validate(path)
    if violations:
        print('REPORT REFUSED - the log is invalid; a summary of a corrupt '
              'log is a fake number. Run --validate for the list.')
        for v in violations[:10]:
            print('  ' + v)
        if len(violations) > 10:
            print('  [...%d more - run --validate...]'
                  % (len(violations) - 10))
        return 1
    superseded = {r['supersedes'] for r in records
                  if isinstance(r.get('supersedes'), str)
                  and r['supersedes'].strip()}
    current = [r for r in records if r['id'] not in superseded]
    shown = current if phase is None else [r for r in current
                                           if r['phase'] == phase]
    print('== audit findings report: %s ==' % os.path.relpath(path, ROOT))
    print('records: %d total | %d current | %d superseded'
          % (len(records), len(current), len(records) - len(current)))
    if phase is not None:
        print('phase filter: %s (%d current record(s))'
              % (phase, len(shown)))
    print('')
    print('by severity (current%s):'
          % ('' if phase is None else ', phase ' + phase))
    for sev in SEVERITIES:
        n = sum(1 for r in shown if r['severity'] == sev)
        print('  %-12s %d' % (sev, n))
    print('by verdict:  ' + ' | '.join(
        '%s %d' % (v, sum(1 for r in shown if r['verdict'] == v))
        for v in VERDICTS))
    open_recs = [r for r in shown if r['verdict'] == 'OPEN']
    if open_recs:
        print('OPEN verdicts (unfinished work): %s'
              % ', '.join(r['id'] for r in open_recs))
    # AUDITFIX-1: the action queue, as DATA rather than as prose to re-read.
    outstanding = [r for r in shown if needs_action(r)]
    unrecorded = [r for r in outstanding if not (r.get('remediation') or ''
                                                 ).strip()]
    print('remediation: %d of %d current record(s) still need action '
          '(%d of those have NO remediation recorded at all)'
          % (len(outstanding), len(shown), len(unrecorded)))
    if only_open:
        print('')
        print('== --open: what is still owed, most severe first ==')
        if not outstanding:
            print('  nothing outstanding.')
        for sev in SEVERITIES:
            group = [r for r in outstanding if r['severity'] == sev]
            for r in group:
                rem = (r.get('remediation') or '').strip()
                print('  %s  %-10s %-9s %s'
                      % (r['id'], sev, r['owner'],
                         rem or 'NO REMEDIATION RECORDED'))
                print('  %s  %s' % (' ' * len(r['id']), r['title'][:96]))
        return 0
    for sev in SEVERITIES:
        group = [r for r in shown if r['severity'] == sev]
        if not group:
            continue
        print('')
        print('-- %s (%d) --' % (sev, len(group)))
        for r in group:
            print('  %s  %-12s %-8s [phase %s] %s'
                  % (r['id'], r['verdict'], r['confidence'], r['phase'],
                     r['title']))
            if r['money_at_risk'].strip().lower() != 'none':
                print('  %s  money_at_risk: %s'
                      % (' ' * len(r['id']), r['money_at_risk']))
    if len(records) != len(current):
        # History is never hidden: every retirement is listed, with a loud
        # marker when a superseder is a LOWER severity class than what it
        # retired (the hide-a-BLOCKER-behind-an-INFO shape).
        by_id = {r['id']: r for r in records}
        print('')
        print('supersede trail (all phases; history, never hidden):')
        for r in records:
            sup = r.get('supersedes')
            if not (isinstance(sup, str) and sup.strip()):
                continue
            old = by_id.get(sup)
            dropped = ''
            if old is not None and (SEVERITIES.index(r['severity'])
                                    > SEVERITIES.index(old['severity'])):
                dropped = ('  [SEVERITY DROPPED %s -> %s - check the '
                           'superseder carries real evidence]'
                           % (old['severity'], r['severity']))
            print('  %s (%s/%s) -> superseded by %s (%s/%s)%s'
                  % (sup,
                     old['severity'] if old else '?',
                     old['verdict'] if old else '?',
                     r['id'], r['severity'], r['verdict'], dropped))
    print('')
    phase_counts = {}
    for r in current:
        phase_counts[r['phase']] = phase_counts.get(r['phase'], 0) + 1
    print('phases logged (current): ' + (', '.join(
        '%s (%d)' % (p, phase_counts[p]) for p in PHASES
        if p in phase_counts) or '(none)'))
    return 0


def main(argv):
    # cp1252 console: never let a print() crash the harness.
    try:
        sys.stdout.reconfigure(errors='replace')
        sys.stderr.reconfigure(errors='replace')
    except Exception:
        pass
    ap = argparse.ArgumentParser(
        description='Findings-log harness (READ-ONLY). See the module '
                    'docstring and docs/SPRINT_SYSTEM_AUDIT_PLAN.md 2.4.')
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument('--validate', action='store_true',
                      help='exit non-zero if any record breaks the schema')
    mode.add_argument('--report', action='store_true',
                      help='human summary by severity (validates first)')
    ap.add_argument('--phase', default=None, choices=PHASES,
                    help='limit --report to one phase')
    ap.add_argument('--open', dest='only_open', action='store_true',
                    help='with --report: list ONLY what still needs action '
                         '(AUDITFIX-1) - every current record whose verdict '
                         'is not REFUTED/UNVERIFIABLE and whose remediation '
                         'is missing, OPEN, PARTIAL or CLIENT')
    ap.add_argument('--file', default=DEFAULT_LOG, metavar='PATH',
                    help='jsonl to read (default: the real findings log; '
                         'override only for probe self-tests)')
    args = ap.parse_args(argv)
    if args.validate and args.phase is not None:
        ap.error('--phase only applies to --report (validation is always '
                 'whole-log; a per-phase validate would be a fake green)')
    if args.validate and args.only_open:
        ap.error('--open only applies to --report (it is a view of the '
                 'action queue, not a schema check)')
    if args.validate:
        return cmd_validate(args.file)
    return cmd_report(args.file, args.phase, args.only_open)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
