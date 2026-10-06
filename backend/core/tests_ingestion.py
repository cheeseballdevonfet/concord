"""M1 ingestion behavior tests (Sprint 2). Runs in the preship behavior gate.

Proves the front-door safety posture: every row is validated, resolved against
the masters, and de-duplicated; anything broken/ambiguous is SURFACED with a
reason (ERROR / HELD / DUPLICATE) and never consolidated - NO SILENT WRONG
PAYOUT at ingestion. Also proves the M1 -> M2 -> engine chain: a consolidated
policy carries the CANONICAL insurer string, so the engine's unchanged rate
join resolves.

Fixtures are SYNTHETIC in-memory workbooks (openpyxl -> BytesIO); no client
data, no committed binaries.
"""
import io
from datetime import date
from decimal import Decimal

import openpyxl
from django.test import TestCase
from unittest import mock

from core import ingestion, models, normalize

STD_HEADERS = ['Policy Number', 'Segment', 'Product Name', 'Policy Type',
               'Insurer Company', 'Partner', 'Net Premium', 'Sum Insured',
               'Issue Date']
STD_MAP = {
    'policy_no': 'Policy Number', 'product': 'Segment',
    'segment': 'Product Name', 'plan_type': 'Policy Type',
    'insurer': 'Insurer Company', 'partner': 'Partner',
    'net_premium': 'Net Premium', 'sum_insured': 'Sum Insured',
    'issue_date': 'Issue Date',
}


