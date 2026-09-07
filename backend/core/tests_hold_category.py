"""AUD-2ND-004 / AUD-2ND-012: the hold CATEGORY is a column, not a prefix.

THE DEFECT. Every resolver HOLD carries exactly one ResolveHoldCategory -
the spine of NO SILENT WRONG PAYOUT - and the engine flattened it into
`'[%s] %s' % (category, reason)`, then stored the result truncated at 500.
Nothing downstream could read it back (AUD-2ND-004 measured that no code
parses the prefix anywhere), so triage by category was human-eyes-only, and
a reason long enough to be cut lost its TAIL while keeping a label no human
asked for.

Seam (a): the flatten sat inside the md5-frozen compute region, so the
change re-stamped the region hash in the same commit, on Tanish's explicit
go recorded in the ledger for this session.

Sub-defect (b) is pinned here too: a STEP-0 slab miss used to be reported
as VERSION, which reads as "the rate book has no version for this month"
and sends the reader to the grid loader. The partner simply has no slab, so
there is no book to look in yet - a different owner and a different fix.
"""
import importlib
from datetime import date

from django.test import TestCase

from core import engine, models, payouts, rate_resolver
from core.tests_rate_resolver import (make_partner, make_policy,
                                      make_slab, seed_config)

MONTH = date(2026, 5, 1)
HC = models.ResolveHoldCategory


class CategoryIsAColumnTests(TestCase):
    """What the engine now writes."""

    def setUp(self):
        seed_config(MONTH)
        self.partner = make_partner(name='No-slab partner', slab=None)

    def test_a_resolver_hold_stores_the_category_in_its_own_field(self):
        record = engine.record_commission(make_policy(self.partner))
        self.assertEqual(record.status, models.CommissionStatus.HOLD)
        self.assertTrue(record.hold_category,
                        'a resolver hold must carry its category')
        self.assertIn(record.hold_category, set(HC.values))

    def test_the_stored_reason_no_longer_carries_the_prefix(self):
        record = engine.record_commission(make_policy(self.partner))
        self.assertFalse(
            record.hold_reason.startswith('['),
            'the category rode inside the reason text until s107 follow-on '
            '54; it must not any more')
        for value in HC.values:
            self.assertNotIn('[%s]' % value, record.hold_reason)

    def test_the_reason_keeps_its_own_words(self):
        """Only the prefix goes. A reader must still get the sentence."""
        record = engine.record_commission(make_policy(self.partner))
        self.assertIn('slab', record.hold_reason.lower())

    def test_a_gate_ABOVE_the_resolver_leaves_the_category_blank(self):
        """Blank means "not a resolver hold", which is a real distinction -
        not a missing value, and never filled in with a guess. A policy
        with an unreadable transaction type never reaches the resolver."""
        policy = make_policy(self.partner, policy_no='HC-GATE')
        policy.plan_type = ''
        policy.save(update_fields=['plan_type'])
        record = engine.record_commission(policy)
        self.assertEqual(record.status, models.CommissionStatus.HOLD)
        self.assertEqual(record.hold_category, '')
        self.assertIn('transaction/plan type', record.hold_reason)

    def test_nothing_done_to_the_reason_can_lose_the_category(self):
        """THE POINT OF THE COLUMN. The old form put the label and the
        sentence in ONE 500-char field, so a long reason had to lose one of
        them - and it lost the tail, keeping a label no human asked for.
        Now they cannot compete: truncate, blank or rewrite the reason and
        the category is untouched, because it was never in there.

        (Asserting that the DB itself truncates at 500 would be wrong on
        this backend - SQLite does not enforce max_length - and that is not
        the property anyway.)"""
        record = engine.record_commission(make_policy(self.partner))
        category = record.hold_category
        self.assertTrue(category)
        for mangled in ('x' * 700, '', 'rewritten by hand'):
            record.hold_reason = mangled
            record.save(update_fields=['hold_reason'])
            record.refresh_from_db()
            self.assertEqual(record.hold_category, category,
                             'the reason was changed to %r and the category '
                             'moved with it' % mangled[:20])


