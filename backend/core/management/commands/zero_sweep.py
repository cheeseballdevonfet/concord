"""zero_sweep - list every policy in a cycle that computed a ZERO payout
(W-1, BUILDABLE-NOW sprint).

The same findings the Reports & MIS "Zero-Payout Sweep" screen shows, off the
SAME service (core.zero_sweep), for a run week that may be driven from the
command line. READ-ONLY: it prints, it writes nothing, it recomputes nothing,
and engine.py is never imported (seam (a) untouched).

WHY IT MATTERS: a zero rate pays nothing and raises NO hold - status
CALCULATED, full money set, no reason. It is the only failure shape that
looks finished. Show this list to finance BEFORE any approval; a zero
finance confirms is fine, a zero nobody looked at is the failure mode.

Run:
  .venv\\Scripts\\python backend\\manage.py zero_sweep 2026-07
  .venv\\Scripts\\python backend\\manage.py zero_sweep 2026-07 --unexplained
"""
from datetime import datetime

from django.core.management.base import BaseCommand, CommandError

from core import zero_sweep


def parse_cycle(value):
    """'YYYY-MM' -> the first-of-month date every payout surface scopes on."""
    try:
        return datetime.strptime(value.strip(), '%Y-%m').date()
    except (AttributeError, ValueError):
        raise CommandError('Cycle must be YYYY-MM (e.g. 2026-07), got %r.'
                           % value)


class Command(BaseCommand):
    help = ('List every policy in a cycle whose payout computed to zero on a '
            'non-zero premium. Read-only.')

    def add_arguments(self, parser):
        parser.add_argument('cycle', help='Payout cycle as YYYY-MM.')
        parser.add_argument(
            '--unexplained', action='store_true',
            help='Show only findings with NO recorded reason (hide the '
                 'deliberate code-change NILs).')

    def handle(self, *args, **opts):
        cycle = parse_cycle(opts['cycle'])
        result = zero_sweep.sweep_cycle(cycle)
        rows = result['rows']
        if opts['unexplained']:
            rows = [r for r in rows if not r['explained']]
        totals = result['totals']

        self.stdout.write('ZERO-PAYOUT SWEEP - cycle %s' % cycle)
        self.stdout.write('-' * 78)
        if not rows:
            self.stdout.write(
                'No zero-payout policies. Every policy with a premium '
                'computed a payout, or is on HOLD and surfaced elsewhere.')
            return

        for r in rows:
            self.stdout.write(
                '%-18s %-22s %-10s premium %14s  rate %8s  payout %10s'
                % (r['policy_no'][:18], r['partner'][:22], r['product'],
                   r['net_premium'], r['rate_used'], r['net_payable']))
            self.stdout.write('    %s%s'
                              % ('EXPLAINED - ' if r['explained'] else '',
                                 r['provenance']))

        self.stdout.write('-' * 78)
        self.stdout.write(
            '%d finding(s): %d UNEXPLAINED, %d explained by rule.'
            % (totals['policies'], totals['unexplained'],
               totals['explained']))
        self.stdout.write(
            'Net premium that earned nothing: Rs %s (unexplained: Rs %s).'
            % (totals['net_premium'], totals['net_premium_unexplained']))
        if totals['unexplained']:
            self.stdout.write(self.style.WARNING(
                'Confirm every UNEXPLAINED finding with finance before any '
                'approval - a zero rate pays nothing without raising a '
                'hold.'))
