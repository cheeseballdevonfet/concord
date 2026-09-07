"""S-0 PIN + slice D (launch-blockers sprint): the client's closure-export
column layout becomes TRACKED DATA.

The layout that parses Pooja's real export existed as row 6 of the LOCAL
sqlite and NOWHERE else: the API is a read-only ListAPIView, no management
command wrote one, and /admin/ is unreachable on the hosted instance
(bootstrap_users never sets is_staff). So the hosted platform could not read
the client's file at all - and the map itself had never been written down.

These tests pin the fix: the 23 pairs live in core.source_templates as tracked
data, and `ensure_source_template` is the audited, DRY-RUN-DEFAULT write path
that can create it on a fresh database and reports "no change" against a
database that already holds exactly that map (the no-op IS the proof the
tracked copy is faithful to the one that actually worked).

Fixtures are SYNTHETIC template rows; no client data is stored here - a column
HEADER is a file-format fact, not commission data (seam (c) untouched).
Nothing computes money (engine.py never imported, seam (a)); nothing is sent
(seam (b)).
"""
import re
from io import StringIO

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from core import models, source_templates


from core.tests_seam_imports import assert_no_engine_import


class HybridHeadersDataTests(TestCase):
    """RED on HEAD: core.source_templates does not exist."""

    def test_the_hybrid_map_is_tracked_data_with_23_pairs(self):
        headers = source_templates.HYBRID_HEADERS
        self.assertEqual(len(headers), 23)
        # The three lowercase snake_case values ARE the client file's literal
        # row-1 headers, not a mistake: ingestion matches BYTE-EXACT against
        # the stripped header string (ingestion._get), so a "tidied" value
        # would silently resolve to None and hold every row.
        self.assertEqual(headers['policy_no'], 'policy_no')
        self.assertEqual(headers['partner'], 'partner')
        self.assertEqual(headers['net_premium'], 'net_premium')
        # The insurer column is 'Company Names' (PLURAL) in this export - it
        # differs from the Master Payout template's 'Company Name'.
        self.assertEqual(headers['insurer'], 'Company Names')

    def test_customer_name_is_deliberately_unmapped(self):
        # OQ-9: PII. Absent is a decision, so it is asserted, not assumed.
        self.assertNotIn('customer_name', source_templates.HYBRID_HEADERS)

    def test_every_key_is_a_real_canonical_field(self):
        from core import ingestion
        for key in source_templates.HYBRID_HEADERS:
            self.assertIn(key, ingestion.CANONICAL_FIELDS)

    def test_every_required_field_is_mapped(self):
        from core import ingestion
        for key in ingestion.REQUIRED_FIELDS:
            self.assertIn(key, source_templates.HYBRID_HEADERS)

    def test_values_are_ascii_and_already_stripped(self):
        for key, label in source_templates.HYBRID_HEADERS.items():
            self.assertEqual(label, label.strip(), key)
            self.assertTrue(all(ord(c) < 128 for c in label), key)


