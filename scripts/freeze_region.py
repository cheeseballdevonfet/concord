#!/usr/bin/env python
"""freeze_region.py - anchor-based frozen-region + whole-file hash checks.

THE PATTERN
-----------
A "frozen region" is a span of code that must never change without explicit
sign-off (e.g. logic a client has blessed: "seems fine now, try not to touch
that"). It is defined by TEXT ANCHORS, not line numbers: line numbers drift
as code grows above the region; anchors don't.

  START anchor = a substring of the first line of the frozen block
                 (typically the first frozen function's signature).
  END anchor   = a substring of the signature line of the FIRST SYMBOL AFTER
                 the frozen block. The region INCLUDES that line, so an insert
                 between the last frozen function and the next symbol still
                 trips the freeze. This is deliberate - do not "fix" it.

The hash is computed over the exact on-disk bytes of the joined lines, so it
is line-ending sensitive. BEFORE relying on any hash here, disable git
line-ending conversion (ideally before the repo's first commit):

    git config core.autocrlf false
    # and in .gitattributes:
    * -text

Keep exactly ONE implementation of the region logic (this module), imported
by every checker (preship gate, audit script, standalone CLI). Two
implementations WILL diverge on boundary questions. The md5 is the authority;
prose descriptions of the span go stale.

Anchors must be UNIQUE: the checker fails hard on an ambiguous anchor
(matched more than once in its search range), because a duplicate - e.g. a
comment quoting the next method's name inside the frozen block - would
silently end the region early and leave the tail unprotected.

Historical trap (do NOT resurrect): an earlier variant defined the region as
"anchor + fixed N lines". A fixed length silently hashes the WRONG span the
moment anything inside the region changes size. Anchor-to-anchor is the only
safe form.

WHOLE-FILE TRIPWIRES (a different tool - do not conflate)
---------------------------------------------------------
Beyond permanent region freezes, you can pin an md5 over an ENTIRE critical
file. This is "era-bound": it is EXPECTED to change at every sanctioned edit,
and the convention is to recompute the constant IN THE SAME COMMIT as the
edit - that baseline edit IS the explicit acknowledgement that a deliberate
change landed. Its job is to trap UNINTENTIONAL edits and tool corruption
(e.g. edit-tool tail truncation) anywhere in the file.

Keep a dated history comment above each constant recording every recompute:
what changed, why, and who signed off. The constant becomes an auditable
changelog.
"""
import hashlib
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ---------------------------------------------------------------------------
# PROJECT CONFIG (EDIT ME)
# ---------------------------------------------------------------------------
# Each region: name, path (repo-relative), start_anchor, end_anchor,
# expected_md5, newline ('\n' or '\r\n' - MUST match the file's actual style).
REGIONS = [
    # THE BLESSED COMMISSION COMPUTE (BLESS sprint, 2026-08-03, session
    # s62, under Tanish's seam-(a) sign-off; finance authority =
    # correspondence/BLESS-signoff-ANSWER-LOG.md: D-1 round-at-END
    # ROUND_HALF_UP, OQ-15(d) DISPLAYED per-cell rendering, OQ-10 July
    # books, D-2 motor held). Span: the PAISE/HUNDRED constants (so _q -
    # the ROUND_HALF_UP quantizer that IS the D-1 mode - is inside the
    # pin) through calculate_for_policy's body end (the D2 wiring, the
    # GAP-S1h transaction gate, is_renewal, ALL HOLD gating, both pure
    # compute functions); the end anchor is now an explicit
    # marker at the END of record_commission, so the PERSIST MAPPING (which
    # computed value lands in which stored column) is inside the hash too.
    # WIDENED s107 follow-on 54, AUD-A3-001 branch 1, under Tanish's
    # recorded seam-(a) go: the region used to stop at the SIGNATURE, so
    # swapping net_payable for final_referral in that dict would have kept
    # the formula correct, kept this gate green, and paid every partner the
    # pre-TDS figure. Proven before pinning: 686 real
    # cells x 2744 engine-vs-oracle comparisons to the paise, 0 failures
    # + 14 wired-path spot proofs (session evidence + the sign-off
    # package). ANY change inside trips this freeze and needs a fresh
    # seam-(a) sign-off + a recompute IN THE SAME COMMIT.
    {
        'name': 'engine-blessed-compute',
        'path': 'backend/core/engine.py',
        'start_anchor': "PAISE = Decimal('0.01')",
        'end_anchor': 'END OF THE FROZEN COMPUTE REGION',
        # RECOMPUTE HISTORY (append a dated line per re-pin; this constant
        # is an auditable changelog, never a value to "just update"):
        #   2026-08-03 (s62)  2a93ba77b918f3983b48a1c44ed2aea3 - the
        #     original BLESS pin.
        #   2026-08-29 (s106) 1f8fc9ab64c9ad4afc170acb2f836d8c - MOTOR
        #     HOLD TEXT ONLY. Signed off by Tanish this session, verbatim:
        #     "Say the word on the motor message and I'll do it under your
        #     sign-off" -> "u have my go". The hold REASON STRING at the
        #     motor gate was rewritten; NO formula, rate, rounding mode,
        #     threshold or branch condition changed, and motor still HOLDS
        #     on exactly the same condition it always did. The old text
        #     said motor was held "until finance settles the motor book
        #     (D-2; OD/TP basis matrix OQ-8)" - untrue since 2026-07-06,
        #     sitting on all 116 live motor records, and it had already
        #     sent one session off to draft a re-ask of an answered
        #     question (D-03, corrected 2026-08-28). Proof the compute is
        #     untouched: the full suite stayed green across the change and
        #     `git diff` over the region is the two string literals plus
        #     their comments.
        #   2026-08-31 (s107) 4c1719212a9fa7d1de37403406abd5c0 - THE MOTOR
        #     RELEASE, the first BEHAVIOURAL re-pin since the BLESS.
        #     Signed off by Tanish this session ("do these items then u
        #     have my go", the list naming motor; banked in the ledger,
        #     follow-on 12, executed follow-on 13). WHAT CHANGED INSIDE
        #     THE REGION: (1) the flat product==MOTOR hold is deleted;
        #     (2) step 8 selects the referral BASE - od_amount for a
        #     motor row whose MotorBasisRule basis is OD (finance 1.3,
        #     approved s24), net premium everywhere else - with three
        #     HOLD gates before any motor money math (underivable matrix
        #     cell; unloaded matrix; CELL-vs-MATRIX basis disagreement);
        #     (3) the non-NET defence-in-depth refusal now scopes to
        #     non-motor products. THE BLESSED FORMULA IS BYTE-UNTOUCHED:
        #     compute_amounts/compute_from_gross/_q are identical, the
        #     divisor and ROUND_HALF_UP unchanged - the release changes
        #     WHICH BASE multiplies the rate, never the arithmetic.
        #     RED-GREEN: tests_motor_release hand-derives the OD golden
        #     figure (5000 x 16% / 1.18 = 677.97, not the 1627.12 net
        #     would give) and fix_proof reverts each changed file
        #     individually. (This line first said "18 tests"; the module
        #     runs 23 after the refuter round - counts live in the suite,
        #     not here.)
        #   2026-08-31 (s107b) e304306c2b213bcfacf38937bb722a71 - the
        #     REFUTER ROUND on the release, same banked go, two edits
        #     inside the region, BOTH new HOLD gates on the OD base:
        #     (1) od_amount <= 0 holds (was < 0: a zero OD would mint an
        #     all-zero CALCULATED record, the AUD-E1-002 class);
        #     (2) od_amount > net_premium holds - a refuter MEASURED
        #     three live July policies storing od = net x 1.18 (the
        #     GST-inclusive figure, one exact to the paise) which the
        #     first cut priced, overstating Rs 742.46; an ex-GST OD
        #     component cannot exceed its net premium, and the gate has
        #     zero July false positives (46 of 49 rows satisfy od<=net,
        #     the 3 violators are the 3 defects). The formula remains
        #     byte-untouched; both gates REMOVE payments, neither adds
        #     one. RED-GREEN: test_a_gst_inclusive_od_amount_holds_...
        #     and test_a_zero_od_amount_holds_... in tests_motor_release
        #     (23 tests); 1921 suite green.
        #   2026-09-07 (s107 follow-on 54) 63e344dc10d3d1fb4b04b3e1075f3bc8 - TWO changes under
        #     Tanish's explicit go this session ("okay u have my go on
        #     those items"), and NO FIGURE MOVES for either.
        #     (1) AUD-2ND-004: the hold CATEGORY stops being flattened
        #     into hold_reason as a '[VERSION] ...' prefix and is carried
        #     on CalcResult.hold_category, persisted to the new
        #     CommissionRecord.hold_category column (migration 0039
        #     back-parses the stored prefixes out of existing rows). The
        #     edited line is on the HOLD branch, whose money is all NULL;
        #     the persist dict gains one NON-money column.
        #     (2) AUD-A3-001 branch 1: the region's END ANCHOR moves from
        #     record_commission's SIGNATURE to an explicit marker at the
        #     END of the function, so the PERSIST MAPPING - which computed
        #     value lands in which stored column - is inside the hash.
        #     Swapping net_payable for final_referral there would have kept
        #     the formula correct, kept this gate green, and paid every
        #     partner the pre-TDS figure. The region grows from 366 to 408
        #     lines; THE BLESSED FORMULA IS BYTE-UNTOUCHED
        #     (compute_amounts / compute_from_gross / _q identical, the
        #     divisor and ROUND_HALF_UP unchanged).
        #     RED-GREEN + a direct parity proof: HEAD's engine.py was
        #     loaded as a SECOND module alongside the new one and both were
        #     run over all 189 policies of the real local book - money
        #     IDENTICAL on 189 of 189, 0 different, with hold_reason
        #     differing on exactly the 17 records that now carry a category
        #     (the same 17 measured as carrying a prefix). tests_hold_
        #     category pins the column, the blank-means-not-a-resolver-hold
        #     distinction, and that nothing done to the reason can lose the
        #     category; fix_proof reverts each changed file individually.
        #   2026-10-06 (s112 follow-on 15) 3b3cc62e8f85b36048e3ebe5da3bd5c9 -
        #     D-79, THE OD-ABOVE-NET HOLD GETS ITS ONE WAY OUT. Signed off
        #     by Tanish this session: told the two client answers not yet
        #     applied ("the OD policies (Rs 742 more) and base-only for Go
        #     Digit and Aditya Birla"), verbatim "build the wrong month
        #     warning now and other fixes.. do not bother me". Decided by
        #     finance three times (2026-09-09, 2026-10-05, 2026-10-06 -
        #     "Correct." to the sentence carrying the Rs 742 and its cause).
        #     THE CHANGE: the hold on an OD-basis motor policy whose stored
        #     OD exceeds its net premium now reads
        #     policy_facts.od_base_confirmed(policy) - finance's recorded
        #     confirmation ON THE POLICY, whose value must equal the stored
        #     od_amount. Unrecorded, it holds exactly as before; the hold
        #     text gains the sentence naming that way out; a priced record
        #     carries `od_above_net` in its motor_basis provenance. THE
        #     BLESSED FORMULA IS BYTE-UNTOUCHED (compute_amounts /
        #     compute_from_gross / _q, the divisor and ROUND_HALF_UP).
        #     PARITY PROOF: HEAD's engine.py loaded as a second module and
        #     both run over all 190 policies of the real local book on a
        #     throwaway copy - nothing confirmed: money IDENTICAL on 190 of
        #     190 (hold text differs on exactly the 3); the three
        #     confirmed: money identical on 187, different on exactly
        #     2302208785952800000 / 2302208792083300000 / D280319913, now
        #     priced at 18% on their stored OD (net payable 4,867.31).
        #     tests_od_base_confirmed pins the hold, the release, the stale
        #     confirmation and the refusals.
        'expected_md5': '3b3cc62e8f85b36048e3ebe5da3bd5c9',
        'newline': '\n',
    },
]

