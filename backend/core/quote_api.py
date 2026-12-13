"""GRID-API-1: the commission estimate for a quote (2026-12-14).

WHAT IT DOES. The Beyond platform sends the details of a quote; this module
answers with the partner's estimated rate and commission, or NOT_AVAILABLE
with a reason code. It never guesses: whatever the monthly run would hold,
this reports as NOT_AVAILABLE.

THE ONE DESIGN CHOICE. A quote is priced by the SAME engine the monthly run
uses. The quote becomes an UNSAVED Policy and goes through
engine.calculate_for_policy untouched, so the estimate follows every gate
the run applies (grid version by date, partner slab, motor OD/TP basis,
transaction type, renewal rules) and cannot drift from what pays. Nothing
here decides a rate or a formula (seam (a) is not touched): the only
arithmetic outside the engine is the multi-year division, done with the
engine's own public compute_amounts on the base core.multi_year_base
divides - the derivation approvals.formula_set uses for the run.

IT WRITES NOTHING. The pricing runs inside a transaction that is always
rolled back, so even a future engine change that wrote a row could not
persist one from here. No request is stored. Customer details are not
fields: a name, a mobile or an email in the request is ignored, never read.

THE RUN-SITE RULES A QUOTE CAN MEET (calc_runs applies these after the
engine; a quote meets the same ones here):
  * a ZERO net premium is not priced (D-62);
  * a multi-year HEALTH quote is priced on premium / term (D-25, D-40);
  * a personal accident quote priced off the health PA row is not priced
    (D-23, core.pa_guard - the one predicate).
The other run-site guards read things a quote does not have (a cancellation
on file, a sheet remark, a twin copy under another partner).

Two answers a caller can get for one quote:
  INVALID        the request cannot be read (a missing or malformed field).
  OK             priced. `estimated` is always true.
  NOT_AVAILABLE  readable, but Concord cannot price it. `reason_code` says
                 why; `fields_not_sent` lists optional fields that matter
                 for this product and were left out.
"""
import datetime
import logging
import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from types import SimpleNamespace

from django.db import transaction
from django.utils import timezone

from core import (engine, ingestion, models, motor_vehicle_rows,
                  multi_year_base, normalize, pa_guard, policy_facts)

log = logging.getLogger(__name__)

OK = 'OK'
NOT_AVAILABLE = 'NOT_AVAILABLE'
INVALID = 'INVALID'

MAX_BATCH = 50
MAX_MONEY = Decimal('999999999999.99')
PAISA = Decimal('0.01')
DAYS_AHEAD = 366
EARLIEST = datetime.date(2020, 1, 1)

# --- the request fields ----------------------------------------------------
# name -> (kind, required, limit). A str limit is its max length; an int
# limit is (low, high). This table IS the contract: the reference endpoint
# and the spec are generated from it.
FIELDS = (
    ('ref', 'str', False, 100),
    ('partner_code', 'str', True, 50),
    ('product', 'str', True, 20),
    ('insurer', 'str', True, 200),
    ('business_type', 'str', True, 40),
    ('net_premium', 'money', True, None),
    ('policy_date', 'date', False, None),
    ('plan_name', 'str', False, 200),
    ('segment', 'str', False, 100),
    ('sum_insured', 'money', False, None),
    ('insured_age', 'int', False, (0, 120)),
    ('vehicle_type', 'str', False, 60),
    ('policy_type', 'str', False, 60),
    ('od_premium', 'money', False, None),
    ('tp_premium', 'money', False, None),
    ('passengers', 'int', False, (0, 100)),
    ('premium_paying_term', 'int', False, (0, 100)),
    ('policy_term_years', 'int', False, (1, 100)),
    ('premium_gst', 'money', False, None),
)
FIELD_NAMES = tuple(f[0] for f in FIELDS)

