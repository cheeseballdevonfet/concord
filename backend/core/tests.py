"""Walking-skeleton behavior tests (Sprint 0).

These run as the preship behavior gate (scripts/behavior_gate.py), so they
assert the properties the platform's safety posture depends on - not just
"models exist":
  - the PROPOSAL section 8 relationship chain traverses end to end;
  - uniqueness/versioning constraints actually fire at the DB layer;
  - PROTECT semantics: money/audit rows never cascade-delete;
  - AuditLog is append-only at instance AND queryset level;
  - explicit-unknown fields are nullable (NULL, never a fake 0);
  - the single-source choice sets match the approved spec exactly;
  - URL -> DRF -> JSON wiring answers.

No calculation is tested here because no calculation exists yet - the
engine is Sprint 1 (sign-off seam (a)). All figures below are arbitrary
FIXTURE values, not blessed numbers.
"""
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.test import TestCase

from core import models


def make_partner(name='Acme Insurance Brokers', **kw):
    defaults = dict(
        partner_type=models.PartnerType.TYPE_1,
        gst_registered=True,
        tds_basis=models.TdsBasis.ORGANISATION,
    )
    defaults.update(kw)
    return models.Partner.objects.create(name=name, **defaults)


def make_policy(partner, policy_no='POL-0001', **kw):
    defaults = dict(
        product=models.ProductLine.HEALTH,
        insurer='Care Health',
        net_premium=Decimal('10000.00'),
        source=models.PolicySource.UPLOAD,
    )
    defaults.update(kw)
    return models.Policy.objects.create(
        partner=partner, policy_no=policy_no, **defaults)


def make_commission(policy, **kw):
    # A CALCULATED record must carry the full computed money set AND the
    # explainability snapshots (rate_used, tds_pct) - the
    # commissionrecord_calculated_money_present constraint (GAP-S1c) enforces
    # this. These remain ARBITRARY fixture values, not blessed numbers (the
    # golden proof lives in tests_engine.py).
    defaults = dict(
        rate_used=Decimal('17.5000'),
        gross_referral=Decimal('1750.00'),
        gst_amount=Decimal('315.00'),
        final_referral=Decimal('2065.00'),
        tds_pct=Decimal('2.00'),
        tds_amount=Decimal('41.30'),
        net_payable=Decimal('2023.70'),
        status=models.CommissionStatus.CALCULATED,
    )
    defaults.update(kw)
    return models.CommissionRecord.objects.create(policy=policy, **defaults)


class HealthEndpointTests(TestCase):
    def test_health_answers_without_auth(self):
        resp = self.client.get('/api/health/')
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body['status'], 'ok')
        self.assertEqual(body['app'], 'concord')
        # s71: + a build marker (asserted on its own below). The payload is
        # checked key by key now, so adding a field is not a silent break.
        self.assertEqual(set(body), {'status', 'app', 'build'})

    # S-0 PIN (launch-blockers sprint, slice A): every hosted act this week
    # ends with "which build is live?" and a 200 proves nothing. RED on HEAD.
    def test_health_carries_a_build_marker(self):
        body = self.client.get('/api/health/').json()
        self.assertIn('build', body)
        # Never absent, never a lie: 'unknown' when no stamp is available.
        self.assertTrue(body['build'])


class UserModelTests(TestCase):
    def test_custom_user_model_is_wired(self):
        self.assertIs(get_user_model(), models.User)

    def test_default_role_is_viewer_least_privilege(self):
        u = models.User.objects.create_user('newuser', password='x')
        self.assertEqual(u.role, models.Role.VIEWER)

    def test_invalid_role_rejected_by_validation(self):
        u = models.User(username='eve', role='SUPERUSER')
        with self.assertRaises(ValidationError):
            u.full_clean()

    def test_role_choice_set_matches_spec(self):
        self.assertEqual(
            set(models.Role.values),
            {'ADMIN', 'OPERATIONS', 'FINANCE', 'VIEWER', 'PARTNER',
             'MEMBER'})