def build_xlsx(data_rows, headers=STD_HEADERS, header_row_index=0,
               sheet_title='Sheet1'):
    """A synthetic workbook: `header_row_index` filler rows, then the header,
    then the data rows. Returns a seekable BytesIO."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = sheet_title
    for i in range(header_row_index):
        ws.append(['(banner row %d)' % (i + 1)])
    ws.append(headers)
    for r in data_rows:
        ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


def make_template(header_row_index=0, column_map=None, sheet_name='', **kw):
    # Unique name per call (SourceTemplate.name is unique) so a test can stage
    # more than one batch.
    name = kw.pop('name', 'T%d' % models.SourceTemplate.objects.count())
    return models.SourceTemplate.objects.create(
        name=name,
        source=models.PolicySource.UPLOAD,
        sheet_name=sheet_name,
        header_row_index=header_row_index,
        column_map=column_map or STD_MAP, **kw)


def seed_insurer(canonical='Acme General Insurance Ltd', aliases=()):
    ins = models.Insurer.objects.create(canonical_name=canonical)
    for a in aliases:
        models.InsurerAlias.objects.create(insurer=ins, raw_name=a)
    return ins


def seed_partner(name='Bright Referrals', aliases=(), **kw):
    defaults = dict(partner_type=models.PartnerType.TYPE_1,
                    gst_registered=True,
                    tds_basis=models.TdsBasis.ORGANISATION)
    defaults.update(kw)
    p = models.Partner.objects.create(name=name, **defaults)
    for a in aliases:
        models.PartnerAlias.objects.create(partner=p, raw_name=a)
    return p


def row(policy_no='POL-1', product='Health', segment='Retail',
        plan='Fresh', insurer='Acme General Insurance Ltd',
        partner='Bright Referrals', net='10000', si='500000',
        issue='2026-05-15'):
    return [policy_no, product, segment, plan, insurer, partner, net, si,
            issue]


def stage(data_rows, template=None, header_row_index=0):
    template = template or make_template(header_row_index=header_row_index)
    batch = models.IngestionBatch.objects.create(
        cycle_month=date(2026, 5, 1), source=models.PolicySource.UPLOAD,
        source_template=template)
    buf = build_xlsx(data_rows, header_row_index=header_row_index)
    ingestion.ingest_workbook(batch, buf)
    return batch


# --------------------------------------------------------------------------
# normalize.py units
# --------------------------------------------------------------------------

class NormalizeTests(TestCase):
    def test_name_folds_case_and_whitespace(self):
        self.assertEqual(normalize.normalize_name('  CENTRUM  '), 'centrum')
        self.assertEqual(normalize.normalize_name('HDFC   Ergo'), 'hdfc ergo')
        self.assertEqual(normalize.normalize_name(None), '')

    def test_name_does_not_strip_semantic_suffix(self):
        # 'MMPL' and 'MMPL - Naman Pansari' must NOT collapse (that needs an
        # explicit alias, not a guessed transform).
        self.assertNotEqual(normalize.normalize_name('MMPL'),
                            normalize.normalize_name('MMPL - Naman Pansari'))

    def test_policy_no_upper_and_collapse(self):
        self.assertEqual(normalize.normalize_policy_no(' d189414912kk '),
                         'D189414912KK')
        self.assertEqual(normalize.normalize_policy_no('620  6247263'),
                         '620 6247263')

    def test_policy_no_strips_excel_text_marker(self):
        # PAY-2 / AUD-P1-001. The client's book stores '`B6186758'; the
        # insurer MIS sends 'B6186758'. Before this, the match key could
        # NEVER join them - 20 of 35 payable July records were NOT_FOUND.
        self.assertEqual(normalize.normalize_policy_no('`B6186758'),
                         'B6186758')
        self.assertEqual(normalize.normalize_policy_no('`B6186758'),
                         normalize.normalize_policy_no('B6186758'))
        # Every marker Excel/Word substitutes, and a doubled one.
        for marked in ("'620 6247263", chr(0x2018) + '620 6247263',
                       chr(0x2019) + '620 6247263', '``620 6247263'):
            self.assertEqual(normalize.normalize_policy_no(marked),
                             '620 6247263')

    def test_strip_text_marker_preserves_the_visible_cell(self):
        # What we STORE is what the client sees: case and internal spacing
        # survive; only the leading marker goes.
        self.assertEqual(normalize.strip_text_marker('`d189414912kk'),
                         'd189414912kk')
        self.assertEqual(normalize.strip_text_marker(' ` 620 6247263 '),
                         '620 6247263')
        # A marker that is NOT leading is content and is kept.
        self.assertEqual(normalize.strip_text_marker("AB'CD"), "AB'CD")
        # A cell of nothing but markers is a MISSING number (-> ERROR row),
        # never a fabricated identifier.
        self.assertEqual(normalize.strip_text_marker('``'), '')
        self.assertEqual(normalize.strip_text_marker(None), '')

    def test_dedup_key_ignores_the_text_marker(self):
        # The key must not depend on a spreadsheet formatting character, or
        # a re-ingest of the same policy from a cleaner export would stage a
        # TWIN policy (double payout).
        self.assertEqual(
            normalize.policy_dedup_key('Acme', '`P1', date(2025, 5, 1), 'A'),
            normalize.policy_dedup_key('Acme', 'P1', date(2025, 5, 1), 'A'))

    def test_dedup_key_renewal_differs_by_date(self):
        a = normalize.policy_dedup_key('Acme', 'P1', date(2025, 5, 1),
                                       'Asha Verma')
        b = normalize.policy_dedup_key('Acme', 'P1', date(2026, 5, 1),
                                       'Asha Verma')
        self.assertNotEqual(a, b)   # renewal = distinct identity
        c = normalize.policy_dedup_key('acme', ' p1 ', date(2025, 5, 1),
                                       ' ASHA  verma ')
        self.assertEqual(a, c)      # case/whitespace invariant

    def test_dedup_key_customer_name_in_identity(self):
        # DR-4 (2026-07-15 domain-review amendment): the identity is
        # 4-part - the same insurer/number/date under a DIFFERENT customer
        # is a DISTINCT policy (real numbers collide across customers),
        # never folded into one identity.
        a = normalize.policy_dedup_key('Acme', 'P1', date(2025, 5, 1),
                                       'Asha Verma')
        b = normalize.policy_dedup_key('Acme', 'P1', date(2025, 5, 1),
                                       'Vikram Rao')
        self.assertNotEqual(a, b)
        # Blank and None customer collapse to ONE identity (documented
        # limit, mirroring the undated-row limit).
        blank = normalize.policy_dedup_key('Acme', 'P1', date(2025, 5, 1), '')
        none = normalize.policy_dedup_key('Acme', 'P1', date(2025, 5, 1),
                                          None)
        self.assertEqual(blank, none)
        self.assertNotEqual(a, blank)

    def test_dedup_key_max_component_lengths_fit_field(self):
        # Field-size derivation: insurer canonical_name <= 200, policy_no
        # <= 100, isoformat date 10, customer_name <= 200, 3 separators
        # -> 513 max; the stored CharFields are 600.
        key = normalize.policy_dedup_key('I' * 200, 'P' * 100,
                                         date(2025, 5, 1), 'C' * 200)
        self.assertLessEqual(len(key), 600)


class ParseDecimalTests(TestCase):
    def test_strips_separators_and_currency_noise(self):
        self.assertEqual(ingestion.parse_decimal('1,00,000'),
                         Decimal('100000'))
        self.assertEqual(ingestion.parse_decimal(chr(0x20b9) + '12,345.50'),
                         Decimal('12345.50'))
        self.assertEqual(ingestion.parse_decimal(12345), Decimal('12345'))

    def test_unparseable_is_none_never_guessed(self):
        for bad in ('N/A', '', '  ', 'abc', None, True):
            self.assertIsNone(ingestion.parse_decimal(bad),
                              'expected None for %r' % (bad,))

    def test_negative_sign_preserved_not_flipped(self):
        # A negative stays negative (never silently made positive); the engine
        # then HOLDs a negative net premium downstream.
        self.assertEqual(ingestion.parse_decimal('-500'), Decimal('-500'))


class ParseHardeningTests(TestCase):
    """AUD-E1-003 (s87): the front-door parsers REFUSE ambiguous or
    non-finite source text - LOUD ERROR, never a guessed number or a
    silently dropped date. No such input exists in the real day-first
    Indian files today; this is the no-silent-wrong-number rule applied at
    the front door."""

    def test_non_finite_text_is_none(self):
        # Decimal('NaN') is NOT None, so a quiet NaN previously slipped
        # past the required-field is-not-None check into a VALID row.
        for bad in ('NaN', 'nan', 'inf', 'Infinity', '-Infinity'):
            self.assertIsNone(ingestion.parse_decimal(bad), bad)

    def test_non_finite_float_is_none(self):
        self.assertIsNone(ingestion.parse_decimal(float('nan')))
        self.assertIsNone(ingestion.parse_decimal(float('inf')))

    def test_european_decimal_comma_refused_not_100x(self):
        # '1,50' is European 1.5 - blind comma-stripping read it as 150
        # (100x). Genuinely ambiguous -> None, never a guessed magnitude.
        for bad in ('1,50', '1234,56', '1,5'):
            self.assertIsNone(ingestion.parse_decimal(bad), bad)

    def test_european_mille_format_refused(self):
        # '1.234,56' (dot-thousands, comma-decimal): the trailing comma IS
        # the decimal - stripping it would misread the amount.
        self.assertIsNone(ingestion.parse_decimal('1.234,56'))

    def test_malformed_groups_refused_when_a_decimal_dot_is_present(self):
        # s87 REVIEW FIND: the both-separators branch validated only the
        # separator ORDER, so a malformed '12,3.45' was minted into 123.45
        # at the net_premium front door - the very guessing this guard
        # exists to stop. The group SHAPE must be checked on the integer
        # part whether or not a decimal dot follows.
        for bad in ('12,3.45', '1,2.5', '1,23.45', '12,345,6.78'):
            self.assertIsNone(ingestion.parse_decimal(bad), bad)

    def test_leading_zero_group_refused(self):
        # '0,500' is European 0.5, never Indian/western grouping (no real
        # grouped number carries a leading-zero first group) - refusing it
        # avoids a silent 1000x.
        for bad in ('0,500', '00,500', '0,5'):
            self.assertIsNone(ingestion.parse_decimal(bad), bad)

    def test_real_grouping_still_parses(self):
        # Indian 2-2-3 and western 3-3-3 grouping keep working, with dot
        # decimals, signs and currency noise.
        self.assertEqual(ingestion.parse_decimal('1,50,000'),
                         Decimal('150000'))
        self.assertEqual(ingestion.parse_decimal('150,000.25'),
                         Decimal('150000.25'))
        self.assertEqual(ingestion.parse_decimal('1,234'), Decimal('1234'))
        self.assertEqual(ingestion.parse_decimal('-1,234'), Decimal('-1234'))
        self.assertEqual(ingestion.parse_decimal('12,34,567'),
                         Decimal('1234567'))


class ParseHardeningRowTests(TestCase):
    """The same three probes end-to-end: each must land as an ERROR row at
    staging, not a VALID row carrying a wrong number / a silently dropped
    date."""

    def setUp(self):
        seed_insurer()
        seed_partner()

    def _one(self, **overrides):
        batch = stage([row(**overrides)])
        return batch.rows.get()

    def test_nan_net_premium_errors(self):
        r = self._one(net='NaN')
        self.assertEqual(r.status, models.IngestionRowStatus.ERROR)
        self.assertIn('net_premium', r.reason)

    def test_european_comma_net_premium_errors(self):
        r = self._one(net='1,50')
        self.assertEqual(r.status, models.IngestionRowStatus.ERROR)
        self.assertIn('net_premium', r.reason)

    def test_unreadable_issue_date_errors(self):
        # A PRESENT but unreadable date is an ERROR - the date drives
        # rate-resolution as-of, so it must be fixed at source, never
        # silently priced date-less. '31/02/2026' is no date in any
        # reading.
        r = self._one(issue='31/02/2026')
        self.assertEqual(r.status, models.IngestionRowStatus.ERROR)
        self.assertIn('issue date', r.reason.lower())
        self.assertIn('31/02/2026', r.reason)

    def test_a_value_that_proves_its_own_order_is_read_that_way(self):
        """RECALIBRATED s107 follow-on 59 (AUD-E1-004). This case used to be
        '04/23/2026' asserted as UNREADABLE, on the stance that "a US-format
        value must be fixed at source". It is not unreadable: 23 cannot be a
        month, so the value can only mean 23 April, and reading it correctly
        beats erroring on it. NO ASSERTION WAS DROPPED - the unreadable case
        above keeps its own test with a value that really is unreadable, and
        the DANGEROUS half of the old stance is now pinned harder in
        test_a_us_date_in_a_day_first_file_is_a_CONTRADICTION: in a layout
        that DECLARES day-first, the same value is refused as a conflict,
        which is stronger than calling it unreadable."""
        r = self._one(issue='04/23/2026')
        self.assertEqual(r.status, models.IngestionRowStatus.VALID)
        self.assertEqual(r.issue_date, date(2026, 4, 23))

    def test_an_ambiguous_date_under_no_declaration_is_REFUSED(self):
        """The defect this closes. '04/03/2026' used to stage VALID as
        4 March, silently, because a global tuple was day-first only - and
        the issue date picks WHICH MONTH'S GRID the policy prices on
        (D-43/D-49), so the silent reading moved money."""
        r = self._one(issue='04/03/2026')
        self.assertEqual(r.status, models.IngestionRowStatus.ERROR)
        self.assertIn('Ambiguous', r.reason)
        # It names BOTH readings, so the operator can tell which they meant.
        self.assertIn('04-03-2026', r.reason)
        self.assertIn('03-04-2026', r.reason)
        self.assertIn('date_format', r.reason)

    def test_a_declared_layout_reads_the_ambiguous_value(self):
        """With the contract stated, the same value is no longer a guess."""
        for declared, expected in (
                (models.SourceDateFormat.DAY_FIRST, date(2026, 3, 4)),
                (models.SourceDateFormat.MONTH_FIRST, date(2026, 4, 3))):
            template = make_template(date_format=declared)
            batch = stage([row(issue='04/03/2026')], template=template)
            got = batch.rows.get()
            self.assertEqual(got.status, models.IngestionRowStatus.VALID,
                             '%s: %s' % (declared, got.reason))
            self.assertEqual(got.issue_date, expected, declared)

    def test_a_us_date_in_a_day_first_file_is_a_CONTRADICTION(self):
        """A file arguing with its own contract is the thing worth catching,
        and it is a different fix from an unreadable cell: either the
        declaration is wrong or this is not the layout it claims to be."""
        template = make_template(
            date_format=models.SourceDateFormat.DAY_FIRST)
        batch = stage([row(issue='04/23/2026')], template=template)
        got = batch.rows.get()
        self.assertEqual(got.status, models.IngestionRowStatus.ERROR)
        self.assertIn('contradicts', got.reason)
        self.assertIn('DAY_FIRST', got.reason)

    def test_an_iso_date_never_needs_a_declaration(self):
        """The control: ISO cannot be read two ways, so an undeclared
        template must not be made harder to use than it was."""
        r = self._one(issue='2026-05-25')
        self.assertEqual(r.status, models.IngestionRowStatus.VALID)
        self.assertEqual(r.issue_date, date(2026, 5, 25))

    def test_empty_issue_date_stays_valid(self):
        # EMPTY stays legitimate (issue_date is optional; the policy HOLDs
        # at calc) - only present-but-garbled is loud.
        r = self._one(issue='')
        self.assertEqual(r.status, models.IngestionRowStatus.VALID)
        self.assertIsNone(r.issue_date)

    def test_whitespace_only_issue_date_is_empty_not_unreadable(self):
        # s87 REVIEW FIND: a whitespace-only cell passed the (None, '')
        # presence check, so the row ERRORed with the self-contradictory
        # message "Unreadable issue date ''". Whitespace IS empty, and
        # empty is legitimate (issue_date is optional).
        r = self._one(issue='   ')
        self.assertEqual(r.status, models.IngestionRowStatus.VALID)
        self.assertIsNone(r.issue_date)

    def test_day_first_issue_date_still_valid(self):
        r = self._one(issue='15/05/2026')
        self.assertEqual(r.status, models.IngestionRowStatus.VALID)
        self.assertEqual(r.issue_date, date(2026, 5, 15))


class JsonableRawTests(TestCase):
    def test_exotic_cell_types_stringified_not_crash(self):
        # An exotic openpyxl cell (a time value) must serialise to a string,
        # not raise at the JSONField write and abort the whole atomic batch.
        from datetime import date, datetime, time
        out = ingestion._jsonable_raw({
            'a': time(10, 30), 'b': 5, 'c': None, 'd': 'x',
            'e': datetime(2026, 5, 1, 9, 0), 'f': date(2026, 5, 1)})
        self.assertEqual(out['a'], '10:30:00')
        self.assertEqual(out['b'], 5)
        self.assertIsNone(out['c'])
        self.assertEqual(out['e'], '2026-05-01T09:00:00')
        self.assertEqual(out['f'], '2026-05-01')


# --------------------------------------------------------------------------
# Resolution against the masters
# --------------------------------------------------------------------------

class ResolutionTests(TestCase):
    def test_insurer_canonical_and_case_match(self):
        ins = seed_insurer()
        self.assertEqual(ingestion.resolve_insurer(
            'acme general insurance ltd'), ins)

    def test_insurer_alias_match(self):
        ins = seed_insurer('ICICI Lombard General Insurance Company Limited',
                           aliases=['ICICI (Kolkata)'])
        self.assertEqual(ingestion.resolve_insurer('ICICI (Kolkata)'), ins)

    def test_insurer_unresolved_is_none_not_guess(self):
        seed_insurer()
        self.assertIsNone(ingestion.resolve_insurer('Unknown Insurer Co'))
        self.assertIsNone(ingestion.resolve_insurer(''))

    def test_inactive_insurer_does_not_resolve(self):
        ins = seed_insurer()
        ins.is_active = False
        ins.save()
        self.assertIsNone(ingestion.resolve_insurer(
            'Acme General Insurance Ltd'))

    def test_partner_alias_maps_cleaned_name(self):
        p = seed_partner('MMPL', aliases=['MMPL - Naman Pansari'])
        self.assertEqual(ingestion.resolve_partner('MMPL - Naman Pansari'), p)
        self.assertEqual(ingestion.resolve_partner('mmpl'), p)

    def test_partner_unresolved_is_none_never_autocreated(self):
        seed_partner()
        before = models.Partner.objects.count()
        self.assertIsNone(ingestion.resolve_partner('Ghost Partner'))
        self.assertEqual(models.Partner.objects.count(), before)


# --------------------------------------------------------------------------
# Parsing (column-map + header detection)
# --------------------------------------------------------------------------

class SegmentCaptureTests(TestCase):
    """PA-1 / D-60. `segment` falls back to the cell the product line was
    read from when a layout maps no `segment` column - every tracked
    layout maps none, so the field was '' by construction on every policy
    ever loaded (the F-8 Remark class). An explicit mapping still wins."""

    NO_SEGMENT_MAP = {k: v for k, v in STD_MAP.items() if k != 'segment'}

    def setUp(self):
        seed_insurer()
        seed_partner()

    def _staged(self, data_row, column_map):
        stage([data_row], template=make_template(column_map=column_map))
        return models.IngestionRow.objects.latest('id')

    def test_unmapped_segment_falls_back_to_the_product_cell(self):
        srow = self._staged(row(product='Health', segment='IGNORED-COLUMN'),
                            self.NO_SEGMENT_MAP)
        self.assertEqual(srow.product, models.ProductLine.HEALTH)
        self.assertEqual(srow.segment, 'Health')

    def test_an_explicit_segment_mapping_still_wins(self):
        srow = self._staged(row(product='Health', segment='Retail'), STD_MAP)
        self.assertEqual(srow.segment, 'Retail')

    def test_an_explicit_mapping_wins_even_when_its_cell_is_blank(self):
        srow = self._staged(row(product='Health', segment=''), STD_MAP)
        self.assertEqual(srow.segment, '')

    def test_the_pa_segment_reaches_the_policy_and_the_health_grid(self):
        """End to end through the real front door: a 'Health-PA' row lands
        on HEALTH (D-47) AND its segment is stored (this change), so the
        resolver can put it on ROW_PA. Both spellings."""
        for spelling in ('Health-PA', 'Health - PA'):
            srow = self._staged(row(policy_no='PA-%d' % len(spelling),
                                    product=spelling),
                                self.NO_SEGMENT_MAP)
            self.assertEqual(srow.product, models.ProductLine.HEALTH,
                             spelling)
            self.assertEqual(srow.segment, spelling)
            self.assertTrue(normalize.is_health_pa_segment(srow.segment))
            batch = srow.batch
            ingestion.consolidate_batch(batch)
            policy = models.Policy.objects.get(policy_no=srow.policy_no)
            self.assertEqual(policy.segment, spelling)
            self.assertEqual(policy.product, models.ProductLine.HEALTH)

    def test_the_overrides_and_the_resolver_share_one_key_list(self):
        for key in normalize.HEALTH_PA_SEGMENT_KEYS:
            self.assertEqual(ingestion.SEGMENT_PRODUCT_OVERRIDES[key],
                             models.ProductLine.HEALTH.value)
            self.assertTrue(normalize.is_health_pa_segment(key))
        self.assertFalse(normalize.is_health_pa_segment('health-travel'))


class ParseTests(TestCase):
    def test_header_row_index_skips_banner_rows(self):
        tmpl = make_template(header_row_index=3)
        buf = build_xlsx([row()], header_row_index=3)
        header, rows = ingestion.parse_workbook(buf, tmpl)
        self.assertIn('Policy Number', header)
        self.assertEqual(len(rows), 1)
        srow, raw = rows[0]
        self.assertEqual(raw['Policy Number'], 'POL-1')
        self.assertEqual(srow, 5)   # 3 banners + header(row4) + data(row5)

    def test_blank_rows_skipped(self):
        tmpl = make_template()
        buf = build_xlsx([row(policy_no='A'), ['', '', '', '', '', '', '',
                                               '', ''], row(policy_no='B')])
        _h, rows = ingestion.parse_workbook(buf, tmpl)
        self.assertEqual(len(rows), 2)

    def test_duplicate_mapped_header_rejected_not_last_wins(self):
        # A second 'Net Premium' column that the template maps to must raise -
        # never silently keep the last column's value.
        tmpl = make_template()
        buf = build_xlsx([row() + [5]], headers=STD_HEADERS + ['Net Premium'])
        with self.assertRaises(ValueError):
            ingestion.parse_workbook(buf, tmpl)

    def test_an_empty_duplicate_of_a_mapped_header_is_ignored(self):
        """DUPCOL-1: the client's real July book carries a second, blank
        'GST' column. A duplicate that is blank on every row carries
        nothing to confuse - the file loads, the filled column is read, and
        the ignored column is named."""
        tmpl = make_template()
        buf = build_xlsx([row(net='10000') + [None], row(policy_no='POL-2', net='2500') + ['']],
                         headers=STD_HEADERS + ['Net Premium'])
        notes = []
        _h, rows = ingestion.parse_workbook(buf, tmpl, notes=notes)
        self.assertEqual([raw['Net Premium'] for _n, raw in rows],
                         ['10000', '2500'])
        self.assertEqual(notes, ["Ignored an empty duplicate 'Net Premium' "
                                 "column (column 10); read column 7."])

    def test_the_filled_copy_wins_whichever_side_it_is_on(self):
        tmpl = make_template()
        headers = list(STD_HEADERS)
        headers[6] = 'Blank'
        data = row(net='')
        data[6] = ''
        buf = build_xlsx([data[:6] + [''] + data[7:] + ['777']],
                         headers=headers[:6] + ['Net Premium'] + headers[7:]
                         + ['Net Premium'])
        _h, rows = ingestion.parse_workbook(buf, tmpl)
        self.assertEqual(rows[0][1]['Net Premium'], '777')

    def test_an_empty_duplicate_is_noted_on_the_staged_batch(self):
        seed_insurer()
        models.Partner.objects.create(
            name='Bright Referrals', partner_type=models.PartnerType.TYPE_1,
            gst_registered=False, tds_basis=models.TdsBasis.INDIVIDUAL)
        tmpl = make_template()
        batch = models.IngestionBatch.objects.create(
            cycle_month=date(2026, 5, 1), source=models.PolicySource.UPLOAD,
            source_template=tmpl)
        buf = build_xlsx([row() + [None]], headers=STD_HEADERS + ['Net Premium'])
        ingestion.ingest_workbook(batch, buf)
        batch.refresh_from_db()
        self.assertIn("Ignored an empty duplicate 'Net Premium'", batch.notes)
        self.assertEqual(batch.counts()['total'], 1)

    def test_cell_str_integral_float_has_no_dot_zero(self):
        self.assertEqual(ingestion._cell_str(78701689.0), '78701689')
        self.assertEqual(ingestion._cell_str(78701689), '78701689')
        self.assertEqual(ingestion._cell_str('78701689'), '78701689')
        self.assertEqual(ingestion._cell_str(None), '')


# --------------------------------------------------------------------------
# S-0 (partner-load sprint): segment -> product overrides
# --------------------------------------------------------------------------

class MapProductOverrideTests(TestCase):
    """Finance 2026-08-03 (ask 3, correspondence/2026-08-03-monday-mail-
    answers-RECEIVED.md): the closure book's TRAVEL segment variants
    Health-Travel / Health - Travel take the TRAVEL grid. The bare token
    'Health' stays HEALTH; anything unlisted is still None -> ERROR, never a
    defaulted product line.

    'Health-PA' is NO LONGER one of them - D-47 (Pooja, 2026-08-26) puts it
    on the HEALTH grid. Pinned by its own test below so the 08-03 reading
    cannot come back by accident."""

    def test_health_travel_variants_map_to_travel(self):
        for token in ('Health-Travel', 'Health - Travel'):
            self.assertEqual(ingestion.map_product(token),
                             models.ProductLine.TRAVEL.value, token)

    def test_case_and_whitespace_noise_still_maps(self):
        """RECALIBRATED 2026-08-27 (D-47). This test used to end with a third
        assertion, `map_product('Health-pa') == TRAVEL`. That assertion did
        not disappear - it MOVED to test_health_pa_maps_to_health_not_travel
        with the opposite expected value, because Pooja reversed the answer it
        encoded. The travel-variant noise coverage here is unchanged and is
        restored to three cases so this test is no weaker than it was."""
        self.assertEqual(ingestion.map_product('  HEALTH-TRAVEL  '),
                         models.ProductLine.TRAVEL.value)
        self.assertEqual(ingestion.map_product('health  -  travel'),
                         models.ProductLine.TRAVEL.value)
        self.assertEqual(ingestion.map_product('Health - TRAVEL'),
                         models.ProductLine.TRAVEL.value)

    def test_health_pa_maps_to_health_not_travel(self):
        """D-47, Pooja 2026-08-26 verbatim "when the policy segment is
        Health." Reverses the 2026-08-03 answer that sent this segment to the
        travel grid. A travel result here would price the next paying
        partner's PA policy on the travel flat rate."""
        for token in ('Health-PA', 'Health-pa', '  HEALTH-PA  ',
                      'health-pa'):
            self.assertEqual(ingestion.map_product(token),
                             models.ProductLine.HEALTH.value, token)
            self.assertNotEqual(ingestion.map_product(token),
                                models.ProductLine.TRAVEL.value, token)

    def test_both_spellings_of_health_pa_are_listed(self):
        """The client writes this segment BOTH ways: her 2026-08-03 mail
        spells it "Health - PA" with spaces, the sheet column spells it
        "Health-PA" without. normalize_name folds case and whitespace but
        KEEPS hyphens, so the two are different keys - which is exactly why
        the travel twin is listed twice. Measured 2026-08-27 before this was
        added: map_product('Health - PA') returned None, an ERROR row."""
        for token in ('Health - PA', 'HEALTH - PA', '  health - pa  '):
            self.assertEqual(ingestion.map_product(token),
                             models.ProductLine.HEALTH.value, token)

    def test_health_pa_is_not_silently_dropped_to_error(self):
        """The fix is a RE-POINT, not a deletion. Removing the key instead
        would make map_product return None, which ERRORs the row - a
        different wrong answer that also loses the policy."""
        self.assertIsNotNone(ingestion.map_product('Health-PA'))
        self.assertIn('health-pa', ingestion.SEGMENT_PRODUCT_OVERRIDES)

    def test_bare_health_stays_health(self):
        self.assertEqual(ingestion.map_product('Health'),
                         models.ProductLine.HEALTH.value)

    def test_unlisted_token_still_none_never_defaulted(self):
        self.assertIsNone(ingestion.map_product('Health-Marine'))
        self.assertIsNone(ingestion.map_product('Crop'))


