"""s91: THE PAYABILITY SWITCH - a master row that exists but must not earn.

THE HOLE. core.inhouse_entities refuses an in-house name at CREATE and at
ALIAS. It cannot touch a row that already exists, and one does: master
partner 'BeyondSure Private Limited' (code SIBL) sits in the real master as
an ordinary payable partner with 18 consolidated June policies, while the
client confirmed in writing (2026-08-11, mail items 14/15) that its own book
earns no referral. Nothing objected to a calc run minting commission on it.

WHY A FLAG AND NOT A DELETE, pinned below: those policies are REAL SOURCE
DATA. They must keep ingesting, reporting and reconciling - they simply must
not earn. The requirement Tanish set was TRACEABLE and REVERSIBLE, so both
are asserted here as behaviour, not as intentions.

Every fixture is SYNTHETIC. Nothing here computes real money; the engine is
never imported by the modules under test.
"""
from datetime import date
from io import StringIO

from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError, transaction
from django.test import TestCase
from rest_framework.test import APITestCase

from core import calc_runs, invoices, models, partners


from core.tests_seam_imports import assert_no_engine_import


def _partner(name='Bright Referrals', **kw):
    kw.setdefault('partner_type', models.PartnerType.TYPE_1)
    kw.setdefault('gst_registered', True)
    kw.setdefault('tds_basis', models.TdsBasis.ORGANISATION)
    return models.Partner.objects.create(name=name, **kw)


class PayabilityDefaultsTests(TestCase):

    def test_a_partner_is_payable_by_default(self):
        """The switch must never change what an ordinary partner does."""
        p = _partner()
        self.assertTrue(p.is_payable)
        self.assertEqual(p.non_payable_reason, '')

    def test_a_non_payable_partner_without_a_reason_is_unstorable(self):
        """The DB backstop. The service refuses this at entry, but a direct
        write (admin, shell, a future importer) must not be able to create an
        unexplained non-payable partner either."""
        p = _partner()
        p.is_payable = False
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                p.save(update_fields=['is_payable'])

    def test_a_non_payable_partner_with_a_reason_stores(self):
        p = _partner()
        p.is_payable = False
        p.non_payable_reason = 'In-house book'
        p.save(update_fields=['is_payable', 'non_payable_reason'])
        p.refresh_from_db()
        self.assertFalse(p.is_payable)


class SetPayableServiceTests(TestCase):

    def setUp(self):
        self.actor = models.User.objects.create_user(
            'admin1', password='x', role=models.Role.ADMIN)
        self.partner = _partner()

    def test_switching_off_requires_a_reason_and_writes_nothing(self):
        with self.assertRaises(ValueError) as ctx:
            partners.set_payable(self.partner, False, actor=self.actor)
        self.assertIn('reason', str(ctx.exception).lower())
        self.partner.refresh_from_db()
        self.assertTrue(self.partner.is_payable)
        self.assertFalse(models.AuditLog.objects.filter(
            action=partners.PAYABILITY_AUDIT_ACTION).exists())

    def test_switching_off_is_audited_with_before_and_after(self):
        partners.set_payable(self.partner, False, reason='In-house book',
                             actor=self.actor)
        self.partner.refresh_from_db()
        self.assertFalse(self.partner.is_payable)
        self.assertEqual(self.partner.non_payable_reason, 'In-house book')
        row = models.AuditLog.objects.get(
            action=partners.PAYABILITY_AUDIT_ACTION)
        self.assertEqual(row.actor, self.actor)
        self.assertEqual(row.entity_type, 'Partner')
        self.assertEqual(row.entity_id, str(self.partner.pk))
        self.assertTrue(row.before_values['is_payable'])
        self.assertFalse(row.after_values['is_payable'])
        self.assertEqual(row.after_values['non_payable_reason'],
                         'In-house book')

    def test_switching_back_on_is_the_reversal_and_is_audited_too(self):
        """REVERSIBILITY IS THE REQUIREMENT, so it is a test and not a
        docstring. Turning a partner back on restores exactly the original
        state AND leaves its own trail - the decision and its reversal are
        equally on record."""
        partners.set_payable(self.partner, False, reason='In-house book',
                             actor=self.actor)
        partners.set_payable(self.partner, True, actor=self.actor)
        self.partner.refresh_from_db()
        self.assertTrue(self.partner.is_payable)
        # The stale reason is CLEARED - left on a live partner it would read
        # as still in force.
        self.assertEqual(self.partner.non_payable_reason, '')
        rows = list(models.AuditLog.objects
                    .filter(action=partners.PAYABILITY_AUDIT_ACTION)
                    .order_by('id'))
        self.assertEqual(len(rows), 2)
        self.assertFalse(rows[1].before_values['is_payable'])
        self.assertTrue(rows[1].after_values['is_payable'])

    def test_a_no_op_writes_nothing_and_makes_no_audit_noise(self):
        result = partners.set_payable(self.partner, True, actor=self.actor)
        self.assertFalse(result['changed'])
        self.assertFalse(models.AuditLog.objects.filter(
            action=partners.PAYABILITY_AUDIT_ACTION).exists())

    def test_an_over_long_reason_is_refused_not_truncated(self):
        with self.assertRaises(ValueError) as ctx:
            partners.set_payable(self.partner, False, reason='x' * 301,
                                 actor=self.actor)
        self.assertIn('300', str(ctx.exception))
        self.partner.refresh_from_db()
        self.assertTrue(self.partner.is_payable)

    def test_the_note_is_a_single_source_quoting_the_reason(self):
        self.assertIsNone(partners.non_payable_note(self.partner))
        partners.set_payable(self.partner, False, reason='In-house book',
                             actor=self.actor)
        note = partners.non_payable_note(self.partner)
        self.assertIn('NON-PAYABLE', note)
        self.assertIn('In-house book', note)
        self.assertIn(self.partner.name, note)


