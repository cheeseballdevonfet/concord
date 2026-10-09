"""RECON-MATCH-1 (s109 follow-on 10) - declared per-insurer policy-number
match rules. Runs in the preship gate.

Measured on the real July statements: Tata AIG prints the 10-digit core the
book carries with a 2/4-digit endorsement suffix (28 records), ICICI Lombard's
health file wraps the core as 4225/<core>/00/0000 (5), HDFC ERGO's file drops
the book's spaces (4), and one book number carries a stray trailing comma.
The exact key scored every one of them NOT_FOUND - a HOLD on a policy the
insurer's own statement lists.

Claims pinned here, each RED without the change:
  * no rule = byte-identical keys (every other insurer is untouched);
  * a declared rule keys both sides on the captured core, in production
    (reconcile_workbook) and in the dry run alike;
  * two book policies sharing one core are HELD as ambiguous, never merged;
  * a pattern that cannot yield exactly one core refuses at the save.

Fixtures are SYNTHETIC; no client data. Nothing here computes a payout.
"""
from datetime import date
from decimal import Decimal

from django.test import TestCase

from core import models, recon, recon_dryrun, recon_statement_maps

JUL = date(2026, 7, 1)
INSURER = 'Acme General Insurance Ltd'

TATA_RULE = {
    'policy_no_book_pattern': '([0-9]{10})(?:[0-9]{2}|[0-9]{4})',
    'policy_no_statement_pattern': '([0-9]{10})',
}

LAYOUT = {
    'insurer': INSURER,
    'sheet_name': '',
    'header_row_index': 0,
    'column_map': {
        'policy_no': 'Pol Ref',
        'premium': 'Prem Base',
        'incoming_commission': 'Comm Recd',
    },
}

# The statement prints the core only.
CORE_STATEMENT = (
    b'Pol Ref\tPrem Base\tComm Recd\n'
    b'6206496433\t10000.00\t2500.00\n'
    b'6170632564\t8000.00\t2000.00\n'
    b'0239792220\t5000.00\t1200.00\n'
    b'7000000001\t4000.00\t900.00\n'
)


def rule_of(decl):
    mapping, _ins = recon_statement_maps.build_mapping_from_decl(decl)
    return recon.policy_no_match_rule_of(mapping)


def keys_equal(rule, book_no, statement_no, insurer=INSURER):
    return (recon.policy_key_under(rule, recon.BOOK, insurer, book_no)
            == recon.policy_key_under(rule, recon.STATEMENT, insurer,
                                      statement_no))


def make_book(numbers):
    """numbers: [(policy_no, net_premium)] -> CALCULATED July records."""
    insurer = models.Insurer.objects.create(canonical_name=INSURER)
    partner = models.Partner.objects.create(
        name='Acme Partners', partner_type=models.PartnerType.TYPE_1,
        gst_registered=False, tds_basis=models.TdsBasis.INDIVIDUAL)
    batch = models.IngestionBatch.objects.create(
        cycle_month=JUL, source=models.PolicySource.UPLOAD)
    for no, net in numbers:
        pol = models.Policy.objects.create(
            policy_no=no, partner=partner,
            insurer=insurer.canonical_name, insurer_ref=insurer,
            ingestion_batch=batch, product=models.ProductLine.MOTOR,
            segment='', net_premium=Decimal(net), issue_date=JUL,
            source=models.PolicySource.UPLOAD)
        np = Decimal('500.00')
        models.CommissionRecord.objects.create(
            policy=pol, status=models.CommissionStatus.CALCULATED,
            rate_used=Decimal('10'), gross_referral=np,
            gst_amount=Decimal('0.00'), final_referral=np,
            tds_pct=Decimal('10'), tds_amount=Decimal('0.00'),
            net_payable=np)
    return insurer