# --------------------------------------------------------------------------
# s98: Type-of-Policy -> product overrides (D-17 / D-19)
# --------------------------------------------------------------------------

class TypeOfPolicyProductOverrideTests(TestCase):
    """D-17 (Pooja, 2026-08-14, verbatim "It's Travel"): `B6366274` - Care
    Health, `Type Of Policy` = 'Asia' - is TRAVEL, on a row the client's own
    book segments 'Sme'. D-19 settles that `Type of Policy` is THE column to
    rely on, so the override keys on THAT column, not on the segment cell.

    The posture under test is the same one SEGMENT_PRODUCT_OVERRIDES holds:
    the table RE-POINTS a product the book already stated, and an unlisted
    type changes nothing."""

    def test_asia_repoints_sme_to_travel(self):
        self.assertEqual(
            ingestion.apply_type_of_policy_product_override(
                models.ProductLine.SME.value, {'type_of_policy': 'Asia'}),
            models.ProductLine.TRAVEL.value)

    def test_case_and_whitespace_noise_still_repoints(self):
        for token in ('  ASIA  ', 'asia', 'AsIa', 'Asia  '):
            self.assertEqual(
                ingestion.apply_type_of_policy_product_override(
                    models.ProductLine.SME.value,
                    {'type_of_policy': token}),
                models.ProductLine.TRAVEL.value, token)

    def test_unlisted_type_leaves_the_product_exactly_as_mapped(self):
        for token in ('Fire Insurance', 'Group Mediclaim', 'Family',
                      'Burglary Insurance', ''):
            self.assertEqual(
                ingestion.apply_type_of_policy_product_override(
                    models.ProductLine.SME.value,
                    {'type_of_policy': token}),
                models.ProductLine.SME.value, token)

    def test_the_answered_regions_repoint_to_travel(self):
        """RECALIBRATED 2026-09-10 (s109): this test used to pin that 'Europe'
        and 'WW excl US/CAN- Silver' STAY on SME, because Pooja had answered
        on 'Asia' alone (F-5). She answered on them on 2026-09-09 (item 6,
        verbatim "Yes" to "every Care Health travel-region plan as Travel,
        whatever the Segment says?" - D-66), so the assertion is INVERTED:
        both now re-point to TRAVEL, exactly as the July book spells them,
        with case and whitespace noise tolerated by normalize_name."""
        for token in ('Europe', 'WW excl US/CAN- Silver', 'EUROPE',
                      '  ww excl us/can- silver '):
            self.assertEqual(
                ingestion.apply_type_of_policy_product_override(
                    models.ProductLine.SME.value,
                    {'type_of_policy': token}),
                models.ProductLine.TRAVEL.value, token)

    def test_an_unlisted_region_token_still_stays_on_the_segment_line(self):
        """D-66 is a LIST, not a pattern: a Care travel-region token nobody
        has answered on leaves the product exactly as the segment mapped
        it - it then HOLDs on the SME sub-line rather than paying."""
        for token in ('Americas', 'WW incl US/CAN- Gold', 'Schengen'):
            self.assertEqual(
                ingestion.apply_type_of_policy_product_override(
                    models.ProductLine.SME.value,
                    {'type_of_policy': token}),
                models.ProductLine.SME.value, token)

    # RECALIBRATED 2026-08-26 (s102): the two tests that pinned the 08-19
    # reading - test_group_personal_accident_repoints_sme_to_health and
    # test_pa_case_and_whitespace_noise_still_repoints - are REMOVED and
    # replaced by the two below asserting the OPPOSITE, because Pooja's
    # 2026-08-26 answer (follow-up item 1) says a GROUP personal accident
    # policy takes the SME grid. The gate is not weakened: the same inputs
    # are still pinned, to the corrected product, and reverting
    # ingestion.py turns them RED (fix_proof).
    def test_group_personal_accident_stays_on_the_sme_grid(self):
        """D-23 CORRECTED 2026-08-26 (Pooja, verbatim "There are 2 policies:
        PA takes the health policy, GPA takes SME Grid"). The 2026-08-19
        reading sent a GROUP personal accident row to HEALTH; a group PA
        policy is SME business on the SME grid's GMC/GPA/GTLI row (her own
        July working prices `0239922493` at 0.05 = that row on the TYPE_2
        book). Re-pointing it would price Rs 30,508.47 on the health PA row
        at 15% instead of 5%."""
        self.assertEqual(
            ingestion.apply_type_of_policy_product_override(
                models.ProductLine.SME.value,
                {'type_of_policy': 'Group Personal Accident'}),
            models.ProductLine.SME.value)

    def test_gpa_case_and_whitespace_noise_stays_on_sme_too(self):
        for token in ('GROUP PERSONAL ACCIDENT', 'group personal accident',
                      '  Group Personal Accident  '):
            self.assertEqual(
                ingestion.apply_type_of_policy_product_override(
                    models.ProductLine.SME.value,
                    {'type_of_policy': token}),
                models.ProductLine.SME.value, token)

    def test_an_individual_pa_row_keeps_the_files_product(self):
        # No individual PA row has ever been observed, so no spelling is
        # listed: the file's product stands, and pa_guard holds a HEALTH
        # one that did not price on ROW_PA. Never a guessed re-pointing.
        for product in (models.ProductLine.SME.value,
                        models.ProductLine.HEALTH.value):
            self.assertEqual(
                ingestion.apply_type_of_policy_product_override(
                    product, {'type_of_policy': 'Personal Accident'}),
                product)

    def test_group_mediclaim_is_NOT_repointed_by_the_pa_entry(self):
        """The neighbouring Tata AIG line. D-16 prices Group Mediclaim on the
        SME Tata AIG GMC row and both July GMC policies price there today -
        so if this ever repoints, two live payouts move to the wrong grid."""
        self.assertEqual(
            ingestion.apply_type_of_policy_product_override(
                models.ProductLine.SME.value,
                {'type_of_policy': 'Group Mediclaim'}),
            models.ProductLine.SME.value)

    def test_a_blank_product_is_never_rescued_into_a_paying_one(self):
        """A row whose segment cell is blank/unrecognised must still ERROR
        for a human. The override re-points; it does not classify."""
        self.assertEqual(
            ingestion.apply_type_of_policy_product_override(
                '', {'type_of_policy': 'Asia'}), '')

    def test_absent_or_irrelevant_attributes_change_nothing(self):
        for attrs in (None, {}, {'plan_name': 'Asia'},
                      {'type_of_policy': None}):
            self.assertEqual(
                ingestion.apply_type_of_policy_product_override(
                    models.ProductLine.SME.value, attrs),
                models.ProductLine.SME.value, attrs)

    def test_a_staged_sme_asia_row_lands_on_the_travel_grid(self):
        """End to end through the classifier: the shape of the real row."""
        seed_insurer()
        seed_partner()
        headers = STD_HEADERS + ['Type Of Policy']
        template = make_template(
            column_map=dict(STD_MAP, type_of_policy='Type Of Policy'))
        batch = models.IngestionBatch.objects.create(
            cycle_month=date(2026, 7, 1), source=models.PolicySource.UPLOAD,
            source_template=template)
        ingestion.ingest_workbook(batch, build_xlsx(
            [row(policy_no='B6366274-T', product='Sme', net='834') + ['Asia'],
             row(policy_no='FIRE-1', product='Sme', net='2500')
             + ['Fire Insurance']],
            headers=headers))
        staged = {r.policy_no: r for r in batch.rows.all()}
        self.assertEqual(staged['B6366274-T'].product,
                         models.ProductLine.TRAVEL.value)
        self.assertEqual(staged['B6366274-T'].product_attributes,
                         {'type_of_policy': 'Asia'})
        # the neighbour on the same sheet is untouched
        self.assertEqual(staged['FIRE-1'].product,
                         models.ProductLine.SME.value)


