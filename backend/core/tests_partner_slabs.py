"""S-6 (pre-bless groundwork): effective-dated partner slab assignment.

Pinned by finance 1.1 (approved 2026-07-13): slabs are dynamic - partners
move between 70 and 85 - so the slab a partner reads is effective-dated
DATA. Proven BOTH WAYS: dated assignments resolve the right slab per
as_of (green), and every unresolvable state refuses with a reason (red) -
a partner in the dated world NEVER falls back to the legacy FK.

ALL partners here are SYNTHETIC (no real partner is assigned - the
Partner Data sheet + the SAAS-at-0% disposition are still owed).
"""
from datetime import date
from decimal import Decimal

from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase

from core import models, partner_slabs, rate_resolver

JUNE = date(2026, 6, 1)
JULY = date(2026, 7, 1)
AUG = date(2026, 8, 1)


def make_slab(code, pct='70'):
    return models.PartnerSlab.objects.create(
        code=code, label='Synthetic %s' % code, slab_pct=Decimal(pct))


def make_partner(name, slab=None):
    return models.Partner.objects.create(
        name=name, partner_type=models.PartnerType.TYPE_1,
        gst_registered=True, tds_basis=models.TdsBasis.ORGANISATION,
        partner_slab=slab)


class SlabForTests(TestCase):

    def setUp(self):
        self.slab_a = make_slab('SYN_A')
        self.slab_b = make_slab('SYN_B', '85')
        self.partner = make_partner('Synthetic mover', slab=self.slab_a)

    def test_legacy_fk_serves_partner_without_assignments(self):
        slab, source, reason = partner_slabs.slab_for(self.partner, JULY)
        self.assertEqual(slab, self.slab_a)
        self.assertEqual(source, partner_slabs.SOURCE_LEGACY_FK)
        self.assertEqual(reason, '')

    def test_no_fk_no_assignments_refuses(self):
        bare = make_partner('Synthetic slabless')
        slab, source, reason = partner_slabs.slab_for(bare, JULY)
        self.assertIsNone(slab)
        self.assertIn('no partner slab', reason)

    def test_assignments_are_authoritative_and_dated(self):
        partner_slabs.assign_slab(self.partner, self.slab_b, JULY)
        partner_slabs.assign_slab(self.partner, self.slab_a, AUG)
        # July: the dated row wins over the (contradicting) legacy FK.
        slab, source, _ = partner_slabs.slab_for(
            self.partner, date(2026, 7, 15))
        self.assertEqual(slab, self.slab_b)
        self.assertEqual(source, partner_slabs.SOURCE_ASSIGNMENT)
        # August: the move lands.
        slab, _, _ = partner_slabs.slab_for(self.partner, date(2026, 8, 2))
        self.assertEqual(slab, self.slab_a)

    def test_dated_world_never_falls_back_to_fk(self):
        # RED: assignments exist but none effective for June - the FK
        # (slab_a) must NOT sneak in; a June policy must HOLD.
        partner_slabs.assign_slab(self.partner, self.slab_b, JULY)
        slab, source, reason = partner_slabs.slab_for(self.partner, JUNE)
        self.assertIsNone(slab)
        self.assertEqual(source, partner_slabs.SOURCE_ASSIGNMENT)
        self.assertIn('NONE effective on-or-before', reason)
        # And with no as_of at all: refuse, never pick arbitrarily.
        slab, _, reason = partner_slabs.slab_for(self.partner, None)
        self.assertIsNone(slab)
        self.assertIn('no as_of', reason)

    def test_archived_assignment_is_ignored(self):
        row = partner_slabs.assign_slab(self.partner, self.slab_b, JULY)
        row.is_archived = True
        row.save(update_fields=['is_archived'])
        slab, source, _ = partner_slabs.slab_for(self.partner, JULY)
        self.assertEqual(slab, self.slab_a)          # back to legacy FK
        self.assertEqual(source, partner_slabs.SOURCE_LEGACY_FK)


class AssignSlabTests(TestCase):

    def setUp(self):
        self.slab = make_slab('SYN_A')
        self.partner = make_partner('Synthetic partner')

    def test_assignment_is_audited(self):
        row = partner_slabs.assign_slab(
            self.partner, self.slab, JULY, note='synthetic fixture')
        entry = models.AuditLog.objects.get(
            action='PARTNER_SLAB_ASSIGNED',
            entity_type='PartnerSlabAssignment',
            entity_id=str(row.pk))
        self.assertEqual(entry.after_values['slab'], 'SYN_A')
        self.assertEqual(entry.after_values['effective_month'],
                         '2026-07-01')

    def test_retired_slab_refused(self):
        self.slab.is_active = False
        self.slab.save(update_fields=['is_active'])
        with self.assertRaises(ValueError):
            partner_slabs.assign_slab(self.partner, self.slab, JULY)
        self.assertEqual(models.PartnerSlabAssignment.objects.count(), 0)

    def test_mid_month_refused(self):
        with self.assertRaises(ValueError):
            partner_slabs.assign_slab(
                self.partner, self.slab, date(2026, 7, 15))

    def test_duplicate_active_month_refused(self):
        partner_slabs.assign_slab(self.partner, self.slab, JULY)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                partner_slabs.assign_slab(self.partner, self.slab, JULY)