class ChoiceSingleSourceTests(TestCase):
    """The FULL-CHAIN single sources must match the approved spec exactly;
    a drifted value here silently drifts every downstream surface."""

    def test_product_lines_match_spec(self):
        self.assertEqual(
            set(models.ProductLine.values),
            {'HEALTH', 'MOTOR', 'LIFE', 'SME', 'TRAVEL'})

    def test_match_result_has_not_found_state(self):
        """A missing insurer MIS row is its own state, not a MISMATCH -
        the field help text names it, so the enum must carry it."""
        self.assertEqual(
            set(models.MatchResult.values),
            {'MATCHED', 'MISMATCH', 'NOT_FOUND'})

    def test_approval_chain_covers_all_steps_in_order(self):
        self.assertEqual(models.APPROVAL_CHAIN, [
            models.ApprovalStep.OPERATIONS,
            models.ApprovalStep.REVIEW,
            models.ApprovalStep.APPROVE,
            models.ApprovalStep.RELEASE,
        ])
        self.assertEqual(
            set(models.APPROVAL_CHAIN), set(models.ApprovalStep))
        self.assertEqual(
            len(models.APPROVAL_CHAIN), len(set(models.APPROVAL_CHAIN)))


class RelationshipChainTests(TestCase):
    """PROPOSAL section 8 relationships, traversed end to end."""

    def test_full_chain_partner_to_invoice(self):
        partner = make_partner()
        policy = make_policy(partner)
        record = make_commission(policy)
        recon = models.ReconciliationItem.objects.create(
            commission_record=record,
            cycle_month=date(2026, 7, 1),
            match_result=models.MatchResult.MATCHED,
        )
        user = models.User.objects.create_user(
            'opsuser', password='x', role=models.Role.OPERATIONS)
        approval = models.Approval.objects.create(
            policy=policy,
            step=models.ApprovalStep.OPERATIONS,
            actor=user,
            decision=models.ApprovalDecision.APPROVE,
        )
        batch = models.PayoutBatch.objects.create(
            month=date(2026, 7, 1), partner=partner)
        record.payout_batch = batch
        record.save()
        invoice = models.Invoice.objects.create(
            payout_batch=batch,
            party=models.InvoiceParty.PARTNER,
            amount=Decimal('2023.70'),
        )

        # Traverse every declared related_name.
        self.assertEqual(list(partner.policies.all()), [policy])
        self.assertEqual(policy.commission_record, record)
        # GAP-S3b: reconciliation is now per-cycle history (FK, was OneToOne).
        self.assertEqual(record.reconciliations.get(), recon)
        self.assertEqual(list(policy.approvals.all()), [approval])
        self.assertEqual(list(batch.commission_records.all()), [record])
        self.assertEqual(list(batch.invoices.all()), [invoice])
        self.assertEqual(list(partner.payout_batches.all()), [batch])
        self.assertEqual(list(user.approvals.all()), [approval])

    def test_one_commission_record_per_policy(self):
        policy = make_policy(make_partner())
        make_commission(policy)
        with self.assertRaises(IntegrityError):
            make_commission(policy)