class JulyHeadersDataTests(TestCase):
    """s90 ACT 1. The July book's header row is NOT June's, and the two maps
    must COEXIST rather than supersede - June's consolidated batches still
    point at the hybrid row under on_delete=PROTECT."""

    def test_the_july_map_is_tracked_data_with_29_fields(self):
        """RECALIBRATED s98 (23 -> 24, `remark` mapped ahead of the column,
        D-22) and again s107 (24 -> 29, MOTOR-PARAMS-1: the five future
        motor columns of Pooja's 2026-08-27 mail, same map-ahead pattern).
        June is HISTORICAL and stays as the file was, so the two maps are
        deliberately not identical - asserted as an exact difference rather
        than relaxed to a subset, so a NEW divergence still fails here."""
        july = source_templates.JULY_HEADERS
        june = source_templates.HYBRID_HEADERS
        self.assertEqual(len(july), 29)
        self.assertEqual(len(june), 23)
        self.assertEqual(set(july) - set(june),
                         {'remark', 'vehicle_age', 'gvw', 'vehicle_zone',
                          'total_passengers', 'vehicle_cc'})
        self.assertEqual(set(june) - set(july), set())

    def test_exactly_the_four_known_labels_moved(self):
        june = source_templates.HYBRID_HEADERS
        july = source_templates.JULY_HEADERS
        # Over the SHARED fields only: 'remark' exists in July alone, so
        # there is no June label to have moved from.
        moved = {k: (june[k], july[k]) for k in july
                 if k in june and june[k] != july[k]}
        self.assertEqual(moved, {
            'policy_no': ('policy_no', 'Policy No.'),
            'insurer': ('Company Names', 'Company Name'),
            'partner': ('partner', 'Partner Name'),
            'net_premium': ('net_premium', 'Net Premium Paid'),
        })

    def test_partner_reads_the_cleaned_column_not_the_raw_one(self):
        """THE ONE-LINE WRONG-PAYOUT FORK, pinned.

        The sheet carries three partner columns. Column B ('Partner Name')
        has already folded 'BeyondSure Private Limited (SIBL)' into
        'Tirupati', which is in-house and correctly HOLDS. Column C
        ('Partner Name raw') has not, and differs from B on 91 of 252 rows -
        reading it would resolve 8 SIBL rows to the PAYABLE master partner
        id=9 and mint referral commission on BeyondSure's own book."""
        self.assertEqual(source_templates.JULY_HEADERS['partner'],
                         'Partner Name')
        self.assertNotIn('Partner Name raw',
                         source_templates.JULY_HEADERS.values())
        self.assertNotIn('Partner Name Cleaned',
                         source_templates.JULY_HEADERS.values())

    def test_the_sheet_is_pinned_by_name_never_by_order(self):
        """The workbook also holds 'final Sheet' (266 rows - 14 MORE
        policies) and two hidden working sheets. Sheet ORDER is not a
        contract, so '' (the first sheet) would be a guess."""
        self.assertEqual(source_templates.JULY_TEMPLATE['sheet_name'],
                         'Master Final Sheet')
        self.assertEqual(source_templates.JULY_TEMPLATE['header_row_index'], 0)

    def test_the_two_maps_genuinely_conflict(self):
        """Why a SECOND entry and not --update-map: no single map can read
        both books, because the changed labels are disjoint between them."""
        june = source_templates.HYBRID_HEADERS
        july = source_templates.JULY_HEADERS
        for key in ('policy_no', 'insurer', 'partner', 'net_premium'):
            self.assertNotIn(june[key], july.values(), key)
            self.assertNotIn(july[key], june.values(), key)

    def test_customer_name_is_deliberately_unmapped(self):
        # OQ-9 PII, as in June - and it is part of the de-dup identity, so
        # mapping it later CHANGES what counts as a duplicate row.
        self.assertNotIn('customer_name', source_templates.JULY_HEADERS)

    def test_every_key_is_a_real_canonical_field(self):
        from core import ingestion
        for key in source_templates.JULY_HEADERS:
            self.assertIn(key, ingestion.CANONICAL_FIELDS)

    def test_every_required_field_is_mapped(self):
        from core import ingestion
        for key in ingestion.REQUIRED_FIELDS:
            self.assertIn(key, source_templates.JULY_HEADERS)

    def test_values_are_ascii_and_already_stripped(self):
        for key, label in source_templates.JULY_HEADERS.items():
            self.assertEqual(label, label.strip(), key)
            self.assertTrue(all(ord(c) < 128 for c in label), key)

    def test_every_tracked_layout_declares_its_date_order(self):
        """AUD-E1-004. A tracked layout that declares no date_format means
        every AMBIGUOUS date in a real client file becomes a LOUD ERROR
        rather than a reading - correct, but it would stop a book loading.
        These three layouts each carry rows that PROVE day-first (measured
        2026-09-07: 121 and 132 proving rows, zero proving the opposite),
        so the declaration is a fact about the files, not a preference."""
        legal = set(models.SourceDateFormat.values)
        for name, spec in source_templates.TRACKED.items():
            declared = spec.get('date_format')
            self.assertTrue(
                declared,
                '%s declares no date_format - an ambiguous date in that '
                'layout would ERROR instead of loading. Measure the file '
                '(a first component > 12 proves day-first) and declare it.'
                % name)
            self.assertIn(declared, legal, name)

    def test_both_layouts_are_tracked_and_named(self):
        self.assertIn(source_templates.HYBRID_TEMPLATE_NAME,
                      source_templates.names())
        self.assertIn(source_templates.JULY_TEMPLATE_NAME,
                      source_templates.names())
        self.assertNotEqual(source_templates.HYBRID_TEMPLATE_NAME,
                            source_templates.JULY_TEMPLATE_NAME)
        # The provenance rides IN the module (the s71 precedent).
        self.assertIn('2026-08-12', source_templates.__doc__ or '')