class ResolverIntegrationTests(TestCase):
    """The D2 resolver consumes slab_for: dated assignment beats the FK;
    the dated world with no effective row HOLDs. Minimal TRAVEL fixture
    (empty dimension catalog; one wildcard cell = the flat travel rate
    shape). Synthetic everything."""

    def setUp(self):
        self.slab_a = make_slab('SYN_A')
        self.slab_b = make_slab('SYN_B', '85')
        self.partner = make_partner('Synthetic mover', slab=self.slab_a)
        for slab, rate in ((self.slab_a, '10'), (self.slab_b, '12')):
            version = models.RateGridVersion.objects.create(
                product=models.ProductLine.TRAVEL, partner_slab=slab,
                effective_month=JUNE,
                status=models.GridVersionStatus.ACTIVE,
                source_ref='synthetic fixture')
            cell = models.RateGridCell(
                version=version, key={}, rate=Decimal(rate))
            cell.save()
        models.CalcConfig.objects.create(
            key=models.ConfigKey.GST_PCT, qualifier='',
            value=Decimal('18'), effective_month=JUNE)
        models.CalcConfig.objects.create(
            key=models.ConfigKey.TDS_PCT,
            qualifier=models.TdsBasis.ORGANISATION,
            value=Decimal('2'), effective_month=JUNE)
        self.policy = models.Policy.objects.create(
            policy_no='SYN-TRAVEL-1', partner=self.partner,
            product=models.ProductLine.TRAVEL, segment='',
            insurer='Synthetic Insurer', net_premium=Decimal('1000'),
            issue_date=date(2026, 7, 10),
            source=models.PolicySource.UPLOAD)

    def test_fk_partner_resolves_slab_a_grid(self):
        result = rate_resolver.resolve_rate(self.policy)
        self.assertEqual(result.status, rate_resolver.RESOLVED)
        self.assertEqual(result.rate, Decimal('10'))
        self.assertEqual(result.applied_rules['slab'], 'SYN_A')
        self.assertEqual(result.applied_rules['slab_source'],
                         partner_slabs.SOURCE_LEGACY_FK)

    def test_dated_assignment_beats_fk(self):
        partner_slabs.assign_slab(self.partner, self.slab_b, JULY)
        result = rate_resolver.resolve_rate(self.policy)
        self.assertEqual(result.status, rate_resolver.RESOLVED)
        self.assertEqual(result.rate, Decimal('12'))
        self.assertEqual(result.applied_rules['slab'], 'SYN_B')
        self.assertEqual(result.applied_rules['slab_source'],
                         partner_slabs.SOURCE_ASSIGNMENT)

    def test_dated_world_without_effective_row_holds_SLAB(self):
        """RECALIBRATED s107 follow-on 54 (AUD-2ND-004 sub-defect (b)),
        and RENAMED from test_dated_world_without_effective_row_holds so
        the name says which category it pins. NO ASSERTION WAS DROPPED -
        the hold, the reason text and the category are all still checked,
        and a NOT-VERSION assertion was ADDED. What changed is the expected
        category: a partner WITH assignment rows but none effective
        on-or-before the policy date is a SLAB problem, not a missing grid
        version, and the register predicted this exact test would move."""
        partner_slabs.assign_slab(self.partner, self.slab_b, AUG)
        result = rate_resolver.resolve_rate(self.policy)   # as_of July
        self.assertTrue(result.is_hold)
        self.assertEqual(result.hold_category,
                         str(models.ResolveHoldCategory.SLAB))
        self.assertNotEqual(result.hold_category,
                            str(models.ResolveHoldCategory.VERSION))
        self.assertIn('NONE effective on-or-before', result.hold_reason)


class SeedCommandTests(TestCase):

    def test_seed_partner_slabs(self):
        call_command('seed_partner_slabs', verbosity=0)
        t1 = models.PartnerSlab.objects.get(code='TYPE_1')
        t2 = models.PartnerSlab.objects.get(code='TYPE_2')
        self.assertEqual(t1.slab_pct, Decimal('70'))
        self.assertEqual(t2.slab_pct, Decimal('85'))
        self.assertEqual(models.AuditLog.objects.filter(
            action='PARTNER_SLAB_SEEDED').count(), 2)
        # Idempotent; assigns NO partner.
        call_command('seed_partner_slabs', verbosity=0)
        self.assertEqual(models.PartnerSlab.objects.count(), 2)
        self.assertEqual(models.PartnerSlabAssignment.objects.count(), 0)