class PolicyTests(TestCase):
    def test_policy_dedup_identity_not_bare_policy_no(self):
        """GAP-S2a (Sprint 2) + DR-4 (2026-07-15 amendment): policy_no is
        NO LONGER globally unique - a renewal reuses the number in a new
        period, and numbers collide across customers. The de-dup identity
        is (insurer, policy_no, issue_date, customer_name) via dedup_key.
        Same identity -> rejected; a new date (renewal), a different
        insurer, or a different CUSTOMER -> allowed."""
        from datetime import date
        partner = make_partner()
        make_policy(partner, policy_no='POL-DUP', insurer='Care Health',
                    issue_date=date(2025, 5, 1))
        # Same insurer + number + date (+ same blank customer) -> same
        # identity -> rejected.
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                make_policy(partner, policy_no='POL-DUP', insurer='Care Health',
                            issue_date=date(2025, 5, 1))
        # Renewal: same number, NEW date -> distinct identity -> allowed.
        make_policy(partner, policy_no='POL-DUP', insurer='Care Health',
                    issue_date=date(2026, 5, 1))
        # Cross-insurer: same number/date, different insurer -> allowed.
        make_policy(partner, policy_no='POL-DUP', insurer='HDFC Ergo',
                    issue_date=date(2025, 5, 1))
        # DR-4: same insurer/number/date, DIFFERENT customer -> allowed
        # (real policy numbers collide across customers).
        make_policy(partner, policy_no='POL-DUP', insurer='Care Health',
                    issue_date=date(2025, 5, 1),
                    customer_name='Asha Verma')
        self.assertEqual(models.Policy.objects.filter(
            policy_no='POL-DUP').count(), 4)

    def test_motor_amounts_are_explicit_unknowns_not_zero(self):
        """NO SILENT WRONG PAYOUT: absent OD/TP is NULL, never 0."""
        policy = make_policy(make_partner())
        self.assertIsNone(policy.od_amount)
        self.assertIsNone(policy.tp_amount)
        for field in ('od_amount', 'tp_amount', 'gst_amount', 'sum_insured'):
            self.assertTrue(
                models.Policy._meta.get_field(field).null,
                '%s must be nullable (explicit unknown)' % field)

    def test_product_attributes_roundtrip(self):
        policy = make_policy(
            make_partner(), policy_no='POL-MOTOR',
            product=models.ProductLine.MOTOR,
            od_amount=Decimal('4500.00'), tp_amount=Decimal('2400.00'),
            product_attributes={'vehicle_category': 'PVT Car',
                                'policy_structure': 'Bundle'})
        policy.refresh_from_db()
        self.assertEqual(
            policy.product_attributes['vehicle_category'], 'PVT Car')

    def test_invalid_product_rejected(self):
        policy = make_policy(make_partner(), policy_no='POL-BAD')
        policy.product = 'CROP'
        with self.assertRaises(ValidationError):
            policy.full_clean()


class PartnerTests(TestCase):
    def test_partner_name_unique(self):
        make_partner('Same Name')
        with self.assertRaises(IntegrityError):
            make_partner('Same Name')

    def test_emails_default_is_isolated_per_instance(self):
        a = make_partner('A')
        b = make_partner('B')
        a.emails.append('ops@a.example')
        a.save()
        b.refresh_from_db()
        self.assertEqual(b.emails, [])


class RateGridVersioningTests(TestCase):
    def _cell(self, month, **kw):
        defaults = dict(
            product=models.ProductLine.HEALTH,
            segment='Retail',
            insurer='Care Health',
            partner_type=models.PartnerType.TYPE_1,
            sum_insured_band='5L-10L',
            rate=Decimal('17.5000'),
        )
        defaults.update(kw)
        return models.RateGrid.objects.create(
            effective_month=month, **defaults)

    def test_duplicate_version_key_rejected(self):
        self._cell(date(2026, 7, 1))
        with self.assertRaises(IntegrityError):
            self._cell(date(2026, 7, 1))

    def test_new_month_is_a_new_version_not_a_conflict(self):
        self._cell(date(2026, 7, 1))
        self._cell(date(2026, 8, 1), rate=Decimal('18.0000'))
        self.assertEqual(models.RateGrid.objects.count(), 2)

    def test_archive_then_reinsert_same_key_is_allowed(self):
        """The documented correction workflow: archive the wrong row, then
        insert a corrected row for the SAME version key. The partial unique
        (is_archived=False) constraint must permit this."""
        wrong = self._cell(date(2026, 7, 1), rate=Decimal('17.5000'))
        wrong.is_archived = True
        wrong.save()
        # Same version key, corrected rate, active.
        self._cell(date(2026, 7, 1), rate=Decimal('19.0000'))
        active = models.RateGrid.objects.filter(
            effective_month=date(2026, 7, 1), is_archived=False)
        self.assertEqual(active.count(), 1)
        self.assertEqual(active.get().rate, Decimal('19.0000'))

    def test_two_active_rows_for_same_key_still_rejected(self):
        self._cell(date(2026, 7, 1))
        with self.assertRaises(IntegrityError):
            self._cell(date(2026, 7, 1))

    def test_used_grid_row_cannot_be_deleted(self):
        """Archive-not-delete, machine-enforced: a grid row that produced
        a payout figure is audit history."""
        grid = self._cell(date(2026, 7, 1))
        policy = make_policy(make_partner())
        make_commission(policy, rate_grid=grid)
        with self.assertRaises(ProtectedError):
            grid.delete()