class RemarkReachesThePolicyTests(TestCase):
    """s98, F-4's missing half: the guard that HOLDs a Fire policy carrying an
    unread Remark reads `Policy.remark` - and NO tracked map had a `remark`
    key, so that field was '' by construction and the guard could never fire,
    not even on the first real remark it exists to catch. D-22 settles the
    column ("Let's keep it as a column 'Remark '"), so July maps it AHEAD of
    the column arriving. These tests pin both halves of that bet: mapping it
    early must not disturb a file that lacks the column, and the value must
    actually land the moment one appears - trailing space and all."""

    HEADERS = ['Segment', 'Partner Name', 'Policy No.', 'Company Name',
               'Net Premium Paid', 'Policy Issue Date', 'Type Of Policy']
    ROW = ['Sme', 'Bright Referrals', 'POL-R1', 'Acme General Insurance Ltd',
           '2500', '2026-07-15', 'Fire Insurance']

    def _ingest(self, headers, row):
        from core import ingestion
        from core.tests_ingestion import (build_xlsx, seed_insurer,
                                          seed_partner)
        seed_insurer()
        seed_partner()
        template = models.SourceTemplate.objects.create(
            name='July-shaped %d' % models.SourceTemplate.objects.count(),
            source=models.PolicySource.UPLOAD, sheet_name='',
            header_row_index=0,
            column_map=dict(source_templates.JULY_HEADERS))
        batch = models.IngestionBatch.objects.create(
            cycle_month='2026-07-01', source=models.PolicySource.UPLOAD,
            source_template=template)
        ingestion.ingest_workbook(
            batch, build_xlsx([row], headers=headers))
        # Staging alone leaves the row VALID with no Policy; the guard reads
        # Policy.remark, so the chain is only proven once it consolidates.
        ingestion.consolidate_batch(batch)
        return batch.rows.get()

    def test_the_july_map_carries_remark(self):
        self.assertEqual(source_templates.JULY_HEADERS['remark'], 'Remark')

    def test_a_file_without_the_column_is_undisturbed(self):
        """The July book as it actually is: no Remark column anywhere. The
        row must still stage, and remark must be '' - not an error, not a
        None that breaks the guard's .strip()."""
        staged = self._ingest(self.HEADERS, self.ROW)
        self.assertEqual(staged.status,
                         models.IngestionRowStatus.CONSOLIDATED)
        self.assertEqual(staged.policy.remark, '')

    def test_the_value_lands_when_the_column_appears(self):
        staged = self._ingest(self.HEADERS + ['Remark'],
                              self.ROW + ['Fire (Decline)'])
        self.assertEqual(staged.policy.remark, 'Fire (Decline)')

    def test_poojas_trailing_space_in_the_header_still_matches(self):
        """She wrote the column name as 'Remark ' with a trailing space.
        parse_workbook strips every header before matching, so the map must
        NOT carry the space - this proves the stripped header still binds."""
        staged = self._ingest(self.HEADERS + ['Remark '],
                              self.ROW + ['Decline'])
        self.assertEqual(staged.policy.remark, 'Decline')

    def test_the_guard_can_now_actually_fire(self):
        """The whole point. With a remark on the policy, remark_guard's third
        condition is satisfiable - it returns a flag instead of None."""
        from core import remark_guard
        staged = self._ingest(self.HEADERS + ['Remark'],
                              self.ROW + ['Fire (Decline)'])
        record = models.CommissionRecord(
            policy=staged.policy,
            status=models.CommissionStatus.CALCULATED,
            applied_rules={'dimensions': {
                'sub_line': {'tokens': ['FIRE_PREFERRED_REFERRED']}}})
        flag = remark_guard.flag_for(record)
        self.assertIsNotNone(flag)
        self.assertEqual(flag['remark'], 'Fire (Decline)')