class CalcRunGuardTests(TestCase):
    """THE MINT POINT. This is the guard that actually stops the money."""

    def setUp(self):
        self.partner = _partner(name='BeyondSure Private Limited',
                                partner_code='SIBL')
        self.batch = models.IngestionBatch.objects.create(
            original_filename='june.xlsx', cycle_month=date(2026, 6, 1),
            status=models.IngestionBatchStatus.CONSOLIDATED)
        self.policy = models.Policy.objects.create(
            policy_no='P-INHOUSE-1', product=models.ProductLine.HEALTH,
            insurer='Care Health Insurance Ltd', partner=self.partner,
            issue_date=date(2026, 6, 10), net_premium=10000,
            ingestion_batch=self.batch)

    def _classified(self):
        policy = calc_runs.scope_for_cycle(date(2026, 6, 1)).get(
            pk=self.policy.pk)
        return calc_runs.classify(policy)

    def test_S0_PIN_today_an_in_house_policy_would_be_computed(self):
        """RED-side pin, kept GREEN by asserting the OLD behaviour on a
        PAYABLE partner: a policy with NO commission record sails past every
        record-state guard. That is exactly the shape the client's own
        in-house rows arrive in each cycle - which is why the new guard had
        to be checked BEFORE the record, not after."""
        self.assertIsNone(getattr(self.policy, 'commission_record', None))
        reason, _stale = self._classified()
        self.assertIsNone(reason, 'a payable partner must still compute')

    def test_a_non_payable_partners_policy_is_skipped_with_its_own_reason(self):
        partners.set_payable(self.partner, False, reason='In-house book')
        reason, _stale = self._classified()
        self.assertEqual(reason, calc_runs.SKIP_NON_PAYABLE)

    def test_the_preview_counts_it_and_never_calls_the_engine(self):
        partners.set_payable(self.partner, False, reason='In-house book')
        summary, would_run = calc_runs.preview(date(2026, 6, 1))
        self.assertEqual(would_run, [])
        self.assertEqual(summary.skipped[calc_runs.SKIP_NON_PAYABLE], 1)
        self.assertIn(self.policy.pk,
                      summary.skipped_ids[calc_runs.SKIP_NON_PAYABLE])

    def test_the_run_writes_no_commission_record_at_all(self):
        """The whole point, end to end: after a real run there is no money."""
        partners.set_payable(self.partner, False, reason='In-house book')
        summary = calc_runs.run_cycle(date(2026, 6, 1))
        self.assertEqual(summary.skipped[calc_runs.SKIP_NON_PAYABLE], 1)
        self.assertFalse(models.CommissionRecord.objects.filter(
            policy=self.policy).exists())

    def test_switching_back_on_restores_computation(self):
        """Reversibility proven where it matters - on the money path, not
        just on the flag."""
        partners.set_payable(self.partner, False, reason='In-house book')
        self.assertEqual(self._classified()[0], calc_runs.SKIP_NON_PAYABLE)
        partners.set_payable(self.partner, True)
        self.assertIsNone(self._classified()[0])

    def test_the_guard_is_load_bearing(self):
        """Neuter it and the skip disappears - so the test is testing the
        guard, not a coincidence."""
        partners.set_payable(self.partner, False, reason='In-house book')
        self.assertEqual(self._classified()[0], calc_runs.SKIP_NON_PAYABLE)
        self.partner.is_payable = True
        self.partner.non_payable_reason = ''
        self.partner.save(update_fields=['is_payable', 'non_payable_reason'])
        self.assertIsNone(self._classified()[0])

    def test_every_policy_has_a_partner_so_the_guard_always_applies(self):
        """Found while writing this file: Policy.partner is NOT NULL, so
        there is no partner-less policy for the guard to miss. The None
        branch in classify is defence-in-depth against an unsaved/in-memory
        Policy (the july_readiness probe builds those), not a real row -
        worth stating, because 'what about policies with no partner?' is the
        first question anyone reviewing this guard will ask."""
        field = models.Policy._meta.get_field('partner')
        self.assertFalse(field.null)
        self.policy.partner = None
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.policy.save(update_fields=['partner'])

    def test_the_skip_reason_is_in_the_declared_set(self):
        # SKIP_REASONS is what the UI words - a reason outside it would
        # render as a raw key.
        self.assertIn(calc_runs.SKIP_NON_PAYABLE, calc_runs.SKIP_REASONS)