# --------------------------------------------------------------------------
# Classification: VALID / ERROR / HELD / DUPLICATE
# --------------------------------------------------------------------------

class ClassificationTests(TestCase):
    def setUp(self):
        seed_insurer()
        seed_partner()

    def _one(self, **overrides):
        batch = stage([row(**overrides)])
        return batch.rows.get()

    def test_clean_row_is_valid(self):
        r = self._one()
        self.assertEqual(r.status, models.IngestionRowStatus.VALID)
        self.assertIsNotNone(r.resolved_insurer)
        self.assertIsNotNone(r.resolved_partner)
        self.assertTrue(r.dedup_key)

    def test_missing_policy_no_errors(self):
        r = self._one(policy_no='')
        self.assertEqual(r.status, models.IngestionRowStatus.ERROR)
        self.assertIn('policy_no', r.reason)

    # F-9a (s107 follow-on 37): the gate IS the constant.
    def test_the_gate_follows_required_fields(self):
        # With 'partner' taken out of the constant a blank partner must
        # pass the required-field gate (it is then an unresolved partner,
        # a HOLD downstream - never an ERROR naming a field the constant
        # does not require). Before the fix the hand-written chain
        # flagged it regardless of the constant.
        without_partner = tuple(f for f in ingestion.REQUIRED_FIELDS
                                if f != 'partner')
        with mock.patch.object(ingestion, 'REQUIRED_FIELDS', without_partner):
            r = self._one(partner='')
        self.assertNotEqual(r.status, models.IngestionRowStatus.ERROR)
        self.assertNotIn('Missing/invalid required field', r.reason or '')
        # And with the real constant, the same row is the ERROR it always
        # was, with the item string unresolved_names parses, unchanged.
        r = self._one(partner='')
        self.assertEqual(r.status, models.IngestionRowStatus.ERROR)
        self.assertEqual(r.reason,
                         'Missing/invalid required field(s): partner.')

    def test_every_required_field_has_exactly_one_check(self):
        self.assertEqual(set(ingestion.REQUIRED_CHECKS),
                         set(ingestion.REQUIRED_FIELDS))
        # The reason lists fields in the constant's order, byte-identical
        # item strings (the client export parses them - unresolved_names).
        r = self._one(policy_no='', partner='', net='')
        self.assertEqual(
            r.reason,
            'Missing/invalid required field(s): policy_no, partner, '
            'net_premium (missing or unparseable).')

    def test_unknown_product_errors(self):
        r = self._one(product='Crop')
        self.assertEqual(r.status, models.IngestionRowStatus.ERROR)
        self.assertIn('product', r.reason)

    def test_unparseable_net_premium_errors(self):
        r = self._one(net='N/A')
        self.assertEqual(r.status, models.IngestionRowStatus.ERROR)
        self.assertIn('net_premium', r.reason)

    def test_unresolved_insurer_holds(self):
        r = self._one(insurer='Some Unknown Insurer')
        self.assertEqual(r.status, models.IngestionRowStatus.HELD)
        self.assertIn('insurer', r.reason.lower())

    def test_unresolved_partner_holds(self):
        r = self._one(partner='Ghost Partner')
        self.assertEqual(r.status, models.IngestionRowStatus.HELD)
        self.assertIn('partner', r.reason.lower())

    def test_duplicate_within_batch(self):
        batch = stage([row(policy_no='DUP'), row(policy_no='DUP')])
        statuses = sorted(batch.rows.values_list('status', flat=True))
        self.assertEqual(
            statuses, [models.IngestionRowStatus.DUPLICATE,
                       models.IngestionRowStatus.VALID])

    def test_in_batch_same_identity_different_values_conflicts(self):
        # Same insurer/number/date but different net premium in one file is a
        # CONFLICT (HELD), never silently swallowed as a duplicate.
        batch = stage([row(policy_no='CB', net='10000'),
                       row(policy_no='CB', net='20000')])
        statuses = sorted(batch.rows.values_list('status', flat=True))
        self.assertEqual(statuses, [models.IngestionRowStatus.HELD,
                                    models.IngestionRowStatus.VALID])
        held = batch.rows.get(status=models.IngestionRowStatus.HELD)
        self.assertIn('conflict', held.reason.lower())

    def test_excel_text_marker_stripped_at_the_front_door(self):
        # PAY-2 / AUD-P1-001: what we STORE is the client's VISIBLE cell.
        # The marked cell '`B6186758' displays as B6186758 in their own book
        # and arrives from the insurer as B6186758.
        r = self._one(policy_no='`B6186758')
        self.assertEqual(r.status, models.IngestionRowStatus.VALID)
        self.assertEqual(r.policy_no, 'B6186758')
        self.assertNotIn('`', r.dedup_key)
        # The RAW cell keeps the marker - provenance is never rewritten.
        self.assertIn('`B6186758', str(r.raw))

    def test_marker_only_policy_number_errors_not_blanks(self):
        r = self._one(policy_no='``')
        self.assertEqual(r.status, models.IngestionRowStatus.ERROR)
        self.assertIn('policy_no', r.reason)

    def test_motor_row_ingests_valid(self):
        # Motor is HELD by the ENGINE at calc, but it ingests fine (M1 does
        # not pre-judge product logic).
        r = self._one(product='Motor')
        self.assertEqual(r.status, models.IngestionRowStatus.VALID)
        self.assertEqual(r.product, models.ProductLine.MOTOR)