class SlabIsNotVersionTests(TestCase):
    """Sub-defect (b)."""

    def setUp(self):
        seed_config(MONTH)

    def test_a_partner_with_no_slab_holds_SLAB(self):
        partner = make_partner(name='Slabless', slab=None)
        result = rate_resolver.resolve_rate(make_policy(partner),
                                            as_of=MONTH)
        self.assertTrue(result.is_hold)
        self.assertEqual(result.hold_category, HC.SLAB)
        self.assertNotEqual(result.hold_category, HC.VERSION)

    def test_VERSION_still_means_a_missing_grid_version(self):
        """THE CONTROL. The correction must not swallow the case VERSION is
        FOR: a partner that HAS a usable slab, with no ACTIVE grid version
        for its product, still holds VERSION. Without this test, simply
        renaming VERSION to SLAB everywhere would pass the suite."""
        from core import partner_slabs
        slab = make_slab(code='HC_SLAB')
        partner = make_partner(name='Slabbed')
        partner_slabs.assign_slab(partner, slab, MONTH)
        result = rate_resolver.resolve_rate(make_policy(partner),
                                            as_of=MONTH)
        self.assertTrue(result.is_hold)
        self.assertEqual(result.hold_category, HC.VERSION)
        self.assertIn('version', result.hold_reason.lower())

    def test_the_member_is_declared_on_the_single_source(self):
        self.assertIn('SLAB', HC.values)
        self.assertEqual(HC.SLAB.label,
                         'No partner slab assignment for the date')
        self.assertNotIn('slab', HC.VERSION.label.lower(),
                         "VERSION's label must stop claiming the slab case")


class LegacyPrefixTests(TestCase):
    """The display strip stays, and this says why it is not dead code."""

    def test_the_humaniser_still_strips_a_legacy_prefix(self):
        """A row written by an older deploy, or one migration 0039 left
        alone, can still reach a client-facing cell between a deploy and
        its migrate. The strip is a compatibility belt now, not the
        mechanism - and deleting it would be the tidy-up that regresses."""
        self.assertEqual(
            payouts.humanize_hold_reason('[VERSION] No active grid version'),
            'No active grid version')

    def test_it_still_leaves_a_human_bracket_alone(self):
        self.assertEqual(
            payouts.humanize_hold_reason('[see the 25-Aug file] ask Pooja'),
            '[see the 25-Aug file] ask Pooja')


class MigrationBackParseTests(TestCase):
    """0039's data step, exercised directly on its own functions.

    The migration moves the category out of the reason text on records that
    already exist - 17 of local's 24 held records carried a prefix when it
    was written (VERSION 12, MEMBERSHIP 3, DIMENSION 2). What matters is
    which strings it will and will not touch."""

    MODULE = 'core.migrations.0039_hold_category_column'

    def test_the_prefix_regex_matches_every_declared_category(self):
        mod = importlib.import_module(self.MODULE)
        for value in HC.values:
            m = mod._PREFIX.match('[%s] something' % value)
            self.assertIsNotNone(m, value)
            self.assertEqual(m.group(1), value)

    def test_it_does_not_match_an_ordinary_bracket(self):
        """A human-typed leading bracket is CONTENT. The migration leaves
        such a row alone rather than eating the first clause of a reason
        somebody wrote by hand."""
        mod = importlib.import_module(self.MODULE)
        self.assertIsNone(mod._PREFIX.match('[see the file] ask Pooja'))
        self.assertIsNone(mod._PREFIX.match('no bracket at all'))
        self.assertIsNone(mod._PREFIX.match('[NOTACATEGORY] something'))


class CategoryReachesTheSurfaceTests(TestCase):
    """A value the backend has and no surface can reach is the AUD-P6-005
    shape: the partner directory could not show payability for a year
    because PartnerRow never declared the two fields. The same mistake here
    would leave the column unreadable by anything but a DB client."""

    def setUp(self):
        seed_config(MONTH)
        self.partner = make_partner(name='Surface partner', slab=None)
        self.record = engine.record_commission(make_policy(self.partner))

    def test_the_payout_row_payload_carries_the_category(self):
        from core import serializers
        payload = serializers.PayoutRowSerializer(self.record).data
        self.assertIn('hold_category', payload)
        self.assertEqual(payload['hold_category'], self.record.hold_category)
        self.assertTrue(payload['hold_category'])

    def test_the_payload_reason_is_clean_beside_it(self):
        """Both halves on one row: the category readable as data, the reason
        readable as a sentence, neither carrying the other."""
        from core import serializers
        payload = serializers.PayoutRowSerializer(self.record).data
        self.assertFalse(payload['hold_reason'].startswith('['))
        self.assertIn('slab', payload['hold_reason'].lower())