FIELD_HELP = {
    'ref': 'Your own id for the quote. Echoed back, never stored.',
    'partner_code': "The partner's code (saas_short_code), e.g. XLNC.",
    'product': 'HEALTH, MOTOR, LIFE, SME or TRAVEL.',
    'insurer': "The insurer's name. Any spelling on Concord's insurer "
               'list or its aliases.',
    'business_type': 'FRESH, RENEWAL or PORTABILITY.',
    'net_premium': 'Premium before GST, in rupees.',
    'policy_date': 'YYYY-MM-DD. Picks the grid in force. Default: today.',
    'plan_name': 'The plan. Needed for life, and for health plans that '
                 'pay a different rate (e.g. HDFC Optima Secure).',
    'segment': 'Health only: send "Health - PA" for personal accident.',
    'sum_insured': 'Health: rates change at 10 lakh.',
    'insured_age': 'Health: some insurers pay by age band.',
    'vehicle_type': 'Motor: PVT_4W, PVT_2W, CV_GCV or CV_PCV.',
    'policy_type': 'Motor: OD, TP, COMPREHENSIVE or BUNDLE.',
    'od_premium': 'Motor: the own-damage premium. A private car OD, '
                  'comprehensive or bundle policy pays on this.',
    'tp_premium': 'Motor: the third-party premium.',
    'passengers': 'Motor passenger vehicles: seating capacity.',
    'premium_paying_term': 'Life: premium paying term in years.',
    'policy_term_years': 'Health: years covered when the premium is paid '
                         'once for 2 or more years.',
    'premium_gst': 'SME: GST on the premium.',
}

# --- vocabularies ----------------------------------------------------------
# Products come from the single source (models.ProductLine). The motor
# spellings map onto the tokens core.motor_vehicle_rows declares; a spelling
# not here is passed through as it is, and the engine holds on it by name.
PRODUCTS = {str(p): str(p) for p in models.ProductLine.values}

_VEHICLE_TOKENS = {
    'PVT 4W': 'PVT - 4W',
    'PVT 2W': 'PVT - 2W',
    'CV GCV': 'CV - GCV',
    'CV PCV': 'CV - PCV',
    'PCV': 'PCV',
    # the Beyond platform's own product-type names and codes
    'FOUR WHEELER': 'PVT - 4W',
    'CR': 'PVT - 4W',
    'TWO WHEELER': 'PVT - 2W',
    'BK': 'PVT - 2W',
    'GOODS CARRYING VEHICLE': 'CV - GCV',
    'GC': 'CV - GCV',
    'PASSENGER CARRYING VEHICLE': 'CV - PCV',
    'PC': 'CV - PCV',
}
VEHICLE_TYPES = ('PVT_4W', 'PVT_2W', 'CV_GCV', 'CV_PCV')

_POLICY_TYPE_TOKENS = {
    'OD': 'OD',
    'TP': 'TP',
    'COMPREHENSIVE': 'COMPREHENSIVE',
    'BUNDLE': 'BUNDLE',
    'PACKAGE': 'COMPREHENSIVE',
    # the Beyond platform's own plan_name spellings for motor
    'OD ONLY': 'OD',
    'TP ONLY': 'TP',
    'OWN DAMAGE': 'OD',
    'THIRD PARTY': 'TP',
}
POLICY_TYPES = ('OD', 'TP', 'COMPREHENSIVE', 'BUNDLE')
BUSINESS_TYPES = ('FRESH', 'RENEWAL', 'PORTABILITY')

_SEP = re.compile(r'[\s_\-]+')
_DATE = re.compile(r'^\d{4}-\d{2}-\d{2}([T ]\d{2}:\d{2}(:\d{2}(\.\d+)?)?'
                   r'(Z|[+\-]\d{2}:?\d{2})?)?$')
_INT = re.compile(r'^\d{1,6}$')
_CONTROL = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]')


def _token(value):
    """'pvt_4w', 'PVT - 4W', 'Pvt-4W' -> 'PVT 4W'."""
    return _SEP.sub(' ', str(value).strip().upper()).strip()