# --------------------------------------------------------------------------
# Consolidation -> Policy, provenance, de-dup, idempotency
# --------------------------------------------------------------------------

class ConsolidationTests(TestCase):
    def setUp(self):
        self.insurer = seed_insurer()
        self.partner = seed_partner()

    def test_valid_rows_become_policies_with_canonical_insurer(self):
        # Ingest with an ALIAS insurer spelling; the Policy must store the
        # CANONICAL name (so the engine join later resolves).
        models.InsurerAlias.objects.create(
            insurer=self.insurer, raw_name='Acme Genl Ins')
        batch = stage([row(insurer='Acme Genl Ins')])
        n = ingestion.consolidate_batch(batch)
        self.assertEqual(n, 1)
        policy = models.Policy.objects.get()
        self.assertEqual(policy.insurer, 'Acme General Insurance Ltd')
        self.assertEqual(policy.insurer_ref, self.insurer)
        self.assertEqual(policy.ingestion_batch, batch)
        self.assertEqual(policy.partner, self.partner)
        r = batch.rows.get()
        self.assertEqual(r.status, models.IngestionRowStatus.CONSOLIDATED)
        self.assertEqual(r.policy, policy)
        self.assertEqual(batch.status,
                         models.IngestionBatchStatus.CONSOLIDATED)

    def test_only_valid_rows_consolidate(self):
        batch = stage([row(policy_no='OK'),
                       row(policy_no='', partner='Bright Referrals'),
                       row(policy_no='H', partner='Ghost Partner')])
        n = ingestion.consolidate_batch(batch)
        self.assertEqual(n, 1)
        self.assertEqual(models.Policy.objects.count(), 1)

    def test_reingest_same_policy_is_duplicate(self):
        b1 = stage([row(policy_no='SAME')])
        ingestion.consolidate_batch(b1)
        b2 = stage([row(policy_no='SAME')])
        self.assertEqual(b2.rows.get().status,
                         models.IngestionRowStatus.DUPLICATE)
        ingestion.consolidate_batch(b2)
        self.assertEqual(models.Policy.objects.count(), 1)

    def test_renewal_same_number_new_date_is_distinct(self):
        b1 = stage([row(policy_no='REN', issue='2025-05-15')])
        ingestion.consolidate_batch(b1)
        b2 = stage([row(policy_no='REN', issue='2026-05-15')])
        self.assertEqual(b2.rows.get().status,
                         models.IngestionRowStatus.VALID)
        ingestion.consolidate_batch(b2)
        self.assertEqual(models.Policy.objects.count(), 2)

    def test_identity_conflict_holds_not_overwrites(self):
        b1 = stage([row(policy_no='CFL', net='10000')])
        ingestion.consolidate_batch(b1)
        original = models.Policy.objects.get()
        b2 = stage([row(policy_no='CFL', net='99999')])   # same id, diff money
        r = b2.rows.get()
        self.assertEqual(r.status, models.IngestionRowStatus.HELD)
        self.assertIn('conflict', r.reason.lower())
        ingestion.consolidate_batch(b2)
        original.refresh_from_db()
        self.assertEqual(original.net_premium, Decimal('10000.00'))
        self.assertEqual(models.Policy.objects.count(), 1)

    def test_reupload_different_plan_type_conflicts(self):
        # A re-upload with the same identity but a changed plan_type must be a
        # CONFLICT (HELD) - the difference is surfaced, not swallowed as a
        # duplicate (the broadened content comparison).
        b1 = stage([row(policy_no='PT', plan='Fresh')])
        ingestion.consolidate_batch(b1)
        b2 = stage([row(policy_no='PT', plan='Renewal')])
        r = b2.rows.get()
        self.assertEqual(r.status, models.IngestionRowStatus.HELD)
        self.assertIn('conflict', r.reason.lower())

    def test_counts_reflect_row_states(self):
        batch = stage([row(policy_no='A'), row(policy_no='B'),
                       row(policy_no='', partner='Bright Referrals')])
        c = batch.counts()
        self.assertEqual(c['VALID'], 2)
        self.assertEqual(c['ERROR'], 1)
        self.assertEqual(c['total'], 3)

    def test_consolidate_is_idempotent(self):
        batch = stage([row(policy_no='ID')])
        ingestion.consolidate_batch(batch)
        ingestion.consolidate_batch(batch)
        self.assertEqual(models.Policy.objects.count(), 1)

    def test_cross_batch_conflict_held_at_consolidation(self):
        # Two batches STAGED before either consolidates: both VALID (neither
        # sees the other's policy yet). After consolidating both, the second
        # (differing value) must be HELD as a conflict, not mislabelled a
        # benign DUPLICATE - and the first policy is never overwritten.
        b1 = stage([row(policy_no='XB', net='10000')])
        b2 = stage([row(policy_no='XB', net='99999')])
        self.assertEqual(b1.rows.get().status, models.IngestionRowStatus.VALID)
        self.assertEqual(b2.rows.get().status, models.IngestionRowStatus.VALID)
        ingestion.consolidate_batch(b1)
        ingestion.consolidate_batch(b2)
        r2 = b2.rows.get()
        self.assertEqual(r2.status, models.IngestionRowStatus.HELD)
        self.assertIn('conflict', r2.reason.lower())
        self.assertEqual(models.Policy.objects.count(), 1)
        self.assertEqual(models.Policy.objects.get().net_premium,
                         Decimal('10000.00'))

    def test_cross_batch_identical_is_duplicate_at_consolidation(self):
        b1 = stage([row(policy_no='XBI', net='10000')])
        b2 = stage([row(policy_no='XBI', net='10000')])
        ingestion.consolidate_batch(b1)
        ingestion.consolidate_batch(b2)
        self.assertEqual(b2.rows.get().status,
                         models.IngestionRowStatus.DUPLICATE)
        self.assertEqual(models.Policy.objects.count(), 1)

    def test_numeric_and_text_policy_number_same_identity(self):
        # An Excel numeric policy cell (float) and its text spelling must be
        # ONE identity - not two policies (which would risk a double payout).
        b1 = stage([row(policy_no=78701689.0)])
        ingestion.consolidate_batch(b1)
        self.assertEqual(models.Policy.objects.get().policy_no, '78701689')
        b2 = stage([row(policy_no='78701689')])
        self.assertEqual(b2.rows.get().status,
                         models.IngestionRowStatus.DUPLICATE)
        ingestion.consolidate_batch(b2)
        self.assertEqual(models.Policy.objects.count(), 1)

    def test_master_removed_after_staging_holds_not_crash(self):
        batch = stage([row()])
        self.assertEqual(batch.rows.get().status,
                         models.IngestionRowStatus.VALID)
        self.insurer.delete()   # SET_NULL on the staging row; no policy yet
        n = ingestion.consolidate_batch(batch)
        self.assertEqual(n, 0)
        r = batch.rows.get()
        self.assertEqual(r.status, models.IngestionRowStatus.HELD)
        self.assertIn('removed', r.reason.lower())
        self.assertEqual(models.Policy.objects.count(), 0)


