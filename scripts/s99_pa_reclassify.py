r"""SUPERSEDED 2026-08-26 - DO NOT RUN. Pooja, answering the 25-Aug follow-up
item 1, verbatim: "There are 2 policies: PA takes the health policy, GPA
takes SME Grid". `0239922493` is a GROUP personal accident policy, so it
stays SME and prices on the SME grid's GMC/GPA/GTLI row (her own 0.05) -
scripts/s102_gpa_sme.py is the act that does that. Every entry this script
would write is keyed on 'Group Personal Accident', the wrong reading. main()
refuses below. Kept as the record of what the 08-19 reading would have done
(Rs 4,498.71 at 15% on the health PA row vs Rs 1,499.57 at 5%).

THE PERSONAL-ACCIDENT ACT - apply D-23 to the one policy it names.

SEAM (a) + (c). This script writes NOTHING without --apply; without it the
whole transaction rolls back and you still see the full before/after.

THE ANSWER BEING APPLIED. Pooja, 2026-08-19, answering whether the Tata AIG
GROUP personal accident policy takes the SME Tata AIG line, verbatim: "PA
policy will take health Grid PA section in the end of the Grid", with a
screenshot of the health grid's closing Personal Accident block circled by
hand. Recorded as D-23. It SUPERSEDES the D-16 inference, which read her
earlier "For Tata AIG, it will be the Tata AIG line" as covering GPA too -
that inference was wrong, and leaving it unapplied on 2026-08-14 is the only
reason Rs 30,508.47 did not price on the wrong grid.

WHY THIS IS TWO CHANGES, NOT ONE. Moving the policy to HEALTH is not enough
on its own, and shipping only that half would have been a silent wrong rate:
`health_rate_row` maps every insurer to its own row UNCONDITIONALLY, so a PA
policy landing on HEALTH would have priced on ROW_TATA_AIG - the insurer's
ordinary health row - instead of ROW_PA. So the act also teaches that table
what a PA policy is.

WHY EVERY INSURER, NOT JUST TATA AIG. The client's own grid carries Personal
Accident as a STANDALONE block at the foot of the health sheet, with no
insurer column - "Personal Accident | PA | Fresh | Renewal". Her sentence is
about PA policies, not about Tata AIG. And the front door
(ingestion.TYPE_OF_POLICY_PRODUCT_OVERRIDES) now re-points ANY 'Group
Personal Accident' row to HEALTH, so if only Tata AIG carried a PA entry,
next month's PA policy from another insurer would land on HEALTH and price
on THAT insurer's ordinary row, silently and wrongly. An insurer absent from
the table entirely still HOLDs, which is the correct fail-safe.

WHAT MAKES THE ENTRY WORK AT ALL. Before s99 the resolver called a generic
entry and a conditioned entry for the same insurer AMBIGUOUS and held. It now
prefers the strictly more REFINED entry - one that states everything the other
states and more. Two entries whose conditions are about different things are
rivals, not a refinement: they still tie, and a tie still HOLDs. Measured
first: across all six live MembershipTables, ZERO source keys carried both a
generic and a conditioned entry, so no existing lookup could change. See
rate_resolver._membership_lookup and MembershipSpecificityTests.

ONE THING THIS DOES NOT CLOSE (DECISIONS U-06). MembershipTables are per
month and refinements do NOT carry into a new month's table. That was
fail-safe while a missing entry meant a HOLD; once this act has run it is
not, because the generic entry survives and the PA one does not. Nothing
here triggers it - the trigger is the NEXT grid load. Settle U-06 before
the August book is loaded.

WHAT IT DOES NOT DO. It blesses no formula, edits no grid cell and invents no
rate. The rate keeps coming from the loaded ROW_PA cell of the partner's own
book - which is exactly why this is a membership entry and not a FORCE_RATE
RateRule: a rule cannot see the partner slab, and PA is 12% on the TYPE_1
book against 15% on TYPE_2, so one forced number would be wrong for one
partner type.

USAGE:
    .venv\Scripts\python scripts\s99_pa_reclassify.py            # dry run
    .venv\Scripts\python scripts\s99_pa_reclassify.py --apply

To target the hosted database, set DATABASE_URL first; the banner prints
which database it is about to touch, every time, before it does anything.
"""
import argparse
import os
import sys
import traceback
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'backend'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'concord.settings')
if os.environ.get('DATABASE_URL') and not os.environ.get(
        'CONCORD_SECRET_KEY'):
    os.environ['CONCORD_SECRET_KEY'] = 'pa-reclassify-throwaway'
    print('Note: supplied a throwaway CONCORD_SECRET_KEY for this local '
          'command (it signs nothing here).', flush=True)

import django                                              # noqa: E402
django.setup()

from django.db import transaction                          # noqa: E402
from core import calc_runs, db_target, models              # noqa: E402

