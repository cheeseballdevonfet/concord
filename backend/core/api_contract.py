"""API-CONTRACT-CHECK-1: does an API IT hands us match what Concord needs?

THE CONTRACT is the table sent to Srinivas on 2026-10-30
(`docs/BRD_PARTNER_INTEGRATION_FEASIBILITY.md`, "What we need from IT").
CONTRACT below is its executable form, and tests_api_contract pins the two
together. When IT answers and a field changes, change it here and there.

WHAT THIS IS. A reader's check. Hand it a response (or a link, through
scripts/api_contract_check.py) and it lists what is missing or malformed, so a
gap is found in one run rather than at the first held policy. It writes
nothing, imports no Django model and reads no database, so it cannot touch
money: seams (a) and (c) do not arise.

NOTHING PRINTS A VALUE. These responses will carry customer names, PANs and
mobiles. A finding names a field and a count, never what the field held.
"""
import re
from datetime import date, datetime

# Value kinds. REQUIRED: must hold a value on every record. OPTIONAL: the key
# must be on every record but may be empty. WHEN: required only for one
# segment (a health policy has no OD amount).
TEXT, ID_TEXT, MONEY, NUMBER, DATE, STAMP, FLAG = (
    'text', 'id', 'money', 'number', 'date', 'stamp', 'flag')

FAIL, WARN = 'FAIL', 'WARN'


def field(kind, required=True, when=None):
    return {'kind': kind, 'required': required, 'when': when}


MOTOR, LIFE, HEALTH = 'motor', 'life', 'health'

CONTRACT = {
    'policy': {
        'label': 'Policy (Leads)',
        'key': 'lead_id',
        'fields': {
            'lead_id': field(ID_TEXT),
            'policy_no': field(ID_TEXT),
            'status': field(TEXT),
            'insurer_id': field(ID_TEXT),
            'product_id': field(ID_TEXT),
            'partner_code': field(ID_TEXT),
            'rm_code': field(ID_TEXT, required=False),
            'segment': field(TEXT),
            'plan_type': field(TEXT),
            'vehicle_type': field(TEXT, when=MOTOR),
            'net_premium': field(MONEY),
            'od_amount': field(MONEY, when=MOTOR),
            'tp_amount': field(MONEY, when=MOTOR),
            'gst_amount': field(MONEY),
            'sum_insured': field(MONEY, required=False),
            'ppt': field(NUMBER, when=LIFE),
            'customer_age': field(NUMBER, when=HEALTH),
            'customer_name': field(TEXT),
            'issue_date': field(DATE),
            'start_date': field(DATE),
            'end_date': field(DATE, required=False),
            'updated_at': field(STAMP),
        },
        # In the sample and not wanted: personal data Concord never uses.
        'not_needed': ('customer_email', 'customer_mobile', 'email', 'mobile',
                       'contact', 'Email ID', 'Contact'),
    },
    'product': {
        'label': 'Product',
        'key': 'product_id',
        'fields': {
            'insurer_id': field(ID_TEXT),
            'insurer_name': field(TEXT),
            'product_id': field(ID_TEXT),
            'product_name': field(TEXT),
            'segment': field(TEXT),
            'active': field(FLAG),
        },
        'not_needed': (),
    },
    'employee': {
        'label': 'Employee',
        'key': 'employee_code',
        'fields': {
            'employee_code': field(ID_TEXT),
            'name': field(TEXT),
            'mobile': field(TEXT, required=False),
            'partner_code': field(ID_TEXT),
            'reports_to_code': field(ID_TEXT, required=False),
            'posp_id': field(ID_TEXT, required=False),
            'active': field(FLAG),
        },
        'not_needed': (),
    },
    # What vendor_sync reads off /api/vendors/list today, plus the three
    # fields asked for. The API's own vocabulary, so no rename is asked of IT.
    'partner': {
        'label': 'Partner / POSP',
        'key': 'short_code',
        'fields': {
            'short_code': field(ID_TEXT),
            'organization_name': field(TEXT),
            'sales_manager': field(TEXT, required=False),
            'state': field(TEXT, required=False),
            'email': field(TEXT, required=False),
            'partner_type': field(TEXT),
            'GST_registered': field(TEXT),
            'tds_percentage_rate': field(TEXT),
            'pan': field(TEXT, required=False),
            'gstin': field(TEXT, required=False),
            'address': field(TEXT, required=False),
        },
        'not_needed': (),
    },
}