class MigrationStateTests(TestCase):
    """0040 is a choices-only AlterField, so nothing BEHAVIOURAL can see it -
    Django does not enforce choices at the database. What it is, is the
    recorded agreement between the models and the migration state, and that
    is what this asks. Without 0040 the models declare a SLAB member the
    migrations have never heard of, and makemigrations --check says so."""

    def test_the_models_and_the_migrations_agree(self):
        from io import StringIO

        from django.core.management import call_command
        from django.core.management.base import SystemCheckError

        out = StringIO()
        try:
            call_command('makemigrations', 'core', '--check', '--dry-run',
                         stdout=out, stderr=out, verbosity=1)
        except SystemExit as exc:                    # --check exits non-zero
            self.fail('models and migrations disagree - a field or choice '
                      'set changed with no migration written. '
                      'makemigrations --check said:\n%s\n(exit %s)'
                      % (out.getvalue(), exc.code))
        except SystemCheckError as exc:              # pragma: no cover
            self.fail(str(exc))


class RetiredCategoryTests(TestCase):
    """PLATFORM-MEMBER-1. A choice-set member nothing can produce is either
    deliberately retired or dead config, and in the code those look
    identical - which is what the register objected to. This makes them
    different."""

    def test_PLATFORM_has_no_producing_site(self):
        """Its producer was the resolver's motor refusal, deleted with the
        motor release (52337ef). Re-introducing one would quietly revive a
        refusal that was removed on purpose, so it fails here first and the
        person doing it has to mean it."""
        import os
        import re

        core = os.path.dirname(os.path.abspath(models.__file__))
        offenders = []
        for base, dirs, files in os.walk(core):
            dirs[:] = [d for d in dirs if d != '__pycache__']
            for name in files:
                if not name.endswith('.py') or name.startswith('tests_'):
                    continue
                path = os.path.join(base, name)
                with open(path, encoding='utf-8', errors='replace') as fh:
                    src = fh.read()
                for line_no, line in enumerate(src.split('\n'), 1):
                    if 'ResolveHoldCategory.PLATFORM' not in line:
                        continue
                    if name == 'models.py' and line.strip().startswith('#'):
                        continue
                    if re.match(r'\s*PLATFORM = ', line):
                        continue          # the declaration itself
                    offenders.append('%s:%d' % (name, line_no))
        self.assertEqual(
            offenders, [],
            'ResolveHoldCategory.PLATFORM is RETIRED - the motor release '
            'deleted its producing site. These production lines emit or '
            'compare it again: %s. If that is intended, say so in the '
            'choice set and change this test deliberately.'
            % ', '.join(offenders))

    def test_the_member_still_exists_so_a_historical_row_reads(self):
        """Retired is not removed. A stored 'PLATFORM' must still render a
        label rather than a blank, which is the whole reason for keeping
        it - and the label now says it is retired."""
        self.assertIn('PLATFORM', HC.values)
        self.assertIn('RETIRED', HC.PLATFORM.label)

    def test_nothing_on_this_database_carries_it(self):
        self.assertEqual(
            models.CommissionRecord.objects.filter(
                hold_category='PLATFORM').count(), 0)

    def test_the_migration_state_records_the_retirement(self):
        """A label lives in TWO places - the model and the migration that
        recorded it - and Django does not enforce choices at the database,
        so nothing behavioural can tell you they agree. Read the migrated
        state and compare. Without the migration that records it, the state
        still carries the pre-retirement label and this fails."""
        from django.db.migrations.loader import MigrationLoader

        state = MigrationLoader(None, ignore_no_migrations=True).project_state()
        field = state.models['core', 'commissionrecord'].fields[
            'hold_category']
        recorded = dict(field.choices)
        self.assertIn('PLATFORM', recorded)
        self.assertIn('RETIRED', recorded['PLATFORM'])
        self.assertEqual(recorded['PLATFORM'], HC.PLATFORM.label,
                         'the migration state and the model disagree about '
                         'what a reader sees')
        # And the member added alongside it, for the same reason.
        self.assertIn('SLAB', recorded)
        self.assertEqual(recorded['SLAB'], HC.SLAB.label)
