"""THE SME SUB-LINE ACT - wire the SME grid to Pooja's 2026-08-14 answers.

SEAM (a) + (c). Tanish gave the go on 2026-08-14 ("Yes, build it") after being
shown the money at stake. This script is the act; it writes nothing without
--apply.

WHAT WAS BLOCKING, measured not assumed:

  1. The live `RateDimension(SME, sub_line)` is `match_kind=EXACT,
     source_ref=sme_sub_line` - it reads `product_attributes['sme_sub_line']`
     directly. NOTHING has ever written that key, so it is absent on every
     policy and the dimension is underivable -> all 10 SME policies HOLD.
     (grid_parse_specs._SME_DIMENSIONS already declares the REPLACEMENT shape
     - MEMBERSHIP over `sme_sub_line_map` - but that only reaches the database
     on a grid re-load, which has never run here.)
  2. `sme_sub_line_map` does not exist at all.
  3. `sme_insurer_category` is missing IndusInd and Care Health, which is the
     separate reason their policies could not price even once sub_line worked.

WHY THE MEMBERSHIP ROUTE AND NOT THE ATTRIBUTE ROUTE. The cheaper fix is to
write `sme_sub_line` into each policy's product_attributes and leave the
dimension EXACT. It is rejected: that bakes the classification into policy
ROWS, so every future SME policy arrives blank and holds again, and changing a
mapping means editing policies rather than config. CONFIG, NOT CODE. The
membership table is versioned, audit-logged, re-editable, and keeps working
next month - which is exactly what D-19 ("Type of Policy will be in every
file") makes safe to rely on.

WHAT IS DELIBERATELY *NOT* MAPPED - both must stay on HOLD:

  * `0239922493` Tata AIG GROUP PERSONAL ACCIDENT (Rs 30,508.47). D-16 reads
    her "For Tata AIG, it will be the Tata AIG line" as covering GPA. That is
    a READING, not her words. NO SILENT WRONG PAYOUT: it holds until she
    confirms. The confirming question went to her 2026-08-14 by WhatsApp.
  * `B6366274` Care Health "Asia" (Rs 834.00). D-17 says it is TRAVEL, not
    SME. Moving a policy between product lines is a different act.

USAGE:
    .venv\\Scripts\\python scripts\\sme_subline_apply.py            # dry run
    .venv\\Scripts\\python scripts\\sme_subline_apply.py --apply
"""
import argparse
import os
import sys
import traceback
from datetime import date
from decimal import Decimal

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'backend'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'concord.settings')
if os.environ.get('DATABASE_URL') and not os.environ.get(
        'CONCORD_SECRET_KEY'):
    os.environ['CONCORD_SECRET_KEY'] = 'sme-subline-act-throwaway'
    print('Note: supplied a throwaway CONCORD_SECRET_KEY for this local '
          'command (it signs nothing here).', flush=True)

import django                                              # noqa: E402
django.setup()

from django.db import transaction                          # noqa: E402
from core import (calc_runs, db_target, grid_membership,    # noqa: E402
                  models, payouts)

CYCLE = date(2026, 7, 1)
S = models.ProductLine.SME
TABLE = 'sme_sub_line_map'
NOTE = ('Pooja 2026-08-14 SME answers (D-15..D-19); Tanish seam (a)+(c) go '
        'the same day.')

# source_key is the policy's INSURER string; the discriminator is the
# type_of_policy product attribute. This ordering is forced, not chosen:
# rate_resolver._membership_lookup matches match_attrs against
# product_attributes ONLY, and the insurer is a plain Policy field - so a
# table keyed the other way round could not say "Group Mediclaim, but only
# for Tata AIG" and would wrongly price HDFC (row 21) and everyone else
# (row 19).
TATA = 'Tata AIG General Insurance Company Limited'
ICICI = 'ICICI Lombard General Insurance Company Limited'
INDUSIND = 'IndusInd General Insurance'
CARE = 'Care Health Insurance Ltd'

SUB_LINE_ENTRIES = [
    # (insurer, type_of_policy, sub_line token, why)
    (TATA, 'Group Mediclaim', 'TATA_AIG_GMC',
     'D-16 verbatim: "For Tata AIG, it will be the Tata AIG line."'),
    (TATA, 'Fire Insurance', 'FIRE_PREFERRED_REFERRED',
     'D-15: Preferred unless flagged; neither plan_type nor remark is '
     'flagged on any July Fire policy.'),
    (ICICI, 'Professional Indemnity', 'LIABILITY_ALL',
     'The 2026-08-12 mail said we would map this ourselves; she did not '
     'object.'),
    (ICICI, 'Fire Insurance', 'FIRE_PREFERRED_REFERRED', 'D-15.'),
    (INDUSIND, 'Fire Insurance', 'FIRE_PREFERRED_REFERRED', 'D-15.'),
    (INDUSIND, 'Burglary Insurance', 'BURGLARY',
     'The 2026-08-12 mail said we would map this ourselves; she did not '
     'object.'),
]

