"""REL-1: see who has earned the held half back, and release it.

THE RULE, all of it the client's (docs/DECISIONS.md). A partner whose health
business in a month is only renewals has HALF of its gross referral held
(E7). The held half is released when the partner's FRESH health business is
30% of its TOTAL health business by net premium - over the quarter, or over
the financial year so far, whichever is met first (D-81). A fresh policy
counts only at a sum insured of 5,00,000 or more (D-77); a portability case
and a Top Up count as fresh (D-36, D-78). Met by the quarter, that quarter's
held money is released; met by the year so far, the WHOLE year's held money
is released, earlier quarters included (D-83).

WHAT THIS MODULE IS. The measurement is not here - it is
core.partner_period.assess_release, unchanged, and this module never
re-derives a share. This module is (1) the read the Renewal holds screen
shows - one row per partner, the two tests, the held records, what a
release would pay - and (2) the ONE writer of a release.

HOW A RELEASE PAYS. Through the route the platform already has for money
owed to a partner outside a policy row (ADJ-1): ONE released adjustment
line, kind HOLD_RELEASE, whose gross is the held gross being released. Its
GST and TDS are derived on that half by the same blessed back-half every
adjustment uses (calc_runs.adjustment_figures - "GST + TDS are computed on
the half actually paid", finance 2026-08-05), and it prints on the
partner's next payout, where it is footed, staged and recorded in the
ledger like any other line. Nothing here computes a payout of its own, and
there is no separate batch: the payout pipeline holds one batch per partner
and month by design.

ONLY MONEY WHOSE PAYOUT HAS BEEN STAGED. A hold is written when its
month's payout is generated, and that payout may still be generated again
until it is staged. Releasing a hold under a payout that can still be
re-generated would trap that payout (payout_holds.apply_holds refuses to
re-derive a batch one of whose holds was released - rightly, it would pay
twice). So a hold is releasable once the payout that withheld it is staged;
before that the screen says which month's payout to stage first.

WHAT IT REFUSES. A release is one partner, by Finance or Admin, with a
note. Under a lock the server tests the 30% again and reads the held rows
again; if the partner no longer meets it, if nothing is held, or if the
page the person confirmed from no longer matches (the `expect` token), it
releases nothing and says which. There is no bulk release, no automatic
release and no reversal on the screen.
"""
import hashlib
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.utils import timezone

from core import adjustments, calc_runs, models, partner_period, payout_holds
from core.models import Role

RELEASE_ROLES = (Role.FINANCE, Role.ADMIN)
NOTE_MAX = 500
AUDIT_ACTION = 'renewal_hold_released'
PRODUCT = payout_holds.HOLD_PRODUCT
ZERO = Decimal('0')
PAISE = Decimal('0.01')

# The five results the screen names - a closed set, word for word.
MEETS_QUARTER = 'MEETS_QUARTER'
MEETS_YEAR = 'MEETS_YEAR'
DOES_NOT_MEET = 'DOES_NOT_MEET'
CANNOT_TEST = 'CANNOT_TEST'
RELEASED = 'RELEASED'
RESULT_LABELS = {
    MEETS_QUARTER: 'Meets 30% - quarter',
    MEETS_YEAR: 'Meets 30% - year so far',
    DOES_NOT_MEET: 'Does not meet',
    CANNOT_TEST: 'Cannot be tested',
    RELEASED: 'Released',
}
FILTERS = (('ALL', 'All'), ('MEETS', 'Meets 30%'),
           (DOES_NOT_MEET, 'Does not meet'), (RELEASED, 'Released'),
           (CANNOT_TEST, 'Cannot be tested'))

MOVED = ('The figures moved since this page was loaded. Reload and review '
         'again.')
ROLE_NOTE = 'Finance releases held payouts.'


class ReleaseRefused(ValueError):
    """A release that cannot be made; the message is the sentence shown."""


class NotAllowed(Exception):
    """The actor's role may not release."""


def can_release(user):
    return getattr(user, 'role', None) in RELEASE_ROLES


def _money(value):
    return None if value is None else str(
        Decimal(value).quantize(PAISE, rounding=ROUND_HALF_UP))


def _first(month):
    return month.replace(day=1)