PAGINATION_KEYS = ('current_page', 'per_page', 'total', 'last_page')

_DATE = re.compile(r'^\d{4}-\d{2}-\d{2}$')
_PLAIN_NUMBER = re.compile(r'^-?\d+(\.\d+)?$')
_WHOLE_NUMBER = re.compile(r'^\d+$')


def _blank(value):
    return value is None or (isinstance(value, str) and not value.strip())


def _good_date(value):
    if not isinstance(value, str) or not _DATE.match(value):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _good_stamp(value):
    if _good_date(value):
        return True
    if not isinstance(value, str):
        return False
    try:
        datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError:
        return False
    return True


def _bad_value(kind, value):
    """Why `value` does not meet `kind`, in words that name no value - or ''."""
    if kind == ID_TEXT:
        # A number on the wire is how 15-digit policy numbers lost their tail
        # in Excel. An ID arrives as text or it is not safe.
        if not isinstance(value, str):
            return 'sent as a number, not text'
        if value != value.strip() or value.startswith(('`', "'")):
            return 'carries a text marker or stray spaces'
        return ''
    if kind == TEXT:
        return '' if isinstance(value, (str, int)) else 'is not text'
    if kind == MONEY:
        if isinstance(value, bool):
            return 'is not a plain number'
        if isinstance(value, (int, float)):
            return ''
        if isinstance(value, str) and _PLAIN_NUMBER.match(value.strip()):
            return ''
        return 'is not a plain number'
    if kind == NUMBER:
        if isinstance(value, bool):
            return 'is not a whole number'
        if isinstance(value, int) and value >= 0:
            return ''
        if isinstance(value, str) and _WHOLE_NUMBER.match(value.strip()):
            return ''
        return 'is not a whole number'
    if kind == DATE:
        return '' if _good_date(value) else 'is not YYYY-MM-DD'
    if kind == STAMP:
        return '' if _good_stamp(value) else 'is not a YYYY-MM-DD date or time'
    if kind == FLAG:
        return '' if value in (True, False, 0, 1) else 'is not true / false'
    raise ValueError('unknown field kind %r' % kind)


def _applies(rule, record):
    if rule['when'] is None:
        return rule['required']
    return str(record.get('segment') or '').strip().lower() == rule['when']


def _chain_findings(records):
    """The reporting lines must end somewhere: a manager who is not in the
    list breaks a chain, and a loop would never end."""
    managers = {}
    for rec in records:
        code = rec.get('employee_code')
        if not _blank(code):
            managers[code] = rec.get('reports_to_code')
    unknown = sum(1 for m in managers.values()
                  if not _blank(m) and m not in managers)
    out = []
    if unknown:
        out.append((FAIL, 'reports_to_code: %d point to an employee not in '
                          'this list' % unknown))
    looped = 0
    for start in managers:
        seen, at = {start}, managers.get(start)
        while not _blank(at) and at in managers:
            if at in seen:
                looped += 1
                break
            seen.add(at)
            at = managers.get(at)
    if looped:
        out.append((FAIL, 'reports_to_code: %d employees sit in a reporting '
                          'loop' % looped))
    return out


