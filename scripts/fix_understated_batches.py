"""Pay the Rs 4,248.28 the SME act left stranded in three STAGED batches.

Tanish, 2026-08-14: "i say we fix it if we can". We can.

**A CORRECTION FIRST.** `scripts/finish_july_cycle.py` and its WORKLOG entry
both state that these three batches "cannot be fixed by this platform today"
and that the only route was an unbuilt supplementary run. **That was wrong.**
I read `regenerate_block`, saw it refuse, and stopped there instead of asking
what the codebase offers INSTEAD of a re-generate. `invoices.withdraw_batch`
(invoices.py:1617) exists and was built for precisely this dead end - its own
docstring says "this is the door". The refusal I hit was a signpost, not a
wall, and I reported the wall.

THE PROBLEM. The SME sub-line mapping landed AFTER ten batches were staged, so
three of them are footed on figures that no longer match the sheet. PAY-1
flagged all three unprompted, with exact arithmetic:

    Bluegrid Financial Services LLP   1,939.44 -> 5,478.42   (+3,538.98)
    Prithvi Money IMF Pvt. Ltd        1,421.70 -> 1,777.10   (+  355.40)
    Param Investopedia Private Ltd      908.58 -> 1,262.48   (+  353.90)
                                                   TOTAL      +4,248.28

THE ROUTE: withdraw (STAGED -> GENERATED) -> re-generate -> re-stage. Each
step is an existing audited service; this script sequences them and checks the
result. `withdraw_batch` refuses on its own if a ledger settlement stands
against the batch, so the "money already moved" case cannot slip through.

WHAT THE PLATFORM CANNOT KNOW, quoted from withdraw_batch's docstring:
"staging dispatches nothing (seam (b)), so an advice leaves this building only
when a human emails it. If that has happened, the partner is holding the old
figures and withdrawing does not recall them." These three were staged by the
2026-08-14 rehearsal a couple of hours before this act and nothing has been
sent from this project all session - but that is a HUMAN fact, not a
detectable one, so the script states it and asks for --sent-nothing rather
than assuming it.

SCOPE, and it is narrow ON PURPOSE. Only batches that are ALL of: STAGED, in
drift, and UNDERSTATED (live figure HIGHER than the footed one). A REDUCTION
is never corrected by a script - on this cycle the only one is XLNC, whose
shortfall comes from the SYNTHETIC rehearsal MIS, and baking that into a real
advice is exactly the silent wrong payout this project exists to prevent.

USAGE:
    .venv\\Scripts\\python scripts\\fix_understated_batches.py                  # dry run
    .venv\\Scripts\\python scripts\\fix_understated_batches.py --apply --sent-nothing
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
    os.environ['CONCORD_SECRET_KEY'] = 'fix-understated-act-throwaway'
    print('Note: supplied a throwaway CONCORD_SECRET_KEY for this local '
          'command (it signs nothing here).', flush=True)

import django                                              # noqa: E402
django.setup()

from django.db import transaction                          # noqa: E402
from core import (db_target, invoices, models,             # noqa: E402
                  payout_holds, payouts)

CYCLE = date(2026, 7, 1)
ACTOR_NAME = 'e2e.release'


def say(m=''):
    print(m, flush=True)


def payable_records():
    out = []
    for r in payouts.scope_for_cycle(CYCLE):
        if (payouts.display_status(r) in ('reconciled', 'calculated')
                and r.net_payable is not None):
            out.append(r)
    return out


def live_totals():
    """Per-partner live net on the E7 CONTRIBUTION basis - the same basis the
    batch is footed on. Summing record.net_payable instead is wrong and made
    every 50/50 partner read as understated by exactly 2x."""
    records = payable_records()
    plan, _blocked = payout_holds.plans_for_scope(CYCLE, records, records)
    totals = {}
    for r in records:
        got = payout_holds.contribution(r, plan)
        pid = r.policy.partner_id
        totals[pid] = totals.get(pid, Decimal('0')) + (got['net']
                                                       or Decimal('0'))
    return totals


def targets():
    """STAGED + in drift + UNDERSTATED. Everything else is left alone."""
    totals = live_totals()
    picked, skipped = [], []
    idx = invoices.build_index(CYCLE)
    for row in (idx['rows'] if isinstance(idx, dict) else idx):
        pid = row['partner_id']
        name = str(row.get('partner'))
        bid = row.get('batch_id')
        why = row.get('drift_reason')
        if bid is None or not why:
            continue
        batch = models.PayoutBatch.objects.filter(pk=bid).first()
        footed = Decimal(str(row.get('net_payable') or 0))
        live = totals.get(pid, Decimal('0'))
        status = batch.status if batch else '?'
        if live < footed:
            skipped.append((name, bid, status, footed, live,
                            'REDUCTION - a script never applies one; on this '
                            'cycle the cause is the SYNTHETIC rehearsal MIS'))
        elif status != models.PayoutBatchStatus.STAGED:
            skipped.append((name, bid, status, footed, live,
                            'not STAGED - withdraw_batch only accepts a '
                            'staged batch'))
        else:
            picked.append((pid, name, bid, footed, live))
    return sorted(picked, key=lambda t: -(t[4] - t[3])), skipped


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--apply', action='store_true',
                    help='Commit. Without it everything rolls back.')
    ap.add_argument('--sent-nothing', action='store_true',
                    help='Assert that NONE of these advices has been emailed '
                         'to its partner. The platform cannot detect this '
                         '(seam (b)); a human must say so.')
    opts = ap.parse_args()

    db_target.print_banner(say)
    say('MODE: %s' % ('APPLY (writing)' if opts.apply
                      else 'DRY RUN (everything rolls back at the end)'))

    actor = models.User.objects.filter(username=ACTOR_NAME).first()
    say('ACTOR: %s' % (actor.username if actor else '(none)'))

    picked, skipped = targets()

    say('')
    say('LEFT ALONE:')
    for name, bid, status, footed, live, why in skipped:
        say('    %-42s batch=%-4s %-10s footed %-11s live %-11s'
            % (name[:42], bid, status, footed, live))
        say('        %s' % why)
    if not skipped:
        say('    (none)')

    say('')
    say('TO CORRECT  (STAGED + in drift + understated):')
    total = Decimal('0')
    for pid, name, bid, footed, live in picked:
        total += live - footed
        say('    %-42s batch=%-4s footed %-11s live %-11s (+%s)'
            % (name[:42], bid, footed, live, live - footed))
    if not picked:
        say('    (none) - nothing to do.')
        return 0
    say('    ------------------------------------------------------------')
    say('    stranded and recoverable: %s' % total)

    if opts.apply and not opts.sent_nothing:
        say('')
        say('REFUSING TO APPLY. withdraw_batch cannot detect whether an advice')
        say('was already emailed - staging dispatches nothing, so only a human')
        say('knows. If ANY of the advices above has gone to its partner, that')
        say('partner is holding the old figure and a withdraw does NOT recall')
        say('it; a corrected document has to be sent with an explanation.')
        say('')
        say('Re-run with --sent-nothing to assert that none has been sent.')
        return 2

    rc = 0
    try:
        with transaction.atomic():
            for pid, name, bid, footed, live in picked:
                say('')
                say('--- %s (batch %s) ---' % (name, bid))
                invoices.withdraw_batch(CYCLE, pid, actor=actor)
                say('    withdrawn  STAGED -> GENERATED')

                detail = invoices.generate_batch(CYCLE, pid, actor=actor)
                net = (detail.get('net') or {}).get('net_payable')
                say('    regenerated batch=%s net=%s'
                    % (detail.get('batch_id'), net))

                if Decimal(str(net)) != live:
                    rc = 1
                    say('    *** MISMATCH: re-footed %s but the live figure '
                        'is %s ***' % (net, live))
                    continue

                invoices.stage_batch(CYCLE, pid, actor=actor)
                say('    re-staged  net=%s  (+%s vs before)'
                    % (net, live - footed))

            say('')
            say('THE SHEET AFTER')
            idx = invoices.build_index(CYCLE)
            rows = idx['rows'] if isinstance(idx, dict) else idx
            tot = Decimal('0')
            stale = 0
            for r in sorted(rows, key=lambda x: str(x.get('partner'))):
                n = Decimal(str(r.get('net_payable') or 0))
                tot += n
                if r.get('drift_reason'):
                    stale += 1
                if n:
                    say('    %-44s %-12s %s'
                        % (str(r.get('partner'))[:44], n,
                           'STALE' if r.get('drift_reason') else ''))
            say('')
            say('    advisory total: %s   rows still stale: %d' % (tot, stale))

            if not opts.apply:
                transaction.set_rollback(True)
                say('')
                say('DRY RUN COMPLETE - rolled back. Nothing above was kept.')
    except Exception:                                         # noqa: BLE001
        say('')
        say('ABORTED - nothing was written:')
        traceback.print_exc()
        rc = 1
    return rc


if __name__ == '__main__':
    raise SystemExit(main())
