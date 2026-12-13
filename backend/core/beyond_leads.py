"""GRID-API-1: read leads from the Beyond platform and show what each would
earn - the integration check for the estimate API.

Srinivas shared the lead API on 2026-12-11
(correspondence/2026-12-11-srinivas-mail-lead-api-RAW.md). This module
turns one of its leads into an estimate request (`to_quote`) exactly as
their server would send it, so staff can see - on real leads, before their
side is built - which leads price and which fields are still missing.

READ-ONLY, AND NOTHING IS KEPT. One GET per page; nothing is written to
the Beyond platform and no lead is stored in Concord. A lead carries the
customer's name, mobile, email, PAN and date of birth: none of them leaves
this module. The date of birth is read once, to work out the age the
health grid needs, and dropped.

THE TOKEN is theirs, issued to us. It is read from the environment
(BEYOND_API_TOKEN) or from a file outside version control
(BEYOND_API_TOKEN_FILE, default client_data/beyond_api_token.txt). It is
never logged and never sent to a browser.

WHAT THE LEAD API DOES NOT CARRY (measured 2026-12-14 on 30 leads): the
OD premium, the premium paying term, and whether a policy is a port. The
business type is read from the end of the lead's unique_code (NB = fresh,
RN = renewal); any other ending is left as it is and the estimate answers
BUSINESS_TYPE_UNKNOWN - never guessed.
"""
import datetime
import json
import os
import urllib.error
import urllib.parse
import urllib.request

from django.conf import settings

DEFAULT_BASE = 'https://www.insurance.beyondsure.in/api'
USER_AGENT = 'Concord-partner-sync/1.0'
TIMEOUT_SECONDS = 25
MAX_BODY_BYTES = 5 * 1024 * 1024

# unique_code ending -> business_type. Only the two endings whose meaning
# the leads themselves show (an RN lead's remark reads "renewal policy
# issued"). Anything else is passed through unmapped.
CODE_ENDINGS = {'NB': 'FRESH', 'RN': 'RENEWAL'}

MOTOR = 'motor'


class BeyondError(Exception):
    """The Beyond API could not be read. The message is safe to show."""


def base_url():
    return os.environ.get('BEYOND_API_BASE', DEFAULT_BASE).rstrip('/')


def token():
    """The bearer token, or '' when none is configured."""
    value = os.environ.get('BEYOND_API_TOKEN', '').strip()
    if value:
        return value
    path = os.environ.get('BEYOND_API_TOKEN_FILE', '')
    if not path:
        path = os.path.join(str(settings.BASE_DIR.parent), 'client_data',
                            'beyond_api_token.txt')
    try:
        with open(path, 'r', encoding='ascii') as handle:
            return handle.read().strip()
    except (OSError, UnicodeDecodeError):
        return ''


def is_configured():
    return bool(token())


def _get(path, params, opener=None):
    secret = token()
    if not secret:
        raise BeyondError('The Beyond API token is not set up on this '
                          'server.')
    url = '%s/%s?%s' % (base_url(), path, urllib.parse.urlencode(params))
    request = urllib.request.Request(url, headers={
        'User-Agent': USER_AGENT,
        'Accept': 'application/json',
        'Authorization': 'Bearer %s' % secret,
    })
    open_url = opener or urllib.request.urlopen
    try:
        with open_url(request, timeout=TIMEOUT_SECONDS) as response:
            body = response.read(MAX_BODY_BYTES + 1)
    except urllib.error.HTTPError as exc:
        raise BeyondError('The Beyond API answered HTTP %s.' % exc.code)
    except (urllib.error.URLError, OSError):
        raise BeyondError('The Beyond API did not answer.')
    if len(body) > MAX_BODY_BYTES:
        raise BeyondError('The Beyond API answer was too large.')
    try:
        data = json.loads(body.decode('utf-8'))
    except (ValueError, UnicodeDecodeError):
        raise BeyondError('The Beyond API answer was not JSON.')
    if not isinstance(data, dict):
        raise BeyondError('The Beyond API answer was not an object.')
    return data


def fetch_leads(date_from, date_upto, page=1, opener=None):
    """One page of leads between two dates (inclusive)."""
    data = _get('leads', {'from': date_from.isoformat(),
                          'upto': date_upto.isoformat(),
                          'page': int(page)}, opener=opener)
    rows = data.get('data')
    if not isinstance(rows, list):
        raise BeyondError('The Beyond API answer had no lead list.')
    pagination = data.get('pagination')
    return ([r for r in rows if isinstance(r, dict)],
            pagination if isinstance(pagination, dict) else {})


def _text(value):
    return value.strip() if isinstance(value, str) else ''


def _nested(lead, key, field):
    inner = lead.get(key)
    return _text(inner.get(field)) if isinstance(inner, dict) else ''


def _date_part(value):
    text = _text(value)[:10]
    try:
        return datetime.date.fromisoformat(text)
    except ValueError:
        return None


def _age(dob, on):
    born = _date_part(dob)
    if born is None or on is None or born > on:
        return None
    years = on.year - born.year - (
        (on.month, on.day) < (born.month, born.day))
    return years if 0 <= years <= 120 else None


def business_type(unique_code):
    ending = _text(unique_code).rsplit('-', 1)[-1].upper()
    return CODE_ENDINGS.get(ending, ending)


def to_quote(lead):
    """The estimate request for one lead, or (None, why) when the lead has
    not got far enough to be priced. Carries no customer detail."""
    insurer = _nested(lead, 'insurer', 'name')
    premium = _text(lead.get('net_premium'))
    if not insurer or not premium:
        return None, 'No insurer or premium yet - the customer has not ' \
                     'picked a plan.'
    category = _text(lead.get('product_category')).lower()
    created = _date_part(lead.get('created_at'))
    quote = {
        'ref': _text(lead.get('unique_code'))[:100],
        'partner_code': _text(lead.get('saas_short_code')),
        'product': category.upper(),
        'insurer': insurer,
        'business_type': business_type(lead.get('unique_code')),
        'net_premium': premium,
    }
    when = _date_part(lead.get('inception_date')) or created
    if when is not None:
        quote['policy_date'] = when.isoformat()
    plan = _text(lead.get('plan_name'))
    if category == MOTOR:
        vehicle = _nested(lead, 'product_type', 'name')
        if vehicle:
            quote['vehicle_type'] = vehicle
        if plan:
            quote['policy_type'] = plan
    else:
        if plan:
            quote['plan_name'] = plan
        sum_insured = _text(lead.get('sum_insured'))
        if sum_insured and sum_insured != '0':
            quote['sum_insured'] = sum_insured
        age = _age(lead.get('dob'), created)
        if age is not None:
            quote['insured_age'] = age
    return quote, ''


def summary(lead):
    """What a staff screen may show of a lead: no customer detail."""
    return {
        'ref': _text(lead.get('unique_code')),
        'partner_code': _text(lead.get('saas_short_code')),
        'product': _text(lead.get('product_category')).upper(),
        'product_type': _nested(lead, 'product_type', 'name'),
        'insurer': (_nested(lead, 'insurer', 'short_name')
                    or _nested(lead, 'insurer', 'name')),
        'plan': _text(lead.get('plan_name')),
        'net_premium': _text(lead.get('net_premium')),
        'lead_status': _text(lead.get('lead_status')),
        'created_at': _text(lead.get('created_at')),
    }
