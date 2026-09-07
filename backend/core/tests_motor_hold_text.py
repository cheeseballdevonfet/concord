"""MOTOR-HOLDTEXT-1 - the motor hold must not blame the client for our own
unfinished work. Runs in the preship gate.

THE DEFECT: for seven weeks both motor gates told whoever opened a record
that motor was held "until finance settles the motor book (D-2; OD/TP basis
matrix OQ-8)". Finance settled it on 2026-07-06 and re-stated it verbatim at
the s24 sign-off; OQ-14 is CLOSED on it. All 116 live motor records carried
that sentence, and the misreading was not hypothetical - it sent a session
off to draft a re-ask of an already-answered question (D-03, corrected
2026-08-28).

THE RULE, stated without naming the bug: a hold reason names what is
actually preventing the money, and it attributes that to whoever owns it. A
message that points at a party who owes nothing is not merely untidy - it
routes real work to the wrong desk, and in this repo asking the client
something they already answered is a rule violation.

WHAT THESE TESTS PIN is the message's PROPERTIES, not its prose. Asserting
the exact sentence would make every future wording change a test edit, and
the point is not this sentence - it is that no future sentence may resurrect
the retired citation or the client-blocked framing.

RECALIBRATED s107 (the motor RELEASE, then a refuter pass on the
recalibration): the flat motor holds are GONE, so this module's original
fixtures now hold at generic gates - and a first recalibration left the
RETIRED/BLAME scans touching no motor-specific text at all (guard
regression, caught by the refuter). ReleasedMotorHoldTextTests re-points
the guards at the release's OWN hold sentences, produced through the
real code paths, plus a source scan of the four motor modules.
"""
from datetime import date
from decimal import Decimal

from django.test import TestCase

from core import engine, models, rate_resolver
from core.tests_recon import make_insurer, make_partner

JUL = date(2026, 7, 1)

# The retired citations. OQ-8 was superseded; OQ-14 is CLOSED. Either one in
# a hold a human reads means "the client owes us something", which is false.
RETIRED = ('OQ-8', 'OQ-14')
# Phrases that put the ball in the client's court.
BLAME = ('until finance settles', 'until the OD/TP basis conflict',
         'finance settles the motor book')


def motor_policy():
    partner = make_partner(name='Motor Partner')
    insurer = make_insurer()
    return models.Policy.objects.create(
        policy_no='MOT-1', partner=partner,
        insurer=insurer.canonical_name, insurer_ref=insurer,
        product=models.ProductLine.MOTOR, segment='',
        # RECALIBRATED s107: plan_type so the transaction gate passes and
        # the fixture reaches the gate this module is ABOUT.
        plan_type='Fresh',
        net_premium=Decimal('10000.00'), issue_date=JUL,
        source=models.PolicySource.UPLOAD)


class EngineMotorHoldTextTests(TestCase):
    def setUp(self):
        self.policy = motor_policy()
        self.result = engine.calculate_for_policy(self.policy, as_of=JUL)

    def test_motor_still_holds(self):
        """THE CONTROL. This act changed a sentence, not a decision."""
        self.assertEqual(self.result.status, models.CommissionStatus.HOLD)
        self.assertIsNone(self.result.net_payable)

    def test_it_does_not_cite_a_retired_question(self):
        for token in RETIRED:
            self.assertNotIn(token, self.result.hold_reason)

    def test_it_does_not_say_the_client_is_blocking(self):
        low = self.result.hold_reason.lower()
        for phrase in BLAME:
            self.assertNotIn(phrase.lower(), low)

    def test_it_says_what_is_actually_true(self):
        """RECALIBRATED s107 (the motor RELEASE): the flat platform hold
        is gone, so this fixture - a motor policy on a database with NO
        motor grid - now holds for the ACTUAL gap: no ACTIVE grid
        version. The rule this module exists for is unchanged and still
        asserted above: the reason names the real gap and blames no one
        who owes nothing."""
        reason = self.result.hold_reason
        # This bare fixture's first real gap is the unseeded config - the
        # ENGINE meets its TDS gate before it ever asks the resolver. The
        # module's rule is carried by the assertions above (no retired
        # citation, no client-blame); this one pins that the reason names
        # the fixture's ACTUAL gap.
        self.assertIn('No TDS %', reason)


