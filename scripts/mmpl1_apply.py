r"""MMPL-1 - the one partner whose commercials contradict the client's own
file, and the slab that is blocking its two July motor policies.

SEAM (c). Writes NOTHING without --apply; a dry run does both writes inside
a transaction, shows the full before/after AND what the two policies would
then resolve to, and rolls the whole thing back.

WHAT IS BEING APPLIED, AND WHO DECIDED IT. Both values come from D-29, which
reads the client's 2026-08-25 attachment columns `Partner Type` /
`GST Non GST Status` / `TDS %.`:

  (1) GST. D-29, verbatim: "GST status was NOT part of that check; compared
      on the recheck it has ONE mismatch, MMPL (R-8)". The file says Non-GST
      on both MMPL rows; the master says GST-registered. Pooja confirmed it
      separately in writing (WhatsApp 15:22, logged in
      correspondence/2026-08-11-consolidated-open-asks-ANSWER-LOG.md) - the
      FIRST answer against the 31-item mail.
  (2) SLAB. D-29: "Partner Type in the client's file IS the slab: SAAS =
      TYPE_2 (85%), Regular = TYPE_1 (70%)", and the eleven partners her
      2026-08-25 mail names as waiting - MMPL - Naman Pansari among them -
      are "all Regular, TDS 2%". Regular therefore means TYPE_1, and MMPL is
      NOT among the four she marked GST (Leaz9 / LKP / Vishal Jain / Law
      Accumen), which is the same sentence's other half and the second
      independent reason the GST flip is right.

WHAT IT DOES NOT TOUCH. partner_type is ALREADY TYPE_1 on both instances, so
nothing is written there - the slab was never the type, it was the missing
ASSIGNMENT row. TDS stays exactly as her file states it (D-32: "keep it as
is"). No rate, no grid, no policy and no commission record is written here.

WHY THE MONEY IS SHOWN BUT NOT MOVED. Adding the slab is what makes MMPL's
two July MOTOR policies resolvable - today they hold on "no partner slab
assigned", which since the motor release is the only belt left on them. This
act reports what each policy WOULD resolve to, read-only, through the same
resolver the engine calls. Actually re-pricing them is the ordinary gated
act (`run_calc_cycle --apply`), deliberately not folded in here: a
commercial correction and a cycle recompute are two decisions and should be
two audit trails.

Run:
    .venv\Scripts\python scripts\mmpl1_apply.py                 # dry run
    .venv\Scripts\python scripts\mmpl1_apply.py --apply --actor <you>
    .\scripts\hosted_apply.ps1 -Act mmpl1_apply.py -ActArgs '--actor <you>'
"""
import argparse
import os
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'backend'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'concord.settings')

import django                                              # noqa: E402

django.setup()

from django.db import transaction                          # noqa: E402

from core import (db_target, models, partner_slabs, partners,  # noqa: E402
                  rate_resolver)

PARTNER_NAME = 'MMPL - Naman Pansari'
SLAB_CODE = 'TYPE_1'                     # D-29: Regular = TYPE_1 (70%)
EFFECTIVE = date(2026, 7, 1)
NOTE = ("D-29: the client's 2026-08-25 Partner Type column reads Regular "
        "for MMPL - Naman Pansari, and Regular = TYPE_1 (70%). MMPL-1.")


class _Rollback(Exception):
    """Ends the dry run's transaction without writing."""


def show(partner):
    res = partner_slabs.slab_for(partner, EFFECTIVE)
    print('  name           : %s (id %s)' % (partner.name, partner.pk))
    print('  partner_type   : %s' % partner.partner_type)
    print('  gst_registered : %s' % partner.gst_registered)
    print('  tds_basis      : %s' % partner.tds_basis)
    print('  slab @ %s : %s' % (EFFECTIVE, getattr(res, 'slab', None)
                                or '(none - %s)' % getattr(res, 'reason', '')))


def policies_verdict(partner):
    """What the RESOLVER says for each of this partner's policies. Read-only:
    resolve_rate persists nothing."""
    rows = (models.Policy.objects.filter(partner=partner)
            .order_by('issue_date', 'policy_no'))
    if not rows:
        print('  (this partner has no policies on this instance)')
        return
    for policy in rows:
        as_of = policy.issue_date or policy.start_date
        try:
            r = rate_resolver.resolve_rate(policy, as_of=as_of)
        except Exception as exc:                       # pragma: no cover
            print('  %-26s %s -> resolver raised %s'
                  % (policy.policy_no[:26], policy.product, exc))
            continue
        if r.is_hold:
            print('  %-26s %-8s HOLD [%s] %s'
                  % (policy.policy_no[:26], policy.product,
                     r.hold_category, (r.hold_reason or '')[:64]))
        else:
            print('  %-26s %-8s RESOLVED rate=%s basis=%s'
                  % (policy.policy_no[:26], policy.product, r.rate, r.basis))