class MatchKeyTests(TestCase):

    def test_no_rule_is_byte_identical_to_the_exact_key(self):
        for no in ('6206496433 00 00', '3001/399890195/01/000,', 'P-1 a',
                   '', '0239792220-02', '4225/1000815738/00/0000'):
            for side in (recon.BOOK, recon.STATEMENT):
                self.assertEqual(
                    recon.policy_key_under(None, side, INSURER, no),
                    recon.policy_match_key(INSURER, no), no)

    def test_tata_core_matches_every_measured_book_spelling(self):
        rule = rule_of(dict(LAYOUT, **TATA_RULE))
        for book, stmt in (('617063256400', '6170632564'),
                           ('6206496433 00 00', '6206496433'),
                           ('6204802313 01 00', '6204802313'),
                           ('0239792220-02', '0239792220')):
            self.assertTrue(keys_equal(rule, book, stmt), book)
        # Without the rule the same pairs never meet.
        self.assertFalse(keys_equal(None, '617063256400', '6170632564'))

    def test_tata_rule_does_not_stretch_to_other_lengths(self):
        rule = rule_of(dict(LAYOUT, **TATA_RULE))
        # A 1- or 3-digit tail fits no declared suffix: whole form, no match.
        self.assertFalse(keys_equal(rule, '61706325640', '6170632564'))
        self.assertFalse(keys_equal(rule, '6170632564000', '6170632564'))
        # A different core never meets.
        self.assertFalse(keys_equal(rule, '617063256500', '6170632564'))

    def test_icici_wrap_and_long_forms(self):
        decl = recon_statement_maps.STATEMENT_LAYOUTS['ICICI_LOMBARD']
        rule = rule_of(dict(decl, insurer=INSURER))
        self.assertTrue(keys_equal(rule, '100081573800',
                                   '4225/1000815738/00/0000'))
        self.assertTrue(keys_equal(rule, '3001/399890195/01/000',
                                   '3001/399890195/01/000'))
        # The stray trailing comma on a book number.
        self.assertTrue(keys_equal(rule, '3001/399890195/01/000,',
                                   '3001/399890195/01/000'))
        self.assertFalse(keys_equal(rule, '100081573900',
                                    '4225/1000815738/00/0000'))

    def test_icici_wrap_under_any_product_code_and_a_renewal(self):
        # 2026-10-09, the August cycle files: the wrap carries a product
        # code that is not always 4225 and a middle block that is '01' on a
        # renewal; the book has the core plus that block. The July-only rule
        # scored these NOT_FOUND. Numbers are the statement's own shapes
        # with synthetic digits.
        decl = recon_statement_maps.STATEMENT_LAYOUTS['ICICI_LOMBARD']
        rule = rule_of(dict(decl, insurer=INSURER))
        for book, stmt in (('100014000701', '4226/1000140007/01/0000'),
                           ('100016000301', '4193/1000160003/01/0000'),
                           ('100086000200', '4226/1000860002/00/0000'),
                           ('100087000200', '4008/1000870002/00/0000')):
            self.assertTrue(keys_equal(rule, book, stmt), stmt)

    def test_icici_renewal_never_meets_its_first_year(self):
        decl = recon_statement_maps.STATEMENT_LAYOUTS['ICICI_LOMBARD']
        rule = rule_of(dict(decl, insurer=INSURER))
        # Same core, another year: two policies, two keys.
        self.assertFalse(keys_equal(rule, '100014000701',
                                    '4226/1000140007/00/0000'))
        self.assertFalse(keys_equal(rule, '100014000700',
                                    '4226/1000140007/01/0000'))
        # A last block other than 0000 is not unwrapped.
        self.assertFalse(keys_equal(rule, '100014000701',
                                    '4226/1000140007/01/0001'))
        # The long motor form (18 digits) is never read as a wrap.
        self.assertFalse(keys_equal(rule, '139989019501',
                                    '3001/399890195/01/000'))

    def test_hdfc_compares_on_letters_and_digits(self):
        decl = recon_statement_maps.STATEMENT_LAYOUTS['HDFC_ERGO']
        rule = rule_of(dict(decl, insurer=INSURER))
        self.assertTrue(keys_equal(rule, '2302 2087 3770 2500 000',
                                   '2302208737702500000'))
        self.assertFalse(keys_equal(rule, '2302 2087 3770 2500 001',
                                    '2302208737702500000'))

    def test_a_pattern_must_yield_exactly_one_core(self):
        self.assertEqual(recon.validate_match_pattern('', 'f'), '')
        self.assertEqual(recon.validate_match_pattern(' (.+) ', 'f'), '(.+)')
        for bad in ('[0-9]{10}', '([0-9])([0-9])', '([0-9', '(' + 'x' * 100 + ')'):
            with self.assertRaises(ValueError, msg=bad):
                recon.validate_match_pattern(bad, 'f')

    def test_only_the_measured_layouts_declare_a_rule(self):
        declared = {name for name, decl
                    in recon_statement_maps.STATEMENT_LAYOUTS.items()
                    if decl.get('policy_no_book_pattern')
                    or decl.get('policy_no_statement_pattern')}
        # RECALIBRATED 2026-10-08 (D-86): Zuno joins - its statement pads
        # every policy number to 17 digits with leading zeros and the book
        # writes the health ones bare, measured on the August file.
        self.assertEqual(declared, {'TATA_AIG', 'ICICI_LOMBARD', 'HDFC_ERGO',
                                    'ZUNO'})
        tata = recon_statement_maps.STATEMENT_LAYOUTS['TATA_AIG']
        self.assertEqual(
            (tata['policy_no_book_pattern'],
             tata['policy_no_statement_pattern']),
            (TATA_RULE['policy_no_book_pattern'],
             TATA_RULE['policy_no_statement_pattern']))
        for name in declared:
            decl = recon_statement_maps.STATEMENT_LAYOUTS[name]
            for field in ('policy_no_book_pattern',
                          'policy_no_statement_pattern'):
                self.assertEqual(
                    recon.validate_match_pattern(decl[field], field),
                    decl[field], '%s.%s' % (name, field))