# --------------------------------------------------------------------------
# M1 -> M2 -> engine: a consolidated policy computes via the blessed engine
# --------------------------------------------------------------------------

class IngestToEngineTests(TestCase):
    def test_consolidated_policy_resolves_rate_and_calculates(self):
        from core import engine
        seed_insurer()
        partner = seed_partner()
        # D2 grid (BLESS step 6: the engine's rate source is the
        # dimensional grid) + slab via the legacy FK arm + config.
        slab, _ = models.PartnerSlab.objects.get_or_create(
            code='TYPE_1', defaults=dict(label='Slab TYPE_1'))
        partner.partner_slab = slab
        partner.save(update_fields=['partner_slab'])
        version = models.RateGridVersion.objects.create(
            product=models.ProductLine.HEALTH, partner_slab=slab,
            effective_month=date(2026, 5, 1),
            status=models.GridVersionStatus.ACTIVE,
            source_ref='tests_ingestion synthetic')
        models.RateGridCell.objects.create(
            version=version, key={}, rate=Decimal('15.0000'),
            basis=models.RateBasis.NET)
        for key, qual, val in [
                (models.ConfigKey.GST_PCT, '', '18'),
                (models.ConfigKey.TDS_PCT, models.TdsBasis.ORGANISATION, '2')]:
            models.CalcConfig.objects.create(
                key=key, qualifier=qual, value=Decimal(val),
                effective_month=date(2026, 5, 1))
        batch = stage([row(net='100000')])
        ingestion.consolidate_batch(batch)
        policy = models.Policy.objects.get()
        rec = engine.record_commission(policy)
        self.assertEqual(rec.status, models.CommissionStatus.CALCULATED)
        # Candidate re-bless: base = 100000 * 15% / 1.18 = 12711.86 (GST-
        # inclusive divisor; tier baked into the grid rate, no x tier factor).
        self.assertEqual(rec.gross_referral, Decimal('12711.86'))
        self.assertIsNotNone(rec.rate_cell_id)