# --- reason codes ----------------------------------------------------------
REASONS = {
    'PRODUCT_NOT_COVERED': 'Concord has no grid for this product.',
    'PARTNER_UNKNOWN': 'No partner with this code in Concord.',
    'PARTNER_NOT_PAYABLE': 'This partner is not paid commission.',
    'INSURER_UNKNOWN': 'This insurer name is not on Concord\'s list.',
    'BUSINESS_TYPE_UNKNOWN': 'business_type is not FRESH, RENEWAL or '
                             'PORTABILITY.',
    'ZERO_PREMIUM': 'The net premium is zero.',
    'MULTI_YEAR_TERM_NEEDED': 'A multi-year quote needs '
                              'policy_term_years.',
    'MULTI_YEAR_TERM_OUT_OF_RANGE': 'policy_term_years is outside the '
                                    'terms Concord divides a premium by.',
    'RENEWAL_ON_HOLD': 'Renewals for this partner are held for review.',
    'MOTOR_DETAILS_NEEDED': 'vehicle_type or policy_type is missing or '
                            'not a known value.',
    'OD_PREMIUM_NEEDED': 'This motor policy pays on the OD premium: send '
                         'od_premium.',
    'OD_ABOVE_NET': 'od_premium is more than net_premium.',
    'PERSONAL_ACCIDENT': 'A personal accident quote: send segment '
                         '"Health - PA".',
    'NO_GRID_FOR_DATE': 'No grid is in force for this product and '
                        'partner on that date.',
    'PARTNER_SLAB_MISSING': 'The partner has no grid type set for that '
                            'date.',
    'NOT_IN_GRID': 'The grid has no rate for this insurer or plan, or '
                   'more than one could apply.',
    'DETAIL_NEEDED': 'A field the grid needs is missing or not '
                     'recognised.',
    'NO_SINGLE_RATE': 'More than one rate could apply and they differ.',
    'HELD_BY_RULE': 'A grid rule holds this for review.',
    'CONFIG_MISSING': 'GST or TDS is not set up for that date.',
    'NOT_PRICEABLE': 'Concord cannot price this quote.',
    'ERROR': 'Concord could not price this quote. Try again.',
}

# engine / resolver hold category -> public code
_CATEGORY_CODES = {
    'VERSION': 'NO_GRID_FOR_DATE',
    'SLAB': 'PARTNER_SLAB_MISSING',
    'DIMENSION': 'DETAIL_NEEDED',
    'MEMBERSHIP': 'NOT_IN_GRID',
    'BAND': 'DETAIL_NEEDED',
    'MATCH': 'NO_SINGLE_RATE',
    'OVERRIDE_INPUT': 'DETAIL_NEEDED',
    'RULE_GATE': 'HELD_BY_RULE',
    'MODIFIER': 'DETAIL_NEEDED',
    'BASIS': 'OD_PREMIUM_NEEDED',
    'CONFIG': 'CONFIG_MISSING',
    'GUARD': 'NOT_PRICEABLE',
    'BASE': 'NOT_PRICEABLE',
}

# optional fields that matter per product (the "fields_not_sent" hint)
_PRODUCT_FIELDS = {
    'HEALTH': ('sum_insured', 'plan_name', 'insured_age'),
    'MOTOR': ('vehicle_type', 'policy_type', 'od_premium', 'passengers'),
    'LIFE': ('plan_name', 'premium_paying_term'),
    'SME': ('plan_name', 'policy_type', 'premium_gst'),
    'TRAVEL': (),
}


# --- reading the request ---------------------------------------------------

def _read_str(raw, name, limit, errors):
    if not isinstance(raw, str):
        errors[name] = 'Must be text.'
        return None
    text = raw.strip()
    if _CONTROL.search(text):
        errors[name] = 'Has a control character in it.'
        return None
    if len(text) > limit:
        errors[name] = 'Longer than %d characters.' % limit
        return None
    return text or None


def _read_money(raw, name, errors, warnings):
    if isinstance(raw, bool) or not isinstance(raw, (int, float, str)):
        errors[name] = 'Must be a number.'
        return None
    text = str(raw).strip().replace(',', '') if isinstance(raw, str) \
        else repr(raw)
    if text == '':
        return None
    try:
        value = Decimal(text)
    except InvalidOperation:
        errors[name] = 'Must be a number.'
        return None
    if not value.is_finite():
        errors[name] = 'Must be a number.'
        return None
    if value < 0:
        errors[name] = 'Cannot be negative.'
        return None
    if value > MAX_MONEY:
        errors[name] = 'Too large.'
        return None
    rounded = value.quantize(PAISA, rounding=ROUND_HALF_UP)
    if rounded != value:
        warnings.append('%s was rounded to 2 decimals.' % name)
    return rounded


def _read_int(raw, name, limit, errors):
    if isinstance(raw, bool):
        errors[name] = 'Must be a whole number.'
        return None
    if isinstance(raw, float):
        if raw != raw or raw in (float('inf'), float('-inf')) \
                or raw != int(raw):
            errors[name] = 'Must be a whole number.'
            return None
        raw = int(raw)
    if isinstance(raw, str):
        text = raw.strip()
        if text == '':
            return None
        if not _INT.match(text):
            errors[name] = 'Must be a whole number.'
            return None
        raw = int(text)
    if not isinstance(raw, int):
        errors[name] = 'Must be a whole number.'
        return None
    low, high = limit
    if raw < low or raw > high:
        errors[name] = 'Must be between %d and %d.' % (low, high)
        return None
    return raw