class MotorFutureColumnsReachTheAttributesTests(TestCase):
    """MOTOR-PARAMS-1 (s107): Pooja's 2026-08-27 mail asks that six columns
    be "available in the system" for FUTURE motor calculations. One
    (Vehicle Make/Model) was already mapped; these tests pin the other five
    the same way the Remark tests above pin D-22: mapping them AHEAD of the
    columns must not disturb a file that lacks them, and the values must
    land in product_attributes the moment a sheet carries them. They are
    captured, never computed on - no rate keys on any of them today."""

    HEADERS = ['Segment', 'Partner Name', 'Policy No.', 'Company Name',
               'Net Premium Paid', 'Policy Issue Date', 'Type Of Policy']
    ROW = ['Sme', 'Bright Referrals', 'POL-M1', 'Acme General Insurance Ltd',
           '2500', '2026-07-15', 'Fire Insurance']
    MOTOR_LABELS = {
        'vehicle_age': 'Vehicle Age',
        'gvw': 'GVW',
        'vehicle_zone': 'Vehicle Zone',
        'total_passengers': 'Total Passengers',
        'vehicle_cc': 'Vehicle CC',
    }

    def _ingest(self, headers, row):
        from core import ingestion
        from core.tests_ingestion import (build_xlsx, seed_insurer,
                                          seed_partner)
        seed_insurer()
        seed_partner()
        template = models.SourceTemplate.objects.create(
            name='July-shaped %d' % models.SourceTemplate.objects.count(),
            source=models.PolicySource.UPLOAD, sheet_name='',
            header_row_index=0,
            column_map=dict(source_templates.JULY_HEADERS))
        batch = models.IngestionBatch.objects.create(
            cycle_month='2026-07-01', source=models.PolicySource.UPLOAD,
            source_template=template)
        ingestion.ingest_workbook(
            batch, build_xlsx([row], headers=headers))
        ingestion.consolidate_batch(batch)
        return batch.rows.get()

    def test_the_july_map_carries_the_five_exact_labels(self):
        # Spelled exactly as her mail spells them - ingestion matches the
        # stripped header byte-exact, so a "tidied" label would never bind.
        for key, label in self.MOTOR_LABELS.items():
            self.assertEqual(source_templates.JULY_HEADERS[key], label)

    def test_the_five_are_capture_fields(self):
        from core import ingestion
        for key in self.MOTOR_LABELS:
            self.assertIn(key, ingestion.ATTRIBUTE_FIELDS)
            self.assertIn(key, ingestion.CANONICAL_FIELDS)

    def test_a_file_without_the_columns_is_undisturbed(self):
        """Every book received so far: none of the five columns exists. The
        row must consolidate and the attributes must stay ABSENT - never
        defaulted to '' (absent means underivable, the D2 resolver's
        contract)."""
        staged = self._ingest(self.HEADERS, self.ROW)
        self.assertEqual(staged.status,
                         models.IngestionRowStatus.CONSOLIDATED)
        for key in self.MOTOR_LABELS:
            self.assertNotIn(key, staged.policy.product_attributes)

    def test_the_values_land_when_the_columns_appear(self):
        staged = self._ingest(
            self.HEADERS + list(self.MOTOR_LABELS.values()),
            self.ROW + ['6', '3500', 'Zone A', '5', '1197'])
        attrs = staged.policy.product_attributes
        self.assertEqual(attrs['vehicle_age'], '6')
        self.assertEqual(attrs['gvw'], '3500')
        self.assertEqual(attrs['vehicle_zone'], 'Zone A')
        self.assertEqual(attrs['total_passengers'], '5')
        self.assertEqual(attrs['vehicle_cc'], '1197')

    def test_the_aug25_layout_inherits_the_five(self):
        # AUG25_HEADERS derives from JULY_HEADERS, so the map-ahead must
        # flow through - pinned so a future literal rewrite cannot drop it.
        for key, label in self.MOTOR_LABELS.items():
            self.assertEqual(source_templates.AUG25_HEADERS[key], label)


