"""recon_demo - a runnable end-to-end demonstration of the M4 reconciliation
engine (Sprint 3). SYNTHETIC data only (no client data, no seam touched): it
seeds a small DEMO-namespaced scenario, reconciles an insurer MIS against it,
and prints each of PROPOSAL section 6's three checks, the Pending-Payout hold
queue, carry-forward aging across a second cycle, and a reviewer release.

By default it ROLLS BACK (nothing persisted - safe to re-run any time). Pass
--keep to persist the DEMO data so you can also browse it in the Django admin
(runserver -> /admin/ -> Reconciliation runs / items).

Run: .venv\\Scripts\\python backend\\manage.py recon_demo
     .venv\\Scripts\\python backend\\manage.py recon_demo --keep
"""
from datetime import date
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from core import db_target, models, recon

INS = 'DEMO General Insurance Ltd'
PARTNER = 'DEMO Referral Partner'
JUL = date(2026, 7, 1)
AUG = date(2026, 8, 1)


def _rule(w=92):
    return '-' * w


class Command(BaseCommand):
    help = 'Runnable end-to-end demo of the M4 reconciliation engine.'

    def add_arguments(self, parser):
        parser.add_argument('--keep', action='store_true',
                            help='Persist the DEMO data for admin browsing '
                                 '(default rolls back).')

    def handle(self, *args, **options):
        db_target.print_banner(self.stdout.write)   # PAY-8
        with transaction.atomic():
            self._clear()
            self._run()
            if not options['keep']:
                transaction.set_rollback(True)
                self.stdout.write('')
                self.stdout.write('(rolled back - nothing persisted. Pass '
                                  '--keep to persist for /admin browsing.)')
            else:
                self.stdout.write('')
                self.stdout.write(self.style.SUCCESS(
                    'DEMO data persisted. runserver, then browse '
                    '/admin/core/reconciliationrun/ and '
                    '/admin/core/reconciliationitem/.'))

    # -- teardown (idempotent; DEMO-namespaced) ---------------------------
    def _clear(self):
        models.ReconciliationItem.objects.filter(
            commission_record__policy__partner__name__startswith='DEMO'
        ).delete()
        models.ReconciliationRun.objects.filter(
            original_filename__startswith='DEMO').delete()
        models.CommissionRecord.objects.filter(
            policy__partner__name__startswith='DEMO').delete()
        models.Policy.objects.filter(
            partner__name__startswith='DEMO').delete()
        models.Partner.objects.filter(name__startswith='DEMO').delete()
        models.InsurerAlias.objects.filter(
            insurer__canonical_name__startswith='DEMO').delete()
        models.Insurer.objects.filter(
            canonical_name__startswith='DEMO').delete()

    # -- the scenario -----------------------------------------------------
    def _seed_record(self, insurer, partner, policy_no, net_premium,
                     net_payable):
        pol = models.Policy.objects.create(
            policy_no=policy_no, partner=partner,
            insurer=insurer.canonical_name, insurer_ref=insurer,
            product=models.ProductLine.HEALTH, segment='',
            net_premium=Decimal(net_premium), issue_date=JUL,
            source=models.PolicySource.UPLOAD)
        np = Decimal(net_payable)
        return models.CommissionRecord.objects.create(
            policy=pol, status=models.CommissionStatus.CALCULATED,
            rate_used=Decimal('20'),
            gross_referral=np, gst_amount=Decimal('0.00'), final_referral=np,
            tds_pct=Decimal('0'), tds_amount=Decimal('0.00'), net_payable=np)

    def _run(self):
        out = self.stdout.write
        insurer = models.Insurer.objects.create(canonical_name=INS)
        partner = models.Partner.objects.create(
            name=PARTNER, partner_type=models.PartnerType.TYPE_1,
            gst_registered=False, tds_basis=models.TdsBasis.INDIVIDUAL)
        reviewer, _ = models.User.objects.get_or_create(
            username='demo_reviewer',
            defaults={'role': models.Role.FINANCE})

        # 4 policies, each a CALCULATED Master-Payout record (net_payable known)
        r_match = self._seed_record(insurer, partner, 'POL-MATCH', '10000',
                                    '1960')
        r_prem = self._seed_record(insurer, partner, 'POL-PREMISM', '20000',
                                   '3920')
        r_loss = self._seed_record(insurer, partner, 'POL-LOSS', '15000',
                                   '3000')
        r_miss = self._seed_record(insurer, partner, 'POL-MISSING', '12000',
                                   '2400')
        records = [r_match, r_prem, r_loss, r_miss]

        out('')
        out('=' * 92)
        out('  CONCORD M4 RECONCILIATION - DEMO (synthetic data; out>in basis '
            '= net_payable)')
        out('=' * 92)
        out('Master Payout (what WE computed) for cycle %s:' % JUL)
        for rec in records:
            out('  %-12s net_premium=%-8s net_payable(outgoing)=%s'
                % (rec.policy.policy_no, rec.policy.net_premium,
                   rec.net_payable))

        # The insurer MIS for July (POL-MISSING deliberately absent).
        mis = [
            self._cell('POL-MATCH', '10000', '2500'),    # clean match
            self._cell('POL-PREMISM', '19500', '6000'),  # premium differs 500
            self._cell('POL-LOSS', '15000', '2800'),     # incoming < outgoing
        ]
        out('')
        out('Insurer MIS received for %s (3 rows; POL-MISSING not reported):'
            % JUL)
        for c in mis:
            out('  %-12s premium=%-8s incoming=%s'
                % (c['policy_no'], c['premium'], c['incoming_commission']))

        # --- reconcile July ---
        run_jul = models.ReconciliationRun.objects.create(
            cycle_month=JUL, original_filename='DEMO july mis.xlsx',
            uploaded_by=reviewer)
        recon.stage_mis_run(run_jul, [(i + 2, c) for i, c in enumerate(mis)])
        report = recon.reconcile_run(run_jul, records)

        out('')
        out('RECONCILIATION (%s) - the three checks per record:' % JUL)
        out(_rule())
        out('  %-12s %-12s %-10s %-9s %-11s %s'
            % ('policy', 'premium', 'incoming', 'outgoing', 'result', 'why'))
        out(_rule())
        for rec in records:
            it = rec.reconciliations.get(run=run_jul)
            prem = ('%s/%s' % (it.insurer_premium, rec.policy.net_premium)
                    if it.insurer_premium is not None else '-/%s'
                    % rec.policy.net_premium)
            inc = it.incoming_commission if it.incoming_commission is not None \
                else '-'
            outg = it.outgoing_commission if it.outgoing_commission is not None \
                else '-'
            why = it.hold_reason or 'clean match'
            out('  %-12s %-12s %-10s %-9s %-11s %s'
                % (rec.policy.policy_no, prem, inc, outg,
                   it.match_result, why[:34]))
        out(_rule())
        out('  summary: %d matched, %d mismatch, %d not-found, %d on HOLD'
            % (report['matched'], report['mismatch'], report['not_found'],
               report['on_hold']))

        # --- hold queue ---
        self._print_queue('PENDING-PAYOUT HOLD QUEUE (after %s)' % JUL)

        # --- carry-forward to August (same problems remain) ---
        held = list(models.CommissionRecord.objects.filter(
            id__in=recon.open_hold_record_ids()))
        run_aug = models.ReconciliationRun.objects.create(
            cycle_month=AUG, original_filename='DEMO august mis.xlsx',
            uploaded_by=reviewer)
        # August MIS still carries the SAME unresolved problems (POL-MISSING
        # still absent) -> the holds carry forward and age by one cycle.
        aug_mis = [
            self._cell('POL-PREMISM', '19500', '6000'),
            self._cell('POL-LOSS', '15000', '2800'),
        ]
        recon.stage_mis_run(run_aug, [(i + 2, c) for i, c in enumerate(aug_mis)])
        recon.reconcile_run(run_aug, held)
        self._print_queue('HOLD QUEUE (after %s) - note cycles_carried aged'
                          % AUG)

        # --- reviewer releases one hold ---
        rel_item = (r_loss.reconciliations
                    .filter(hold_state=models.HoldState.OPEN).get())
        recon.release_hold(rel_item, reviewer,
                           note='confirmed short receipt with insurer; approved')
        out('')
        out('RELEASE: %s reviewer released POL-LOSS (%s @ %s).'
            % ('demo_reviewer', rel_item.match_result, rel_item.released_at))
        self._print_queue('HOLD QUEUE (after release) - POL-LOSS gone')

    def _cell(self, policy_no, premium, incoming):
        return dict(policy_no=policy_no, insurer=INS, premium=premium,
                    incoming_commission=incoming)

    def _print_queue(self, title):
        out = self.stdout.write
        items = (models.ReconciliationItem.objects
                 .filter(id__in=recon.open_hold_item_ids())
                 .select_related('commission_record__policy')
                 .order_by('first_held_cycle', 'commission_record_id'))
        out('')
        out('%s:' % title)
        out(_rule(72))
        out('  %-12s %-10s %-13s %-15s %s'
            % ('policy', 'result', 'first_held', 'cycles_carried', 'reason'))
        out(_rule(72))
        if not items:
            out('  (empty)')
        for it in items:
            out('  %-12s %-10s %-13s %-15s %s'
                % (it.commission_record.policy.policy_no, it.match_result,
                   it.first_held_cycle, it.cycles_carried,
                   (it.hold_reason or '')[:22]))
        out(_rule(72))