def _read_date(raw, name, errors, today):
    if not isinstance(raw, str):
        errors[name] = 'Must be a date, YYYY-MM-DD.'
        return None
    text = raw.strip()
    if text == '':
        return None
    if not _DATE.match(text):
        errors[name] = 'Must be a date, YYYY-MM-DD.'
        return None
    try:
        value = datetime.date.fromisoformat(text[:10])
    except ValueError:
        errors[name] = 'Not a real date.'
        return None
    if value < EARLIEST:
        errors[name] = 'Earlier than %s.' % EARLIEST.isoformat()
        return None
    if value > today + datetime.timedelta(days=DAYS_AHEAD):
        errors[name] = 'More than a year ahead.'
        return None
    return value


def read(payload, today):
    """(data, errors, warnings). `data` holds every sent field, cleaned;
    a blank or null field is absent. `errors` is {field: message}."""
    errors, warnings, data = {}, [], {}
    if not isinstance(payload, dict):
        return data, {'_': 'A quote must be a JSON object.'}, warnings
    unknown = sorted(str(k)[:40] for k in payload if k not in FIELD_NAMES)
    if unknown:
        shown = ', '.join(unknown[:8])
        more = '' if len(unknown) <= 8 else ' and %d more' % (
            len(unknown) - 8)
        warnings.append('Ignored, not a field of this API: %s%s.'
                        % (shown, more))
    for name, kind, required, limit in FIELDS:
        raw = payload.get(name)
        value = None
        if raw is not None:
            if kind == 'str':
                value = _read_str(raw, name, limit, errors)
            elif kind == 'money':
                value = _read_money(raw, name, errors, warnings)
            elif kind == 'int':
                value = _read_int(raw, name, limit, errors)
            else:
                value = _read_date(raw, name, errors, today)
        if value is None:
            if required and name not in errors:
                errors[name] = 'Required.'
            continue
        data[name] = value
    return data, errors, warnings


# --- the answer shapes -----------------------------------------------------

def _rate_text(rate):
    """18.0000 -> '18.00'; 33.3540 -> '33.354'. At least two decimals."""
    text = format(rate.quantize(Decimal('0.0001'),
                                rounding=ROUND_HALF_UP), 'f')
    whole, _dot, frac = text.partition('.')
    frac = frac.rstrip('0')
    return '%s.%s' % (whole, frac.ljust(2, '0'))


# the reasons a missing optional field can explain; for any other reason
# (an unknown partner, a product Concord does not pay on) the list would
# only send the caller looking in the wrong place
_FIELD_REASONS = frozenset((
    'NOT_IN_GRID', 'DETAIL_NEEDED', 'NO_SINGLE_RATE', 'OD_PREMIUM_NEEDED',
    'MOTOR_DETAILS_NEEDED', 'MULTI_YEAR_TERM_NEEDED', 'NOT_PRICEABLE',
    'HELD_BY_RULE'))


# the reasons that name their own field: only that field is listed
_ONE_FIELD = {
    'OD_PREMIUM_NEEDED': ('od_premium',),
    'MULTI_YEAR_TERM_NEEDED': ('policy_term_years',),
}


def _fields_not_sent(code, product, data):
    if code not in _FIELD_REASONS:
        return []
    names = _ONE_FIELD.get(code) or _PRODUCT_FIELDS.get(product, ())
    return [f for f in names if f not in data]


def _not_available(code, ref, warnings, product=None, data=None,
                   detail=None, show_detail=False):
    out = {
        'status': NOT_AVAILABLE,
        'ref': ref,
        'reason_code': code,
        'reason': REASONS[code],
        'fields_not_sent': _fields_not_sent(code, product, data or {}),
        'warnings': list(warnings),
    }
    if show_detail and detail:
        out['detail'] = detail
    return out