# WHAT THE FREEZE DOES NOT COVER, AND WHAT GUARDS IT INSTEAD
# (AUD-A3-001 / AUD-A3-002, recorded s107 follow-on 48 - read this before
# adding a region, and before assuming one protects you).
#
# The region above pins the BLESSED FORMULA AND ITS HOLD GATING: a ~290-line
# span of ONE file. It does NOT pin the rest of the money path. All of these
# steer money and NONE of them trips a hash:
#   backend/core/rate_resolver.py   - WHICH rate cell a policy resolves on
#   backend/core/normalize.py       - how a transaction type CANONICALISES
#   backend/core/partner_slabs.py   - WHICH slab applies
#   engine.record_commission's persist mapping (engine.py after the region's
#                                     end anchor) - what actually gets STORED
#   backend/core/payout_holds.py    - how a hold SPLITS the money
#   backend/core/invoices.py        - what the outbound documents FOOT to
#
# THEIR DESIGNATED GUARD IS THE BEHAVIOUR SUITE, deliberately, not by
# oversight: backend/core/tests*.py run by scripts/behavior_gate.py inside
# preship every turn, with scripts/fix_proof.py reverting each changed source
# file on its own and requiring the new tests to go RED. Phase A measured
# that suite as load-bearing at the sampled points (AUD-A2-001/002: 9 of 9
# money-path mutations killed by named tests); its soft spots were
# AUD-A2-003/004/005 and are closed at s107 follow-on 48.
#
# WHY NOT JUST FREEZE THEM. A whole-file tripwire on rate_resolver.py would
# trip on every legitimate edit to an actively-worked 900-line file and
# demand a re-bless each time - a gate nobody can live with is a gate that
# gets worked around, which is the failure mode these gates exist to
# prevent. Extending the engine region over the persist mapping IS
# defensible and remains OPEN: it re-stamps a blessed md5, so it is a
# seam-(a) act needing an explicit sign-off, and it belongs to a bless
# sprint (AUD-A3-001's own words). If you take it: the span is from the
# region's current end anchor to the end of record_commission.
#
# repo-relative path -> expected whole-file md5 (era-bound tripwire).
# History convention: keep a dated comment line per recompute above each entry.
WHOLE_FILE_TRIPWIRES = {
    # 'src/Core/Important.cs': 'put-computed-md5-here',
}
# ---------------------------------------------------------------------------


