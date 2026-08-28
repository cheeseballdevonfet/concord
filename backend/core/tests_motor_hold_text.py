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

Behaviour is deliberately UNCHANGED and that is asserted too: motor still
holds, on exactly the same condition, at both gates.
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
        reason = self.result.hold_reason
        self.assertIn('not activated', reason)
        self.assertIn('OURS', reason)       # whose work it is
        self.assertIn('D-03', reason)       # where the detail lives


class ResolverMotorHoldTextTests(TestCase):
    """The resolver's refusal is textually DISTINCT from the engine's and was
    just as stale - two gates saying the same wrong thing in two wordings is
    why D-03 needed correcting twice. Both are pinned."""

    def setUp(self):
        self.result = rate_resolver.resolve_rate(motor_policy(), as_of=JUL)

    def test_resolver_still_refuses_motor(self):
        self.assertEqual(self.result.hold_category,
                         models.ResolveHoldCategory.PLATFORM)

    def test_resolver_text_is_not_stale_either(self):
        reason = self.result.hold_reason
        for token in RETIRED:
            self.assertNotIn(token, reason)
        for phrase in BLAME:
            self.assertNotIn(phrase.lower(), reason.lower())
        self.assertIn('not activated', reason)
        self.assertIn('D-03', reason)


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