def main(argv):
    ap = argparse.ArgumentParser(description='MMPL-1')
    ap.add_argument('--apply', action='store_true',
                    help='write it. Without this, everything rolls back.')
    ap.add_argument('--actor', default='',
                    help='the username to record on the audit rows')
    opts = ap.parse_args(argv)

    db_target.print_banner(print)
    print('MMPL-1: %s' % ('APPLY - this WRITES' if opts.apply
                          else 'DRY RUN - nothing is kept'))
    print('')

    actor = None
    if opts.actor:
        actor = models.User.objects.filter(username=opts.actor).first()
        if actor is None:
            raise SystemExit('No user %r on this instance - pass the '
                             'username the audit row should carry.'
                             % opts.actor)
    if opts.apply and actor is None:
        raise SystemExit('REFUSED: --apply needs --actor. A commercial '
                         'correction with no named actor is not an audit '
                         'trail.')

    partner = models.Partner.objects.filter(name=PARTNER_NAME).first()
    if partner is None:
        raise SystemExit('No partner named %r on this instance. MMPL is a '
                         'fixture-era row that exists on LOCAL and, per the '
                         'ledger, not on hosted - if this is hosted, the row '
                         'has to be created first and that is a different '
                         'act.' % PARTNER_NAME)
    slab = models.PartnerSlab.objects.filter(code=SLAB_CODE).first()
    if slab is None:
        raise SystemExit('No PartnerSlab %r on this instance.' % SLAB_CODE)

    print('BEFORE')
    show(partner)
    print('  its policies, as the resolver sees them now:')
    policies_verdict(partner)
    print('')

    try:
        with transaction.atomic():
            result = partners.update_partner_commercials(
                partner, {'gst_registered': False}, actor=actor)
            changed = result['changed']
            if changed:
                for field, move in changed.items():
                    print('CORRECTED %s: %r -> %r'
                          % (field, move['from'], move['to']))
            else:
                print('CORRECTED nothing - gst_registered is already False '
                      '(a no-op writes no audit row, by design).')
            if result.get('recompute_warning'):
                print('  note: %s' % result['recompute_warning'])

            existing = models.PartnerSlabAssignment.objects.filter(
                partner=partner, effective_month=EFFECTIVE)
            if existing.exists():
                print('SLAB already assigned for %s - not writing a second '
                      'row (corrections archive + reinsert, never edit in '
                      'place).' % EFFECTIVE)
            else:
                row = partner_slabs.assign_slab(
                    partner, slab, EFFECTIVE, actor=actor, note=NOTE)
                print('ASSIGNED slab %s effective %s (assignment id %s)'
                      % (slab.code, EFFECTIVE, row.pk))

            partner.refresh_from_db()
            print('')
            print('AFTER')
            show(partner)
            print('  its policies, as the resolver would then see them:')
            policies_verdict(partner)
            print('')
            print('EXPECT ONE OF THE TWO TO STAY HELD, and it is not this')
            print('act failing. D272795679 is issued 2026-06-19, and D-49')
            print("records that the May-June books' MOTOR block is NEVER")
            print('parsed (grid_parse_specs._MAYJUN_MOTOR_SKIP): the 85%')
            print("book's Cat B column is live formulas over the comparison")
            print('strip, one caching a 0 the loader would have stored as a')
            print('real 0.00 payout rate. So there is no ACTIVE motor grid')
            print('effective on or before June, and a June-dated motor')
            print('policy holds whatever slab it has. Assigning MMPL a')
            print("2026-05-01 slab would only change the hold's WORDING.")

            if not opts.apply:
                raise _Rollback()
    except _Rollback:
        print('')
        print('DRY RUN - rolled back. Nothing was written.')
        print('To apply: --apply --actor <username>. Take a backup first:')
        print('  python scripts/db_backup.py --out <path outside the repo>')
        return 0

    print('')
    print('APPLIED. Audit rows: partner_commercials_corrected (if it '
          'changed) + PARTNER_SLAB_ASSIGNED.')
    print('The two motor policies are now RESOLVABLE but not yet re-priced -')
    print('that is the ordinary gated act, on purpose:')
    print('  .venv\\Scripts\\python backend\\manage.py run_calc_cycle '
          '--cycle 2026-07-01            (dry run)')
    print('Then stamp R-8 applied in docs/DECISIONS.md.')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