def region_md5(region, root=ROOT):
    """Return (md5_hex, start_line_1idx, end_line_1idx, n_lines) or
    (None, reason, None, None) if the file or an anchor is missing.
    Callers must treat the missing-anchor branch as its own failure class."""
    path = os.path.join(root, region['path'])
    if not os.path.exists(path):
        return (None, 'file not found: %s' % region['path'], None, None)
    with open(path, 'rb') as f:
        raw = f.read()
    try:
        text = raw.decode('utf-8')
    except UnicodeDecodeError as e:
        return (None, 'not utf-8 decodable: %s' % e, None, None)
    nl = region.get('newline', '\n')
    lines = text.split(nl)
    start_hits = [i for i, line in enumerate(lines)
                  if region['start_anchor'] in line]
    if not start_hits:
        return (None, 'START anchor not found: %r' % region['start_anchor'],
                None, None)
    if len(start_hits) > 1:
        return (None, 'START anchor AMBIGUOUS (%d matches: lines %s) - '
                'anchors must be unique; widen the anchor string'
                % (len(start_hits), [i + 1 for i in start_hits[:5]]),
                None, None)
    start = start_hits[0]
    end_hits = [i for i in range(start + 1, len(lines))
                if region['end_anchor'] in lines[i]]
    if not end_hits:
        return (None, 'END anchor not found: %r' % region['end_anchor'],
                None, None)
    if len(end_hits) > 1:
        return (None, 'END anchor AMBIGUOUS (%d matches after start: lines '
                '%s) - a duplicate (e.g. a comment naming the next method '
                'inside the frozen block) would silently end the region '
                'early; widen the anchor string'
                % (len(end_hits), [i + 1 for i in end_hits[:5]]),
                None, None)
    end = end_hits[0]
    blob = nl.join(lines[start:end + 1]) + nl
    md5 = hashlib.md5(blob.encode('utf-8')).hexdigest()
    return (md5, start + 1, end + 1, end - start + 1)