class InvoiceGuardTests(TestCase):
    """THE PAY POINT. Records can predate the switch, so the payout side
    refuses independently rather than trusting the mint point."""

    def setUp(self):
        self.partner = _partner(name='In House Co', partner_code='IHC')
        self.batch = models.IngestionBatch.objects.create(
            original_filename='june.xlsx', cycle_month=date(2026, 6, 1),
            status=models.IngestionBatchStatus.CONSOLIDATED)

    def test_generate_refuses_loudly_and_names_the_reason(self):
        partners.set_payable(self.partner, False,
                             reason='In-house: BeyondSure own book')
        with self.assertRaises(ValueError) as ctx:
            invoices.generate_batch(date(2026, 6, 1), self.partner.pk)
        message = str(ctx.exception)
        self.assertIn('NON-PAYABLE', message)
        self.assertIn('In-house: BeyondSure own book', message)
        # NO SILENT WRONG PAYOUT: no zero-value document is fabricated.
        self.assertFalse(models.PayoutBatch.objects.exists())

    def test_a_payable_partner_still_reaches_the_normal_refusal(self):
        """The guard must not swallow the pre-existing behaviour: a payable
        partner with no payable policy still gets its OWN loud refusal."""
        with self.assertRaises(ValueError) as ctx:
            invoices.generate_batch(date(2026, 6, 1), self.partner.pk)
        self.assertNotIn('NON-PAYABLE', str(ctx.exception))


class ReportingIsNotGatedTests(TestCase):
    """DELIBERATE SCOPE. 'Not paid' must never quietly become
    'disappeared' - the rows stay visible everywhere they were visible."""

    def test_the_policies_survive_and_stay_queryable(self):
        partner = _partner(name='In House Co')
        batch = models.IngestionBatch.objects.create(
            original_filename='june.xlsx', cycle_month=date(2026, 6, 1),
            status=models.IngestionBatchStatus.CONSOLIDATED)
        models.Policy.objects.create(
            policy_no='P-1', product=models.ProductLine.HEALTH,
            insurer='Care Health Insurance Ltd', partner=partner,
            issue_date=date(2026, 6, 10), net_premium=10000,
            ingestion_batch=batch)
        partners.set_payable(partner, False, reason='In-house book')
        # Still in the cycle scope (the Master Payout / reports path), and
        # still attached to its partner.
        self.assertEqual(
            calc_runs.scope_for_cycle(date(2026, 6, 1)).count(), 1)
        self.assertEqual(
            models.Policy.objects.filter(partner=partner).count(), 1)