def _classify_hold(policy, result, tx, config):
    """The public code for an engine HOLD. Labels a decision the engine
    already made; it never changes one. The checks follow the engine's own
    order, so the first that fits is the gate that held."""
    if result.hold_category:
        return _CATEGORY_CODES.get(str(result.hold_category),
                                   'NOT_PRICEABLE')
    if tx is None:
        return 'BUSINESS_TYPE_UNKNOWN'
    if (policy.partner.renewal_hold_flag
            and tx == normalize.TRANSACTION_RENEWAL):
        return 'RENEWAL_ON_HOLD'
    if (config.gst_pct is None
            or config.tds_pct.get(policy.partner.tds_basis) is None):
        return 'CONFIG_MISSING'
    if policy.product == models.ProductLine.MOTOR:
        vt, _pt, _why = motor_vehicle_rows.derive_matrix_cell(policy)
        if vt is None:
            return 'MOTOR_DETAILS_NEEDED'
        if policy.od_amount is None or policy.od_amount <= 0:
            return 'OD_PREMIUM_NEEDED'
        if (policy.net_premium is not None
                and policy.od_amount > policy.net_premium):
            return 'OD_ABOVE_NET'
    return 'NOT_PRICEABLE'


def _build_policy(data, partner, insurer, product, as_of):
    attrs = {}
    if 'plan_name' in data:
        attrs['plan_name'] = data['plan_name']
    if 'policy_type' in data:
        key = _token(data['policy_type'])
        attrs['type_of_policy'] = _POLICY_TYPE_TOKENS.get(
            key, data['policy_type'])
    if 'passengers' in data:
        attrs[motor_vehicle_rows.PASSENGER_ATTR] = data['passengers']
    if 'insured_age' in data:
        attrs['age'] = data['insured_age']
    vehicle = ''
    if 'vehicle_type' in data:
        vehicle = _VEHICLE_TOKENS.get(_token(data['vehicle_type']),
                                      data['vehicle_type'])
    return models.Policy(
        policy_no='QUOTE',
        partner=partner,
        insurer_ref=insurer,
        insurer=insurer.canonical_name,
        product=product,
        segment=data.get('segment', ''),
        plan_type=data['business_type'],
        net_premium=data['net_premium'],
        od_amount=data.get('od_premium'),
        tp_amount=data.get('tp_premium'),
        gst_amount=data.get('premium_gst'),
        sum_insured=data.get('sum_insured'),
        vehicle_type=vehicle,
        ppt=data.get('premium_paying_term'),
        pt=data.get('policy_term_years'),
        issue_date=as_of,
        product_attributes=attrs,
        source=models.PolicySource.PORTAL,
    )


def _provenance(result):
    cell = result.rate_cell
    out = {'applied_rules': result.applied_rules}
    if cell is not None:
        out['rate_cell'] = {'key': cell.key, 'note': cell.note,
                            'basis': str(cell.basis)}
    return out