class EnsureJulyTemplateCommandTests(TestCase):
    """s90 ACT 1: the July layout goes into a database the same audited,
    dry-run-default way the June one does - and creating it must not touch
    the June row two CONSOLIDATED batches still point at."""

    def _run(self, *args, **kw):
        out = StringIO()
        call_command('ensure_source_template', *args, stdout=out,
                     stderr=out, **kw)
        return out.getvalue()

    def test_dry_run_is_the_default_and_writes_nothing(self):
        text = self._run('--template', source_templates.JULY_TEMPLATE_NAME)
        self.assertIn('DRY-RUN', text)
        self.assertEqual(models.SourceTemplate.objects.count(), 0)

    def test_apply_creates_it_with_the_pinned_sheet_and_audits_it(self):
        self._run('--template', source_templates.JULY_TEMPLATE_NAME,
                  '--apply')
        tmpl = models.SourceTemplate.objects.get(
            name=source_templates.JULY_TEMPLATE_NAME)
        self.assertEqual(tmpl.column_map, source_templates.JULY_HEADERS)
        self.assertEqual(tmpl.sheet_name, 'Master Final Sheet')
        self.assertEqual(tmpl.header_row_index, 0)
        self.assertTrue(tmpl.is_active)
        row = models.AuditLog.objects.get(action='source_template_created')
        self.assertEqual(row.after_values['sheet_name'], 'Master Final Sheet')

    def test_creating_july_leaves_the_june_row_untouched(self):
        """June's map is the source_template FK of two CONSOLIDATED batches
        under on_delete=PROTECT - its history must keep parsing."""
        self._run('--apply')                       # June (the default)
        june = models.SourceTemplate.objects.get(
            name=source_templates.HYBRID_TEMPLATE_NAME)
        self._run('--template', source_templates.JULY_TEMPLATE_NAME,
                  '--apply')
        june.refresh_from_db()
        self.assertEqual(june.column_map, source_templates.HYBRID_HEADERS)
        self.assertEqual(june.sheet_name, '')
        self.assertEqual(models.SourceTemplate.objects.count(), 2)

    def test_applying_july_twice_is_a_no_op(self):
        self._run('--template', source_templates.JULY_TEMPLATE_NAME,
                  '--apply')
        text = self._run('--template', source_templates.JULY_TEMPLATE_NAME,
                         '--apply')
        self.assertIn('no change', text)
        self.assertEqual(models.SourceTemplate.objects.count(), 1)
        self.assertEqual(
            models.AuditLog.objects.filter(
                action='source_template_created').count(), 1)

    def test_list_prints_both_layouts(self):
        text = self._run('--list')
        self.assertIn(source_templates.HYBRID_TEMPLATE_NAME, text)
        self.assertIn(source_templates.JULY_TEMPLATE_NAME, text)
        self.assertEqual(models.SourceTemplate.objects.count(), 0)