def period_label(period):
    """'Jul-Sep 2026' / 'Apr-Aug 2026' / 'Aug 2026' for a one-month span."""
    first, last = period.months[0], period.months[-1]
    if first == last:
        return last.strftime('%b %Y')
    if first.year == last.year:
        return '%s-%s' % (first.strftime('%b'), last.strftime('%b %Y'))
    return '%s-%s' % (first.strftime('%b %Y'), last.strftime('%b %Y'))


def _fy_label(month):
    year = month.year if month.month >= partner_period.FY_START_MONTH \
        else month.year - 1
    return 'FY %d-%02d' % (year, (year + 1) % 100)


# ---------------------------------------------------------------------------
# What is held, and what was released
# ---------------------------------------------------------------------------

def _holds(months, partner_id=None, status=models.HoldStatus.HELD,
           lock=False):
    """The 50/50 holds of the health policies read under `months`, the SAME
    filter partner_period.assess counts held money with."""
    qs = (models.CommissionHold.objects
          .filter(kind=models.HoldKind.RENEWAL_5050, status=status,
                  record__policy__product=PRODUCT,
                  record__policy__ingestion_batch__cycle_month__in=list(
                      months)))
    if partner_id is not None:
        qs = qs.filter(record__policy__partner_id=partner_id)
    if lock:
        qs = qs.select_for_update()
        return list(qs.order_by('pk'))
    return list(qs.select_related('record__policy', 'batch',
                                  'record__policy__ingestion_batch',
                                  'released_adjustment',
                                  'released_adjustment__raised_by',
                                  'released_adjustment__payout_batch')
                .order_by('record__policy__ingestion_batch__cycle_month',
                          'record__policy__policy_no', 'pk'))


def _hold_month(hold):
    return hold.record.policy.ingestion_batch.cycle_month


# The payout states that mean the payout has left the building - it can no
# longer be generated again (invoices.regenerate_block's own set).
CLOSED_BATCH_STATUSES = (models.PayoutBatchStatus.STAGED,
                         models.PayoutBatchStatus.SENT,
                         models.PayoutBatchStatus.PAID)


def unstaged_block(holds):
    """Why these holds cannot be released yet, or ''. See the module
    docstring: only money whose payout has been staged."""
    months = sorted({h.batch.month for h in holds
                     if h.batch.status not in CLOSED_BATCH_STATUSES})
    if not months:
        return ''
    return ('The %s payout%s that withheld this money %s not been staged '
            'yet. Stage %s on Invoices first - a payout that can still be '
            'generated again must not have its holds released under it.'
            % (', '.join(m.strftime('%B %Y') for m in months),
               '' if len(months) == 1 else 's',
               'has' if len(months) == 1 else 'have',
               'it' if len(months) == 1 else 'them'))


def _total(holds):
    return sum((h.held_amount for h in holds), ZERO)


def _token(period, holds):
    """What a person confirmed from: the releasing period and exactly which
    held rows, at what amounts. Any change to either changes the token."""
    text = '%s|%s' % (
        period.label if period is not None else '-',
        ';'.join('%d:%s' % (h.pk, h.held_amount) for h in sorted(
            holds, key=lambda h: h.pk)))
    return hashlib.sha256(text.encode('ascii')).hexdigest()[:20]


# ---------------------------------------------------------------------------
# One partner, measured
# ---------------------------------------------------------------------------

def _classify(assessment):
    """(result, releasing period assessment or None, reason). The measure's
    own verdicts, mapped onto the screen's words: a period that MET wins
    (quarter first - D-81); else a period whose share cannot be taken makes
    the partner untestable; else it does not meet (an empty period has no
    fresh business to meet with)."""
    if assessment.quarter_met is True:
        return MEETS_QUARTER, assessment.quarter, ''
    if assessment.year_met is True:
        return MEETS_YEAR, assessment.year, ''
    for period in (assessment.quarter, assessment.year):
        problem = period.premium_basis_problem
        if problem:
            return CANNOT_TEST, None, problem
    return DOES_NOT_MEET, None, ''