class ProductionReconcileTests(TestCase):
    """reconcile_workbook - the production run - keys both sides through the
    mapping's rule."""

    def _run(self, decl):
        mapping, _ins = recon_statement_maps.build_mapping_from_decl(decl)
        mapping.name = 'match-%d' % models.MisColumnMapping.objects.count()
        mapping.save()
        run = models.ReconciliationRun.objects.create(cycle_month=JUL)
        return recon.reconcile_workbook(
            run, CORE_STATEMENT, recon.default_scope_for_cycle(JUL),
            mapping=mapping)

    def test_without_the_rule_every_suffixed_number_is_not_found(self):
        make_book([('6206496433 00 00', '10000.00'),
                   ('617063256400', '8000.00'),
                   ('0239792220-02', '5000.00')])
        report = self._run(LAYOUT)
        self.assertEqual((report['total'], report['matched'],
                          report['not_found']), (3, 0, 3))

    def test_with_the_rule_they_match_their_statement_rows(self):
        make_book([('6206496433 00 00', '10000.00'),
                   ('617063256400', '8000.00'),
                   ('0239792220-02', '5000.00')])
        report = self._run(dict(LAYOUT, **TATA_RULE))
        self.assertEqual((report['total'], report['matched'],
                          report['not_found']), (3, 3, 0))
        item = models.ReconciliationItem.objects.get(
            commission_record__policy__policy_no='6206496433 00 00')
        self.assertEqual(item.insurer_mis_row.policy_no, '6206496433')
        self.assertFalse(item.payout_hold)

    def test_two_book_policies_sharing_a_core_are_held_not_merged(self):
        make_book([('620649643300', '10000.00'),
                   ('620649643301', '10000.00')])
        report = self._run(dict(LAYOUT, **TATA_RULE))
        self.assertEqual(report['matched'], 0)
        self.assertEqual(report['mismatch'], 2)
        for item in models.ReconciliationItem.objects.all():
            self.assertTrue(item.payout_hold)
            self.assertIn('shared by more than one record', item.hold_reason)

    def test_a_premium_difference_still_holds_under_the_rule(self):
        make_book([('617063256400', '8000.50')])
        report = self._run(dict(LAYOUT, **TATA_RULE))
        self.assertEqual((report['matched'], report['mismatch']), (0, 1))