class SetPartnerPayableCommandTests(TestCase):

    def setUp(self):
        self.partner = _partner(name='In House Co', partner_code='IHC')
        models.User.objects.create_user('admin1', password='x',
                                        role=models.Role.ADMIN)

    def _run(self, *args):
        out = StringIO()
        call_command('set_partner_payable', *args, stdout=out, stderr=out)
        return out.getvalue()

    def test_dry_run_is_the_default_and_writes_nothing(self):
        text = self._run('--partner-code', 'IHC', '--off',
                         '--reason', 'In-house book')
        self.assertIn('DRY-RUN', text)
        self.partner.refresh_from_db()
        self.assertTrue(self.partner.is_payable)
        self.assertFalse(models.AuditLog.objects.exists())

    def test_apply_switches_it_off_and_audits(self):
        self._run('--partner-code', 'IHC', '--off', '--reason',
                  'In-house book', '--apply', '--actor', 'admin1')
        self.partner.refresh_from_db()
        self.assertFalse(self.partner.is_payable)
        self.assertEqual(models.AuditLog.objects.filter(
            action=partners.PAYABILITY_AUDIT_ACTION).count(), 1)

    def test_off_without_a_reason_is_loud_and_writes_nothing(self):
        with self.assertRaises(CommandError):
            self._run('--partner-code', 'IHC', '--off', '--apply')
        self.partner.refresh_from_db()
        self.assertTrue(self.partner.is_payable)

    def test_neither_on_nor_off_refuses_to_guess(self):
        with self.assertRaises(CommandError):
            self._run('--partner-code', 'IHC', '--apply')

    def test_an_unknown_partner_is_loud(self):
        with self.assertRaises(CommandError):
            self._run('--partner-code', 'NOPE', '--on', '--apply')

    def test_list_prints_the_non_payable_partners_only(self):
        partners.set_payable(self.partner, False, reason='In-house book')
        _partner(name='Ordinary Co', partner_code='ORD')
        text = self._run('--list')
        self.assertIn('In House Co', text)
        self.assertIn('In-house book', text)
        self.assertNotIn('Ordinary Co', text)

    def test_apply_twice_reports_no_change_and_adds_no_second_audit_row(self):
        for _ in range(2):
            self._run('--partner-code', 'IHC', '--off', '--reason',
                      'In-house book', '--apply')
        self.assertEqual(models.AuditLog.objects.filter(
            action=partners.PAYABILITY_AUDIT_ACTION).count(), 1)

    def test_the_reversal_runs_through_the_same_command(self):
        self._run('--partner-code', 'IHC', '--off', '--reason', 'x',
                  '--apply')
        self._run('--partner-code', 'IHC', '--on', '--apply')
        self.partner.refresh_from_db()
        self.assertTrue(self.partner.is_payable)
        self.assertEqual(self.partner.non_payable_reason, '')


class NoEngineImportPinTests(TestCase):

    def test_partners_does_not_import_engine(self):
        # RECALIBRATED s107 follow-on 48 (AUD-A2-003 / AUD-A2-006).
        # This body used to be `assertNotIn('engine', vars(...))`, which
        # by Python import semantics catches ONLY the `from core import
        # engine` spelling - `from core.engine import X`, `import
        # core.engine`, an `as` alias and any function-local import all
        # load engine.py and left it green. NO ASSERTION WAS DROPPED: the
        # count fell because both moved into assert_no_engine_import,
        # which makes the SAME name-binding assertion AND an AST walk over
        # every import statement at any depth. The helper's own behaviour
        # - that it catches all five spellings, flags calc_runs (which
        # imports the engine by design), and does not fire on innocent
        # imports - is pinned in tests_seam_imports.
        assert_no_engine_import(self, partners)


# ---------------------------------------------------------------------------
# PAY-7 / AUD-P6-001 - the switch is ENFORCED and now also VISIBLE
# ---------------------------------------------------------------------------
# It was enforced in calc_runs and invoices.generate_batch from s91 and
# appeared in no serializer, view or frontend file. Tirupati (D-04) was
# blocked in code and invisible on every screen: its rows simply never
# acquired a figure and nothing said why.

class PayabilityIsVisibleTests(APITestCase):
    def setUp(self):
        self.admin = models.User.objects.create_user(
            'admin-vis', password='x', role=models.Role.ADMIN)
        self.client.force_authenticate(self.admin)
        self.partner = _partner('Tirupati Test Entity')
        partners.set_payable(self.partner, False,
                             reason='In-house business - no payout (D-04).',
                             actor=self.admin)

    def test_the_partner_directory_row_carries_it(self):
        resp = self.client.get('/api/partners/')
        self.assertEqual(resp.status_code, 200)
        payload = resp.json()
        rows = payload['results'] if isinstance(payload, dict) else payload
        row = [r for r in rows if r['id'] == self.partner.id][0]
        self.assertFalse(row['is_payable'])
        self.assertIn('no payout', row['non_payable_reason'])

    def test_a_payable_partner_reads_as_payable(self):
        other = _partner('Ordinary Partner')
        resp = self.client.get('/api/partners/%d/' % other.id)
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.json()['is_payable'])
        self.assertEqual(resp.json()['non_payable_reason'], '')