def _share(period):
    """The share as the measure holds it, or None. Two decimals - unless
    two decimals would contradict the verdict (29.996 reading "30.00" beside
    "does not meet"), in which case as many more as it takes: the measure's
    own rendering rule (partner_period._render), so the figure on the
    screen never argues with the result next to it."""
    ratio = period.ratio_for(partner_period.CLIENT_MEASURE, exact=True)
    if ratio is None:
        return None
    threshold = Decimal(partner_period.CLIENT_THRESHOLD_PCT)
    return partner_period._render(ratio, threshold,
                                  ratio >= threshold).rstrip('%')


def _pays(partner, gross, month):
    """What releasing `gross` would pay, by the adjustment back-half - or the
    sentence that says why it cannot be worked out."""
    if gross is None or gross <= ZERO:
        return None
    try:
        f = calc_runs.adjustment_figures(
            gross, partner.gst_registered, partner.tds_basis, _first(month))
    except ValueError as exc:
        return {'error': str(exc)}
    return {
        'gross': _money(f['gross_amount']),
        'gst_registered': f['gst_registered'],
        'gst_pct': str(f['gst_pct']),
        'gst_amount': _money(f['gst_amount']),
        'tds_basis': f['tds_basis'],
        'tds_basis_label': models.TdsBasis(f['tds_basis']).label,
        'tds_pct': str(f['tds_pct']),
        'tds_amount': _money(f['tds_amount']),
        'net': _money(f['net_payable']),
        'error': None,
    }


class _Measured:
    """One partner as of one month: the assessment, its result, and the held
    rows of the period that result refers to."""

    def __init__(self, partner, month, assessment, year_holds, released):
        self.partner = partner
        self.month = month
        self.assessment = assessment
        self.result, self.releasing, self.reason = _classify(assessment)
        q_months = set(assessment.quarter.quarter.months)
        self.year_holds = year_holds
        self.quarter_holds = [h for h in year_holds
                              if _hold_month(h) in q_months]
        # "Held now" is for the period the result refers to: the quarter
        # when the quarter meets, else the year so far.
        self.holds = (self.quarter_holds if self.result == MEETS_QUARTER
                      else self.year_holds)
        self.period = (assessment.quarter.quarter
                       if self.result == MEETS_QUARTER
                       else assessment.year.quarter)
        self.held = _total(self.holds)
        self.released = released
        if (self.result in (MEETS_QUARTER, MEETS_YEAR) and not self.holds
                and released):
            self.result = RELEASED
        self.pays = (_pays(partner, self.held, month)
                     if self.result in (MEETS_QUARTER, MEETS_YEAR)
                     and self.holds else None)
        self.unstaged = (unstaged_block(self.holds)
                         if self.result in (MEETS_QUARTER, MEETS_YEAR)
                         else '')

    @property
    def releasable(self):
        return (self.result in (MEETS_QUARTER, MEETS_YEAR)
                and bool(self.holds) and self.pays is not None
                and not self.pays.get('error') and not self.unstaged)

    @property
    def token(self):
        return _token(self.period, self.holds)


def _scopes(month):
    """(quarter period, year period, quarter scope, year scope): the year so
    far is read once and the quarter's months are taken from it."""
    quarter = partner_period.quarter_of(month)
    year = partner_period.year_to_date(month)
    year_scope = partner_period.scope_by_month(year)
    quarter_scope = {m: (year_scope[m] if m in year_scope
                         else partner_period.scope_by_month(
                             partner_period.Quarter(label='', months=(m,)))[m])
                     for m in quarter.months}
    return quarter, year, quarter_scope, year_scope


def _measure(partner, month, scopes, year_holds, released):
    quarter, year, quarter_scope, year_scope = scopes
    assessment = partner_period.assess_release(
        partner.pk, month, quarter_scope=quarter_scope, year_scope=year_scope)
    return _Measured(partner, month, assessment, year_holds, released)


def _measure_one(partner_id, month):
    partner = models.Partner.objects.filter(pk=partner_id).first()
    if partner is None:
        raise KeyError(partner_id)
    month = _first(month)
    scopes = _scopes(month)
    year = scopes[1]
    return _measure(
        partner, month, scopes,
        _holds(year.months, partner_id=partner.pk),
        _holds(year.months, partner_id=partner.pk,
               status=models.HoldStatus.RELEASED))


# ---------------------------------------------------------------------------
# The page
# ---------------------------------------------------------------------------

