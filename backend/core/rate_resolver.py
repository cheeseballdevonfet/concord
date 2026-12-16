"""D2 single rate resolver over the dimensional grid model (GAP-S2h).

Spec: docs/RATE_GRID_MODEL_DESIGN.md sections 3-6 (+ the section-7
corrections). ONE resolver serves all five products; every per-product
difference lives in DATA (RateDimension / MembershipTable / BandScheme /
RateRule), never in code forks.

STATUS / SEAM (a): this module SELECTS a rate - it computes NO money.
The money arithmetic (gross / GST / TDS / net payable) stays in the
blessed engine.py, which this module reads ONLY through
engine.resolve_config (a read-only consumer). SINCE THE BLESS SPRINT
(2026-08-03, under session sign-off) this IS the production rate source:
engine.calculate_for_policy consumes resolve_rate for every non-motor,
non-code-change policy (the engine imports lazily - the config read here
makes a top-level mutual import a cycle). No real rate appears anywhere
in this file or its tests - fixtures are synthetic.

The structural guarantee (NO SILENT WRONG PAYOUT): resolve_rate() can only
ever return (a) exactly one cell/rule outcome, or (b) a HOLD carrying one
ResolveHoldCategory + a specific reason. There is no third best-guess
branch:

  - an OMITTED cell dimension is ANY; a blank/dash source cell is NO CELL,
    never a 0-cell (an explicit 0 rate IS a real 0.00 payout);
  - a required-but-underivable dimension HOLDs outright; a non-required
    underivable dimension blocks ONLY the cells that key on it (section 7
    fix 2 - the SA-band-less PA row must not trip a NULL-SA hold), and any
    blocked cell that could outrank the best full match HOLDs the policy
    (the named-cell guard, design 5d - never fall through to a group
    default);
  - a rule whose decisive input is missing while it could apply HOLDs
    (decline/terrorism HOLD-UNTIL-PRESENT, section 7 fix 4);
  - matching terminal rules tied on priority HOLD, never an arbitrary
    first-by-code pick;
  - a negative post-modifier rate HOLDs (the EMI_UNDERFLOW_POLICY clamp is
    NOT blessed - underflow always holds this sprint);
  - basis=OD without a usable od_amount HOLDs (never falls back to net);
  - MOTOR RELEASED s107: vehicle_row derives through motor_vehicle_rows
    (declared single-source maps) and the category through the declared
    book-key aliases - a motor policy holds per-gap with the gap named,
    no longer for being motor.
"""
import itertools
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Optional

from core import (engine, health_age_band, models, motor_vehicle_rows,
                  normalize, partner_slabs,
                  volume_slabs)

# Resolution outcome statuses. HOLD deliberately reuses the commission
# vocabulary (single source); RESOLVED is resolver-local - it asserts a
# selected rate, not a computed payout.
RESOLVED = 'RESOLVED'
HOLD = models.CommissionStatus.HOLD

# Policy MODEL fields a rule condition / EXACT dimension / band-or-
# membership source may read directly. Everything else falls through to
# product_attributes. An allowlist, so a typo'd source never silently
# reads None off the ORM. 'ppt' joined in the BLESS sprint (the Life
# ppt_band BandScheme bins the S-1 Policy.ppt field).
_POLICY_FIELDS = (
    'policy_no', 'product', 'segment', 'plan_type', 'insurer',
    'net_premium', 'od_amount', 'tp_amount', 'gst_amount', 'sum_insured',
    'ppt', 'issue_date', 'start_date', 'end_date',
)
_ATTR_PREFIX = 'product_attributes.'

_KIND_HOLD_CATEGORY = {
    models.DimensionMatchKind.EXACT: models.ResolveHoldCategory.DIMENSION,
    models.DimensionMatchKind.MEMBERSHIP: (
        models.ResolveHoldCategory.MEMBERSHIP),
    models.DimensionMatchKind.BAND: models.ResolveHoldCategory.BAND,
    models.DimensionMatchKind.SCOPE: models.ResolveHoldCategory.MEMBERSHIP,
}


@dataclass(frozen=True)
class RateResolution:
    """The resolver's whole contract: ONE selected rate (+ provenance) or
    a categorized HOLD. Money fields do not exist here on purpose."""
    status: str
    hold_category: str = ''
    hold_reason: str = ''
    rate: Optional[Decimal] = None        # final rate, post-modifiers
    base_rate: Optional[Decimal] = None   # cell / FORCE_RATE rate pre-delta
    basis: str = ''                       # models.RateBasis value
    cell: object = None
    terminal_rule: object = None
    version: object = None
    applied_rules: dict = field(default_factory=dict)

    @property
    def is_hold(self):
        return self.status == HOLD


@dataclass(frozen=True)
class _DimDerivation:
    """One dimension's derived policy value. tokens=() = underivable (the
    reason says why - including 'ambiguous', which is treated as
    underivable so it escalates exactly when the dimension matters,
    never over-holds an unrelated policy). group_universe applies to
    SCOPE with an underivable group: the set of tokens the group COULD
    have been (the table's distinct member values) - a cell keyed to a
    token outside it (another insurer's named row) is definitively
    unmatched, never blocked; None = unknown universe (no active table),
    which conservatively blocks every non-concrete token."""
    dim: object
    tokens: tuple = ()
    concrete: str = ''      # SCOPE: the concrete token (tokens[0])
    reason: str = ''
    group_universe: object = None
    provenance: dict = field(default_factory=dict)
    # s101: a MEMBERSHIP dimension whose token maps to a SET of groups and
    # nothing on the policy picks one. NOT derivable as it stands (tokens is
    # empty); _base_cell_lookup resolves the cell lookup ONCE PER CANDIDATE
    # and prices the policy only when every reading agrees.
    candidates: tuple = ()

    @property
    def derivable(self):
        return bool(self.tokens)


def _hold(category, reason, version=None, applied=None):
    return RateResolution(
        status=HOLD, hold_category=str(category), hold_reason=reason,
        version=version, applied_rules=dict(applied or {}))


# ---------------------------------------------------------------------------
# Input derivation (shared by rule conditions and dimension vectors)
# ---------------------------------------------------------------------------

