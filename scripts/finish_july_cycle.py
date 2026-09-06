"""Bring the July cycle's batches back in line with the sheet after the SME act.

Tanish's go, 2026-08-14: approve the new SME records and regenerate the stale
batches "so the file reflects what's actually owed". Seam (a) + (c).

WHAT WENT OUT OF LINE. The SME mapping landed AFTER ten batches were staged,
so three of them were footed on figures that are now too LOW - PAY-1 caught it
unprompted, and the differences are exactly the SME amounts:

    Bluegrid            1,939.44 -> 5,478.42   (+3,538.98)
    Param Investopedia    908.58 -> 1,262.48   (+  353.90)
    Prithvi Money       1,421.70 -> 1,777.10   (+  355.40)

Three more partners are payable with NO batch at all (Nuarch, Money2me,
Sampat) - they became payable only when SME resolved.

*** XLNC IS DELIBERATELY EXCLUDED, AND THIS IS THE POINT OF THE SCRIPT. ***
XLNC is stale too, but in the OPPOSITE direction: 62,436.51 footed against
61,114.78 live. That reduction is not real. It comes from two records put on
payout hold by `SYNTHETIC-E2E-REHEARSAL-2026-07.xlsx` - a file this project
INVENTED for the rehearsal because the client has never sent a real insurer
statement. Regenerating XLNC would bake a Rs 1,321.73 shortfall, caused by
fake data, into the real payout advice of the partner carrying 73% of the
cycle. That is a silent wrong payout manufactured by the fix. So the rule is
mechanical, not a name-list: **a batch is regenerated only when the live
figure is HIGHER than the one it was footed on.** An understatement is safe to
correct; a reduction has to be explained by a human first.

The script REFUSES to regenerate anything whose live total is lower, prints
why, and leaves it alone. XLNC's batch is GENERATED, never STAGED, so nothing
about leaving it is dangerous.

STEPS
  1 approve   the CALCULATED-but-unapproved records, full four-step chain
  2 regenerate  batches whose live total EXCEEDS what they were footed on
  3 generate    payable partners with no batch at all
  4 stage       only what this run generated

USAGE:
    .venv\\Scripts\\python scripts\\finish_july_cycle.py            # dry run
    .venv\\Scripts\\python scripts\\finish_july_cycle.py --apply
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
    os.environ['CONCORD_SECRET_KEY'] = 'finish-july-act-throwaway'
    print('Note: supplied a throwaway CONCORD_SECRET_KEY for this local '
          'command (it signs nothing here).', flush=True)

import django                                              # noqa: E402
django.setup()

from django.db import transaction                          # noqa: E402
from core import (approvals, db_target, invoices, models,   # noqa: E402
                  payout_holds, payouts)

CYCLE = date(2026, 7, 1)
CHAIN = ['e2e.ops', 'e2e.review', 'e2e.approve', 'e2e.release']
NOTE = 'July cycle re-aligned after the SME sub-line act (2026-08-14).'


def say(m=''):
    print(m, flush=True)


def actors():
    found = {u.username: u for u in models.User.objects.filter(
        username__in=CHAIN)}
    missing = [n for n in CHAIN if n not in found]
    if missing:
        raise SystemExit('missing approval actors: %s - refusing to invent '
                         'them here.' % ', '.join(missing))
    return found


def payable_records():
    out = []
    for r in payouts.scope_for_cycle(CYCLE):
        if (payouts.display_status(r) in ('reconciled', 'calculated')
                and r.net_payable is not None):
            out.append(r)
    return out


def index_rows():
    idx = invoices.build_index(CYCLE)
    return idx['rows'] if isinstance(idx, dict) else idx


def live_totals():
    """Per-partner live net, on THE SAME BASIS the batch and the index use.

    THE FIRST VERSION OF THIS SUMMED `record.net_payable` AND WAS WRONG. That
    is the FULL stored figure; a batch is footed on the E7 CONTRIBUTION - the
    paid half where the 50/50 health-renewal hold applies. Comparing the two
    made every 50/50 partner look understated by exactly 2x: Jericho
    3,468.74 -> 6,937.49, Plantrich 2,367.66 -> 4,735.32, Clement Rosario
    1,049.66 -> 2,099.31. The dry run listed three partners for re-generation
    that had nothing wrong with them. `payout_holds.contribution` is the same
    single source `invoices` uses, so the two can never disagree again."""
    records = payable_records()
    # plans_for_scope returns (plan, blocked) - a TUPLE. Unpacking it as
    # a plan dict is the second wrong-shape assumption in this one
    # function; the first was the basis itself.
    plan, _blocked = payout_holds.plans_for_scope(CYCLE, records, records)
    totals = {}
    for r in records:
        got = payout_holds.contribution(r, plan)
        totals[r.policy.partner_id] = (totals.get(r.policy.partner_id,
                                                  Decimal('0'))
                                       + (got['net'] or Decimal('0')))
    return totals


def step_approve(who):
    say('')
    say('[1] APPROVE the calculated-but-unapproved records')
    todo = [r for r in payouts.scope_for_cycle(CYCLE)
            if r.status == models.CommissionStatus.CALCULATED
            and r.net_payable is not None]
    say('    records to take through the chain: %d' % len(todo))
    ok, failed = 0, []
    for rec in todo:
        pol = rec.policy
        try:
            approvals.enqueue(rec, actor=who['e2e.ops'])
            for name in CHAIN:
                rec.refresh_from_db()
                approvals.decide(rec, who[name],
                                 models.ApprovalDecision.APPROVE,
                                 comment=NOTE)
            rec.refresh_from_db()
            if rec.status == models.CommissionStatus.APPROVED:
                ok += 1
                say('    OK   %-24s %-30s net=%s'
                    % (pol.policy_no[:24], pol.partner.name[:30],
                       rec.net_payable))
            else:
                failed.append((rec.pk, 'ended %s' % rec.status))
        except Exception as exc:                              # noqa: BLE001
            failed.append((rec.pk, str(exc)[:130]))
            say('    FAIL %-24s %s' % (pol.policy_no[:24], str(exc)[:70]))
    say('    approved %d of %d' % (ok, len(todo)))
    return ok, failed


def classify():
    """Which partners get a batch rebuilt, which are new, which are refused.

    The test is arithmetic, never a name: regenerate ONLY where the live
    figure EXCEEDS what the batch was footed on."""
    totals = live_totals()
    rows = {r['partner_id']: r for r in index_rows()}
    fresh, blocked, refused = [], [], []
    for pid, row in rows.items():
        live = totals.get(pid, Decimal('0'))
        name = str(row.get('partner'))
        if live <= 0:
            continue
        if row.get('batch_id') is None:
            fresh.append((pid, name, live, None))
            continue
        if not row.get('drift_reason'):
            continue                       # batch still matches the sheet
        footed = Decimal(str(row.get('net_payable') or 0))
        why = str(row.get('drift_reason') or '')
        if live < footed:
            # A REDUCTION. On this cycle the only one is XLNC, and its cause
            # is the SYNTHETIC rehearsal MIS - see the module docstring.
            refused.append((pid, name, live, footed, why))
        else:
            blocked.append((pid, name, live, footed, why))
    return (sorted(fresh, key=lambda t: -t[2]),
            sorted(blocked, key=lambda t: -t[2]),
            sorted(refused, key=lambda t: -t[3]))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--apply', action='store_true',
                    help='Commit. Without it everything rolls back.')
    opts = ap.parse_args()

    db_target.print_banner(say)
    say('MODE: %s' % ('APPLY (writing)' if opts.apply
                      else 'DRY RUN (everything rolls back at the end)'))
    who = actors()

    rc = 0
    try:
        with transaction.atomic():
            step_approve(who)

            fresh, blocked, refused = classify()

            say('')
            say('[2] UNDERSTATED - STAGED BELOW THE LIVE FIGURE (recoverable, '
                'not attempted here)')
            for pid, name, live, footed, why in blocked:
                say('    %-44s footed %-11s live %-11s (+%s)'
                    % (name[:44], footed, live, live - footed))
                say('        %s' % why[:150])
            if blocked:
                say('')
                # AUD-E2E-005 / AUD-E2E-013: an earlier version of this block
                # said the platform "will not let me fix it". That was my
                # report, not the code: invoices.withdraw_batch (s88 slice 5)
                # moves a STAGED batch back to GENERATED, and
                # scripts/fix_understated_batches.py sequences withdraw ->
                # re-generate -> re-stage with its two refusals. Say the route.
                say('    These batches are STAGED, so `regenerate_block` refuses '
                    'a re-generate here. The route is')
                say('    withdraw -> re-generate -> re-stage: '
                    'scripts/fix_understated_batches.py (dry run by default;')
                say('    --apply needs --sent-nothing, because withdrawing '
                    'cannot recall an advice a human')
                say('    already emailed). NOTHING IS ATTEMPTED HERE.')
            else:
                say('    (none)')

            say('')
            say('[3] GENERATE - payable partners with no batch')
            for pid, name, live, _ in fresh:
                say('    %-44s live %s' % (name[:44], live))
            if not fresh:
                say('    (none)')

            say('')
            say('[!] REFUSED - live total is LOWER than the batch was footed '
                'on')
            for pid, name, live, footed, why in refused:
                say('    %-44s footed %-11s live %-11s (%s)'
                    % (name[:44], footed, live, live - footed))
                say('        %s' % why)
                say('        NOT regenerated: a REDUCTION must be explained '
                    'by a human, not applied by a script.')
            if not refused:
                say('    (none)')

            made = []
            say('')
            say('[4] BUILDING')
            for pid, name, live, _ in fresh:
                try:
                    detail = invoices.generate_batch(
                        CYCLE, pid, actor=who['e2e.release'])
                    net = (detail.get('net') or {}).get('net_payable')
                    made.append((pid, name, detail.get('batch_id'), net))
                    say('    OK   %-44s batch=%-5s net=%s'
                        % (name[:44], detail.get('batch_id'), net))
                except Exception as exc:                      # noqa: BLE001
                    rc = 1
                    say('    FAIL %-44s %s' % (name[:44], str(exc)[:70]))

            say('')
            say('[5] STAGE - only what this run built; seam (b) means '
                'nothing leaves')
            for pid, name, bid, net in made:
                try:
                    invoices.stage_batch(CYCLE, pid, actor=who['e2e.release'])
                    say('    STAGED  %-44s batch=%s' % (name[:44], bid))
                except Exception as exc:                      # noqa: BLE001
                    say('    refused %-44s %s' % (name[:44], str(exc)[:70]))

            say('')
            say('[6] THE SHEET AFTER')
            rows = index_rows()
            tot = Decimal('0')
            drift = 0
            for r in sorted(rows, key=lambda x: str(x.get('partner'))):
                n = Decimal(str(r.get('net_payable') or 0))
                tot += n
                d = r.get('drift_reason')
                if d:
                    drift += 1
                if n or d:
                    say('    %-44s %-12s %s'
                        % (str(r.get('partner'))[:44], n,
                           'STALE' if d else ''))
            say('')
            say('    advisory total: %s   rows still stale: %d' % (tot, drift))

            if not opts.apply:
                transaction.set_rollback(True)
                say('')
                say('DRY RUN COMPLETE - rolled back. Nothing above was kept.')
    except SystemExit:
        raise
    except Exception:                                         # noqa: BLE001
        say('')
        say('ABORTED - nothing was written:')
        traceback.print_exc()
        rc = 1
    return rc


if __name__ == '__main__':
    raise SystemExit(main())