CYCLE = date(2026, 7, 1)
POLICY_NO = '0239922493'
FROM_PRODUCT = models.ProductLine.SME
TO_PRODUCT = models.ProductLine.HEALTH
TYPE_TOKEN = 'Group Personal Accident'
TABLE_NAME = 'health_rate_row'
PA_ROW = 'ROW_PA'
NOTE = ('D-23: Pooja 2026-08-19, verbatim "PA policy will take health Grid '
        'PA section in the end of the Grid", answering whether the Tata AIG '
        'group personal accident policy takes the SME Tata AIG line. '
        'Supersedes the D-16 GPA inference.')


def say(msg=''):
    print(msg, flush=True)


def money(v):
    return '-' if v is None else format(v, ',.2f')


def snapshot():
    """(status, net, rate, hold) for EVERY record in the cycle, so "nothing
    else moved" is proven rather than hoped."""
    rows = {}
    qs = (models.CommissionRecord.objects
          .filter(policy__ingestion_batch__cycle_month=CYCLE)
          .values_list('policy__policy_no', 'status', 'net_payable',
                       'rate_used', 'hold_reason'))
    for policy_no, status, net, rate, hold in qs:
        rows[policy_no] = {'status': status, 'net': net, 'rate': rate,
                           'hold': (hold or '')[:90]}
    return rows


def find_policy():
    """The ONE policy D-23 names, or a refusal. Never a fuzzy match."""
    qs = list(models.Policy.objects.filter(
        ingestion_batch__cycle_month=CYCLE, policy_no=POLICY_NO))
    if len(qs) != 1:
        raise SystemExit(
            'REFUSING: expected exactly 1 policy %s in cycle %s, found %d.'
            % (POLICY_NO, CYCLE, len(qs)))
    policy = qs[0]
    top = (policy.product_attributes or {}).get('type_of_policy')
    if policy.product == TO_PRODUCT:
        raise SystemExit(
            'ALREADY APPLIED: %s is already %s. Nothing to do.'
            % (POLICY_NO, TO_PRODUCT))
    if policy.product != FROM_PRODUCT:
        raise SystemExit(
            'REFUSING: %s is product=%r, expected %r. The database is not '
            'in the state this act was written for.'
            % (POLICY_NO, policy.product, FROM_PRODUCT.value))
    if str(top).strip().lower() != TYPE_TOKEN.lower():
        raise SystemExit(
            'REFUSING: %s has Type Of Policy %r, expected %r.'
            % (POLICY_NO, top, TYPE_TOKEN))
    return policy


def find_table():
    """The ACTIVE health_rate_row table, or a refusal."""
    qs = (models.MembershipTable.objects
          .filter(product=TO_PRODUCT, name=TABLE_NAME, is_archived=False,
                  effective_month__lte=CYCLE)
          .order_by('-effective_month'))
    table = qs.first()
    if table is None:
        raise SystemExit(
            'REFUSING: no active %s.%s table on-or-before %s.'
            % (TO_PRODUCT, TABLE_NAME, CYCLE))
    return table


def check_pa_cells():
    """ROW_PA must already exist in the loaded grid for BOTH slabs. The act
    adds no rate of its own - if the cells are missing, the answer cannot be
    applied and this refuses rather than inventing one."""
    cells = list(models.RateGridCell.objects.filter(
        version__product=TO_PRODUCT, version__status='ACTIVE',
        key__rate_row=PA_ROW).values_list(
            'version__partner_slab__code', 'key', 'rate'))
    if not cells:
        raise SystemExit(
            'REFUSING: no ACTIVE %s cell keyed rate_row=%s exists. The '
            'grid does not carry the row the client named.'
            % (TO_PRODUCT, PA_ROW))
    say('THE PA CELLS ALREADY IN THE LOADED GRID (no rate is invented here)')
    for slab, key, rate in sorted(cells, key=lambda c: (str(c[0]), str(c[1]))):
        say('    slab %-8s %-46s %s' % (slab, key, rate))
    return cells