def _raw_input(policy, name):
    """(present, value) for a policy field / product_attributes key /
    derived token. present=False means ABSENT (an explicit unknown) -
    False/0 are real values and count as present."""
    if name == 'gross_premium':
        # Derived: net + source-reported GST. Absent unless BOTH parts are
        # known - the SME >=10L gate must HOLD, not compute, while the
        # basis is unconfirmed (design section 7 fix 3). NOTE: this
        # DEFINITION of gross is itself a working proxy (open question
        # F2 - the true gross may carry non-GST components); the net-leg
        # rule triggers independently, so the proxy can only over-hold,
        # never under-hold below the net threshold.
        if policy.net_premium is None or policy.gst_amount is None:
            return False, None
        return True, policy.net_premium + policy.gst_amount
    if name == 'health_pa_segment':
        # Derived (PA-1 / D-60): is this policy's segment the health PA
        # segment. TOTAL - present=True ALWAYS, the value a bool - because
        # a membership entry conditioned on it must be DECIDABLE for every
        # policy: 'not PA' is a definite answer, not a missing attribute.
        # Were a blank segment 'absent', the PA entry beside every insurer's
        # ordinary entry would be UNDECIDABLE for every policy loaded before
        # segments were captured, and the whole health book would re-hold.
        return True, normalize.is_health_pa_segment(policy.segment)
    if name == 'deductible_plan':
        # Derived (D-82): is this policy MARKED as a deductible plan - its
        # Plan Name says so (normalize.is_deductible_plan). TOTAL, like
        # health_pa_segment: present=True always and the value a bool,
        # because "not marked" is a definite answer. Were a blank plan name
        # 'absent', the entry conditioned on it would be undecidable for
        # every policy with no plan name and each would hold.
        return True, normalize.is_deductible_plan(
            (policy.product_attributes or {}).get('plan_name'))
    if name == 'business_type':
        # Derived (BLESS step 6, GAP-S1h): the CANONICAL transaction-type
        # token from the raw plan_type via the single-source normaliser -
        # the grid business_type vocabularies (FRESH / PORTABILITY /
        # RENEWAL) are canonical members, never raw spellings.
        # Unrecognised/blank -> ABSENT, so a policy HOLDs wherever
        # business_type actually matters (never guessed into a member).
        token = normalize.normalize_transaction_type(policy.plan_type)
        if token is None:
            return False, None
        return True, token
    if name == 'vehicle_row':
        # Derived (MOTOR release, s107): the grid row token from
        # vehicle_type + type_of_policy + insurer through the declared
        # single-source maps (motor_vehicle_rows - the SAME reading the
        # engine's basis lookup uses). Unmapped or ambiguous -> ABSENT;
        # _derive_dimension surfaces the derivation's own reason.
        present, token, _why = motor_vehicle_rows.derive_vehicle_row(policy)
        if not present:
            return False, None
        return True, token
    if name == volume_slabs.DIMENSION:
        # Derived (VOLUME-GRIDS-1, D-97): the commitment slab the partner's
        # MONTH earns with this policy's insurer, after the grid's own
        # conditions - volume_slabs measures it, nothing here does. Unknown
        # for any reason -> ABSENT, so every cell keyed on the slab is
        # blocked and the policy HOLDs; never read at a guessed slab.
        present, token, _why, _meta = volume_slabs.slab_for_policy(policy)
        if not present:
            return False, None
        return True, token
    if name.startswith(_ATTR_PREFIX):
        key = name[len(_ATTR_PREFIX):]
        attrs = policy.product_attributes or {}
        if key not in attrs or attrs[key] is None or attrs[key] == '':
            return False, None
        return True, attrs[key]
    if name in _POLICY_FIELDS:
        value = getattr(policy, name)
        if value is None or value == '':
            return False, None
        return True, value
    # Bare name: a product_attributes key.
    attrs = policy.product_attributes or {}
    if name in attrs and attrs[name] is not None and attrs[name] != '':
        return True, attrs[name]
    return False, None


def _as_decimal(value):
    """Decimal or None (never raises; a non-numeric source is an explicit
    underivable upstream, not a crash)."""
    if isinstance(value, bool):
        return None
    if isinstance(value, Decimal):
        return value
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return None


def _latest_active(qs, as_of):
    return (qs.filter(is_archived=False, effective_month__lte=as_of)
            .order_by('-effective_month').first())


def _derive_band(policy, product, dimension_name, as_of):
    """(present, label, reason, meta). Uses the active BandScheme (meta
    identifies WHICH scheme version fired, design 2.8); a value in no
    interval (the deliberate Life PPT 1-4 gap) or in intervals with
    DIFFERENT labels is underivable with a reason.

    D-86: the health PSU row's age_sa_band is a JOINT band (age and sum
    assured together, three book headings) that no single-source scheme can
    express, so it has its own declared reading - core.health_age_band -
    exactly as vehicle_row has motor_vehicle_rows. No scheme row is
    consulted for it; the derivation carries its own reason."""
    if (product == models.ProductLine.HEALTH
            and dimension_name == 'age_sa_band'):
        present, label, reason = health_age_band.derive(policy)
        meta = {'derived_by': 'health_age_band',
                'age': (policy.product_attributes or {}).get(
                    health_age_band.AGE_ATTR)}
        return present, label, reason, meta
    scheme = _latest_active(
        models.BandScheme.objects.filter(
            product=product, dimension_name=dimension_name), as_of)
    if scheme is None:
        return False, None, ('no active BandScheme for %s.%s on-or-before '
                             '%s' % (product, dimension_name, as_of)), None
    meta = {'scheme_id': scheme.pk,
            'scheme_month': scheme.effective_month.isoformat()}
    present, value = _raw_input(policy, scheme.source_field)
    if not present:
        return False, None, ('band source %s is absent'
                             % scheme.source_field), meta
    number = _as_decimal(value)
    if number is None:
        return False, None, ('band source %s value %r is not numeric'
                             % (scheme.source_field, value)), meta
    labels = sorted({i.label for i in scheme.intervals.all()
                     if i.contains(number)})
    if not labels:
        return False, None, ('value %s falls in NO %s interval (bands may '
                             'be deliberately non-contiguous - a gap is an '
                             'explicit unknown, never binned to a '
                             'neighbour)' % (number, dimension_name)), meta
    if len(labels) > 1:
        return False, None, ('value %s falls in OVERLAPPING %s intervals '
                             'with different labels %s - ambiguous, '
                             'surfaced, never an arbitrary pick'
                             % (number, dimension_name, labels)), meta
    return True, labels[0], '', meta


def _attr_equal(actual, expected):
    """Type-strict equality for match_attrs, reading a STRING in the same
    canonical form the front door reads it in.

    bool and non-bool never compare equal (Python 1 == True would
    otherwise silently select a variant off a mis-typed source
    attribute), and that is unchanged.

    Two STRINGS compare casefolded with whitespace collapsed
    (normalize.normalize_name), because the front door already reads
    `Type of Policy` that way: `ingestion` re-points
    'GROUP  personal Accident' onto the health grid, and a verbatim
    comparison HERE would then miss that row's PA condition, fall
    through to the insurer's generic entry, and price it on the ordinary
    health row - a plausible number, no hold, nothing to look at. Two
    layers reading one token two different ways is how a silent wrong
    rate gets in. Casing and padding are ALL that collapse; content is
    never rewritten ('GPA' stays a different token from 'Group Personal
    Accident'), and non-strings are untouched.
    """
    if isinstance(actual, bool) != isinstance(expected, bool):
        return False
    if isinstance(actual, str) and isinstance(expected, str):
        return (normalize.normalize_name(actual)
                == normalize.normalize_name(expected))
    return actual == expected