class ProtectSemanticsTests(TestCase):
    def test_partner_with_policies_cannot_be_deleted(self):
        partner = make_partner()
        make_policy(partner)
        with self.assertRaises(ProtectedError):
            partner.delete()

    def test_policy_with_commission_record_cannot_be_deleted(self):
        policy = make_policy(make_partner())
        make_commission(policy)
        with self.assertRaises(ProtectedError):
            policy.delete()

    def test_batch_with_records_cannot_be_deleted(self):
        partner = make_partner()
        policy = make_policy(partner)
        batch = models.PayoutBatch.objects.create(
            month=date(2026, 7, 1), partner=partner)
        make_commission(policy, payout_batch=batch)
        with self.assertRaises(ProtectedError):
            batch.delete()


class CommissionRecordTests(TestCase):
    def test_status_must_be_explicit(self):
        """No default: the writer states CALCULATED/HOLD/APPROVED/REJECTED
        itself."""
        field = models.CommissionRecord._meta.get_field('status')
        self.assertFalse(field.has_default())
        record = make_commission(make_policy(make_partner()))
        record.status = ''
        with self.assertRaises(ValidationError):
            record.full_clean()

    def test_empty_status_rejected_at_db_layer(self):
        """The CheckConstraint fires even on the raw create() path that
        skips full_clean() - an omitted status cannot persist as ''."""
        policy = make_policy(make_partner())
        with self.assertRaises(IntegrityError):
            models.CommissionRecord.objects.create(
                policy=policy, status='')

    def test_incoming_commission_null_until_known(self):
        record = make_commission(make_policy(make_partner()))
        self.assertIsNone(record.incoming_commission)

    def test_hold_is_a_first_class_status(self):
        record = make_commission(
            make_policy(make_partner()),
            status=models.CommissionStatus.HOLD)
        self.assertEqual(record.status, models.CommissionStatus.HOLD)

    def test_hold_record_needs_no_fabricated_money(self):
        """NO SILENT WRONG PAYOUT: a rate-missing HOLD record persists with
        NULL money + a reason, never invented numbers."""
        policy = make_policy(make_partner())
        record = models.CommissionRecord.objects.create(
            policy=policy, status=models.CommissionStatus.HOLD,
            hold_reason='no rate grid row for product/insurer/month')
        record.refresh_from_db()
        self.assertEqual(record.status, models.CommissionStatus.HOLD)
        for field in ('rate_used', 'gross_referral',
                      'gst_amount', 'final_referral', 'tds_pct',
                      'tds_amount', 'net_payable'):
            self.assertIsNone(getattr(record, field),
                              '%s must be NULL on a HOLD record' % field)
        self.assertTrue(record.hold_reason)


class ReconciliationItemTests(TestCase):
    def test_unconfirmed_values_are_null_not_zero(self):
        """A record with no MIS row carries NULL typed check fields (an
        explicit unknown), never a fabricated 0 / passing match (GAP-S3a)."""
        record = make_commission(make_policy(make_partner()))
        recon = models.ReconciliationItem.objects.create(
            commission_record=record,
            cycle_month=date(2026, 7, 1),
            match_result=models.MatchResult.NOT_FOUND,
            hold_reason='no insurer MIS row for policy',
            payout_hold=True,
        )
        self.assertIsNone(recon.insurer_premium)
        self.assertIsNone(recon.premium_variance)
        self.assertIsNone(recon.premium_matched)
        self.assertIsNone(recon.incoming_commission)
        self.assertIsNone(recon.outgoing_commission)
        self.assertIsNone(recon.commission_margin)
        self.assertIsNone(recon.incoming_exceeds_outgoing)


class PayoutBatchTests(TestCase):
    def test_one_batch_per_partner_per_month(self):
        partner = make_partner()
        models.PayoutBatch.objects.create(
            month=date(2026, 7, 1), partner=partner)
        with self.assertRaises(IntegrityError):
            models.PayoutBatch.objects.create(
                month=date(2026, 7, 1), partner=partner)

    def test_totals_null_until_computed(self):
        batch = models.PayoutBatch.objects.create(
            month=date(2026, 7, 1), partner=make_partner())
        for field in ('total_gross_referral', 'total_gst', 'total_tds',
                      'total_net_payable'):
            self.assertIsNone(getattr(batch, field),
                              '%s must start NULL, not 0' % field)
        self.assertEqual(batch.status, models.PayoutBatchStatus.DRAFT)