def _period_cell(period):
    if period.is_empty:
        return {'share': None, 'total': None, 'note': 'no health business'}
    share = _share(period)
    if share is None:
        return {'share': None, 'total': _money(period.total_premium),
                'note': 'cannot be tested'}
    return {'share': share, 'total': _money(period.total_premium), 'note': ''}


def _released_summary(released):
    """Net paid and the latest date over a partner's released rows."""
    entries = {}
    for h in released:
        if h.released_adjustment_id:
            entries[h.released_adjustment_id] = h.released_adjustment
    net = sum((e.net_payable for e in entries.values()), ZERO)
    when = max((h.released_at for h in released if h.released_at),
               default=None)
    return net, when


def _row(m):
    net, when = _released_summary(m.released) if m.released else (None, None)
    meets = m.result in (MEETS_QUARTER, MEETS_YEAR)
    if m.result == RELEASED:
        held_note, pay, pay_note = 'released', _money(net), (
            when.date().isoformat() if when else '')
    elif not m.holds:
        held_note = 'nothing held'
        pay = None
        pay_note = ('nothing to release' if meets else
                    'cannot be tested' if m.result == CANNOT_TEST
                    else 'does not meet')
    else:
        held_note = ('quarter' if m.result == MEETS_QUARTER
                     else 'year so far')
        if meets and m.unstaged:
            pay, pay_note = None, 'stage its payout first'
        elif meets and m.pays and not m.pays.get('error'):
            pay, pay_note = m.pays['net'], 'net of GST and TDS'
        elif meets:
            pay, pay_note = None, 'cannot be worked out'
        else:
            pay = None
            pay_note = ('cannot be tested' if m.result == CANNOT_TEST
                        else 'does not meet')
    return {
        'partner_id': m.partner.pk,
        'partner': m.partner.name,
        'partner_type': m.partner.partner_type,
        'partner_type_label': models.PartnerType(m.partner.partner_type).label,
        'quarter': _period_cell(m.assessment.quarter),
        'year': _period_cell(m.assessment.year),
        'result': m.result,
        'result_label': RESULT_LABELS[m.result],
        'held': _money(m.held),
        'held_count': len(m.holds),
        'held_note': held_note,
        'would_pay': pay,
        'would_pay_note': pay_note,
        'releasable': m.releasable,
    }


def overview(month, user=None):
    """The Renewal holds page as of `month`: one row per partner with held
    money this financial year or any health business in it."""
    month = _first(month)
    scopes = _scopes(month)
    quarter, year, _qs, year_scope = scopes
    held_by, released_by = {}, {}
    for h in _holds(year.months):
        held_by.setdefault(h.record.policy.partner_id, []).append(h)
    for h in _holds(year.months, status=models.HoldStatus.RELEASED):
        released_by.setdefault(h.record.policy.partner_id, []).append(h)
    partner_ids = set(held_by) | set(released_by)
    for records in year_scope.values():
        for record in records:
            if record.policy.product == PRODUCT:
                partner_ids.add(record.policy.partner_id)
    measured = [
        _measure(p, month, scopes, held_by.get(p.pk, []),
                 released_by.get(p.pk, []))
        for p in models.Partner.objects.filter(pk__in=partner_ids)]
    measured.sort(key=lambda m: (-(m.held or ZERO), m.partner.name.lower()))
    rows = [_row(m) for m in measured]

    holding = [m for m in measured if m.year_holds]
    released_only = [m for m in measured if m.released and not m.year_holds]
    meets = [m for m in measured if m.result in (MEETS_QUARTER, MEETS_YEAR)]
    ready = [m for m in meets if m.releasable]
    held_all = sum((_total(m.year_holds) for m in measured), ZERO)
    could = sum((Decimal(m.pays['net']) for m in ready), ZERO)
    counts = {
        'ALL': len(rows),
        'MEETS': len(meets),
        DOES_NOT_MEET: sum(1 for m in measured if m.result == DOES_NOT_MEET),
        RELEASED: sum(1 for m in measured if m.result == RELEASED),
        CANNOT_TEST: sum(1 for m in measured if m.result == CANNOT_TEST),
    }
    return {
        'month': month.strftime('%Y-%m'),
        'month_label': month.strftime('%B %Y'),
        'fy_label': _fy_label(month),
        'quarter_label': period_label(quarter),
        'year_label': period_label(year),
        'threshold_pct': str(partner_period.CLIENT_THRESHOLD_PCT),
        'fresh_floor': _money(partner_period.FRESH_SUM_INSURED_FLOOR),
        'strip': {
            'partners_with_held': len(holding) + len(released_only),
            'holding_now': len(holding),
            'released_this_year': sum(1 for m in measured if m.released),
            'held_total': _money(held_all),
            'meet_with_held': len([m for m in meets if m.holds]),
            'meet_in_all': len(meets),
            'could_release': _money(could),
        },
        'filters': [{'key': key, 'label': label, 'count': counts[key]}
                    for key, label in FILTERS],
        'rows': rows,
        'can_release': can_release(user),
        'role_note': '' if can_release(user) else ROLE_NOTE,
    }