def _table_meta(table):
    """JSON-safe provenance for WHICH membership table version fired
    (design 2.8)."""
    return {'table_id': table.pk,
            'table_month': table.effective_month.isoformat()}


def _membership_lookup(policy, product, table_name, as_of):
    """(status, member_value, reason, meta) with status in {'ok',
    'absent'}; meta identifies the table version consulted (None when no
    table). Entries whose match_attrs reference an ABSENT product
    attribute are UNDECIDABLE: if they could change the group, the group
    is underivable (the HDFC variant triplet must never fall through to
    a sibling variant)."""
    table = _latest_active(
        models.MembershipTable.objects.filter(
            product=product, name=table_name), as_of)
    if table is None:
        return 'absent', None, ('no active MembershipTable %s.%s '
                                'on-or-before %s'
                                % (product, table_name, as_of)), None
    meta = _table_meta(table)
    present, value = _raw_input(policy, table.source_field)
    if not present:
        return 'absent', None, ('membership source %s is absent'
                                % table.source_field), meta
    source_token = str(value)
    matched, undecidable = [], []
    for entry in table.entries.all():
        if entry.source_key != source_token:
            continue
        entry_attrs = entry.match_attrs or {}
        # PA-1 (D-60): a condition is read the way EVERY other policy
        # input is read - through _raw_input - so a match key may be a
        # product_attributes key (as it always was: 'type_of_policy',
        # 'plan_name'), a Policy FIELD ('segment'), or a DERIVED name
        # ('health_pa_segment'). Before this the lookup read
        # product_attributes directly, so a condition on anything else was
        # permanently 'missing' and therefore permanently undecidable. An
        # absent input still makes the entry undecidable, exactly as
        # before; nothing here changes what 'absent' means.
        actual, missing = {}, []
        for key in entry_attrs:
            present, value = _raw_input(policy, key)
            if present:
                actual[key] = value
            else:
                missing.append(key)
        if missing:
            undecidable.append(entry)
            continue
        if all(_attr_equal(actual[k], v) for k, v in entry_attrs.items()):
            matched.append(entry)
    # REFINEMENT (s99). A conditioned entry BEATS a generic one for the
    # same source_key: 'Tata AIG -> ROW_TATA_AIG' is the insurer's default
    # row, and 'Tata AIG WHEN type_of_policy=Personal Accident -> ROW_PA'
    # (an INDIVIDUAL PA policy - a GROUP one is SME business since the
    # 2026-08-26 answer) is a statement about a NARROWER set of the same
    # policies,
    # not a rival claim about one policy. Before this, the two MATCHED
    # together and the lookup called itself AMBIGUOUS, so the client's own
    # answer - PA prices on the health grid's PA row - was unexpressible:
    # every way to force it either duplicated a blessed grid rate in a
    # RateRule (which cannot see the partner slab, so 12% vs 15% would be
    # wrong for one slab) or enumerated an insurer's every policy type.
    #
    # WHAT MAKES ONE ENTRY NARROWER IS NOT HOW MANY ATTRIBUTES IT
    # CARRIES. It is whether it states everything the other states AND
    # more. Counting was the first shape of this and it was wrong:
    # {'unrelated': 'yes'} and {'type_of_policy': PA, 'tier': 'A'} are
    # claims about DIFFERENT things, and ranking by length would let the
    # longer, unrelated one silently outrank a genuinely conflicting
    # entry - a wrong rate, priced, with nothing on it to look at. Rivals
    # therefore TIE, and a tie is the AMBIGUOUS hold below.
    #
    # Measured before shipping: across all 6 live MembershipTables, ZERO
    # source_keys carry both a generic and a conditioned entry, so no
    # existing lookup changes - the seam this touches is rate SELECTION,
    # and it moves for exactly the rows a new conditioned entry is added
    # for. tests_rate_resolver pins every branch.
    def _refines(win, lose):
        """`win` states everything `lose` states, and at least one thing
        more."""
        w = win.match_attrs or {}
        losing = lose.match_attrs or {}
        return len(w) > len(losing) and all(
            k in w and _attr_equal(w[k], v) for k, v in losing.items())

    if len(matched) > 1:
        matched = [e for e in matched
                   if not any(_refines(other, e) for other in matched)]

    values = set()
    for e in matched:
        values.update(e.member_values())
    values = sorted(values)
    # NOTHING FILTERS `undecidable`, DELIBERATELY. An earlier shape of
    # this dropped undecidable entries the winner "out-scored". Under
    # refinement that filter is not merely unnecessary, it is
    # unreachable: for the winner to refine an entry, every attribute
    # that entry names is one the winner also names - and the winner
    # matched, so all of those attributes are present, so that entry
    # could not have been undecidable in the first place. Any entry that
    # IS undecidable therefore names something the winner does not, which
    # makes it a possible RIVAL, which is exactly what must still block.
    open_values = set()
    for e in undecidable:
        open_values.update(e.member_values())
    open_values = sorted(open_values)
    if values:
        outside = [v for v in open_values if v not in values]
        if outside:
            return 'absent', None, (
                'membership for %s in %s is UNDECIDABLE: entries with '
                'missing attributes could map it elsewhere (%s)'
                % (source_token, table_name, outside)), meta
        if len(values) > 1:
            # s101 - CANDIDATE SET. More than one group and nothing on the
            # policy decides between them: either one entry declared a set
            # (member_value + alternatives) or two rival entries matched at
            # equal specificity. Before s101 this was an AMBIGUOUS hold
            # outright. It is now handed up as a set of READINGS, and
            # _base_cell_lookup prices the policy ONLY if every reading
            # resolves to the same rate and basis - a choice between rows
            # that price identically cannot pay the wrong number - and
            # HOLDs otherwise, naming each reading. An undecidable entry
            # whose values lie OUTSIDE the set still blocks above: an
            # unseen reading is not a reading we can check.
            return 'candidates', tuple(values), (
                'membership for %s in %s is a CANDIDATE SET %s - priced '
                'only if every reading agrees'
                % (source_token, table_name, values)), dict(
                    meta, source_token=source_token)
        return 'ok', values[0], '', meta
    if open_values:
        return 'absent', None, ('membership for %s in %s is UNDECIDABLE: '
                                'candidate entries need absent attributes'
                                % (source_token, table_name)), meta
    return 'absent', None, ('no membership entry for %s in %s (no silent '
                            'group-default)' % (source_token,
                                                table_name)), meta


def _vehicle_row_token(policy):
    """The reading that produced a vehicle_row candidate set: the three
    policy facts the derivation used. A MEMBERSHIP dimension's
    `source_token` is the spelling it looked up; a derived dimension has no
    single lookup key, so it reports the triple instead of leaving the hold
    text saying 'None'."""
    attrs = policy.product_attributes or {}
    return '%s / %s / %s' % (policy.vehicle_type or '(no vehicle type)',
                             attrs.get('type_of_policy')
                             or '(no type of policy)',
                             policy.insurer or '(no insurer)')


