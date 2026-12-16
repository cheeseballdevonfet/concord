"""VOLUME-GRIDS-1: the partner's month, measured for the commitment slab grids.

WHAT IT IS. A commitment slab grid ("Partner Slab Grid" sheet of the health
and motor slab books, 2026-12-10) pays a higher rate the more FRESH business a
partner writes with an insurer in the month: No commitment / Rs 2 lakh /
Rs 5 lakh / Rs 10 lakh. So a volume partner's rate depends on the partner's
whole month, which the per-policy engine cannot see. This module measures the
month and names the slab. It sits ABOVE the engine (it never imports
engine.py - pinned by test) and computes no money: the resolver reads the slab
it names as the grid dimension `commitment_slab` and the cell is the rate.

WHAT IS SETTLED (Pooja, WhatsApp 2026-12-14, D-97) and therefore built:
  * the slab is set by the partner's FRESH NET PREMIUM with EACH INSURER in
    that MONTH ("fresh, for each insurer for that month");
  * Concord checks the conditions in the grid notes, except the claims ratio
    ("check everything except claim ratio");
  * Pocket is not paid through Concord for now.

WHAT THE BOOKS SAY and is built as written:
  * health: "Only Fresh commission moves with the slab" and a fresh to
    portability/renewal mix under 30:70 "reverts to the No Commitment column -
    no slab uplift at all. Strict, not tapered";
  * the motor book's own qualifying gates carry no fresh mix, so motor has
    none here.

WHAT SHE SETTLED 2026-12-16 (D-105):
  * a partner under the 20% health or 20% motor share of its book is paid
    the No Commitment column ("we pay at the no-commitment rate in the volume
    grids"). Pocket is not in Concord at all, so its share cannot be
    measured: a POCKET share above 0 in the config is unmeasurable and
    holds; 0 means finance has said to leave Pocket out;
  * the 30:70 mix is checked on the partner's WHOLE health book in the
    month, never one insurer's (the grid's notes do not put it per insurer);
  * Life, SME and Travel are paid on the 85% grid: only health fresh and
    motor change (see `base_grid_slab`).

WHAT IS OPEN - AND SO HOLDS, NEVER GUESSED:
  * a plan type Concord cannot read as fresh or not, a Top Up (it PRICES as
    fresh, D-78, but nobody has said it counts toward a commitment) and a
    multi-year policy (its premium base is held, D-40) are counted both ways.
    The slab stands only when both counts land in the same slab.

THE MONTH is the cycle month of the upload the policy came in (the same scope
calc_runs and the Master Payout use). A policy with no upload has no month
and no slab. A cancelled policy does not count.

CONFIG, NOT CODE: every threshold is a VolumeConfig row. There is no code
default: an unset key leaves the slab unknown.
"""
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from django.db import transaction

from core import grid_slab_specs, models, normalize, partner_slabs

ZERO = Decimal('0')
HUNDRED = Decimal(100)
PAISE = Decimal('0.01')
TENTH = Decimal('0.1')

DIMENSION = 'commitment_slab'   # the grid dimension AND its resolver input

Slab = models.CommitmentSlab
Key = models.VolumeConfigKey

# Lowest to highest: (token, the config key holding its rupee floor).
SLAB_FLOORS = ((Slab.L2, Key.SLAB_2L_MIN),
               (Slab.L5, Key.SLAB_5L_MIN),
               (Slab.L10, Key.SLAB_10L_MIN))
SLAB_ORDER = (Slab.NONE, Slab.L2, Slab.L5, Slab.L10)

# The products that HAVE a commitment slab grid. Life, SME and Travel ride the
# volume partner's 85% rates with no slab axis.
SLAB_PRODUCTS = (models.ProductLine.HEALTH, models.ProductLine.MOTOR)

# D-105: the products a volume grid type reads from its BASE grid type when
# it has no grid of its own for the month. Health and motor never do: their
# rate is the slab grid, and a missing one holds.
BASE_GRID_PRODUCTS = (models.ProductLine.LIFE, models.ProductLine.SME,
                      models.ProductLine.TRAVEL)

MET = 'MET'
NOT_MET = 'NOT_MET'
UNKNOWN = 'UNKNOWN'
LEFT_OUT = 'LEFT_OUT'      # a share of 0: the condition asks nothing