class EnsureSourceTemplateCommandTests(TestCase):
    """RED on HEAD: the command does not exist."""

    def _run(self, *args, **kw):
        out = StringIO()
        call_command('ensure_source_template', *args, stdout=out,
                     stderr=out, **kw)
        return out.getvalue()

    def _existing(self, column_map=None, date_format=None):
        """A row IDENTICAL to the tracked spec unless a test asks
        otherwise. date_format joined the spec at s107 follow-on 59
        (AUD-E1-004) and has to be built here too, or every 'no change'
        assertion in this class becomes a change."""
        spec = source_templates.HYBRID_TEMPLATE
        return models.SourceTemplate.objects.create(
            name=spec['name'], source=spec['source'],
            sheet_name=spec['sheet_name'],
            header_row_index=spec['header_row_index'],
            date_format=(spec.get('date_format', '')
                         if date_format is None else date_format),
            column_map=dict(column_map if column_map is not None
                            else spec['column_map']))

    # -- dry run ---------------------------------------------------------
    def test_dry_run_is_the_default_and_writes_nothing(self):
        text = self._run()
        self.assertIn('DRY-RUN', text)
        self.assertEqual(models.SourceTemplate.objects.count(), 0)
        self.assertEqual(
            models.AuditLog.objects.filter(
                action__startswith='source_template').count(), 0)

    def test_dry_run_against_an_identical_row_reports_no_change(self):
        self._existing()
        text = self._run()
        self.assertIn('no change', text)
        self.assertEqual(
            models.AuditLog.objects.filter(
                action__startswith='source_template').count(), 0)

    # -- create ----------------------------------------------------------
    def test_apply_creates_the_template_and_audits_it(self):
        self._run('--apply')
        tmpl = models.SourceTemplate.objects.get(
            name=source_templates.HYBRID_TEMPLATE_NAME)
        self.assertEqual(tmpl.column_map, source_templates.HYBRID_HEADERS)
        self.assertEqual(tmpl.header_row_index, 0)
        self.assertTrue(tmpl.is_active)
        row = models.AuditLog.objects.get(action='source_template_created')
        self.assertEqual(row.entity_type, 'SourceTemplate')
        self.assertEqual(row.entity_id, str(tmpl.pk))
        self.assertEqual(row.after_values['column_map'],
                         source_templates.HYBRID_HEADERS)

    def test_apply_twice_is_a_no_op_with_no_second_audit_row(self):
        self._run('--apply')
        self._run('--apply')
        self.assertEqual(models.SourceTemplate.objects.count(), 1)
        self.assertEqual(
            models.AuditLog.objects.filter(
                action='source_template_created').count(), 1)

    # -- additive merge --------------------------------------------------
    def test_a_missing_key_is_added_additively_and_audited(self):
        partial = dict(source_templates.HYBRID_HEADERS)
        removed = partial.pop('ncb')
        tmpl = self._existing(partial)
        text = self._run('--apply')
        tmpl.refresh_from_db()
        self.assertEqual(tmpl.column_map['ncb'], removed)
        self.assertIn('ncb', text)
        row = models.AuditLog.objects.get(action='source_template_map_updated')
        self.assertEqual(row.after_values['added']['ncb'], removed)

    def test_an_operator_added_key_is_never_removed(self):
        extra = dict(source_templates.HYBRID_HEADERS)
        extra['remark'] = 'Operator note column'
        tmpl = self._existing(extra)
        self._run('--apply')
        tmpl.refresh_from_db()
        self.assertEqual(tmpl.column_map['remark'], 'Operator note column')

    # -- the refusal that matters ---------------------------------------
    def test_the_declared_date_order_reaches_the_database(self):
        """AUD-E1-004. The declaration is only worth anything if the command
        WRITES it - a tracked value the applied row does not carry is the
        AUD-P6-005 shape all over again (data the backend has and nothing
        can reach). It was in neither the create nor the settings list when
        this test was written, so the layouts would have stayed blank."""
        self._run('--apply')
        row = models.SourceTemplate.objects.get(
            name=source_templates.HYBRID_TEMPLATE_NAME)
        self.assertEqual(
            row.date_format,
            source_templates.HYBRID_TEMPLATE['date_format'])
        self.assertTrue(row.date_format)

    def test_a_changed_existing_key_refuses_without_update_map(self):
        wrong = dict(source_templates.HYBRID_HEADERS)
        wrong['insurer'] = 'Company Name'      # the WRONG column
        tmpl = self._existing(wrong)
        with self.assertRaises(CommandError):
            self._run('--apply')
        tmpl.refresh_from_db()
        # A silent repoint would mis-price a whole book: nothing moved.
        self.assertEqual(tmpl.column_map['insurer'], 'Company Name')
        self.assertEqual(
            models.AuditLog.objects.filter(
                action__startswith='source_template').count(), 0)

    def test_the_refusal_prints_before_and_after_per_changed_key(self):
        wrong = dict(source_templates.HYBRID_HEADERS)
        wrong['insurer'] = 'Company Name'
        self._existing(wrong)
        text = self._run()                     # dry run: prints, no raise
        self.assertIn('insurer', text)
        # s107 follow-on 48 (AUD-A2-005 site 10): `assertIn('Company Name')`
        # is ENTAILED by `assertIn('Company Names')` - it is a substring, so
        # the BEFORE check discriminated nothing and an output printing only
        # the AFTER value passed. Require the before value to stand on its
        # own, not merely as a prefix of the after value.
        self.assertIsNotNone(
            re.search(r'Company Name(?!s)', text),
            'the BEFORE value must print in its own right, not only as a '
            'prefix of the AFTER value "Company Names"')
        self.assertIn('Company Names', text)

    def test_update_map_applies_the_change_and_audits_before_after(self):
        wrong = dict(source_templates.HYBRID_HEADERS)
        wrong['insurer'] = 'Company Name'
        tmpl = self._existing(wrong)
        self._run('--apply', '--update-map')
        tmpl.refresh_from_db()
        self.assertEqual(tmpl.column_map['insurer'], 'Company Names')
        row = models.AuditLog.objects.get(action='source_template_map_updated')
        self.assertEqual(row.before_values['column_map']['insurer'],
                         'Company Name')
        self.assertEqual(row.after_values['changed']['insurer'],
                         ['Company Name', 'Company Names'])

    # -- attribution / selection ----------------------------------------
    def test_an_actor_is_recorded_on_the_audit_row(self):
        user = models.User.objects.create_user(
            'ops', password='x', role=models.Role.OPERATIONS)
        self._run('--apply', '--actor', 'ops')
        row = models.AuditLog.objects.get(action='source_template_created')
        self.assertEqual(row.actor, user)

    def test_an_unknown_actor_is_loud_and_nothing_is_written(self):
        with self.assertRaises(CommandError):
            self._run('--apply', '--actor', 'nobody')
        self.assertEqual(models.SourceTemplate.objects.count(), 0)

    def test_an_unknown_template_name_is_loud(self):
        with self.assertRaises(CommandError):
            self._run('--template', 'not-a-template')

    def test_list_prints_the_tracked_templates_and_writes_nothing(self):
        text = self._run('--list')
        self.assertIn(source_templates.HYBRID_TEMPLATE_NAME, text)
        self.assertEqual(models.SourceTemplate.objects.count(), 0)