def _derive_commitment_slab(policy, dim):
    """The commitment_slab dimension (VOLUME-GRIDS-1). volume_slabs names
    the slab and says why; the provenance carries what it measured (the
    month, the insurer, the fresh premium, the slab earned and the slab the
    grid is read at) so the record explains its own rate."""
    present, token, why, meta = volume_slabs.slab_for_policy(policy)
    provenance = dict(meta or {}, source=dim.source_ref,
                      weight=dim.specificity_weight)
    if not present:
        return _DimDerivation(
            dim=dim, reason='commitment slab not known: %s' % why,
            provenance=provenance)
    vocab = dim.token_vocabulary or []
    if vocab and token not in vocab:
        return _DimDerivation(dim=dim, reason=(
            '%s value %r is not in the recognised vocabulary %s'
            % (dim.name, token, vocab)), provenance=provenance)
    if why:
        provenance['note'] = why
    return _DimDerivation(dim=dim, tokens=(token,), provenance=provenance)


def _derive_dimension(policy, dim, as_of):
    """Build one _DimDerivation. Ambiguity/absence both come back as
    underivable-with-reason; the CALLER escalates (required dim -> HOLD
    outright; otherwise only cells keying on it are blocked)."""
    kind = dim.match_kind
    if (kind == models.DimensionMatchKind.EXACT
            and dim.source_ref == volume_slabs.DIMENSION):
        return _derive_commitment_slab(policy, dim)
    if kind == models.DimensionMatchKind.EXACT:
        present, value = _raw_input(policy, dim.source_ref)
        if not present:
            reason = '%s (%s) is blank/absent' % (dim.name, dim.source_ref)
            if dim.source_ref == 'vehicle_row':
                # The derivation carries its own WHY - the Go Digit
                # two-row and IndusInd CV-GCV holds must be readable on
                # the record, never a generic blank/absent (s107).
                _p, _t, why = motor_vehicle_rows.derive_vehicle_row(policy)
                if why:
                    reason = 'vehicle_row underivable: %s' % why
                # s107 follow-on 31: "cannot pick one of TWO KNOWN rows" is
                # not the same fact as "cannot derive a row". Where the
                # derivation can enumerate a CLOSED set, hand it over as
                # candidates and let _base_cell_lookup price it only if
                # every reading agrees. An open-ended gap still returns
                # underivable above.
                candidates, why_set = (
                    motor_vehicle_rows.vehicle_row_candidates(policy))
                if candidates:
                    return _DimDerivation(
                        dim=dim, candidates=tuple(candidates),
                        reason='vehicle_row is a closed candidate set: %s'
                               % why_set,
                        provenance={'source': dim.source_ref,
                                    'source_token': _vehicle_row_token(
                                        policy),
                                    'candidates': list(candidates),
                                    'weight': dim.specificity_weight})
            return _DimDerivation(dim=dim, reason=reason)
        token = str(value)
        vocab = dim.token_vocabulary or []
        if vocab and token not in vocab:
            # An UNRECOGNISED token must never resolve against a broader
            # cell (design section 5 DIMENSION row: business_type not in
            # {FRESH, PORTABILITY, RENEWAL} -> HOLD).
            return _DimDerivation(dim=dim, reason=(
                '%s value %r is not in the recognised vocabulary %s'
                % (dim.name, token, vocab)))
        return _DimDerivation(dim=dim, tokens=(token,),
                              provenance={'source': dim.source_ref,
                                          'weight':
                                          dim.specificity_weight})
    if kind == models.DimensionMatchKind.BAND:
        present, label, reason, meta = _derive_band(
            policy, dim.product, dim.name, as_of)
        if not present:
            return _DimDerivation(dim=dim, reason=reason,
                                  provenance=dict(meta or {}))
        return _DimDerivation(
            dim=dim, tokens=(label,),
            provenance=dict(meta or {}, band=label,
                            weight=dim.specificity_weight))
    if kind == models.DimensionMatchKind.MEMBERSHIP:
        status, value, reason, meta = _membership_lookup(
            policy, dim.product, dim.source_ref, as_of)
        if status == 'candidates':
            return _DimDerivation(
                dim=dim, candidates=tuple(value), reason=reason,
                provenance=dict(meta or {}, candidates=list(value),
                                weight=dim.specificity_weight))
        if status != 'ok':
            return _DimDerivation(dim=dim, reason=reason,
                                  provenance=dict(meta or {}))
        return _DimDerivation(
            dim=dim, tokens=(value,),
            provenance=dict(meta or {}, membership=value,
                            weight=dim.specificity_weight))
    if kind == models.DimensionMatchKind.SCOPE:
        table = _latest_active(
            models.MembershipTable.objects.filter(
                product=dim.product, name=dim.source_ref), as_of)
        source_field = table.source_field if table else 'insurer'
        present, value = _raw_input(policy, source_field)
        if not present:
            return _DimDerivation(dim=dim, reason=(
                'scope source %s is absent' % source_field))
        concrete = str(value)
        universe = None
        if table is not None:
            members = set()
            for entry in table.entries.all():
                members.update(entry.member_values())
            universe = tuple(sorted(members))
        if universe and concrete in universe:
            # Vocabulary collision: an insurer literally named like a
            # group token would score CATEGORY cells at full CONCRETE
            # weight. Refuse to score it (design 5a assumes disjoint
            # vocabularies; the load sprint lints this at publish time).
            return _DimDerivation(dim=dim, reason=(
                'scope vocabulary collision: concrete token %r is also '
                'a group token in %s - fix the membership data'
                % (concrete, dim.source_ref)))
        status, group, reason, meta = _membership_lookup(
            policy, dim.product, dim.source_ref, as_of)
        weights = {'weight': dim.specificity_weight,
                   'group_weight': dim.group_specificity_weight}
        if status == 'ok':
            return _DimDerivation(
                dim=dim, tokens=(concrete, group), concrete=concrete,
                provenance=dict(meta or {}, scope=[concrete, group],
                                **weights))
        # Concrete-only scope: legal (an insurer on NO Cat list - e.g.
        # Bajaj Allianz on motor, whose category is Pooja's open ask - is
        # reachable only via named rows; the s107 comment here used to
        # cite Royal Sundaram, which IS Cat A on motor since the release).
        # A CATEGORY cell is then BLOCKED, not silently unmatched - the
        # guard escalates it;
        # the table's member-value universe distinguishes category
        # tokens from other insurers' named tokens (which stay
        # definitively unmatched). Publish-time cross-validation of cell
        # tokens vs the membership universe is a LOAD-sprint lint.
        return _DimDerivation(
            dim=dim, tokens=(concrete,), concrete=concrete, reason=reason,
            group_universe=universe,
            provenance=dict(meta or {}, scope=[concrete], **weights))
    return _DimDerivation(dim=dim, reason=('unknown match_kind %r' % kind))