class AuditLogAppendOnlyTests(TestCase):
    def _entry(self):
        return models.AuditLog.objects.create(
            action='create', entity_type='Policy', entity_id='1',
            after_values={'policy_no': 'POL-0001'})

    def test_insert_and_read(self):
        entry = self._entry()
        self.assertIsNone(entry.actor)
        self.assertEqual(models.AuditLog.objects.count(), 1)

    def test_instance_update_blocked_and_row_unchanged(self):
        entry = self._entry()
        entry.action = 'tampered'
        with self.assertRaises(TypeError):
            entry.save()
        self.assertEqual(models.AuditLog.objects.get().action, 'create')

    def test_instance_delete_blocked(self):
        entry = self._entry()
        with self.assertRaises(TypeError):
            entry.delete()
        self.assertEqual(models.AuditLog.objects.count(), 1)

    def test_queryset_update_blocked(self):
        self._entry()
        with self.assertRaises(TypeError):
            models.AuditLog.objects.all().update(action='tampered')

    def test_queryset_delete_blocked(self):
        self._entry()
        with self.assertRaises(TypeError):
            models.AuditLog.objects.all().delete()

    def test_queryset_bulk_update_blocked(self):
        entry = self._entry()
        entry.action = 'tampered'
        with self.assertRaises(TypeError):
            models.AuditLog.objects.bulk_update([entry], ['action'])

    def test_bulk_create_update_conflicts_blocked(self):
        """The INSERT ... ON CONFLICT DO UPDATE route must not rewrite an
        existing audit row."""
        original = self._entry()
        forged = models.AuditLog(
            pk=original.pk, action='tampered', entity_type='Policy',
            entity_id='1')
        with self.assertRaises(TypeError):
            models.AuditLog.objects.bulk_create(
                [forged], update_conflicts=True,
                unique_fields=['id'], update_fields=['action'])
        self.assertEqual(models.AuditLog.objects.get().action, 'create')

    def test_pure_bulk_create_insert_still_allowed(self):
        """Only the update variant is blocked; plain append works."""
        models.AuditLog.objects.bulk_create([
            models.AuditLog(action='a', entity_type='Policy', entity_id='1'),
            models.AuditLog(action='b', entity_type='Policy', entity_id='2'),
        ])
        self.assertEqual(models.AuditLog.objects.count(), 2)

    def test_recycled_pk_save_cannot_silently_update(self):
        """A fresh instance carrying an existing pk has _state.adding=True;
        force_insert must turn the collision into a loud IntegrityError,
        never a silent overwrite of the existing row."""
        from django.utils import timezone
        original = self._entry()
        forged = models.AuditLog(
            pk=original.pk, action='tampered', entity_type='Policy',
            entity_id='1', timestamp=timezone.now())
        # atomic() contains the IntegrityError so the connection is usable
        # for the verification query that follows.
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                forged.save()
        self.assertEqual(models.AuditLog.objects.get().action, 'create')


class AdminTests(TestCase):
    def test_auditlog_admin_is_truly_read_only(self):
        """'Registered read-only' must include no-add, else staff could
        forge history rows the model layer would happily insert."""
        from django.contrib import admin as dj_admin
        from core.admin import AuditLogAdmin
        ma = AuditLogAdmin(models.AuditLog, dj_admin.site)
        self.assertFalse(ma.has_add_permission(None))
        self.assertFalse(ma.has_change_permission(None))
        self.assertFalse(ma.has_delete_permission(None))


class TransactionSafetyTests(TestCase):
    def test_integrity_error_rolls_back_cleanly(self):
        """The unique-violation path must not poison the connection."""
        partner = make_partner()
        make_policy(partner, policy_no='POL-X')
        try:
            with transaction.atomic():
                make_policy(partner, policy_no='POL-X')
        except IntegrityError:
            pass
        self.assertEqual(models.Policy.objects.count(), 1)