class DryRunParityTests(TestCase):
    """The dry run reads the rule from the layout and lands on production's
    verdicts."""

    def test_dry_run_counts_equal_production_under_the_rule(self):
        make_book([('6206496433 00 00', '10000.00'),
                   ('617063256400', '8000.00'),
                   ('0239792220-02', '5100.00'),
                   ('9999999999 00', '100.00')])
        layout = dict(LAYOUT, **TATA_RULE)
        dry = recon_dryrun.dry_run(JUL, [
            {'filename': 'tata.txt', 'data': CORE_STATEMENT,
             'layout': layout}])
        combined = dry['combined']['record_verdicts']
        per_file = dry['files'][0]
        self.assertEqual(per_file['mis_row_fate'].get(
            'matches_reconcilable_record'), 3)
        mapping, _ins = recon_statement_maps.build_mapping_from_decl(layout)
        mapping.name = 'parity'
        mapping.save()
        run = models.ReconciliationRun.objects.create(cycle_month=JUL)
        prod = recon.reconcile_workbook(
            run, CORE_STATEMENT, recon.default_scope_for_cycle(JUL),
            mapping=mapping)
        self.assertEqual((prod['total'], prod['matched'], prod['mismatch'],
                          prod['not_found']), (4, 2, 1, 1))
        self.assertEqual(combined.get(models.MatchResult.MATCHED, 0),
                         prod['matched'])
        self.assertEqual(combined.get(models.MatchResult.MISMATCH, 0),
                         prod['mismatch'])
        self.assertEqual(combined.get(models.MatchResult.NOT_FOUND, 0),
                         prod['not_found'])
        self.assertEqual(per_file['record_verdicts'], combined)


class MappingSaveTests(TestCase):

    def setUp(self):
        self.insurer = models.Insurer.objects.create(canonical_name=INSURER)

    def _data(self, **extra):
        return dict({'name': 'm', 'insurer': self.insurer,
                     'column_map': dict(LAYOUT['column_map']),
                     'sheet_name': '', 'header_row_index': 0,
                     'is_active': True}, **extra)

    def test_the_rule_survives_the_save_and_the_audit_row(self):
        saved = recon.save_mapping(None, self._data(**TATA_RULE))
        saved.refresh_from_db()
        self.assertEqual(saved.policy_no_book_pattern,
                         TATA_RULE['policy_no_book_pattern'])
        audit = models.AuditLog.objects.get(entity_type='MisColumnMapping',
                                            entity_id=str(saved.pk))
        self.assertEqual(audit.after_values['policy_no_statement_pattern'],
                         TATA_RULE['policy_no_statement_pattern'])
        self.assertIsNotNone(recon.policy_no_match_rule_of(saved))

    def test_a_bad_pattern_refuses_at_the_save(self):
        with self.assertRaises(ValueError):
            recon.save_mapping(None, self._data(
                policy_no_book_pattern='[0-9]{10}'))
        self.assertEqual(models.MisColumnMapping.objects.count(), 0)

    def test_the_rule_is_on_the_mapping_read_shape(self):
        from core import serializers
        saved = recon.save_mapping(None, self._data(**TATA_RULE))
        data = serializers.MisColumnMappingSerializer(saved).data
        self.assertEqual(data['policy_no_book_pattern'],
                         TATA_RULE['policy_no_book_pattern'])
        self.assertEqual(data['policy_no_statement_pattern'],
                         TATA_RULE['policy_no_statement_pattern'])
