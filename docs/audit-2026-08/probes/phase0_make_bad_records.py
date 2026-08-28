#!/usr/bin/env python
"""Regenerate phase0_bad_records.jsonl - ONE record per violation class
that scripts/audit_log.py --validate must reject.

This is the RED half of the phase-0 harness proof: every rule the
validator claims to enforce has a line here that breaks it, and the
expected outcome is exit 1 with every class named. The GREEN half is
phase0_good_records.jsonl (hand-written; must validate clean).

Generated (not hand-written) because several classes need byte-exact
content no editor round-trips reliably: a JSON \\u200b zero-width space,
a raw UTF-8 e-acute byte, a form feed inside one line, a duplicate JSON
key. json.dumps(ensure_ascii=True) pins the escapes; raw bytes are
composed explicitly.

Run:  python docs/audit-2026-08/probes/phase0_make_bad_records.py
Then: python scripts/audit_log.py --validate --file \
          docs/audit-2026-08/probes/phase0_bad_records.jsonl   # exit 1

Writes ONLY phase0_bad_records.jsonl beside itself. Touches nothing else.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'phase0_bad_records.jsonl')


def base(n, **over):
    rec = {
        'id': 'AUD-0-%03d' % n, 'phase': '0', 'area': '0 probe',
        'title': 'probe', 'severity': 'INFO', 'verdict': 'REFUTED',
        'confidence': 'OBSERVED', 'claim_under_test': None,
        'method': 'probe', 'evidence': 'probe evidence',
        'second_derivation': 'probe second route', 'finding': 'probe',
        'impact': 'none', 'money_at_risk': 'none',
        'production_path': 'probe fixture, not production',
        'repro': 'echo probe', 'owner': 'us', 'fix_sketch': 'not needed',
        'supersedes': None, 'session': 'audit phase 0, 2026-08-10',
    }
    rec.update(over)
    return rec


def enc(rec):
    return json.dumps(rec, ensure_ascii=True).encode('ascii')


def main():
    lines = []
    # 1. missing required field: the evidence key is absent entirely
    rec = base(901, title='missing required field: evidence key absent')
    del rec['evidence']
    lines.append(enc(rec))
    # 2. confidence REPORTED - rejected by name
    lines.append(enc(base(902, confidence='REPORTED',
                          title='confidence REPORTED must be rejected')))
    # 3. whitespace-only evidence counts as empty
    lines.append(enc(base(903, evidence='   ',
                          title='whitespace-only evidence')))
    # 4. empty repro string
    lines.append(enc(base(904, repro='', title='empty repro')))
    # 5. severity outside vocabulary
    lines.append(enc(base(905, severity='CRITICAL',
                          title='severity outside vocabulary')))
    # 6. verdict outside vocabulary
    lines.append(enc(base(906, verdict='TRUE',
                          title='verdict outside vocabulary')))
    # 7. not JSON at all
    lines.append(b'this line is not JSON at all {')
    # 8. JSON but not an object
    lines.append(b'[1, 2, 3]')
    # 9. duplicate id (twin of line 1)
    lines.append(enc(base(901, title='duplicate id of line 1')))
    # 10. supersedes an id that never appeared earlier
    lines.append(enc(base(907, supersedes='AUD-0-999',
                          title='supersedes an unknown id')))
    # 11. record supersedes itself
    lines.append(enc(base(908, supersedes='AUD-0-908',
                          title='record supersedes itself')))
    # 12. DERIVED with no cannot-be-observed statement at all
    lines.append(enc(base(909, confidence='DERIVED',
                          method='read the code and reasoned',
                          title='DERIVED with no phrase at all')))
    # 13. id not shaped AUD-<AREA>-NNN (two digits)
    lines.append(enc(base(913, id='AUD-0-13',
                          title='id with two digits')))
    # 14. phase outside vocabulary
    lines.append(enc(base(910, phase='Z',
                          title='phase outside vocabulary')))
    # 15. owner outside vocabulary
    lines.append(enc(base(911, owner='me',
                          title='owner outside vocabulary')))
    # 16. nullable field as empty string instead of null
    lines.append(enc(base(912, claim_under_test='',
                          title='nullable field as empty string')))
    # 17. money_at_risk as a number instead of a string
    lines.append(enc(base(927, money_at_risk=0,
                          title='money_at_risk as a number')))
    # 18. raw non-ASCII BYTE in the file (UTF-8 e-acute; chr() keeps THIS
    #     source file ASCII)
    s = json.dumps(base(914, title='non-ASCII byte in the log: cafe'),
                   ensure_ascii=True)
    lines.append(s.replace('cafe', 'caf' + chr(0xE9)).encode('utf-8'))
    # 19. invisible evidence: U+200B ZERO WIDTH SPACE (json.dumps turns it
    #     into a pure-ASCII escape on disk, visually empty everywhere) in
    #     evidence AND repro. chr() keeps THIS source file ASCII.
    zwsp = chr(0x200B)
    lines.append(enc(base(915, evidence=zwsp, repro=zwsp,
                          title='zero-width-space evidence and repro')))
    # 20. id with a trailing newline INSIDE the JSON string - a visual
    #     twin of a clean id that must fail the shape check
    lines.append(enc(base(916, id='AUD-0-916\n',
                          title='id with trailing newline')))
    # 21. duplicate JSON key: raw line visibly says REPORTED, last-wins
    #     parsing would see OBSERVED
    s = json.dumps(base(917, title='duplicate confidence key'),
                   ensure_ascii=True)
    lines.append(s.replace(
        '"confidence": "OBSERVED"',
        '"confidence": "REPORTED", "confidence": "OBSERVED"'
    ).encode('ascii'))
    # 22. DERIVED with the phrase but NO because-reason
    lines.append(enc(base(918, confidence='DERIVED',
                          method='read the code; cannot be observed.',
                          title='DERIVED phrase without a because')))
    # 23. DERIVED phrase assembled only across a field boundary
    lines.append(enc(base(919, confidence='DERIVED',
                          method='the race window cannot be',
                          evidence='observed; because timing traces were '
                                   'not captured',
                          title='DERIVED phrase split across fields')))
    # 24. evidence that is ONLY a trim marker
    lines.append(enc(base(920, evidence='[...trimmed 40 lines...]',
                          title='evidence is only a trim marker')))
    # 25. repro that is a placeholder, not a command
    lines.append(enc(base(921, repro='n/a',
                          title='repro is a placeholder')))
    # 26. id area token does not belong to the record's phase
    lines.append(enc(base(928, id='AUD-B3-001',
                          title='id area B3 filed under phase 0')))
    # 27. lowercase area token fails the UPPERCASE shape rule
    lines.append(enc(base(929, id='AUD-b3-004',
                          title='lowercase id area token')))
    # 28. non-cp1252 character (U+2192 arrow) smuggled as an ASCII escape
    lines.append(enc(base(922, title='arrow %s smuggled via escape'
                          % chr(0x2192))))
    # 29. form feed between two complete objects on ONE \n-line
    lines.append(enc(base(923, title='first object before form feed'))
                 + b'\x0c'
                 + enc(base(924, title='second object after form feed')))
    # 30. a VALID supersede of line 3 (contributes no violation itself;
    #     sets up the chain-fork on the next line)
    lines.append(enc(base(925, supersedes='AUD-0-903',
                          title='valid supersede of AUD-0-903')))
    # 31. chain fork: supersedes an id that is ALREADY superseded
    lines.append(enc(base(926, supersedes='AUD-0-903',
                          title='supersedes an already-superseded id')))
    # 32. non-ASCII VALUE in an EXTRA (non-required) field - stays
    #     pure-ASCII bytes on disk via the json escape, so the whole-file
    #     decode cannot catch it; the first validator scanned only the
    #     required fields and let it through (2026-08 second pass,
    #     AUD-2ND-001). Every string in the record must be printable ASCII.
    lines.append(enc(base(930, sneaky_extra='arrow %s here' % chr(0x2192),
                          title='non-ASCII value in an extra field')))
    # 33. non-ASCII in an extra KEY NAME - a field name is itself a string
    #     in the log (same 2026-08 gap; keys are checked too).
    rec = base(931, title='non-ASCII extra key name')
    rec['extra%skey' % chr(0x2192)] = 'plain ascii value'
    lines.append(enc(rec))

    # --- AUDITFIX-1 (2026-08-29): the optional `remediation` field ----
    # A new rule with no line here is an unproven rule. Each of these was
    # a way the first cut could have been fooled.
    # 34. a bare state where a reference is required - the whole point of
    #     the field is that "FIXED" alone is a tracker row, not evidence.
    lines.append(enc(base(940, remediation='FIXED',
                          title='remediation FIXED with no reference')))
    # 35. same for the other two reference-taking states.
    lines.append(enc(base(941, remediation='PARTIAL',
                          title='remediation PARTIAL with no reference')))
    # 36. a state outside the vocabulary entirely (the plausible synonym
    #     is the dangerous one - it reads fine to a human).
    lines.append(enc(base(942, remediation='DONE',
                          title='remediation outside the vocabulary')))
    # 37. present but empty: omit the field or say something. An empty
    #     string must not read as "recorded".
    lines.append(enc(base(943, remediation='   ',
                          title='remediation present but whitespace-only')))
    # 38. lowercase must not pass - the vocabulary is a closed set of
    #     tokens, not free prose that happens to start with a word.
    lines.append(enc(base(944, remediation='fixed abc1234',
                          title='remediation in the wrong case')))

    with open(OUT, 'wb') as f:
        f.write(b'\n'.join(lines) + b'\n')
    print('wrote %s: %d lines' % (OUT, len(lines)))


if __name__ == '__main__':
    main()