def main():
    raise SystemExit(
        'SUPERSEDED 2026-08-26: a GROUP personal accident policy takes the '
        'SME grid (Pooja, follow-up item 1). Run scripts/s102_gpa_sme.py '
        'instead. This script writes nothing.')
    ap = argparse.ArgumentParser(description='Apply D-23 (PA -> health PA row).')
    ap.add_argument('--apply', action='store_true',
                    help='Commit. Without it everything rolls back.')
    ap.add_argument('--actor', default='tanish.ahire',
                    help='Username recorded on the audit rows.')
    opts = ap.parse_args()

    db_target.print_banner(say)
    say('MODE: %s' % ('APPLY (writing)' if opts.apply
                      else 'DRY RUN (everything rolls back at the end)'))
    actor = models.User.objects.filter(username=opts.actor).first()
    say('ACTOR: %s' % (actor.username if actor else
                       '(none - %r not found)' % opts.actor))
    say('')

    policy = find_policy()
    table = find_table()
    check_pa_cells()
    say('')
    say('THE POLICY D-23 NAMES')
    say('  policy_no      : %s' % policy.policy_no)
    say('  insurer        : %s' % policy.insurer)
    say('  partner        : %s' % getattr(policy.partner, 'name', None))
    say('  type_of_policy : %r' % (policy.product_attributes or {}).get(
        'type_of_policy'))
    say('  plan_type      : %s' % policy.plan_type)
    say('  net_premium    : %s' % money(policy.net_premium))
    say('  product        : %s  ->  %s' % (policy.product, TO_PRODUCT.value))

    before = snapshot()
    b = before.get(POLICY_NO, {})
    say('')
    say('  record BEFORE  : status=%s rate=%s net=%s'
        % (b.get('status'), b.get('rate'), money(b.get('net'))))
    say('  hold BEFORE    : %s' % b.get('hold'))
    say('  records in cycle: %d' % len(before))

    rc = 0
    try:
        with transaction.atomic():
            say('')
            say('[1] TEACH %s WHAT A PA POLICY IS' % TABLE_NAME)
            keys = sorted(set(table.entries.values_list(
                'source_key', flat=True)))
            attrs = {'type_of_policy': TYPE_TOKEN}
            added = skipped = 0
            for key in keys:
                exists = table.entries.filter(
                    source_key=key, match_attrs=attrs).exists()
                if exists:
                    skipped += 1
                    continue
                models.MembershipEntry.objects.create(
                    table=table, source_key=key, match_attrs=attrs,
                    member_value=PA_ROW)
                added += 1
            say('    source keys in the table : %d' % len(keys))
            say('    PA entries ADDED         : %d' % added)
            say('    already present (skipped): %d' % skipped)
            say('    every one maps -> %s, because the client grid carries '
                'Personal Accident as a standalone block with no insurer '
                'column.' % PA_ROW)
            if added:
                models.AuditLog.objects.create(
                    actor=actor, action='MEMBERSHIP_ENTRIES_ADDED',
                    entity_type='MembershipTable', entity_id=str(table.pk),
                    before_values={'pa_entries': skipped},
                    after_values={'pa_entries': skipped + added,
                                  'member_value': PA_ROW,
                                  'match_attrs': attrs,
                                  'note': NOTE[:400]})

            say('')
            say('[2] RECLASSIFY THE POLICY')
            old = policy.product
            policy.product = TO_PRODUCT
            policy.save(update_fields=['product'])
            models.AuditLog.objects.create(
                actor=actor, action='POLICY_PRODUCT_RECLASSIFIED',
                entity_type='Policy', entity_id=str(policy.pk),
                before_values={'product': old},
                after_values={'product': policy.product,
                              'note': NOTE[:400]})
            say('    %s: %s -> %s  (audited)'
                % (policy.policy_no, old, policy.product))

            say('')
            say('[3] RECOMPUTE  calc_runs.run_cycle(%s)' % CYCLE)
            summary = calc_runs.run_cycle(
                CYCLE, actor=actor,
                note='D-23 PA reclassification of %s.' % POLICY_NO)
            d = summary.as_dict() if hasattr(summary, 'as_dict') else {}
            for k in sorted(d):
                if isinstance(d[k], (int, str)) and d[k]:
                    say('    %-24s %s' % (k, d[k]))

            after = snapshot()
            a = after.get(POLICY_NO, {})
            say('')
            say('  record AFTER   : status=%s rate=%s net=%s'
                % (a.get('status'), a.get('rate'), money(a.get('net'))))
            say('  hold AFTER     : %s' % (a.get('hold') or '(none)'))

            say('')
            say('[4] DID ANYTHING ELSE MOVE?')
            moved = []
            for pn in sorted(set(before) | set(after)):
                x, y = before.get(pn), after.get(pn)
                if x is None or y is None or (
                        x['status'], x['net'], x['rate']) != (
                        y['status'], y['net'], y['rate']):
                    moved.append(pn)
            for pn in moved:
                x, y = before.get(pn, {}), after.get(pn, {})
                say('    %-22s %s/%s/%s  ->  %s/%s/%s'
                    % (pn[:22], x.get('status'), x.get('rate'),
                       money(x.get('net')), y.get('status'), y.get('rate'),
                       money(y.get('net'))))
            if moved == [POLICY_NO]:
                say('    exactly ONE record moved, and it is the one D-23 '
                    'names. Nothing else in the cycle changed.')
            elif not moved:
                say('    *** NOTHING MOVED - the change did not reach the '
                    'engine. Investigate before applying. ***')
                rc = 1
            else:
                say('    *** UNEXPECTED: %d records moved. This act is '
                    'supposed to touch exactly one. ***' % len(moved))
                rc = 1

            if not opts.apply:
                transaction.set_rollback(True)
                say('')
                say('DRY RUN COMPLETE - the transaction is being rolled '
                    'back. Nothing above was kept.')
    except SystemExit:
        raise
    except Exception:                                      # noqa: BLE001
        say('')
        say('ABORTED - nothing was written:')
        traceback.print_exc()
        rc = 1

    if opts.apply and rc == 0:
        say('')
        say('APPLIED. On the HOSTED database this act is not finished until '
            'you also run an export + scripts/db_backup.py (the 3-day '
            'recovery window rule).')
    return rc


if __name__ == '__main__':
    raise SystemExit(main())