def check_records(api, records):
    """[(level, sentence)] for one API's records, against CONTRACT[api]."""
    spec = CONTRACT[api]
    total = len(records)
    findings = []
    if not total:
        return [(FAIL, 'no records to check')]
    bad_rows = sum(1 for r in records if not isinstance(r, dict))
    if bad_rows:
        return [(FAIL, '%d records are not objects' % bad_rows)]

    for name, rule in spec['fields'].items():
        without_key = sum(1 for r in records if name not in r)
        if without_key:
            findings.append((FAIL, '%s: missing on %d of %d records'
                             % (name, without_key, total)))
            continue
        needed = [r for r in records if _applies(rule, r)]
        empty = sum(1 for r in needed if _blank(r[name]))
        if empty:
            findings.append((FAIL, '%s: empty on %d of %d records that need it'
                             % (name, empty, len(needed))))
        problems = {}
        for rec in records:
            if _blank(rec[name]):
                continue
            why = _bad_value(rule['kind'], rec[name])
            if why:
                problems[why] = problems.get(why, 0) + 1
        for why, count in sorted(problems.items()):
            findings.append((FAIL, '%s: %d values %s' % (name, count, why)))

    key = spec['key']
    seen, repeats = set(), 0
    for rec in records:
        value = rec.get(key)
        if _blank(value):
            continue
        if value in seen:
            repeats += 1
        seen.add(value)
    if repeats:
        findings.append((FAIL, '%s: %d repeats - it must be unique'
                         % (key, repeats)))

    if api == 'employee':
        findings.extend(_chain_findings(records))

    for name in spec['not_needed']:
        if any(name in r for r in records):
            findings.append((WARN, '%s: Concord does not need this personal '
                                   'data - please leave it out' % name))
    return findings


def extract_records(payload, merged=False):
    """(records or None, [(level, sentence)]) from a raw response. `merged` is
    a file partner_api_pull.py joined from every page: it has no paging."""
    if not isinstance(payload, dict):
        return None, [(FAIL, 'the response is not the /api/vendors/list '
                             'envelope')]
    findings = []
    if payload.get('status') is not True:
        findings.append((FAIL, 'status is not true'))
    records = payload.get('response')
    if not isinstance(records, list):
        return None, findings + [(FAIL, 'no list under "response"')]
    if not merged:
        paging = payload.get('pagination')
        if not isinstance(paging, dict):
            findings.append((FAIL, 'no "pagination" block'))
        else:
            for name in PAGINATION_KEYS:
                if name not in paging:
                    findings.append((FAIL, 'pagination: %s is missing' % name))
    return records, findings


def check_payload(api, payload, merged=False):
    records, findings = extract_records(payload, merged=merged)
    if records is None:
        return 0, findings
    return len(records), findings + check_records(api, records)


def check_link(api, fetch, url):
    """The checks a saved file cannot make. `fetch(url, with_key)` returns
    (http status, parsed body or None). Every page is walked, so a defect on
    page 4 is found. Returns (record count, findings)."""
    findings = []
    status, _body = fetch(url, False)
    if status == 200:
        findings.append((FAIL, 'the API answers without a key'))

    status, body = fetch(url, True)
    if status != 200 or body is None:
        return 0, findings + [(FAIL, 'the API answered HTTP %s with the key'
                               % status)]
    records, first = extract_records(body)
    findings.extend(first)
    if records is None:
        return 0, findings
    records = list(records)
    paging = body.get('pagination') if isinstance(body.get('pagination'), dict) else {}
    last = paging.get('last_page') or 1
    joiner = '&' if '?' in url else '?'
    for page in range(2, int(last) + 1):
        status, more = fetch('%s%spage=%d' % (url, joiner, page), True)
        rows = more.get('response') if isinstance(more, dict) else None
        if status != 200 or not isinstance(rows, list):
            findings.append((FAIL, 'page %d answered HTTP %s' % (page, status)))
            continue
        records.extend(rows)

    status, future = fetch('%s%supdated_since=2099-01-01' % (url, joiner), True)
    rows = future.get('response') if isinstance(future, dict) else None
    if status != 200 or not isinstance(rows, list):
        findings.append((FAIL, 'updated_since answered HTTP %s' % status))
    elif rows:
        findings.append((FAIL, 'updated_since is ignored: a date in 2099 '
                               'still returned records'))
    return len(records), findings + check_records(api, records)