COND_HEALTH_SHARE = 'HEALTH_SHARE'
COND_MOTOR_SHARE = 'MOTOR_SHARE'
COND_POCKET_SHARE = 'POCKET_SHARE'
COND_FRESH_MIX = 'FRESH_MIX'

FRESH = 'FRESH'            # counts toward the commitment
OTHER = 'OTHER'            # portability / renewal / code change
UNSURE = 'UNSURE'          # counted both ways


def _q(value, quantum=PAISE):
    return value.quantize(quantum, rounding=ROUND_HALF_UP)


def _money(value):
    return format(_q(value), 'f')


def _pct(value):
    return format(_q(value, TENTH), 'f')


def _rs(value):
    """'Rs 2,10,000.00' - a figure inside a sentence a person reads (lakh
    grouping; the screen formats its own number columns)."""
    text = format(abs(_q(value)), 'f')
    whole, paise = text.split('.')
    head, tail = whole[:-3], whole[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    grouped = ','.join(groups + [tail])
    return '%sRs %s.%s' % ('-' if value < ZERO else '', grouped, paise)


# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

def _resolve(key, as_of):
    return (models.VolumeConfig.objects
            .filter(key=key, is_archived=False, effective_month__lte=as_of)
            .order_by('-effective_month', '-id')
            .values_list('value', flat=True)
            .first())


@dataclass(frozen=True)
class Config:
    values: dict
    missing: tuple
    problem: str = ''

    @property
    def usable(self):
        return not self.missing and not self.problem


def config_at(as_of):
    """Every VolumeConfig value in force at `as_of`. `missing` names the unset
    keys; `problem` says so when the slab floors are not strictly rising (a
    2 lakh slab above the 5 lakh one would band every month wrongly)."""
    values, missing = {}, []
    for key in Key.values:
        value = _resolve(key, as_of)
        if value is None:
            missing.append(key)
        else:
            values[key] = value
    problem = ''
    floors = [values.get(k) for _t, k in SLAB_FLOORS]
    if all(f is not None for f in floors):
        if not (ZERO < floors[0] < floors[1] < floors[2]):
            problem = ('The slab floors must rise: Rs 2 lakh slab %s, '
                       'Rs 5 lakh slab %s, Rs 10 lakh slab %s.'
                       % tuple(_rs(f) for f in floors))
    return Config(values=values, missing=tuple(missing), problem=problem)


# The few words a person reads for each setting (the choice label is the
# full sentence; the screen shows both).
KEY_NAMES = {
    Key.SLAB_2L_MIN: 'Rs 2 lakh slab floor',
    Key.SLAB_5L_MIN: 'Rs 5 lakh slab floor',
    Key.SLAB_10L_MIN: 'Rs 10 lakh slab floor',
    Key.HEALTH_SHARE_MIN_PCT: 'Health share',
    Key.MOTOR_SHARE_MIN_PCT: 'Motor share',
    Key.POCKET_SHARE_MIN_PCT: 'Pocket share',
    Key.FRESH_MIX_MIN_PCT: 'Health fresh mix',
}


def _config_reason(config):
    if config.missing:
        return ('Volume slab settings are not set: %s.'
                % ', '.join(KEY_NAMES[k] for k in config.missing))
    return config.problem


def slab_of(amount, config):
    """The slab a fresh net premium earns: the highest floor it reaches. A
    commitment is met AT its figure (exactly Rs 2,00,000 earns Rs 2 lakh)."""
    earned = Slab.NONE
    for token, key in SLAB_FLOORS:
        if amount >= config.values[key]:
            earned = token
    return earned


# ---------------------------------------------------------------------------
# Reading the month
# ---------------------------------------------------------------------------

def classify(plan_type, plan_sub_type=None):
    """FRESH / OTHER / UNSURE for one policy's plan type - whether its premium
    counts toward a commitment. The canonical reading is normalize's; the
    three cases nobody has settled for a COMMITMENT are UNSURE, never folded
    into either side."""
    tx = normalize.normalize_transaction_type(plan_type)
    if tx is None:
        return UNSURE
    if tx != normalize.TRANSACTION_FRESH:
        return OTHER
    if normalize.is_top_up(plan_type):
        return UNSURE
    if normalize.is_multi_year(plan_type, plan_sub_type):
        return UNSURE
    return FRESH


def insurer_key(insurer):
    return normalize.normalize_name(insurer)


@dataclass
class _Bucket:
    """One (product, insurer) of one partner's month."""
    product: str
    insurer: str
    fresh: Decimal = ZERO
    other: Decimal = ZERO
    unsure_up: Decimal = ZERO     # unsure premium that could ADD to fresh
    unsure_down: Decimal = ZERO   # unsure negative premium (endorsements)
    policies: int = 0
    unsure_policies: int = 0

    def add(self, kind, premium):
        self.policies += 1
        if kind == FRESH:
            self.fresh += premium
        elif kind == OTHER:
            self.other += premium
        else:
            self.unsure_policies += 1
            if premium >= ZERO:
                self.unsure_up += premium
            else:
                self.unsure_down += premium

    @property
    def fresh_low(self):
        return self.fresh + self.unsure_down

    @property
    def fresh_high(self):
        return self.fresh + self.unsure_up

    @property
    def total(self):
        return self.fresh + self.other + self.unsure_up + self.unsure_down


def month_buckets(cycle_month, partner_id=None):
    """{partner_id: {(product, insurer key): _Bucket}} for the cycle month.
    One query. Cancelled policies are left out; a policy with no upload has
    no month and is never here."""
    qs = (models.Policy.objects
          .filter(ingestion_batch__cycle_month=cycle_month,
                  cancellation__isnull=True)
          .values_list('partner_id', 'product', 'insurer', 'plan_type',
                       'net_premium', 'product_attributes'))
    if partner_id is not None:
        qs = qs.filter(partner_id=partner_id)
    out = {}
    for pid, product, insurer, plan_type, premium, attrs in qs.iterator():
        sub = (attrs or {}).get('plan_sub_type')
        key = (product, insurer_key(insurer))
        buckets = out.setdefault(pid, {})
        bucket = buckets.get(key)
        if bucket is None:
            bucket = buckets[key] = _Bucket(product=product, insurer=insurer)
        bucket.add(classify(plan_type, sub), premium or ZERO)
    return out


# ---------------------------------------------------------------------------
# The position
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Condition:
    code: str
    label: str
    status: str
    detail: str
    actual_pct: object = None     # Decimal or None
    needed_pct: object = None


@dataclass(frozen=True)
class Line:
    """One insurer of one product: what was written and the slab it earns."""
    product: str
    insurer: str
    fresh: Decimal
    fresh_low: Decimal
    fresh_high: Decimal
    other: Decimal
    policies: int
    unsure_policies: int
    earned: object                # CommitmentSlab value, or None = unknown
    earned_reason: str
    mix: object = None            # health only: this insurer's fresh mix
    paid: object = None           # the slab the grid is read at, or None
    paid_reason: str = ''


@dataclass(frozen=True)
class Position:
    partner_id: int
    cycle_month: object
    total_book: Decimal
    by_product: dict
    conditions: tuple
    lines: tuple
    config_reason: str = ''

    def line(self, product, insurer):
        key = insurer_key(insurer)
        for ln in self.lines:
            if ln.product == product and insurer_key(ln.insurer) == key:
                return ln
        return None

    def condition(self, code):
        for c in self.conditions:
            if c.code == code:
                return c
        return None


def _share_condition(code, label, part, total, needed):
    if total <= ZERO:
        return Condition(code, label, UNKNOWN,
                         'No business in the month to take a share of.',
                         None, needed)
    actual = part * HUNDRED / total
    if actual >= needed:
        return Condition(code, label, MET,
                         '%s%% of the book, at least %s%% asked.'
                         % (_pct(actual), _pct(needed)), actual, needed)
    return Condition(code, label, NOT_MET,
                     '%s%% of the book, under the %s%% asked.'
                     % (_pct(actual), _pct(needed)), actual, needed)


def _mix(fresh_low, fresh_high, total, needed, what):
    """The fresh mix of one scope, counted both ways when some premium is
    unsure. (status, detail, low pct or None)."""
    if total <= ZERO:
        return UNKNOWN, 'No %s business in the month.' % what, None
    low = fresh_low * HUNDRED / total
    high = fresh_high * HUNDRED / total
    if low >= needed:
        return MET, ('%s: fresh is %s%%, at least %s%% asked.'
                     % (what, _pct(low), _pct(needed))), low
    if high < needed:
        return NOT_MET, ('%s: fresh is %s%%, under the %s%% asked.'
                         % (what, _pct(high), _pct(needed))), low
    return UNKNOWN, ('%s: fresh is between %s%% and %s%% depending on '
                     'policies whose plan type is not settled as fresh; '
                     '%s%% is asked.'
                     % (what, _pct(low), _pct(high), _pct(needed))), low


def _build(partner_id, cycle_month, buckets, config):
    by_product = {}
    for (product, _ins), b in buckets.items():
        by_product[product] = by_product.get(product, ZERO) + b.total
    total_book = sum(by_product.values(), ZERO)

    if not config.usable:
        lines = tuple(
            Line(product=b.product, insurer=b.insurer, fresh=b.fresh,
                 fresh_low=b.fresh_low, fresh_high=b.fresh_high,
                 other=b.other, policies=b.policies,
                 unsure_policies=b.unsure_policies, earned=None,
                 earned_reason=_config_reason(config), paid=None,
                 paid_reason=_config_reason(config))
            for _k, b in sorted(buckets.items())
            if b.product in SLAB_PRODUCTS)
        return Position(partner_id=partner_id, cycle_month=cycle_month,
                        total_book=total_book, by_product=by_product,
                        conditions=(), lines=lines,
                        config_reason=_config_reason(config))

    v = config.values
    health = by_product.get(models.ProductLine.HEALTH, ZERO)
    motor = by_product.get(models.ProductLine.MOTOR, ZERO)
    conditions = [
        _share_condition(COND_HEALTH_SHARE, 'Health share of the book',
                         health, total_book, v[Key.HEALTH_SHARE_MIN_PCT]),
        _share_condition(COND_MOTOR_SHARE, 'Motor share of the book',
                         motor, total_book, v[Key.MOTOR_SHARE_MIN_PCT]),
    ]
    pocket_needed = v[Key.POCKET_SHARE_MIN_PCT]
    if pocket_needed == ZERO:
        conditions.append(Condition(
            COND_POCKET_SHARE, 'Pocket share of the book', LEFT_OUT,
            'Pocket is left out of the checks (the setting is 0).',
            None, pocket_needed))
    else:
        conditions.append(Condition(
            COND_POCKET_SHARE, 'Pocket share of the book', UNKNOWN,
            'Pocket business is not in Concord, so its share (%s%% asked) '
            'cannot be measured.' % _pct(pocket_needed),
            None, pocket_needed))

    # Health fresh mix, whole health book.
    h = [b for b in buckets.values()
         if b.product == models.ProductLine.HEALTH]
    mix_needed = v[Key.FRESH_MIX_MIN_PCT]
    book_status, book_detail, book_pct = _mix(
        sum((b.fresh_low for b in h), ZERO),
        sum((b.fresh_high for b in h), ZERO),
        sum((b.total for b in h), ZERO), mix_needed, 'Health book')
    conditions.append(Condition(
        COND_FRESH_MIX, 'Health fresh to portability/renewal mix',
        book_status, book_detail, book_pct, mix_needed))

    book_mix = [c for c in conditions
                if c.code in (COND_HEALTH_SHARE, COND_MOTOR_SHARE,
                              COND_POCKET_SHARE)]
    book_unknown = [c for c in book_mix if c.status == UNKNOWN]
    book_missed = [c for c in book_mix if c.status == NOT_MET]

    lines = []
    for _k, b in sorted(buckets.items()):
        if b.product not in SLAB_PRODUCTS:
            continue
        low, high = slab_of(b.fresh_low, config), slab_of(b.fresh_high, config)
        if low == high:
            earned, earned_reason = low, ''
        else:
            earned = None
            earned_reason = (
                '%d polic%s with %s ha%s a plan type not settled as fresh '
                'or not; counted in, fresh is %s (%s), counted out %s (%s).'
                % (b.unsure_policies,
                   'y' if b.unsure_policies == 1 else 'ies', b.insurer,
                   's' if b.unsure_policies == 1 else 've',
                   _rs(b.fresh_high), Slab(high).label,
                   _rs(b.fresh_low), Slab(low).label))
        mix = None
        paid, paid_reason = earned, earned_reason
        if earned is not None:
            if book_unknown:
                paid, paid_reason = None, book_unknown[0].detail
            elif book_missed:
                # D-105 (Pooja, 2026-12-16): "we pay at the no-commitment
                # rate in the volume grids". A miss takes the uplift away;
                # it never takes the line below No commitment.
                paid = Slab.NONE
                paid_reason = ('%s So the grid is read at No commitment.'
                               % ' '.join('%s: %s' % (c.label, c.detail)
                                          for c in book_missed))
        if b.product == models.ProductLine.HEALTH:
            # D-105: the mix is the partner's WHOLE health book in the
            # month, never one insurer's. A line that earned No commitment
            # is read there whatever the mix says: the mix can only take an
            # uplift away.
            mix = book_status
            if paid is not None and paid != Slab.NONE:
                if mix == NOT_MET:
                    paid = Slab.NONE
                    paid_reason = ('Fresh mix not met (%s), so the grid '
                                   'is read at No commitment.' % book_detail)
                elif mix == UNKNOWN:
                    paid = None
                    paid_reason = ('The fresh mix cannot be settled: %s'
                                   % book_detail)
        lines.append(Line(
            product=b.product, insurer=b.insurer, fresh=b.fresh,
            fresh_low=b.fresh_low, fresh_high=b.fresh_high, other=b.other,
            policies=b.policies, unsure_policies=b.unsure_policies,
            earned=earned, earned_reason=earned_reason, mix=mix,
            paid=paid, paid_reason=paid_reason))
    return Position(partner_id=partner_id, cycle_month=cycle_month,
                    total_book=total_book, by_product=by_product,
                    conditions=tuple(conditions), lines=tuple(lines))


def position(partner_id, cycle_month):
    """One partner's month: every health and motor insurer with the slab it
    earns and the slab the grid is read at, plus the conditions. Reads only."""
    buckets = month_buckets(cycle_month, partner_id).get(partner_id, {})
    return _build(partner_id, cycle_month, buckets, config_at(cycle_month))


def positions(cycle_month):
    """{partner_id: Position} for every partner with business in the month."""
    config = config_at(cycle_month)
    return {pid: _build(pid, cycle_month, buckets, config)
            for pid, buckets in month_buckets(cycle_month).items()}


# ---------------------------------------------------------------------------
# The resolver's input
# ---------------------------------------------------------------------------

def slab_for_policy(policy):
    """(present, token, reason, meta) - the `commitment_slab` a policy's grid
    cell is read at. present=False is an explicit unknown: the resolver
    blocks every cell keyed on the slab and the policy HOLDS with `reason`.
    `meta` is what was measured, for the record's own explanation.

    The slab is asked for only by a volume partner's grid, so a partner on
    any other slab is 'not on a volume grid' and never reads the month."""
    as_of = policy.issue_date or policy.start_date
    slab = partner_slabs.slab_for(policy.partner, as_of).slab
    if slab is None or not slab.is_volume:
        return False, None, 'The partner is not on a volume grid.', {}
    if policy.product not in SLAB_PRODUCTS:
        return False, None, ('%s has no commitment slab grid.'
                             % policy.product), {}
    batch = policy.ingestion_batch
    if batch is None or batch.cycle_month is None:
        return False, None, ('The policy came in with no upload, so it '
                             'belongs to no month.'), {}
    meta = {'cycle_month': batch.cycle_month.isoformat(),
            'insurer': policy.insurer}
    pos = position(policy.partner_id, batch.cycle_month)
    if pos.config_reason:
        return False, None, pos.config_reason, meta
    line = pos.line(policy.product, policy.insurer)
    if line is None:
        return False, None, ('The policy is not counted in its month (it '
                             'is cancelled).'), meta
    meta.update(fresh_premium=_money(line.fresh),
                fresh_low=_money(line.fresh_low),
                fresh_high=_money(line.fresh_high),
                earned=str(line.earned) if line.earned is not None else None)
    if line.paid is None:
        return False, None, line.paid_reason, meta
    meta['read_at'] = str(line.paid)
    return True, str(line.paid), line.paid_reason, meta


def base_grid_slab(slab, product):
    """(base PartnerSlab or None, reason) - the grid type a volume partner's
    `product` is read from when the volume grid type has no grid of its own
    for the month (D-105: Life, SME and Travel stay on the 85% grid).

    (None, '') when the question does not arise: not a volume grid type, or
    a product that is only ever read from the volume grid (health, motor).
    (None, reason) when it arises but no base can be trusted: the caller
    HOLDS and shows the reason. A base must be an active, non-volume grid
    type paying the SAME share as the volume one, so a wrong declaration
    holds rather than pays a 70% rate as 85%."""
    if slab is None or not slab.is_volume:
        return None, ''
    if product not in BASE_GRID_PRODUCTS:
        return None, ''
    code = grid_slab_specs.BASE_SLAB_CODES.get(slab.code)
    if code is None:
        return None, ('Grid type %s declares no base grid type for %s.'
                      % (slab.code, product))
    base = models.PartnerSlab.objects.filter(code=code).first()
    if base is None:
        return None, ('The base grid type %s of %s does not exist.'
                      % (code, slab.code))
    if not base.is_active:
        return None, ('The base grid type %s of %s is deactivated.'
                      % (code, slab.code))
    if base.is_volume:
        return None, ('The base grid type %s of %s is itself a volume '
                      'grid type.' % (code, slab.code))
    if (base.slab_pct is None or slab.slab_pct is None
            or base.slab_pct != slab.slab_pct):
        return None, ('The base grid type %s pays %s%%, %s pays %s%%: they '
                      'must be the same share.'
                      % (code, base.slab_pct, slab.code, slab.slab_pct))
    return base, ('%s is paid on the %s grid (D-105: Life, SME and Travel '
                  'stay on the 85%% grid for volume partners).'
                  % (product, code))


# ---------------------------------------------------------------------------
# Setting a value (Finance / Admin, audited, append-only)
# ---------------------------------------------------------------------------

VOLUME_CONFIG_EDIT_ROLES = (models.Role.FINANCE, models.Role.ADMIN)
VOLUME_CONFIG_AUDIT_ACTION = 'volume_config_created'
VALUE_MAX = Decimal('9999999999')
QUANTUM = Decimal('0.0001')
NOTE_MAX = 500

PCT_KEYS = (Key.HEALTH_SHARE_MIN_PCT, Key.MOTOR_SHARE_MIN_PCT,
            Key.POCKET_SHARE_MIN_PCT, Key.FRESH_MIX_MIN_PCT)
KEY_UNITS = {key: ('percent' if key in PCT_KEYS else 'rupees')
             for key in Key.values}


def can_edit_volume_config(user):
    return bool(getattr(user, 'is_authenticated', False)
                and getattr(user, 'role', None) in VOLUME_CONFIG_EDIT_ROLES)


def _parse_value(key, value):
    if isinstance(value, bool) or not isinstance(
            value, (str, int, float, Decimal)):
        raise ValueError('The value must be a number.')
    try:
        dec = Decimal(str(value).strip())
    except InvalidOperation:
        raise ValueError('The value must be a number (got %r).' % (value,))
    if not dec.is_finite():
        raise ValueError('The value must be a finite number.')
    if dec < 0:
        raise ValueError('The value must be 0 or more (got %s).' % dec)
    exponent = dec.as_tuple().exponent
    if isinstance(exponent, int) and -exponent > 4:
        raise ValueError('The value may carry at most 4 decimal places.')
    if key in PCT_KEYS:
        if dec > HUNDRED:
            raise ValueError('A percent must be at most 100 (got %s).' % dec)
    else:
        if dec == 0:
            raise ValueError('A slab floor must be above 0.')
        if dec > VALUE_MAX:
            raise ValueError('The value must be at most %s.' % VALUE_MAX)
    return dec.quantize(QUANTUM, rounding=ROUND_HALF_UP)


def _snapshot(row):
    return {'key': row.key, 'value': str(row.value),
            'effective_month': str(row.effective_month),
            'is_archived': row.is_archived, 'note': row.note}


def append_config(key, value, effective_month, actor=None, note=''):
    """Append one versioned value and audit it. A later effective month
    supersedes at read time; no row is ever changed."""
    if key not in Key.values:
        raise ValueError('Unknown volume setting %r - the settings are: %s.'
                         % (key, ', '.join(Key.values)))
    value = _parse_value(key, value)
    note = '' if note is None else str(note).strip()
    if len(note) > NOTE_MAX:
        raise ValueError('The note must be at most %d characters.' % NOTE_MAX)
    if any(ord(ch) < 32 for ch in note):
        raise ValueError('The note must not contain control characters.')
    models.require_first_of_month(effective_month, 'VolumeConfig')
    with transaction.atomic():
        row = models.VolumeConfig.objects.create(
            key=key, value=value, effective_month=effective_month, note=note)
        models.AuditLog.objects.create(
            actor=actor if getattr(actor, 'pk', None) else None,
            action=VOLUME_CONFIG_AUDIT_ACTION,
            entity_type='VolumeConfig', entity_id=str(row.pk),
            before_values=None, after_values=_snapshot(row))
    return row


def _plain(value):
    return format(Decimal(str(value)).normalize(), 'f')


def settings_view(as_of):
    """Every setting with its value in force at `as_of` (or unset) and its
    history, newest first."""
    rows = list(models.VolumeConfig.objects.order_by(
        'key', '-effective_month', '-id'))
    by_key = {}
    for r in rows:
        by_key.setdefault(r.key, []).append(r)
    out = []
    for key in Key.values:
        group = by_key.get(key, [])
        current = next((r for r in group if not r.is_archived
                        and r.effective_month <= as_of), None)
        out.append({
            'key': key,
            'name': KEY_NAMES[key],
            'label': Key(key).label,
            'unit': KEY_UNITS[key],
            'value': _plain(current.value) if current else None,
            'versions': [{
                'id': r.pk, 'value': _plain(r.value),
                'effective_month': str(r.effective_month),
                'is_current': current is not None and r.pk == current.pk,
                'note': r.note,
                'created_at': (r.created_at.isoformat()
                               if r.created_at else None),
            } for r in group],
        })
    return out


# ---------------------------------------------------------------------------
# The screen's read
# ---------------------------------------------------------------------------

def _line_dict(ln):
    return {
        'product': ln.product,
        'insurer': ln.insurer,
        'fresh': _money(ln.fresh),
        'fresh_low': _money(ln.fresh_low),
        'fresh_high': _money(ln.fresh_high),
        'other': _money(ln.other),
        'policies': ln.policies,
        'unsure_policies': ln.unsure_policies,
        'earned': str(ln.earned) if ln.earned is not None else None,
        'earned_label': (Slab(ln.earned).label
                         if ln.earned is not None else None),
        'earned_reason': ln.earned_reason,
        'paid': str(ln.paid) if ln.paid is not None else None,
        'paid_label': Slab(ln.paid).label if ln.paid is not None else None,
        'paid_reason': ln.paid_reason,
    }


def _condition_dict(c):
    return {'code': c.code, 'label': c.label, 'status': c.status,
            'detail': c.detail,
            'actual_pct': _pct(c.actual_pct)
            if c.actual_pct is not None else None,
            'needed_pct': _pct(c.needed_pct)
            if c.needed_pct is not None else None}


def month_view(cycle_month, volume_only=True):
    """The Volume Slabs screen's month: one entry per partner with business,
    its conditions and its insurer lines. `volume_only` keeps the partners
    whose slab at the month is a volume slab; False shows every partner
    (what each WOULD earn - nothing is paid on it)."""
    models.require_first_of_month(cycle_month, 'cycle_month')
    config = config_at(cycle_month)
    all_positions = {pid: _build(pid, cycle_month, buckets, config)
                     for pid, buckets in month_buckets(cycle_month).items()}
    partners = {p.pk: p for p in models.Partner.objects.filter(
        pk__in=[pid for pid in all_positions if pid is not None])}
    out = []
    for pid, pos in all_positions.items():
        partner = partners.get(pid)
        if partner is None:
            continue
        slab = partner_slabs.slab_for(partner, cycle_month).slab
        on_volume = bool(slab is not None and slab.is_volume)
        if volume_only and not on_volume:
            continue
        held = sum(1 for ln in pos.lines if ln.paid is None)
        out.append({
            'partner_id': pid,
            'partner_name': partner.name,
            'partner_code': partner.partner_code,
            'slab_code': slab.code if slab is not None else None,
            'on_volume_grid': on_volume,
            'total_book': _money(pos.total_book),
            'by_product': {k: _money(val)
                           for k, val in sorted(pos.by_product.items())},
            'conditions': [_condition_dict(c) for c in pos.conditions],
            'lines': [_line_dict(ln) for ln in pos.lines],
            'lines_held': held,
        })
    out.sort(key=lambda r: (not r['on_volume_grid'],
                            r['partner_name'].lower()))
    return {
        'cycle_month': cycle_month.isoformat(),
        'config_reason': _config_reason(config) if not config.usable else '',
        'settings': settings_view(cycle_month),
        'slabs': [{'code': str(s), 'label': Slab(s).label}
                  for s in SLAB_ORDER],
        'partners': out,
    }