# ---------------------------------------------------------------------------
# Rule evaluation (STEP 3 + collected modifiers for STEP 6)
# ---------------------------------------------------------------------------

_OPS = ('eq', 'ne', 'in', 'gt', 'gte', 'lt', 'lte')


def _predicate_ok(op, expected, actual):
    """(decidable, ok). Numeric ops on a non-numeric actual are
    UNDECIDABLE, never coerced."""
    if op in ('eq', 'ne'):
        if isinstance(expected, bool) != isinstance(actual, bool):
            # A flag present with the WRONG type ('yes'/1 vs true) is
            # UNDECIDABLE, never a silent non-match that skips a gate.
            return False, False
        if isinstance(expected, bool):
            same = (expected == actual)
        else:
            en, an = _as_decimal(expected), _as_decimal(actual)
            if en is not None and an is not None:
                same = (en == an)
            else:
                same = (str(expected) == str(actual))
        return True, (same if op == 'eq' else not same)
    if op == 'in':
        if not isinstance(expected, (list, tuple)):
            return False, False
        return True, any(_predicate_ok('eq', e, actual)[1]
                         for e in expected)
    if op in ('gt', 'gte', 'lt', 'lte'):
        en, an = _as_decimal(expected), _as_decimal(actual)
        if en is None or an is None:
            return False, False
        return True, {'gt': an > en, 'gte': an >= en,
                      'lt': an < en, 'lte': an <= en}[op]
    return False, False


def _rule_input(policy, name, as_of):
    """(present, value) for a rule-condition input. Derived tokens are
    AUTHORITATIVE over a same-named raw attribute (design 2.5/2.7): a
    stale precomputed label in product_attributes must never shadow the
    versioned BandScheme binning or MembershipTable mapping. Precedence:
    band dimension -> membership dimension -> policy field / raw
    attribute. (SCOPE dims present a SET, not a token - a rule cannot
    condition on one; use the underlying membership dimension name.)"""
    if name == 'partner_slab':
        # s101 (D-26 amended): a rule may condition on WHICH slab the
        # partner reads - the same resolution STEP 0 already made through
        # partner_slabs.slab_for, never the legacy FK. Unresolvable ->
        # absent -> the rule is UNDECIDABLE and the policy HOLDs (it would
        # have held on the slab anyway).
        slab, _source, _reason = partner_slabs.slab_for(policy.partner, as_of)
        if slab is None:
            return False, None
        return True, slab.code
    has_scheme = models.BandScheme.objects.filter(
        product=policy.product, dimension_name=name,
        is_archived=False, effective_month__lte=as_of).exists()
    if has_scheme:
        ok, label, _reason, _meta = _derive_band(
            policy, policy.product, name, as_of)
        if ok:
            return True, label
        return False, None  # scheme is authoritative: underivable stays
    membership_dim = models.RateDimension.objects.filter(
        product=policy.product, name=name, is_active=True,
        match_kind=models.DimensionMatchKind.MEMBERSHIP).first()
    if membership_dim is not None:
        status, value, _reason, _meta = _membership_lookup(
            policy, policy.product, membership_dim.source_ref, as_of)
        if status == 'ok':
            return True, value
        return False, None  # table is authoritative: underivable stays
    return _raw_input(policy, name)


def _evaluate_rule(policy, rule, as_of):
    """One rule against one policy -> 'match' | 'skip' | ('undecidable',
    reason). A predicate that is decidable and False SKIPS the rule even
    when another input is missing (the rule then provably cannot apply)."""
    condition = rule.condition or {}
    required = list(rule.required_inputs or [])
    missing = []
    for name, spec in condition.items():
        present, actual = _rule_input(policy, name, as_of)
        if not present:
            missing.append(name)
            continue
        if isinstance(spec, (list, tuple)):
            # A bare list is a corrupt rule shape ({'in': [...]} was
            # meant): surface it like an unknown op, never a silent
            # permanent skip.
            return ('undecidable',
                    'rule %s condition for %s is a bare list (corrupt '
                    'rule shape - use {"in": [...]})' % (rule.code, name))
        preds = spec if isinstance(spec, dict) else {'eq': spec}
        for op, expected in preds.items():
            if op not in _OPS:
                return ('undecidable',
                        'rule %s has unknown predicate op %r (corrupt '
                        'rule data)' % (rule.code, op))
            decidable, ok = _predicate_ok(op, expected, actual)
            if not decidable:
                return ('undecidable',
                        'rule %s predicate %s %s cannot be decided '
                        'against %r' % (rule.code, name, op, actual))
            if not ok:
                return 'skip'
    for name in required:
        if name in condition:
            continue  # already tested above
        present, _value = _rule_input(policy, name, as_of)
        if not present:
            missing.append(name)
    if missing:
        # EVERY conditioned input is decisive (plus the explicit
        # required_inputs extras): a missing flag must never silently
        # skip a gate - the terrorism/decline auto-pay leak the design
        # section-7 fix 4 exists to close.
        return ('undecidable',
                'rule %s (%s) could apply but decisive input(s) %s are '
                'absent - HOLD-until-present, never auto-decided'
                % (rule.code, rule.reason, sorted(missing)))
    return 'match'


def _active_rules(product, as_of):
    """CalcConfig-style versioning: per (product, code), the latest
    non-archived row effective on-or-before as_of. Sorted by ascending
    (priority, code)."""
    rows = (models.RateRule.objects
            .filter(product=product, is_archived=False,
                    effective_month__lte=as_of)
            .order_by('code', '-effective_month'))
    picked = {}
    for r in rows:
        if r.code not in picked:
            picked[r.code] = r
    return sorted(picked.values(), key=lambda r: (r.priority, r.code))


# ---------------------------------------------------------------------------
# Base grid lookup (STEP 5): most-specific dimension-vector match
# ---------------------------------------------------------------------------