# ---------------------------------------------------------------------------
# The drawer
# ---------------------------------------------------------------------------

def _test(period, met, releases, name):
    share = _share(period)
    return {
        'key': period.quarter.kind,
        'name': name,
        'range': period_label(period.quarter),
        'releases': releases,
        'empty': period.is_empty,
        'total_premium': _money(period.total_premium),
        'fresh_premium': _money(period.fresh_premium) if share is not None
        or period.is_empty else None,
        'portability_premium': _money(period.portability_premium)
        if share is not None or period.is_empty else None,
        'top_up_premium': _money(period.top_up_premium)
        if share is not None or period.is_empty else None,
        'below_floor_count': period.below_floor_count,
        'below_floor_premium': _money(period.below_floor_premium),
        'share': share,
        'needed': str(Decimal(partner_period.CLIENT_THRESHOLD_PCT).quantize(
            PAISE, rounding=ROUND_HALF_UP)),
        'met': met,
    }


def _groups(holds, quarter):
    """The held rows grouped by financial quarter, earliest first; a group
    before the current quarter is marked `earlier`."""
    groups = {}
    for h in holds:
        q = partner_period.quarter_of(_hold_month(h))
        groups.setdefault(q.label, {'quarter': q, 'holds': []})[
            'holds'].append(h)
    out = []
    for label in sorted(groups):
        g = groups[label]
        out.append({
            'label': period_label(g['quarter']),
            'earlier': g['quarter'].label != quarter.label,
            'count': len(g['holds']),
            'total': _money(_total(g['holds'])),
            'records': [{
                'hold_id': h.pk,
                'record_id': h.record_id,
                'policy_no': h.record.policy.policy_no,
                'month_label': _hold_month(h).strftime('%b %Y'),
                'insurer': h.record.policy.insurer,
                'held_amount': _money(h.held_amount),
            } for h in g['holds']],
        })
    return out


def _shortfall(m):
    def said(period):
        return None if period.is_empty else _share(period)
    q, y = said(m.assessment.quarter), said(m.assessment.year)
    parts = []
    if q is not None:
        parts.append('%s%% of the quarter' % q)
    if y is not None:
        parts.append('%s%% of the year so far' % y)
    if not parts:
        return ('No fresh health business in the quarter or the year so far '
                '- %s%% is needed.' % partner_period.CLIENT_THRESHOLD_PCT)
    return 'Fresh is %s - %s%% is needed.' % (
        ' and '.join(parts), partner_period.CLIENT_THRESHOLD_PCT)


def _released_blocks(released, quarter):
    """One block per release (per adjustment line): who, when, the note, the
    rows, and where the money is."""
    by_entry = {}
    for h in released:
        by_entry.setdefault(h.released_adjustment_id, []).append(h)
    out = []
    for entry_id, holds in by_entry.items():
        entry = holds[0].released_adjustment
        batch = entry.payout_batch if entry is not None else None
        out.append({
            'adjustment_id': entry_id,
            'released_at': max(h.released_at for h in holds).isoformat(),
            'released_by': (entry.raised_by.get_full_name()
                            or entry.raised_by.username)
            if entry is not None and entry.raised_by is not None else '',
            'note': holds[0].notes,
            'gross': _money(_total(holds)),
            'gst_amount': _money(entry.gst_amount) if entry else None,
            'tds_amount': _money(entry.tds_amount) if entry else None,
            'net': _money(entry.net_payable) if entry else None,
            'count': len(holds),
            'groups': _groups(holds, quarter),
            'paid_on': ({'month': batch.month.strftime('%Y-%m'),
                         'month_label': batch.month.strftime('%B %Y'),
                         'status': batch.status}
                        if batch is not None else None),
        })
    out.sort(key=lambda b: b['released_at'], reverse=True)
    return out