class BulkAssignCommandTests(TestCase):
    """s63 partner-load S-3: assign_partner_slabs - the audited bulk path
    for a COMMITTED vendor-sync batch. Dry-run writes NOTHING; --apply
    assigns the SAME-CODE slab per partner (the finance-pinned type
    mapping, never re-derived); one partner_type per invocation (the
    Regular/SAAS sign-off split); a partner already in the dated world is
    skipped LOUDLY, never re-assigned."""

    def setUp(self):
        self.t1 = make_slab('TYPE_1')
        self.t2 = make_slab('TYPE_2', pct='85')
        self.batch = models.VendorSyncBatch.objects.create(
            source_label='test', status=models.VendorSyncBatchStatus.COMMITTED)
        self.reg = models.Partner.objects.create(
            name='Bulk Regular', partner_type=models.PartnerType.TYPE_1,
            gst_registered=True, tds_basis=models.TdsBasis.ORGANISATION)
        self.saas = models.Partner.objects.create(
            name='Bulk Saas', partner_type=models.PartnerType.TYPE_2,
            gst_registered=True, tds_basis=models.TdsBasis.ORGANISATION)
        for i, p in enumerate((self.reg, self.saas)):
            models.VendorRow.objects.create(
                batch=self.batch, source_index=i, name=p.name,
                status=models.VendorRowStatus.COMMITTED, matched_partner=p)

    def _run(self, *extra):
        import io
        out = io.StringIO()
        call_command('assign_partner_slabs', '--batch', str(self.batch.pk),
                     '--effective-month', '2026-07-01', *extra, stdout=out)
        return out.getvalue()

    def test_dry_run_writes_nothing(self):
        out = self._run('--partner-type', 'TYPE_1')
        self.assertIn('would assign  Bulk Regular', out)
        self.assertIn('Nothing written', out)
        self.assertEqual(models.PartnerSlabAssignment.objects.count(), 0)
        self.assertEqual(models.AuditLog.objects.filter(
            action='PARTNER_SLAB_ASSIGNED').count(), 0)

    def test_apply_assigns_same_code_slab_only_for_the_named_type(self):
        out = self._run('--partner-type', 'TYPE_1', '--apply',
                        '--note', 'seam-(c) sign-off ref')
        self.assertIn('assigned  Bulk Regular', out)
        row = models.PartnerSlabAssignment.objects.get()
        self.assertEqual(row.partner, self.reg)          # SAAS untouched
        self.assertEqual(row.slab, self.t1)
        self.assertEqual(str(row.effective_month), '2026-07-01')
        self.assertEqual(row.note, 'seam-(c) sign-off ref')
        log = models.AuditLog.objects.get(action='PARTNER_SLAB_ASSIGNED')
        self.assertEqual(log.after_values['partner'], 'Bulk Regular')
        # The SAAS partner still resolves to NO slab (safe failure).
        res = partner_slabs.slab_for(self.saas, JULY)
        self.assertIsNone(res.slab)

    def test_saas_run_is_its_own_invocation(self):
        self._run('--partner-type', 'TYPE_2', '--apply')
        row = models.PartnerSlabAssignment.objects.get()
        self.assertEqual(row.partner, self.saas)
        self.assertEqual(row.slab, self.t2)
        self.assertEqual(
            partner_slabs.slab_for(self.saas, JULY).slab, self.t2)

    def test_partner_already_in_the_dated_world_is_skipped_loudly(self):
        partner_slabs.assign_slab(self.reg, self.t1, JUNE)
        out = self._run('--partner-type', 'TYPE_1', '--apply')
        self.assertIn('SKIP  Bulk Regular', out)
        self.assertEqual(models.PartnerSlabAssignment.objects.filter(
            partner=self.reg).count(), 1)               # nothing added

    def test_refuses_non_committed_batch_and_bad_month(self):
        from django.core.management.base import CommandError
        staged = models.VendorSyncBatch.objects.create(
            source_label='staged')
        with self.assertRaises(CommandError):
            call_command('assign_partner_slabs', '--batch', str(staged.pk),
                         '--partner-type', 'TYPE_1',
                         '--effective-month', '2026-07-01')
        with self.assertRaises(CommandError):
            call_command('assign_partner_slabs', '--batch',
                         str(self.batch.pk), '--partner-type', 'TYPE_1',
                         '--effective-month', '2026-07-15')
        self.assertEqual(models.PartnerSlabAssignment.objects.count(), 0)

    def test_actor_attributed_on_the_audit_row(self):
        fin = models.User.objects.create_user(
            'fin-bulk', password='x', role=models.Role.FINANCE)
        self._run('--partner-type', 'TYPE_1', '--apply', '--actor',
                  'fin-bulk')
        log = models.AuditLog.objects.get(action='PARTNER_SLAB_ASSIGNED')
        self.assertEqual(log.actor, fin)