CATEGORY_ENTRIES = [
    (INDUSIND, 'CAT_A', 'D-18 verbatim: "It will come under Cat A."'),
    (CARE, 'CAT_A', 'D-18 verbatim: "It will come under Cat A."'),
]

HELD_ON_PURPOSE = {
    '0239922493': 'GPA line is an INFERENCE (D-16) - awaiting Pooja',
    'B6366274': 'TRAVEL, not SME (D-17) - a product move, separate act',
}


def say(msg=''):
    print(msg, flush=True)


def money(v):
    return '-' if v is None else str(v)


def sme_snapshot():
    """Every SME policy in the cycle with its record's money + status."""
    out = []
    for p in (models.Policy.objects
              .filter(ingestion_batch__cycle_month=CYCLE, product=S)
              .select_related('partner').order_by('policy_no')):
        try:
            cr = p.commission_record
        except models.CommissionRecord.DoesNotExist:
            cr = None
        out.append({
            'policy_no': p.policy_no,
            'partner': p.partner.name,
            'insurer': p.insurer,
            'type_of_policy': (p.product_attributes or {}).get(
                'type_of_policy'),
            'premium': p.net_premium,
            'status': cr.status if cr else 'NO RECORD',
            'rate': cr.rate_used if cr else None,
            'net': cr.net_payable if cr else None,
            'hold': (cr.hold_reason or '') if cr else '',
        })
    return out


def show(rows, title):
    say('')
    say(title)
    say('  %-24s %-30s %-24s %10s %-11s %8s %11s'
        % ('policy', 'partner', 'type of policy', 'premium', 'status',
           'rate', 'net'))
    for r in rows:
        say('  %-24s %-30s %-24s %10s %-11s %8s %11s'
            % (r['policy_no'][:24], r['partner'][:30],
               str(r['type_of_policy'])[:24], r['premium'], r['status'],
               money(r['rate']), money(r['net'])))


def cycle_net():
    total = Decimal('0')
    for r in payouts.scope_for_cycle(CYCLE):
        if (payouts.display_status(r) in ('reconciled', 'calculated')
                and r.net_payable is not None):
            total += r.net_payable
    return total


def step_dimension(actor):
    """Flip SME.sub_line from EXACT/sme_sub_line to MEMBERSHIP/the table.

    RateDimension has no effective_month or is_archived - it is a plain
    per-product catalog row, so this is an in-place update, audited by hand
    (persist_draft is its only other writer and that runs on a grid reload).
    Blast radius is SME alone, and every SME policy currently resolves
    NOTHING, so nothing that works today can regress.
    """
    say('')
    say('[1] DIMENSION  SME.sub_line')
    dim = models.RateDimension.objects.filter(product=S,
                                              name='sub_line').first()
    if dim is None:
        raise SystemExit('no RateDimension(SME, sub_line) - refusing to '
                         'invent one; the grid books have never loaded.')
    before = {'match_kind': dim.match_kind, 'source_ref': dim.source_ref}
    say('    before: match_kind=%s source_ref=%s'
        % (dim.match_kind, dim.source_ref))
    if (dim.match_kind == models.DimensionMatchKind.MEMBERSHIP
            and dim.source_ref == TABLE):
        say('    already wired - nothing to do')
        return dim, False
    for token in sorted({e[2] for e in SUB_LINE_ENTRIES}):
        if token not in (dim.token_vocabulary or []):
            raise SystemExit(
                'token %r is not in the dimension vocabulary - refusing to '
                'write a mapping the resolver would reject.' % token)
    say('    all %d target tokens are already in the dimension vocabulary'
        % len({e[2] for e in SUB_LINE_ENTRIES}))
    dim.match_kind = models.DimensionMatchKind.MEMBERSHIP
    dim.source_ref = TABLE
    dim.save(update_fields=['match_kind', 'source_ref'])
    models.AuditLog.objects.create(
        actor=actor, action='RATE_DIMENSION_REWIRED',
        entity_type='RateDimension', entity_id=str(dim.pk),
        before_values=before,
        after_values={'match_kind': str(dim.match_kind),
                      'source_ref': dim.source_ref, 'note': NOTE[:200]})
    say('    after : match_kind=%s source_ref=%s  (audited)'
        % (dim.match_kind, dim.source_ref))
    return dim, True