def _detail(m, user):
    a = m.assessment
    quarter = a.quarter.quarter
    meets = m.result in (MEETS_QUARTER, MEETS_YEAR)
    if m.result == MEETS_QUARTER:
        test_note = ('The quarter is tested first. It meets, so the '
                     "quarter's held money releases.")
    elif m.result == MEETS_YEAR:
        test_note = ('The quarter does not meet; the year so far does. The '
                     "whole year's held money releases, earlier quarters "
                     'included.')
    elif m.result == RELEASED:
        test_note = 'The test was met and the held money has been released.'
    elif m.result == CANNOT_TEST:
        test_note = ('A share cannot be taken until the premiums are '
                     'corrected; the test runs again each month.')
    else:
        test_note = ('Neither period meets. The held money stays held and '
                     'is tested again each month.')

    say = ''
    if m.result == CANNOT_TEST:
        say = 'Cannot be tested: %s' % m.reason
    elif m.result == DOES_NOT_MEET:
        say = _shortfall(m)
    elif meets and not m.holds:
        say = 'Nothing is held for %s, so there is nothing to release.' % (
            period_label(m.period))
    elif meets and m.pays and m.pays.get('error'):
        say = 'This cannot be released yet: %s' % m.pays['error']
    elif meets and m.unstaged:
        say = m.unstaged
    elif meets and not can_release(user):
        say = ROLE_NOTE
    elif m.result == RELEASED:
        say = ("Nothing is left to do here. The released amount is a line on "
               "the partner's next payout.")
    return {
        'partner_id': m.partner.pk,
        'partner': m.partner.name,
        'partner_type_label': models.PartnerType(m.partner.partner_type).label,
        'month': m.month.strftime('%Y-%m'),
        'month_label': m.month.strftime('%B %Y'),
        'result': m.result,
        'result_label': RESULT_LABELS[m.result],
        'cannot_test_reason': m.reason if m.result == CANNOT_TEST else '',
        'tests': [
            _test(a.quarter, a.quarter_met, m.result == MEETS_QUARTER,
                  'Quarter'),
            _test(a.year, a.year_met, m.result == MEETS_YEAR, 'Year so far'),
        ],
        'test_note': test_note,
        'held': {
            'period': ('quarter' if m.result == MEETS_QUARTER
                       else 'year so far'),
            'period_label': period_label(m.period),
            'count': len(m.holds),
            'total': _money(m.held),
            'groups': _groups(m.holds, quarter),
        },
        'pays': m.pays,
        'held_gross_only': _money(m.held) if not m.pays else None,
        'can_release': bool(m.releasable and can_release(user)),
        'say': say,
        'releases': _released_blocks(m.released, quarter),
        'expect': m.token,
    }


def detail(partner_id, month, user=None):
    """The drawer for one partner as of `month`. KeyError when no such
    partner."""
    return _detail(_measure_one(partner_id, month), user)


# ---------------------------------------------------------------------------
# The release
# ---------------------------------------------------------------------------

def clean_note(value):
    note = ' '.join(str(value or '').split())
    if not note:
        raise ReleaseRefused('Say why this is released.')
    if len(note) > NOTE_MAX:
        raise ReleaseRefused('The note is longer than %d characters.'
                             % NOTE_MAX)
    try:
        note.encode('ascii')
    except UnicodeEncodeError:
        # The note is printed on the advice line and stored on audit rows;
        # keep what was typed, only refuse control characters.
        if any(ord(ch) < 32 for ch in note):
            raise ReleaseRefused('The note contains characters that cannot '
                                 'be stored.')
    return note


def _reason_line(period, count, note):
    head = 'Renewal hold released (%s, %d polic%s): ' % (
        period_label(period), count, 'y' if count == 1 else 'ies')
    return (head + note)[:500]