def _cell_match(cell, derived, catalog):
    """One cell against the derived dimension vector.
    Returns ('unmatched', ...) | ('matched', specificity) |
    ('blocked', potential_specificity, blocked_dim_names) |
    ('corrupt', reason)."""
    specificity = 0
    potential = 0
    blocked = []
    for name, token in (cell.key or {}).items():
        dim = catalog.get(name)
        if dim is None:
            return ('corrupt',
                    'cell %s keys dimension %r which is not in the active '
                    '%s catalog' % (cell.key_signature, name,
                                    cell.version.product), 0, [])
        dv = derived[name]
        if not dv.derivable:
            blocked.append(name)
            potential += dim.specificity_weight
            continue
        if dim.match_kind == models.DimensionMatchKind.SCOPE:
            if token == dv.concrete:
                specificity += dim.specificity_weight
                potential += dim.specificity_weight
            elif token in dv.tokens:
                specificity += dim.group_specificity_weight
                potential += dim.group_specificity_weight
            elif len(dv.tokens) == 1 and (
                    dv.group_universe is None
                    or token in dv.group_universe):
                # Group token underivable and this cell's token is (or
                # could be) a category token: the cell COULD have matched
                # - blocked at the group weight, never silently
                # unmatched.
                blocked.append(name)
                potential += dim.group_specificity_weight
            else:
                return ('unmatched', '', 0, [])
        else:
            if token != dv.tokens[0]:
                return ('unmatched', '', 0, [])
            specificity += dim.specificity_weight
            potential += dim.specificity_weight
    if blocked:
        return ('blocked', '', potential, blocked)
    return ('matched', '', specificity, [])


@dataclass(frozen=True)
class _AgreedReading:
    """s101: what _base_cell_lookup returns in place of a cell when a
    candidate set's every reading priced identically. There is NO single
    cell - no one row is the truth - so the record carries rate_cell=None
    and the readings live in applied_rules['membership_candidates']."""
    rate: Decimal
    basis: str
    pk: object = None
    key_signature: str = ''


def _dimensions_snapshot(derived):
    return {
        n: {'kind': str(d.dim.match_kind),
            'tokens': list(d.tokens), 'reason': d.reason,
            'candidates': list(d.candidates),
            'provenance': d.provenance}
        for n, d in derived.items()}


def _base_cell_lookup(policy, version, as_of, applied):
    """STEP 5. Returns (cell, specificity, derived) or a RateResolution
    HOLD. `cell` is an _AgreedReading (rate_cell None) when a candidate set
    agreed - see below."""
    catalog = {d.name: d for d in models.RateDimension.objects.filter(
        product=version.product, is_active=True)}
    derived = {name: _derive_dimension(policy, dim, as_of)
               for name, dim in catalog.items()}
    applied['dimensions'] = _dimensions_snapshot(derived)
    candidate_dims = sorted(n for n, d in derived.items() if d.candidates)
    for name, dim in catalog.items():
        dv = derived[name]
        if dim.is_required and not dv.derivable and name not in candidate_dims:
            return _hold(
                _KIND_HOLD_CATEGORY[dim.match_kind],
                'required dimension %s is underivable: %s (never '
                'defaulted)' % (name, dv.reason),
                version=version, applied=applied)
    if not candidate_dims:
        return _single_cell_lookup(version, applied, catalog, derived)

    # s101 - CANDIDATE READINGS. The lookup is resolved ONCE PER READING
    # (one substitution per candidate dimension, the product across them),
    # each reading through the SAME single-reading lookup every other
    # policy takes - its specificity ranking, its named-cell guard, its
    # tie hold - and the policy is priced only if every reading resolved
    # AND every reading's (rate, basis) is identical. A choice between rows
    # that price the same cannot pay the wrong number; a choice between
    # rows that differ is exactly the fact nobody has given us, so it
    # HOLDs naming each reading. Readings are never ranked against each
    # other: a more specific cell on one row is not evidence about another
    # row (that would be the count-instead-of-compare error of s99 again).
    axes = [[(name, value) for value in derived[name].candidates]
            for name in candidate_dims]
    readings = []
    for combo in itertools.product(*axes):
        substituted = dict(derived)
        for name, value in combo:
            base = derived[name]
            reading = dict(base.provenance, reading=value)
            if base.dim.match_kind == models.DimensionMatchKind.MEMBERSHIP:
                # Only a membership lookup may claim membership provenance;
                # a derived dimension's reading is not a table entry and a
                # stored figure must not say it was.
                reading['membership'] = value
            substituted[name] = _DimDerivation(
                dim=base.dim, tokens=(value,), provenance=reading)
        scratch = {}
        outcome = _single_cell_lookup(version, scratch, catalog, substituted)
        readings.append((combo, outcome))

    def _label(combo):
        return '+'.join(value for _name, value in combo)

    def _describe(outcome):
        # Compact on purpose: the hold reason lives in a 500-char column
        # and a five-row set must fit with every reading named. The cell
        # signatures are recorded in applied['membership_candidates'].
        if isinstance(outcome, RateResolution):
            return 'HOLD [%s]' % outcome.hold_category
        cell, _score, _d = outcome
        return '%s' % cell.rate

    def _reading_record(outcome):
        if isinstance(outcome, RateResolution):
            return {'hold_category': str(outcome.hold_category),
                    'hold_reason': outcome.hold_reason[:200]}
        cell, _score, _d = outcome
        return {'cell_id': cell.pk, 'signature': cell.key_signature,
                'rate': str(cell.rate), 'basis': str(cell.basis)}

    priced = [(combo, o) for combo, o in readings
              if not isinstance(o, RateResolution)]
    agreed = {(o[0].rate, str(o[0].basis)) for _combo, o in priced}
    # The readings are provenance on a HOLD as much as on a price: whoever
    # triages the hold sees which cell each row would have used.
    applied['membership_candidates'] = {
        name: {
            'source_token': derived[name].provenance.get('source_token'),
            'readings': {_label(combo): _reading_record(o)
                         for combo, o in readings},
            'agreed_rate': None,
            'agreed_basis': None,
        }
        for name in candidate_dims}
    if len(priced) != len(readings) or len(agreed) != 1:
        tokens = ', '.join(
            '%s=%r' % (name, derived[name].provenance.get('source_token'))
            for name in candidate_dims)
        # The category follows the DIMENSION KIND, not the mechanism: a
        # membership set that disagrees is a MEMBERSHIP hold and reads
        # exactly as it always did; a derived row that disagrees is a
        # DIMENSION hold. Mixed kinds fall back to MATCH - no single
        # category would be true.
        kinds = {catalog[n].match_kind for n in candidate_dims}
        category = (_KIND_HOLD_CATEGORY[next(iter(kinds))] if len(kinds) == 1
                    else models.ResolveHoldCategory.MATCH)
        return _hold(
            category,
            'AMBIGUOUS %s: %%s maps to a candidate set and the '
            'readings do not price identically - %%s. No cell is chosen '
            'between rows the data cannot tell apart; confirm which row '
            'this policy belongs to.' % str(category).lower()
            % (tokens, '; '.join('%s -> %s' % (_label(combo), _describe(o))
                                 for combo, o in readings)),
            version=version, applied=applied)
    rate, basis = next(iter(agreed))
    for name in candidate_dims:
        applied['membership_candidates'][name]['agreed_rate'] = str(rate)
        applied['membership_candidates'][name]['agreed_basis'] = basis
    top_score = max(o[1] for _combo, o in priced)
    return _AgreedReading(rate=rate, basis=basis), top_score, derived