def step_table(actor):
    say('')
    say('[2] MAPPING TABLE  %s' % TABLE)
    live = models.MembershipTable.objects.filter(
        product=S, name=TABLE, effective_month=CYCLE,
        is_archived=False).first()
    if live is not None:
        say('    already exists (id %s) - reusing' % live.pk)
        return live
    table = grid_membership.create_mapping_table(
        S, TABLE, 'insurer', CYCLE, actor=actor, note=NOTE)
    say('    created id=%s source_field=%r effective=%s'
        % (table.pk, table.source_field, table.effective_month))
    return table


def step_entries(actor):
    say('')
    say('[3] SUB-LINE ENTRIES  (source_key = insurer, discriminated on '
        'type_of_policy)')
    for insurer, top, token, why in SUB_LINE_ENTRIES:
        res = grid_membership.add_alias(
            S, TABLE, insurer, token, CYCLE, actor=actor,
            note='%s %s' % (NOTE, why),
            match_attrs={'type_of_policy': top})
        notes = getattr(res, 'notes', None) or []
        say('    %-46s + %-24s -> %s' % (insurer[:46], top[:24], token))
        for n in notes:
            say('         note: %s' % n)

    say('')
    say('[4] CATEGORY ENTRIES  sme_insurer_category')
    for insurer, cat, why in CATEGORY_ENTRIES:
        res = grid_membership.add_alias(
            S, 'sme_insurer_category', insurer, cat, CYCLE, actor=actor,
            note='%s %s' % (NOTE, why))
        notes = getattr(res, 'notes', None) or []
        say('    %-46s -> %s' % (insurer[:46], cat))
        for n in notes:
            say('         note: %s' % n)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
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

    before_rows = sme_snapshot()
    before_net = cycle_net()
    show(before_rows, 'BEFORE')
    say('')
    say('  cycle net payable BEFORE: %s' % before_net)

    rc = 0
    try:
        with transaction.atomic():
            step_dimension(actor)
            step_table(actor)
            step_entries(actor)

            say('')
            say('[5] RE-RUN THE CYCLE  calc_runs.run_cycle(%s)' % CYCLE)
            summary = calc_runs.run_cycle(
                CYCLE, actor=actor,
                note='SME sub-line mapping applied (D-15..D-19).')
            d = summary.as_dict() if hasattr(summary, 'as_dict') else {}
            for k in sorted(d):
                if isinstance(d[k], (int, str)):
                    say('    %-24s %s' % (k, d[k]))

            after_rows = sme_snapshot()
            after_net = cycle_net()
            show(after_rows, 'AFTER')
            say('')
            say('  cycle net payable AFTER : %s' % after_net)
            say('  DELTA                   : %s' % (after_net - before_net))

            say('')
            say('VERDICT PER POLICY')
            bmap = {r['policy_no']: r for r in before_rows}
            moved = held = 0
            for r in after_rows:
                b = bmap.get(r['policy_no'], {})
                changed = (b.get('status'), b.get('net')) != (r['status'],
                                                              r['net'])
                if r['policy_no'] in HELD_ON_PURPOSE:
                    ok = r['status'] == models.CommissionStatus.HOLD
                    held += 1 if ok else 0
                    say('  %-24s %s  (%s)'
                        % (r['policy_no'][:24],
                           'STILL HELD as intended' if ok
                           else '*** UNEXPECTEDLY MOVED ***',
                           HELD_ON_PURPOSE[r['policy_no']]))
                    if not ok:
                        rc = 1
                elif changed:
                    moved += 1
                    say('  %-24s %s -> %s   rate=%s net=%s'
                        % (r['policy_no'][:24], b.get('status'), r['status'],
                           money(r['rate']), money(r['net'])))
                else:
                    say('  %-24s unchanged (%s)  %s'
                        % (r['policy_no'][:24], r['status'],
                           r['hold'][:80]))
            say('')
            say('  %d policies moved, %d held on purpose' % (moved, held))

            if not opts.apply:
                transaction.set_rollback(True)
                say('')
                say('DRY RUN COMPLETE - the transaction is being rolled '
                    'back. Nothing above was kept.')
    except SystemExit:
        raise
    except Exception:                                     # noqa: BLE001
        say('')
        say('ABORTED - nothing was written:')
        traceback.print_exc()
        rc = 1
    return rc


if __name__ == '__main__':
    raise SystemExit(main())