class ResolverMotorHoldTextTests(TestCase):
    """The resolver's refusal is textually DISTINCT from the engine's and was
    just as stale - two gates saying the same wrong thing in two wordings is
    why D-03 needed correcting twice. Both are pinned."""

    def setUp(self):
        self.result = rate_resolver.resolve_rate(motor_policy(), as_of=JUL)

    def test_resolver_holds_motor_on_the_real_gap_not_the_platform(self):
        """RECALIBRATED s107 (the motor RELEASE): STEP 0's PLATFORM refusal
        is deleted - a motor policy now walks the same path as every
        product. RECALIBRATED AGAIN s107 follow-on 54 (AUD-2ND-004 sub-defect
        (b)): this fixture holds at the SLAB gate, which the sibling test's
        own docstring has said all along while this one asserted VERSION.
        The two now agree, and the category names the gate that actually
        fired. What the test is FOR is unchanged: the refusal is not
        PLATFORM, i.e. motor is no longer held for being motor."""
        self.assertEqual(self.result.hold_category,
                         models.ResolveHoldCategory.SLAB)
        self.assertNotEqual(self.result.hold_category,
                            models.ResolveHoldCategory.PLATFORM)

    def test_resolver_text_is_not_stale_either(self):
        """RECALIBRATED s107 (the motor RELEASE): the 'D-03' pointer
        assertion is dropped WITH the platform hold it pointed from - the
        fixture now holds at the slab gate, whose reason correctly cites
        nothing motor-specific. The module's rule assertions (no retired
        citation, no client-blame) are kept in full."""
        reason = self.result.hold_reason
        for token in RETIRED:
            self.assertNotIn(token, reason)
        for phrase in BLAME:
            self.assertNotIn(phrase.lower(), reason.lower())
        self.assertIn('no partner slab', reason)


class ReleasedMotorHoldTextTests(TestCase):
    """The refuter-restored guard: the RELEASE's own motor hold sentences
    may never resurrect a retired citation or the client-blame framing -
    scanned on REAL reasons produced through the real code paths, and on
    the four motor modules' source (a docstring resurrection is how OQ-8
    nearly survived the release itself)."""

    def produced_reasons(self):
        from datetime import date

        from core import motor_basis, motor_vehicle_rows
        reasons = []
        p = motor_policy()                       # blank vehicle_type
        _pr, _t, why = motor_vehicle_rows.derive_vehicle_row(p)
        reasons.append(why)
        p.vehicle_type = 'PVT - 2W'
        p.product_attributes = {'type_of_policy': 'TP'}
        p.insurer = 'Go Digit General Insurance Limited'
        _pr, _t, why = motor_vehicle_rows.derive_vehicle_row(p)
        reasons.append(why)                      # the two-row ambiguity
        p.vehicle_type = 'CV - GCV'
        p.insurer = 'IndusInd General Insurance'
        _pr, _t, why = motor_vehicle_rows.derive_vehicle_row(p)
        reasons.append(why)                      # the Reliance question
        _b, why = motor_basis.resolve_motor_basis(
            'PVT_CAR', 'OD', date(2026, 7, 1))
        reasons.append(why)                      # unloaded matrix
        return [r for r in reasons if r]

    def test_no_release_hold_text_resurrects_the_defect(self):
        reasons = self.produced_reasons()
        self.assertGreaterEqual(len(reasons), 4)
        for reason in reasons:
            for token in RETIRED:
                self.assertNotIn(token, reason)
            for phrase in BLAME:
                self.assertNotIn(phrase.lower(), reason.lower())

    def test_the_motor_modules_carry_no_retired_citation(self):
        import core.engine
        import core.motor_basis
        import core.motor_vehicle_rows
        import core.rate_resolver
        for mod in (core.engine, core.motor_basis,
                    core.motor_vehicle_rows, core.rate_resolver):
            source = open(mod.__file__, encoding='ascii',
                          errors='replace').read()
            for token in RETIRED:
                self.assertNotIn(token, source, mod.__name__)


class PlatformCategoryLabelTests(TestCase):
    """The THIRD surface, and the one I nearly shipped unproven.

    `ResolveHoldCategory.PLATFORM`'s LABEL carried the same retired citation
    as the two hold texts, and a TextChoices label propagates to every
    serializer, screen and report (docs/PROPAGATION_MAP.md) - so it is read
    by more people than either hold reason. It was corrected in the same act
    and then fix_proof refused the commit, because nothing here failed
    without it: I had changed a user-facing string and written no assertion
    for it. This class is that assertion.
    """

    def test_the_label_does_not_cite_a_closed_question(self):
        label = models.ResolveHoldCategory.PLATFORM.label
        for token in RETIRED:
            self.assertNotIn(token, label)

    def test_the_label_says_whose_work_it_is(self):
        label = models.ResolveHoldCategory.PLATFORM.label
        self.assertIn('not activated', label)
        self.assertIn('ours', label.lower())

    def test_the_stored_value_is_untouched(self):
        """The CONTROL. Only what a human READS changed - the value is what
        rows carry and what code compares, and moving it would silently
        orphan every stored PLATFORM hold."""
        self.assertEqual(models.ResolveHoldCategory.PLATFORM.value,
                         'PLATFORM')