def _single_cell_lookup(version, applied, catalog, derived):
    """ONE reading of STEP 5 over an already-derived dimension vector.
    Returns (cell, specificity, derived) or a RateResolution HOLD."""
    cells = list(version.cells.filter(is_archived=False))
    matched, blocked = [], []
    for cell in cells:
        state, reason, score, names = _cell_match(cell, derived, catalog)
        if state == 'corrupt':
            return _hold(models.ResolveHoldCategory.GUARD, reason,
                         version=version, applied=applied)
        if state == 'matched':
            matched.append((score, cell))
        elif state == 'blocked':
            blocked.append((score, cell, names))

    if not matched:
        if blocked:
            top_potential, top_cell, names = max(
                blocked, key=lambda b: b[0])
            reasons = '; '.join(
                '%s: %s' % (n, derived[n].reason) for n in names)
            first = catalog[names[0]]
            return _hold(
                _KIND_HOLD_CATEGORY[first.match_kind],
                'no cell is fully derivable: candidate cell %s needs '
                'underivable dimension(s) [%s]'
                % (top_cell.key_signature, reasons),
                version=version, applied=applied)
        return _hold(
            models.ResolveHoldCategory.MATCH,
            'no active cell matches this policy in grid version %s (a '
            'source dash is an ABSENT cell, never 0)' % version.pk,
            version=version, applied=applied)

    top_score = max(score for score, _cell in matched)
    top_cells = [cell for score, cell in matched if score == top_score]
    threats = [(score, cell, names) for score, cell, names in blocked
               if score >= top_score]
    if threats:
        _score, threat, names = max(threats, key=lambda b: b[0])
        reasons = '; '.join(
            '%s: %s' % (n, derived[n].reason) for n in names)
        return _hold(
            models.ResolveHoldCategory.MATCH,
            'named-cell guard: cell %s could outrank the best match but '
            'needs underivable dimension(s) [%s] - refusing to fall '
            'through to a less specific cell'
            % (threat.key_signature, reasons),
            version=version, applied=applied)
    if len(top_cells) > 1:
        return _hold(
            models.ResolveHoldCategory.MATCH,
            'ambiguous: %d cells tie at top specificity %d (%s) - '
            'resolve the grid data before calculating'
            % (len(top_cells), top_score,
               ', '.join(sorted(c.key_signature for c in top_cells))),
            version=version, applied=applied)
    return top_cells[0], top_score, derived


# ---------------------------------------------------------------------------
# The resolver (STEPS 0-6 + basis)
# ---------------------------------------------------------------------------