class NoEngineImportPinTests(TestCase):
    """The template layer is file-format data, never a money path."""

    def test_source_templates_does_not_import_engine(self):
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
        assert_no_engine_import(self, source_templates)


class EnsureSourceTemplateSettingsTests(EnsureSourceTemplateCommandTests):
    """s71 review find: comparing ONLY the column map let the command report
    'no change' over a row that reads the wrong header row, the wrong sheet,
    or is switched OFF and therefore absent from the upload picker - three
    ways the client's file still would not parse."""

    def _stored(self, **overrides):
        # date_format joined the tracked spec at s107 follow-on 59
        # (AUD-E1-004); a row that omits it is NOT identical to the spec,
        # and every 'no change' assertion here depends on identical.
        spec = source_templates.HYBRID_TEMPLATE
        kw = dict(name=spec['name'], source=spec['source'],
                  sheet_name=spec['sheet_name'],
                  header_row_index=spec['header_row_index'],
                  date_format=spec.get('date_format', ''),
                  column_map=dict(spec['column_map']), is_active=True)
        kw.update(overrides)
        return models.SourceTemplate.objects.create(**kw)

    def test_a_wrong_header_row_is_not_no_change(self):
        tmpl = self._stored(header_row_index=3)
        text = self._run()
        self.assertNotIn('no change', text)
        self.assertIn('header_row_index', text)
        with self.assertRaises(CommandError):
            self._run('--apply')
        tmpl.refresh_from_db()
        self.assertEqual(tmpl.header_row_index, 3)   # nothing written

    def test_an_inactive_row_is_not_no_change(self):
        # An inactive template never appears in the upload picker, so the
        # client's file cannot be staged at all - the loudest of the three.
        self._stored(is_active=False)
        text = self._run()
        self.assertNotIn('no change', text)
        self.assertIn('is_active', text)

    def test_a_wrong_sheet_name_is_not_no_change(self):
        self._stored(sheet_name='Sheet2')
        self.assertNotIn('no change', self._run())

    def test_update_map_fixes_the_settings_and_audits_before_after(self):
        tmpl = self._stored(header_row_index=3, is_active=False,
                            sheet_name='Sheet2')
        self._run('--apply', '--update-map')
        tmpl.refresh_from_db()
        self.assertEqual(tmpl.header_row_index, 0)
        self.assertEqual(tmpl.sheet_name, '')
        self.assertTrue(tmpl.is_active)
        row = models.AuditLog.objects.get(action='source_template_map_updated')
        self.assertEqual(row.before_values['settings']['header_row_index'], 3)
        self.assertEqual(row.after_values['settings_changed']['is_active'],
                         [False, True])

    def test_an_extra_operator_key_is_stated_not_folded_into_no_change(self):
        extra = dict(source_templates.HYBRID_HEADERS)
        extra['remark'] = 'Operator note column'
        tmpl = self._stored(column_map=extra)
        text = self._run()
        self.assertIn('no change', text)          # the tracked pairs DO match
        self.assertIn('extra operator key', text)  # ... and the extra is said
        self.assertIn('remark', text)
        tmpl.refresh_from_db()
        self.assertEqual(tmpl.column_map['remark'], 'Operator note column')

    def test_a_source_outside_the_vocabulary_is_loud(self):
        # models.PolicySource is the single source; Django does not validate
        # choices on save, so a typo in the tracked data must be caught here
        # rather than written and silently defeating every source= filter.
        bad = dict(source_templates.HYBRID_TEMPLATE)
        bad['source'] = 'Upload'          # wrong case - not a member
        original = source_templates.TRACKED[source_templates.HYBRID_TEMPLATE_NAME]
        source_templates.TRACKED[source_templates.HYBRID_TEMPLATE_NAME] = bad
        try:
            with self.assertRaises(CommandError):
                self._run('--apply')
            self.assertEqual(models.SourceTemplate.objects.count(), 0)
        finally:
            source_templates.TRACKED[
                source_templates.HYBRID_TEMPLATE_NAME] = original

    def test_the_tracked_source_is_a_real_policysource_member(self):
        for name in source_templates.names():
            self.assertIn(source_templates.TRACKED[name]['source'],
                          models.PolicySource.values)