def file_md5(relpath, root=ROOT):
    path = os.path.join(root, relpath)
    if not os.path.exists(path):
        return None
    h = hashlib.md5()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(65536), b''):
            h.update(chunk)
    return h.hexdigest()


def check_all(root=ROOT):
    """Yield (name, ok, detail) tuples for every configured freeze/tripwire.
    With nothing configured, yields a single passing informational tuple."""
    results = []
    for region in REGIONS:
        md5, a, b, n = region_md5(region, root)
        if md5 is None:
            results.append(('region:%s' % region['name'], False,
                            'anchor/file problem: %s' % a))
        elif md5 != region['expected_md5']:
            results.append(('region:%s' % region['name'], False,
                            'FROZEN REGION CHANGED: md5 %s != expected %s '
                            '(lines %s-%s). This region is under sign-off. '
                            'If the change was NOT signed off, revert it.'
                            % (md5, region['expected_md5'], a, b)))
        else:
            results.append(('region:%s' % region['name'], True,
                            'md5 HELD (lines %s-%s, %s lines)' % (a, b, n)))
    for relpath, expected in WHOLE_FILE_TRIPWIRES.items():
        got = file_md5(relpath, root)
        if got is None:
            results.append(('wholefile:%s' % relpath, False, 'file not found'))
        elif got != expected:
            results.append(('wholefile:%s' % relpath, False,
                            'whole-file md5 %s != recorded %s. If this is a '
                            'SANCTIONED edit, recompute the constant in '
                            'freeze_region.py IN THE SAME COMMIT (that edit '
                            'is the acknowledgement); otherwise investigate '
                            'unintentional edit/corruption.' % (got, expected)))
        else:
            results.append(('wholefile:%s' % relpath, True, 'md5 HELD'))
    if not results:
        results.append(('freeze:none-configured', True,
                        'no frozen regions or tripwires configured yet'))
    return results


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    root = ROOT
    # --root DIR: check the same configured regions against another tree.
    # Used by the birth-certificate drill: copy the target file (preserving
    # its repo-relative path) into a TEMP dir, mutate 1 char, then
    #   python scripts/freeze_region.py --root <TEMPDIR>   -> must FAIL.
    # Never mutate the real file to test the gate.
    if '--root' in argv:
        i = argv.index('--root')
        if i + 1 >= len(argv):
            print('usage: freeze_region.py [--root DIR]')
            return 1
        root = argv[i + 1]
    failed = 0
    for name, ok, detail in check_all(root):
        print('  %s  %s - %s' % ('PASS' if ok else 'FAIL', name, detail))
        if not ok:
            failed += 1
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