def resolve_rate(policy, as_of=None, config=None) -> RateResolution:
    """Resolve ONE policy to exactly one rate outcome or a categorized
    HOLD. Computes NO money (seam (a) untouched)."""
    applied = {'resolver': 'D2/rate_resolver/v1'}

    # STEP 0 - pre-flight. The MOTOR platform refusal that stood here from
    # s22 to s107 is RELEASED (2026-08-31, Tanish's recorded go, ledger
    # s107 follow-on 12): vehicle_row now derives through
    # motor_vehicle_rows (the declared single-source maps), the category
    # aliases are declared in grid_name_maps, and the engine gates the
    # OD/TP basis against MotorBasisRule. A motor policy that cannot
    # derive a row, a category, or a basis still HOLDs - per-gap, with
    # the gap named - it just no longer holds for being motor.
    as_of = as_of or policy.issue_date or policy.start_date
    if as_of is None:
        return _hold(
            models.ResolveHoldCategory.VERSION,
            'No policy issue/start date - cannot pick the grid/config '
            'version to apply.', applied=applied)
    applied['as_of'] = as_of.isoformat()
    if policy.net_premium is None or policy.net_premium < 0:
        return _hold(
            models.ResolveHoldCategory.BASE,
            'Net premium missing or negative - no usable referral base.',
            applied=applied)
    # S-6: WHICH slab is effective-dated DATA (finance 1.1 - partners can
    # move slabs). Assignment rows are AUTHORITATIVE when present; the
    # legacy Partner.partner_slab FK serves only partners with no rows
    # (see partner_slabs.slab_for - no cross-arm fallback, ever).
    slab, slab_source, slab_reason = partner_slabs.slab_for(
        policy.partner, as_of)
    # AUD-2ND-004 sub-defect (b), s107 follow-on 54: these two are SLAB, not
    # VERSION. "No resolvable grid version" reads as a gap in the rate book
    # and sends the reader to the grid loader; the actual problem is that
    # this PARTNER has no usable slab, so there is no book to look in yet.
    # Different owner, different fix - and now a category you can filter on.
    if slab is None:
        return _hold(models.ResolveHoldCategory.SLAB, slab_reason,
                     applied=applied)
    if not slab.is_active:
        return _hold(
            models.ResolveHoldCategory.SLAB,
            'Partner slab %s is deactivated - a retired slab never '
            'resolves (reassign the partner or reactivate the slab).'
            % slab.code, applied=applied)
    applied['slab'] = slab.code
    applied['slab_source'] = slab_source

    # STEP 1 - the grid version (latest ACTIVE for this product+slab).
    def _active_version(for_slab):
        return (models.RateGridVersion.objects
                .filter(product=policy.product, partner_slab=for_slab,
                        status=models.GridVersionStatus.ACTIVE,
                        effective_month__lte=as_of)
                .order_by('-effective_month').first())

    version = _active_version(slab)
    base_note = ''
    if version is None:
        # D-105: a volume grid type with no grid of its own for Life, SME
        # or Travel reads its DECLARED base grid type (the 85% book). The
        # one declared exception to "another slab's grid is never
        # borrowed"; volume_slabs.base_grid_slab refuses any base that
        # does not pay the same share, and health / motor never fall back.
        base, base_why = volume_slabs.base_grid_slab(slab, policy.product)
        if base is not None:
            version = _active_version(base)
            if version is not None:
                applied['grid_from'] = {'slab': base.code,
                                        'reason': base_why}
            else:
                base_note = (' Its base grid type %s has no ACTIVE %s '
                             'grid either.' % (base.code, policy.product))
        elif base_why:
            base_note = ' ' + base_why
    if version is None:
        return _hold(
            models.ResolveHoldCategory.VERSION,
            'No ACTIVE %s grid version for slab %s on-or-before %s '
            '(DRAFT/ARCHIVED grids are never resolved against; another '
            'slab\'s grid is never borrowed).%s'
            % (policy.product, slab.code, as_of, base_note),
            applied=applied)
    applied['version'] = {
        'id': version.pk,
        'effective_month': version.effective_month.isoformat()}

    # STEP 2 - config gates (read-only consumer of the blessed-candidate
    # engine resolver; grids.py precedent - engine.py itself untouched).
    if config is None:
        config = engine.resolve_config(as_of)
    if config.gst_pct is None:
        return _hold(
            models.ResolveHoldCategory.CONFIG,
            'No GST %% configured on-or-before %s - required for every '
            'partner (the grid rate is GST-inclusive).' % as_of,
            version=version, applied=applied)
    tds_pct = config.tds_pct.get(policy.partner.tds_basis)
    if tds_pct is None:
        return _hold(
            models.ResolveHoldCategory.CONFIG,
            'No TDS %% configured for tds_basis=%s on-or-before %s.'
            % (policy.partner.tds_basis, as_of),
            version=version, applied=applied)
    if config.gst_pct < 0 or tds_pct < 0:
        return _hold(
            models.ResolveHoldCategory.GUARD,
            'Negative GST/TDS config value - refusing to select a rate '
            'against corrupt config.', version=version, applied=applied)
    applied['config'] = {'gst_pct': str(config.gst_pct),
                         'tds_pct': str(tds_pct)}

    # STEP 3 - override rules, ascending (priority, code), grouped by
    # priority so a tie can never be won by an arbitrary code sort.
    rules = _active_rules(policy.product, as_of)
    applied['rules'] = []
    terminal_fired = None
    deltas = []
    modifiers_skipped = False
    index = 0
    while index < len(rules):
        priority = rules[index].priority
        group = []
        while index < len(rules) and rules[index].priority == priority:
            group.append(rules[index])
            index += 1
        group_terminal_matches = []
        group_deltas = []
        for rule in group:
            is_terminal_rule = rule.outcome_type in (
                models.TERMINAL_RULE_OUTCOMES)
            if terminal_fired is not None and is_terminal_rule:
                continue  # a lower-priority terminal already won
            outcome = _evaluate_rule(policy, rule, as_of)
            if isinstance(outcome, tuple):
                category = (models.ResolveHoldCategory.MODIFIER
                            if rule.outcome_type ==
                            models.RateRuleOutcome.RATE_DELTA
                            else models.ResolveHoldCategory.OVERRIDE_INPUT)
                return _hold(category, outcome[1], version=version,
                             applied=applied)
            if outcome != 'match':
                continue
            if is_terminal_rule:
                group_terminal_matches.append(rule)
            else:
                group_deltas.append(rule)
        if len(group_deltas) > 1:
            # Delta order changes the payout (skip-on-zero, underflow):
            # a tie must never be broken by an arbitrary code sort.
            return _hold(
                models.ResolveHoldCategory.MODIFIER,
                'RATE_DELTA rules tied at priority %d: %s - modifier '
                'order is payout-relevant, never an arbitrary pick'
                % (priority, sorted(r.code for r in group_deltas)),
                version=version, applied=applied)
        deltas.extend(group_deltas)
        if len(group_terminal_matches) > 1:
            return _hold(
                models.ResolveHoldCategory.MATCH,
                'terminal rules tied at priority %d: %s - never an '
                'arbitrary pick' % (priority, sorted(
                    r.code for r in group_terminal_matches)),
                version=version, applied=applied)
        if group_terminal_matches:
            terminal_fired = group_terminal_matches[0]
            applied['rules'].append({
                'id': terminal_fired.pk, 'code': terminal_fired.code,
                'outcome': str(terminal_fired.outcome_type),
                'value': (str(terminal_fired.outcome_value)
                          if terminal_fired.outcome_value is not None
                          else None),
                'role': 'terminal'})
            if terminal_fired.outcome_type == (
                    models.RateRuleOutcome.FORCE_HOLD):
                return _hold(
                    models.ResolveHoldCategory.RULE_GATE,
                    'rule %s: %s' % (terminal_fired.code,
                                     terminal_fired.reason),
                    version=version, applied=applied)
            if terminal_fired.outcome_type == (
                    models.RateRuleOutcome.FORCE_NIL):
                modifiers_skipped = True
                break  # modifiers are skipped: later rules cannot matter

    # STEP 4/5 - base rate from the fired rule or the grid.
    cell = None
    derived = None
    if terminal_fired is not None:
        if terminal_fired.outcome_type == models.RateRuleOutcome.FORCE_NIL:
            base_rate = Decimal('0.00')
        else:  # FORCE_RATE
            base_rate = terminal_fired.outcome_value
        basis = models.RateBasis.NET
    else:
        looked_up = _base_cell_lookup(policy, version, as_of, applied)
        if isinstance(looked_up, RateResolution):
            return looked_up
        cell, _specificity, derived = looked_up
        base_rate = cell.rate
        basis = cell.basis
        if isinstance(cell, _AgreedReading):
            # s101: no single cell is the truth; the readings and the
            # agreed figure are in applied['membership_candidates'].
            applied['cell'] = None
            cell = None
        else:
            applied['cell'] = {'id': cell.pk,
                               'signature': cell.key_signature,
                               'rate': str(cell.rate), 'basis': str(basis)}

    # STEP 6 - modifiers (already-collected RATE_DELTA rules, ascending
    # priority). A NEGATIVE delta on an already-0 rate is SKIPPED (section
    # 7 fix 5: Portability 0%% + EMI must stay 0, not go negative or
    # HOLD); underflow below 0 HOLDs (the clamp policy is NOT blessed).
    rate = base_rate
    if not modifiers_skipped:
        for rule in deltas:
            if rate == 0 and rule.outcome_value < 0:
                applied['rules'].append({
                    'id': rule.pk, 'code': rule.code,
                    'outcome': str(rule.outcome_type),
                    'value': str(rule.outcome_value),
                    'role': 'delta_skipped_on_zero'})
                continue
            rate = rate + rule.outcome_value
            applied['rules'].append({
                'id': rule.pk, 'code': rule.code,
                'outcome': str(rule.outcome_type),
                'value': str(rule.outcome_value), 'role': 'delta'})
        if rate < 0:
            return _hold(
                models.ResolveHoldCategory.MODIFIER,
                'modifier underflow: rate %s fell below 0 (the '
                'EMI_UNDERFLOW_POLICY clamp is not finance-blessed - '
                'underflow always holds).' % rate,
                version=version, applied=applied)

    # STEP 7 boundary - basis selection only; the money chain (gross /
    # GST / TDS / net) is engine.py, seam (a), NOT called from here.
    if basis == models.RateBasis.OD and (
            policy.od_amount is None or policy.od_amount <= 0):
        return _hold(
            models.ResolveHoldCategory.BASIS,
            'cell basis is OD but od_amount is missing/non-positive - '
            'never falls back to net premium.',
            version=version, applied=applied)
    if rate < 0 or base_rate < 0:
        return _hold(
            models.ResolveHoldCategory.GUARD,
            'negative resolved rate %s - refusing (defence in depth).'
            % rate, version=version, applied=applied)

    applied['base_rate'] = str(base_rate)
    applied['final_rate'] = str(rate)
    return RateResolution(
        status=RESOLVED, rate=rate, base_rate=base_rate, basis=str(basis),
        cell=cell, terminal_rule=terminal_fired, version=version,
        applied_rules=applied)