def _price(data, warnings, ref, show_detail):
    product = PRODUCTS.get(_token(data['product']))
    if product is None:
        return _not_available('PRODUCT_NOT_COVERED', ref, warnings)

    def no(code, detail=None):
        return _not_available(code, ref, warnings, product, data,
                              detail=detail, show_detail=show_detail)

    partners = list(models.Partner.objects.filter(
        partner_code__iexact=data['partner_code'])[:2])
    if len(partners) != 1:
        return no('PARTNER_UNKNOWN')
    partner = partners[0]
    if not partner.is_payable:
        return no('PARTNER_NOT_PAYABLE', partner.non_payable_reason)
    insurer = ingestion.resolve_insurer(data['insurer'])
    if insurer is None:
        return no('INSURER_UNKNOWN')
    if data['net_premium'] == 0:
        return no('ZERO_PREMIUM')

    as_of = data['policy_date']
    tx = normalize.normalize_transaction_type(data['business_type'])
    term = data.get('policy_term_years')
    spelled_multi = normalize.is_multi_year(data['business_type'])
    multi_year = spelled_multi or (
        product == models.ProductLine.HEALTH
        and term is not None and term > 1)
    if multi_year:
        if term is None:
            return no('MULTI_YEAR_TERM_NEEDED')
        if multi_year_base.usable_term(term) is None:
            return no('MULTI_YEAR_TERM_OUT_OF_RANGE',
                      'Terms accepted: %d to %d years.'
                      % policy_facts.MULTI_YEAR_TERM_RANGE)
    elif term is not None and term > 1 and product not in (
            models.ProductLine.LIFE,):
        warnings.append('policy_term_years is only used for health; '
                        'ignored here.')

    policy = _build_policy(data, partner, insurer, product, as_of)
    config = engine.resolve_config(as_of)
    result = engine.calculate_for_policy(policy, as_of=as_of, config=config)
    if result.is_hold:
        return no(_classify_hold(policy, result, tx, config),
                  result.hold_reason)

    shim = SimpleNamespace(
        status=result.status, rate_used=result.rate_used, policy=policy,
        rate_cell=result.rate_cell, applied_rules=result.applied_rules)
    pa_flag = pa_guard.flag_for(shim)
    if pa_flag is not None:
        return no('PERSONAL_ACCIDENT', pa_flag['note'])

    applied = result.applied_rules or {}
    motor_basis = applied.get('motor_basis') or {}
    on_od = motor_basis.get('base_field') == 'od_amount'
    base = policy.od_amount if on_od else policy.net_premium
    amounts = {
        'gross_referral': result.gross_referral,
        'gst_amount': result.gst_amount,
        'final_referral': result.final_referral,
        'tds_amount': result.tds_amount,
        'net_payable': result.net_payable,
    }
    multi = None
    if multi_year:
        divided = multi_year_base.divided(base, term)
        amounts = engine.compute_amounts(
            net_premium=divided, referral_rate=result.rate_used,
            tds_pct=result.tds_pct, gst_pct=config.gst_pct,
            gst_registered=partner.gst_registered)
        multi = {'term_years': term, 'full_base': str(base),
                 'divided_base': str(divided)}
        base = divided
        warnings.append('Multi-year: priced on the premium divided by '
                        'the term. Finance reviews it before it is paid.')
    zero_rate = result.rate_used == 0
    if zero_rate:
        warnings.append('The grid rate for this quote is zero.')

    version = applied.get('version') or {}
    out = {
        'status': OK,
        'estimated': True,
        'ref': ref,
        'partner_code': partner.partner_code,
        'product': product,
        'insurer': insurer.canonical_name,
        'business_type': tx,
        'as_of': as_of.isoformat(),
        'rate_pct': _rate_text(result.rate_used),
        'base': {'field': 'od_premium' if on_od else 'net_premium',
                 'amount': str(base)},
        'commission': {
            'before_gst': str(amounts['gross_referral']),
            'gst': str(amounts['gst_amount']),
            'with_gst': str(amounts['final_referral']),
            'tds': str(amounts['tds_amount']),
            'net_payable': str(amounts['net_payable']),
        },
        'gst_pct': _rate_text(config.gst_pct),
        'tds_pct': _rate_text(result.tds_pct),
        'grid': {'slab': applied.get('slab'),
                 'effective_month': version.get('effective_month')},
        'zero_rate': zero_rate,
        'multi_year': multi,
        'warnings': list(warnings),
    }
    if show_detail:
        out['detail'] = _provenance(result)
    return out


def estimate(payload, show_detail=False, today=None):
    """One quote -> one answer dict (status OK / NOT_AVAILABLE / INVALID).
    Never raises on bad input and never writes."""
    today = today or timezone.localdate()
    data, errors, warnings = read(payload, today)
    ref = data.get('ref')
    if errors:
        return {'status': INVALID, 'ref': ref, 'errors': errors,
                'warnings': warnings}
    data.setdefault('policy_date', today)
    try:
        with transaction.atomic():
            answer = _price(data, warnings, ref, show_detail)
            transaction.set_rollback(True)
        return answer
    except Exception:                       # noqa: BLE001 - see below
        # A defect here must never become a guessed figure or a broken
        # retail page. The quote is reported as not available and the
        # stack goes to the server log.
        log.exception('quote_api: pricing failed (ref %r)', ref)
        return _not_available('ERROR', ref, warnings)


def estimate_many(payloads, show_detail=False, today=None):
    return [estimate(p, show_detail=show_detail, today=today)
            for p in payloads]


def reference():
    """What a caller may send: the fields and the accepted values."""
    return {
        'fields': [
            {'name': name, 'type': kind, 'required': required,
             'help': FIELD_HELP[name]}
            for name, kind, required, _limit in FIELDS],
        'products': sorted(PRODUCTS),
        'business_types': list(BUSINESS_TYPES),
        'vehicle_types': list(VEHICLE_TYPES),
        'policy_types': list(POLICY_TYPES),
        'insurers': list(models.Insurer.objects.filter(is_active=True)
                         .order_by('canonical_name')
                         .values_list('canonical_name', flat=True)),
        'reason_codes': dict(REASONS),
        'max_batch': MAX_BATCH,
    }