def release(partner_id, month, actor, note, expect=''):
    """Release ONE partner's held half as of `month`. Returns the drawer as
    it stands afterwards, with the release under 'released'. Raises
    NotAllowed (role), KeyError (no such partner) or ReleaseRefused with the
    sentence to show; nothing is written on any of them."""
    if not can_release(actor):
        raise NotAllowed('Only Finance and Admin may release a held payout.')
    note = clean_note(note)
    month = _first(month)
    with transaction.atomic():
        partner = (models.Partner.objects.select_for_update()
                   .filter(pk=partner_id).first())
        if partner is None:
            raise KeyError(partner_id)
        m = _measure_one(partner.pk, month)
        if m.result not in (MEETS_QUARTER, MEETS_YEAR):
            if m.result == RELEASED:
                raise ReleaseRefused(
                    'The held money for %s has already been released.'
                    % partner.name)
            raise ReleaseRefused(
                '%s does not meet the %s%% as of %s. %s Nothing was released.'
                % (partner.name, partner_period.CLIENT_THRESHOLD_PCT,
                   month.strftime('%B %Y'),
                   ('Cannot be tested: %s' % m.reason)
                   if m.result == CANNOT_TEST else _shortfall(m)))
        locked = _holds(m.period.months, partner_id=partner.pk, lock=True)
        if not locked:
            raise ReleaseRefused(
                'Nothing is held for %s in %s, so there is nothing to '
                'release.' % (partner.name, period_label(m.period)))
        if expect and expect != _token(m.period, locked):
            raise ReleaseRefused(MOVED)
        blocked = unstaged_block(_holds(m.period.months,
                                        partner_id=partner.pk))
        if blocked:
            raise ReleaseRefused(blocked + ' Nothing was released.')
        if [h.pk for h in locked] != sorted(h.pk for h in m.holds):
            raise ReleaseRefused(MOVED)
        gross = _total(locked)
        trigger = partner_period.largest_fresh_policy(
            partner.pk, m.period, fresh_floor=m.releasing.fresh_floor)
        if trigger is None:
            raise ReleaseRefused(
                'No fresh health policy of %s counts towards the %s%% in %s, '
                'so there is nothing to name as the reason for a release.'
                % (partner.name, partner_period.CLIENT_THRESHOLD_PCT,
                   period_label(m.period)))
        try:
            entry = adjustments.create_hold_release(
                actor, partner, month, gross,
                _reason_line(m.period, len(locked), note))
        except adjustments.AdjustmentError as exc:
            raise ReleaseRefused(str(exc))
        now = timezone.now()
        for hold in locked:
            hold.status = models.HoldStatus.RELEASED
            hold.released_adjustment = entry
            hold.released_trigger = trigger
            hold.released_at = now
            hold.notes = note
            hold.save(update_fields=['status', 'released_adjustment',
                                     'released_trigger', 'released_at',
                                     'notes', 'updated_at'])
        share = _share(m.releasing)
        models.AuditLog.objects.create(
            actor=actor, action=AUDIT_ACTION, entity_type='Partner',
            entity_id=str(partner.pk),
            before_values={
                'held_ids': [h.pk for h in locked],
                'held_gross': _money(gross),
                'status': str(models.HoldStatus.HELD)},
            after_values={
                'status': str(models.HoldStatus.RELEASED),
                'as_of': month.strftime('%Y-%m'),
                'period': m.period.kind,
                'period_label': period_label(m.period),
                'share_pct': share,
                'threshold_pct': str(partner_period.CLIENT_THRESHOLD_PCT),
                'trigger_policy': trigger.policy_no,
                'adjustment_id': entry.pk,
                'gross': _money(entry.gross_amount),
                'gst': _money(entry.gst_amount),
                'tds': _money(entry.tds_amount),
                'net': _money(entry.net_payable),
                'note': note,
                'partner': partner.name})
        result = _detail(_measure_one(partner.pk, month), actor)
        result['released'] = {
            'adjustment_id': entry.pk,
            'partner': partner.name,
            'gross': _money(entry.gross_amount),
            'net': _money(entry.net_payable),
            'count': len(locked),
            'period_label': period_label(m.period),
        }
    return result