class Aug25HeadersDataTests(TestCase):
    """s101 / U-08: the 25-Aug July book's layout - the July map with ONE
    key moved, on a pinned sheet, customer_name still unmapped."""

    def test_only_the_partner_key_differs_from_july(self):
        moved = {k: (source_templates.JULY_HEADERS[k], v)
                 for k, v in source_templates.AUG25_HEADERS.items()
                 if source_templates.JULY_HEADERS.get(k) != v}
        self.assertEqual(moved,
                         {'partner': ('Partner Name', 'Partner Name Cleaned')})
        self.assertEqual(set(source_templates.AUG25_HEADERS),
                         set(source_templates.JULY_HEADERS))

    def test_partner_reads_the_cleaned_column(self):
        # The RAW spelling sits under 'Partner Name' in this file (U-08
        # recheck: 15 known-partner rows would go unresolved).
        self.assertEqual(source_templates.AUG25_HEADERS['partner'],
                         'Partner Name Cleaned')

    def test_customer_name_is_deliberately_unmapped(self):
        # Load-bearing: the de-dup identity includes it, and every loaded
        # July policy carries '' - mapping it would double July.
        self.assertNotIn('customer_name', source_templates.AUG25_HEADERS)

    def test_the_sheet_is_pinned_by_name(self):
        self.assertEqual(source_templates.AUG25_TEMPLATE['sheet_name'],
                         'Sheet1')
        self.assertEqual(source_templates.AUG25_TEMPLATE['header_row_index'],
                         0)

    def test_it_is_tracked_and_the_command_creates_it(self):
        self.assertIn(source_templates.AUG25_TEMPLATE_NAME,
                      source_templates.names())
        out = StringIO()
        call_command('ensure_source_template', '--template',
                     source_templates.AUG25_TEMPLATE_NAME, '--apply',
                     stdout=out, stderr=out)
        tmpl = models.SourceTemplate.objects.get(
            name=source_templates.AUG25_TEMPLATE_NAME)
        self.assertEqual(tmpl.column_map, source_templates.AUG25_HEADERS)
        self.assertEqual(tmpl.sheet_name, 'Sheet1')
        self.assertEqual(models.SourceTemplate.objects.count(), 1)


class MultiYearFlagReachesEveryTrackedLayoutTests(TestCase):
    """s101 review: the multi-year flag is only as good as the template - a
    layout that does not map 'Plan Sub Type' drops the flag silently and a
    multi-year policy prices at full premium with no hold. Every TRACKED
    layout must map both fields the flag reads."""

    def test_every_tracked_layout_maps_plan_type_and_sub_type(self):
        for name in source_templates.names():
            cmap = source_templates.TRACKED[name]['column_map']
            self.assertIn('plan_type', cmap, name)
            self.assertIn('plan_sub_type', cmap, name)
