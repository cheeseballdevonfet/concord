"""s91: switch a partner's payability on or off (DRY-RUN by default).

WHY THIS COMMAND EXISTS. core.inhouse_entities stops an in-house name being
CREATED or ALIASED, but it cannot touch a master row that already exists -
and one does: 'BeyondSure Private Limited' (code SIBL) is an ordinary payable
partner carrying 18 consolidated June policies, while the client confirmed in
writing (2026-08-11, mail item 14) that its book earns no referral. This is
the audited, reversible way to say so.

DISCIPLINE (mirrors map_grid_names / ensure_source_template):
  - DRY-RUN unless --apply: prints exactly what WOULD change, plus the
    money already attached to the partner, and writes nothing;
  - switching OFF requires --reason; switching ON clears it;
  - a no-op prints "no change" and writes nothing (no audit noise);
  - every flip is audited BOTH ways (partner_payable_changed) with
    before -> after, so the decision and its reversal are equally on record;
  - --actor attributes the audit row to a real user.

Reporting and reconciliation are deliberately NOT gated by this flag: the
partner's policies must stay visible and keep reconciling, or "not paid"
silently becomes "disappeared". Only the MINT point (calc_runs) and the PAY
point (invoices.generate_batch) refuse.

Usage:
  manage.py set_partner_payable --list
  manage.py set_partner_payable --partner-code SIBL --off \
      --reason "In-house: BeyondSure's own book (Pooja 2026-08-11 item 14)" \
      [--apply] [--actor admin]
  manage.py set_partner_payable --partner-code SIBL --on --apply
"""
from django.core.management.base import BaseCommand, CommandError

from core import db_target, models, partners


class Command(BaseCommand):
    help = ('s91: mark a partner non-payable (or payable again), audited '
            'and reversible. Dry-run unless --apply.')

    def add_arguments(self, parser):
        parser.add_argument('--partner-code', default='',
                            help='Canonical partner_code (preferred - it is '
                                 'the stable business key).')
        parser.add_argument('--partner-id', default='',
                            help='Master row id, when the code is NULL.')
        parser.add_argument('--list', action='store_true',
                            help='Print every NON-payable partner and exit '
                                 '(writes nothing).')
        group = parser.add_mutually_exclusive_group()
        group.add_argument('--off', action='store_true',
                           help='Mark NON-payable (requires --reason).')
        group.add_argument('--on', action='store_true',
                           help='Mark payable again (clears the reason).')
        parser.add_argument('--reason', default='',
                            help='WHY, required with --off. Quoted verbatim '
                                 'by every skip and refusal message.')
        parser.add_argument('--apply', action='store_true',
                            help='Write it (default: dry-run).')
        parser.add_argument('--actor', default='',
                            help='Username to attribute the audit row to.')

    def handle(self, *args, **options):
        # AUD-P6-006 (s107 follow-on 51): say WHICH database before
        # anything else, dry-run included - a dry-run against the
        # wrong one is still wrong.
        db_target.print_banner(self.stdout.write)
        if options['list']:
            rows = models.Partner.objects.filter(
                is_payable=False).order_by('name')
            if not rows:
                self.stdout.write('No non-payable partners. Every partner in '
                                  'the master can earn commission.')
                return
            self.stdout.write('%d NON-PAYABLE partner(s):' % len(rows))
            for p in rows:
                self.stdout.write('  id=%-4s %-46s code=%-10s'
                                  % (p.pk, p.name, p.partner_code))
                self.stdout.write('      reason: %s'
                                  % (p.non_payable_reason or '(none)'))
            return

        if not options['off'] and not options['on']:
            raise CommandError('Pass --off or --on (or --list). Refusing to '
                               'guess which way you meant.')

        partner = self._resolve(options)
        want_payable = bool(options['on'])
        reason = options['reason'].strip()

        if not want_payable and not reason:
            raise CommandError(
                'A --reason is REQUIRED to mark a partner non-payable. '
                'Whoever later finds these rows skipped needs to know why '
                'without reading a commit log.')

        actor = None
        if options['actor']:
            actor = models.User.objects.filter(
                username=options['actor']).first()
            if actor is None:
                raise CommandError('--actor %r: no such user.'
                                   % options['actor'])

        mode = 'APPLY' if options['apply'] else 'DRY-RUN'
        self.stdout.write('%s: partner id=%s %r (code %s)'
                          % (mode, partner.pk, partner.name,
                             partner.partner_code))
        self.stdout.write('  is_payable  %s -> %s'
                          % (partner.is_payable, want_payable))
        if partner.non_payable_reason or reason:
            self.stdout.write('  reason      %r -> %r'
                              % (partner.non_payable_reason,
                                 reason if not want_payable else ''))

        # The exposure is printed in the DRY RUN, where it can still change
        # the operator's mind - not only after the write.
        exposure = partners._payability_exposure(partner)
        if exposure and not want_payable:
            self.stdout.write(self.style.WARNING('  NOTE %s' % exposure))

        policies = models.Policy.objects.filter(partner=partner).count()
        self.stdout.write('  policies attached: %d (these keep ingesting and '
                          'reporting either way - only calculation and '
                          'payout are gated)' % policies)

        if not options['apply']:
            self.stdout.write(self.style.SUCCESS(
                'Dry-run: nothing written. Re-run with --apply.'))
            return

        result = partners.set_payable(partner, want_payable, reason=reason,
                                      actor=actor)
        if not result['changed']:
            self.stdout.write(self.style.SUCCESS(
                'no change - the partner is already in that state. Nothing '
                'written, no audit row.'))
            return
        self.stdout.write(self.style.SUCCESS(
            'Applied: %r is now %s, audited (partner_payable_changed).'
            % (partner.name,
               'PAYABLE' if want_payable else 'NON-PAYABLE')))

    def _resolve(self, options):
        code = options['partner_code'].strip()
        pid = options['partner_id'].strip()
        if bool(code) == bool(pid):
            raise CommandError('Pass exactly one of --partner-code / '
                               '--partner-id.')
        if code:
            partner = models.Partner.objects.filter(partner_code=code).first()
            if partner is None:
                raise CommandError('No partner with code %r.' % code)
            return partner
        if not pid.isdigit():
            raise CommandError('--partner-id %r is not a number.' % pid)
        partner = models.Partner.objects.filter(pk=int(pid)).first()
        if partner is None:
            raise CommandError('No partner with id %s.' % pid)
        return partner