class PlatformNoteDuplicateTests(TestCase):
    """s101: a policy carrying the platform's own `concord:` note (an
    audited per-policy confirmation) is still a DUPLICATE when its row is
    uploaded again - the note is ours, not the client's row content."""

    def test_reupload_of_a_confirmed_policy_stages_duplicate(self):
        from core import multi_year_guard
        partner = models.Partner.objects.create(
            name='Note Partner', partner_type=models.PartnerType.TYPE_1,
            gst_registered=True, tds_basis=models.TdsBasis.ORGANISATION)
        insurer = models.Insurer.objects.create(
            canonical_name='Note Insurer Ltd')
        template = make_template(column_map=dict(
            STD_MAP, plan_sub_type='Plan Sub Type'))
        headers = list(STD_HEADERS) + ['Plan Sub Type']
        row = ['P-NOTE', 'Health', 'Retail', 'Fresh', 'Note Insurer Ltd',
               'Note Partner', '1000', '500000', '2026-07-05',
               'MULTI- YEAR ']
        batch = models.IngestionBatch.objects.create(
            cycle_month=date(2026, 7, 1), source=models.PolicySource.UPLOAD,
            source_template=template)
        ingestion.ingest_workbook(batch, build_xlsx([row], headers=headers))
        ingestion.consolidate_batch(batch)
        policy = models.Policy.objects.get(policy_no='P-NOTE')
        # The front door strips surrounding whitespace; the multi-year
        # predicate reads it the same way either side.
        self.assertEqual(policy.product_attributes.get('plan_sub_type'),
                         'MULTI- YEAR')
        policy.product_attributes[multi_year_guard.CONFIRMED_BASE_ATTR] = (
            multi_year_guard.FULL_PREMIUM)
        policy.save(update_fields=['product_attributes'])
        again = models.IngestionBatch.objects.create(
            cycle_month=date(2026, 7, 1), source=models.PolicySource.UPLOAD,
            source_template=template)
        ingestion.ingest_workbook(again, build_xlsx([row], headers=headers))
        staged = again.rows.get()
        self.assertEqual(staged.status, models.IngestionRowStatus.DUPLICATE,
                         staged.reason)
        self.assertEqual(models.Policy.objects.filter(
            policy_no='P-NOTE').count(), 1)
