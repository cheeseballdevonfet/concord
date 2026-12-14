"""M1 - Data ingestion & consolidation (Sprint 2).

Pipeline: parse an uploaded workbook (column-map-driven) -> validate + resolve
+ de-duplicate each row into an IngestionRow staging record -> consolidate the
VALID rows into Policy objects (the Business-Closure dataset).

SAFETY POSTURE (the module's whole point): a row is only ever consolidated
when its identity is fully resolved and unambiguous. Anything else is SURFACED
with a reason and left for a human - never coerced to a guess, never silently
dropped:
  - a missing / unparseable required field -> ERROR
  - an insurer or partner name that does not resolve to a master -> HELD
    (NEVER auto-create a partner - it drives tier % and payout)
  - the same business identity as an existing policy, differing values -> HELD
    (identity conflict); identical values -> DUPLICATE (skipped)
This is NO SILENT WRONG PAYOUT applied at the front door.

This module does NOT touch the commission engine (sign-off seam (a)); it only
prepares Policy rows the engine later reads. Insurer names are canonicalised
here so the engine's unchanged string join resolves rate grids correctly.
"""
import re
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

import openpyxl
from django.db import IntegrityError, transaction

from core import (inhouse_entities, models, normalize, notifications,
                  policy_facts, source_templates)

# IN-HOUSE-TAG-1 (Pooja, WhatsApp 2026-10-26 13:53: "Tirupati should not come
# under held. It should have in house tag to it."). A row whose partner is
# BeyondSure's own business (core/inhouse_entities - D-04, D-42) still stays
# out of the payout exactly as before: HELD, no partner, never consolidated.
# What changes is how it READS: not "add it to the partner master" - an
# instruction that must never be followed for these - but in-house, nothing
# to do. The screen tags such rows In-house, counted apart from Held.
IN_HOUSE_REASON = ('In-house business (%s) - no payout. These rows stay out '
                   'of the payout by design; nothing to do.')

# --- single-source role gate (server-enforced; the UI/matrix MIRROR it) -----
# Business Closure is the front door: an upload STAGES a cycle's rows, a
# re-validate RE-RESOLVES them against the masters (revalidate_batch), and a
# consolidate PROMOTES them to the Policy records real money is later computed
# on. All three are write acts on the commission dataset, so they are
# Operations / Finance / Admin - a VIEWER may read a batch but not touch one.
# A wrong role is a LOUD 403 at the view BEFORE any write (the s55 grid-gate
# pattern).
# Single source: users.permission_matrix + the Closure screen MIRROR this, the
# server re-enforces. (Peer to recon.MAPPING_EDIT_ROLES /
# partners.PARTNER_EDIT_ROLES - the operational-write tier, distinct from the
# money-steering Finance/Admin tier.)
CLOSURE_ROLES = (models.Role.OPERATIONS, models.Role.FINANCE,
                 models.Role.ADMIN)


def can_close_business(user):
    """True if `user` may stage, re-validate, or consolidate a
    Business-Closure batch."""
    return bool(getattr(user, 'is_authenticated', False)
                and getattr(user, 'role', None) in CLOSURE_ROLES)


# Optional source columns staged into product_attributes. A key is written
# ONLY when the template maps it AND the cell is non-empty - absent stays
# absent (the D2 resolver treats a missing attribute as underivable ->
# HOLD when it matters), never defaulted to ''. Members:
#   - the HDFC five-variant discriminators (finance 2.4, S-1/s25);
#   - U-1(i): the A1 vehicle-block provenance columns with no typed home
#     (Vehicle No / Make-Model / Fuel Type key NOTHING today - they are
#     output-contract provenance for the M6/M7 exports).
ATTRIBUTE_FIELDS = ('type_of_policy', 'plan_sub_type', 'plan_name',
                    'vehicle_no', 'vehicle_make_model', 'fuel_type',
                    # MOTOR-PARAMS-1 (Pooja, 2026-08-27 mail, logged as
                    # correspondence/2026-08-27-pooja-motor-additional-
                    # parameters.md): the five FUTURE motor columns she asked
                    # to be "available in the system". Captured when a sheet
                    # carries them, NEVER computed on - they key no rate and
                    # feed no money path today; making any of them a pricing
                    # input is a future seam-(a) act of its own.
                    'vehicle_age', 'gvw', 'vehicle_zone',
                    'total_passengers', 'vehicle_cc',
                    # D-86 (2026-10-08): the August file's 'AGE' column -
                    # the customer's age (or its band, as finance writes
                    # it) on a health row; core.health_age_band reads it
                    # for the PSU row. And 'Discription', the cell that
                    # says what the Remark beside it IS (see
                    # DESCRIBED_REMARKS below). Captured only when a
                    # template maps them; no earlier template does.
                    'age', 'remark_description',
                    # HIER-1 (D-93, Pooja 2026-12-10: every policy row will
                    # carry the code of the member who sold it). Captured
                    # only when a template maps the column; it keys no rate
                    # and feeds nothing in the engine - core.hier_split
                    # reads it AFTER the calculation, for the team split.
                    'seller_code')

# D-86: a DESCRIBED remark. Finance's August file answers "how many
# passengers" by writing 'Passengers' under Discription and the figure under
# Remark, because the Total Passengers column itself only arrives with the
# September book (D-58). When the description names one of these facts and
# the row carries no value for it in its own column, the remark IS that
# fact and is staged under its typed attribute - read, never interpreted:
# any other description leaves the remark a remark.
DESCRIBED_REMARKS = {'passengers': 'total_passengers'}

# s101: PLATFORM-AUTHORED attributes. A key under this prefix is a fact the
# platform recorded ON a policy after ingestion (an audited act quoting the
# client - e.g. core.multi_year_guard.CONFIRMED_BASE_ATTR), never something a
# closure row carries. They are therefore NOT part of the client's row content
# for de-duplication: a re-upload of the same book must stage the row as a
# DUPLICATE, not as an identity conflict against our own note. The front door
# never writes a key under this prefix (ATTRIBUTE_FIELDS is the only source),
# so a client column can never masquerade as one.
PLATFORM_ATTR_PREFIX = 'concord:'


def client_attributes(attrs):
    """The client-supplied part of a product_attributes dict - every key
    except the platform-authored ones. The ONE reading used by the three
    content signatures below, so a row and a stored policy are compared on
    the same basis."""
    return {k: v for k, v in (attrs or {}).items()
            if not str(k).startswith(PLATFORM_ATTR_PREFIX)}

# Canonical fields a SourceTemplate.column_map may address (the SINGLE
# SOURCE - SourceTemplate.column_map help_text points here). S-1 (GAP-S2g,
# finance 1.3/2.1/2.4 approved 2026-07-13) added the grid-resolution keys:
# vehicle_type (Master Payout col N), ppt (col R). U-1(i) adds the A1
# output-contract columns: the od/tp/gst money columns (GAP-S2g remaining
# scope) + the s21 columns with no typed home (customer_name is PII -
# OQ-9: dev/synthetic capture only until the client settles production
# capture/retention).
CANONICAL_FIELDS = (
    'policy_no', 'product', 'segment', 'plan_type', 'insurer', 'partner',
    'net_premium', 'sum_insured', 'issue_date',
    'vehicle_type', 'ppt',
    'od_amount', 'tp_amount', 'gst_amount',
    'customer_name', 'login_date', 'ncb', 'pt', 'lead_status', 'remark',
) + tuple(sorted(ATTRIBUTE_FIELDS))

# Source fields that MUST be present/parseable for a row to become a policy.
# (segment / plan_type / sum_insured / issue_date are optional; a missing
# issue_date simply routes the policy to HOLD at calc time - never a guess.)
REQUIRED_FIELDS = ('policy_no', 'product', 'insurer', 'partner', 'net_premium')

# UNAMBIGUOUS forms only - ISO, and anything a human cannot read two ways.
# The D/M/Y family is handled separately below, because which way round it
# goes is a property of the FILE, not of this tuple (AUD-E1-004).
_DATE_FORMATS = ('%Y-%m-%d', '%Y-%m-%d %H:%M:%S', '%Y/%m/%d')

# 3-part numeric dates: 04/03/2026, 1-7-2026, 04.03.2026.
_DMY_RE = re.compile(r'^(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})$')

# What a REFUSED date means, as the reason the front door will quote. The
# caller distinguishes this from "unreadable": a value can be perfectly
# readable and still not tell you which reading was meant.
DATE_AMBIGUOUS = 'AMBIGUOUS'
DATE_CONTRADICTS = 'CONTRADICTS'


def read_dmy(text, date_format=''):
    """Read a D/M/Y date. Returns (date, problem) - exactly one is None.

    THE ORDER OF AUTHORITY, and why (AUD-E1-003 / AUD-E1-004):

    1. THE VALUE, when it proves itself. '25-07-2026' can only be day-first;
       '07-25-2026' can only be month-first. That is arithmetic, not a
       preference, so it beats any declaration - and if it CONTRADICTS the
       declaration the pair is refused, because a file arguing with its own
       contract is exactly the thing worth catching.
    2. THE TEMPLATE's declared date_format, for a value that proves nothing.
    3. NOTHING ELSE. An ambiguous value under no declaration is REFUSED,
       naming both readings. It used to be read day-first by a global tuple,
       silently, and the issue date picks WHICH MONTH'S GRID a policy prices
       on (D-43/D-49) - so the silent reading moved money.
    """
    m = _DMY_RE.match(text)
    if not m:
        return None, None                      # not this shape; caller tries on
    a, b, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
    proven = None
    if a > 12 and b <= 12:
        proven = models.SourceDateFormat.DAY_FIRST
    elif b > 12 and a <= 12:
        proven = models.SourceDateFormat.MONTH_FIRST
    elif a > 12 and b > 12:
        return None, None                      # neither reading is a date

    if proven and date_format and str(date_format) != str(proven):
        return None, DATE_CONTRADICTS
    order = proven or (str(date_format) if date_format else None)
    if order is None:
        return None, DATE_AMBIGUOUS
    day, month = (a, b) if order == models.SourceDateFormat.DAY_FIRST else (b, a)
    try:
        return date(year, month, day), None
    except ValueError:
        return None, None                      # e.g. 31-02; unreadable


# ---------------------------------------------------------------------------
# Normalisation / resolution against the masters
# ---------------------------------------------------------------------------

def resolve_insurer(raw):
    """Raw insurer string -> canonical Insurer, or None (UNRESOLVED -> HELD).
    Matches the canonical normalized_key first, then explicit aliases. Never
    auto-creates."""
    key = normalize.normalize_name(raw)
    if not key:
        return None
    ins = models.Insurer.objects.filter(
        normalized_key=key, is_active=True).first()
    if ins:
        return ins
    alias = (models.InsurerAlias.objects
             .filter(normalized_key=key)
             .select_related('insurer').first())
    if alias and alias.insurer.is_active:
        return alias.insurer
    return None


def resolve_partner(raw):
    """Raw partner string -> canonical Partner, or None (UNRESOLVED -> HELD).
    Matches the canonical normalized_key first, then explicit aliases
    ('MMPL - Naman Pansari' -> MMPL). Never auto-creates: a typo must not mint
    a new partner with a guessed tier."""
    return resolve_partner_detail(raw)[0]


# PARTNER-CODE-NAME-1 (2026-10-26): "<name> (<code>)" - the partner's name
# followed by its own partner code in brackets, the way Concord's own
# partner picker writes it (closureResolveLogic.partnerOptions). The client's
# September file began writing partners this way ("Prithvi Money IMF Pvt.
# Ltd (Prithvi)", "Insurance JITO (VICTRY)"); August's did not.
_NAME_CODE = re.compile(r'^(?P<name>.*\S)\s*\((?P<code>[^()]+)\)\s*$')


def resolve_partner_detail(raw):
    """resolve_partner + HOW it landed: (partner, basis) where basis is
    'name' (canonical normalized_key), 'alias', 'name_code', or '' (no
    match). The SINGLE SOURCE of name-resolution semantics - vendor_sync
    (DR-3) imports this so its match provenance can never drift from
    ingestion's.

    'name_code' (PARTNER-CODE-NAME-1): when neither the whole spelling nor
    an alias matches, "<name> (<code>)" resolves only if the bracket is a
    partner's OWN partner_code AND the name before it is that SAME
    partner's name or one of its aliases. Both halves must name one
    partner; a name of one partner beside the code of another, or a code
    no partner carries, stays unresolved (HELD), never guessed."""
    key = normalize.normalize_name(raw)
    if not key:
        return None, ''
    partner = models.Partner.objects.filter(normalized_key=key).first()
    if partner:
        return partner, 'name'
    alias = (models.PartnerAlias.objects
             .filter(normalized_key=key)
             .select_related('partner').first())
    if alias:
        return alias.partner, 'alias'
    m = _NAME_CODE.match(str(raw).strip())
    if m:
        name_key = normalize.normalize_name(m.group('name'))
        code = m.group('code').strip()
        by_code = (models.Partner.objects.filter(partner_code__iexact=code)
                   .first() if code else None)
        if by_code is not None and name_key and (
                by_code.normalized_key == name_key
                or by_code.aliases.filter(normalized_key=name_key).exists()):
            return by_code, 'name_code'
    return None, ''


# ---------------------------------------------------------------------------
# Cell parsing (structure only - value judgments belong to the engine)
# ---------------------------------------------------------------------------

def _cell_str(value):
    """String form of a cell for identifier / name fields. An INTEGRAL FLOAT
    (openpyxl returns a float for some numeric cells, e.g. 78701689.0 from a
    number-formatted or pandas-exported policy-number column) becomes its
    plain integer string, so a number-formatted policy number does not gain a
    spurious '.0' that would split its identity from the text-formatted
    spelling and create a duplicate Policy. (Precision Excel already lost for
    >15-digit numbers is upstream - GAP-S2d.)"""
    if value is None:
        return ''
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def _degroup(s):
    """`s` with GROUPING commas removed, or None when the commas are not
    provably grouping (an ambiguous value must be refused, never guessed).

    The shape is validated on the INTEGER part whether or not a decimal dot
    follows - checking only the separator ORDER let a malformed '12,3.45'
    through as 123.45 (s87 review find). Accepted: Indian 2-2-3
    ('1,50,000') and western 3-3-3 ('150,000.25') - last group exactly 3
    digits, first 1-3 with no leading zero, middle groups 2 or 3. Refused:
    the European decimal comma ('1,50' -> would read 100x), European mille
    format ('1.234,56'), a leading-zero first group ('0,500' is 0.5, never
    grouping), and any non-digit group."""
    sign = ''
    body = s
    if body[:1] in ('+', '-'):
        sign, body = body[0], body[1:]
    int_part, dot, frac_part = body.partition('.')
    if dot and (not frac_part.isdigit()):
        # More than one dot, or a comma AFTER the decimal dot (European
        # mille) - that comma IS the decimal separator, not grouping.
        return None
    groups = int_part.split(',')
    if not (all(g.isdigit() for g in groups)
            and len(groups[-1]) == 3
            and 1 <= len(groups[0]) <= 3
            and not groups[0].startswith('0')
            and all(len(g) in (2, 3) for g in groups[1:-1])):
        return None
    return sign + ''.join(groups) + ((dot + frac_part) if dot else '')


def parse_decimal(value):
    """Best-effort Decimal from a cell. Returns None if not parseable or not
    an unambiguous FINITE amount (the caller decides whether that is an
    ERROR). Strips REAL grouping and currency noise only; a European decimal
    comma or a NaN/Infinity is REFUSED - never a guessed magnitude or a
    quiet non-number (AUD-E1-003 s87: blind comma-stripping read the
    European '1,50' as 150 - 100x - and Decimal('NaN') is not None, so it
    slipped past the required-field check into a VALID row)."""
    if value is None:
        return None
    if isinstance(value, bool):        # openpyxl booleans are not amounts
        return None
    if isinstance(value, (int, float, Decimal)):
        try:
            parsed = Decimal(str(value))
        except (InvalidOperation, ValueError):
            return None
        return parsed if parsed.is_finite() else None
    s = str(value).strip()
    if not s:
        return None
    # Strip currency noise (INR + the rupee sign chr(0x20b9) - built via
    # chr() so this file stays ASCII per the gate).
    s = s.replace('INR', '').replace(chr(0x20b9), '').strip()
    # A comma is stripped ONLY when it is provably grouping.
    if ',' in s:
        s = _degroup(s)
        if s is None:
            return None
    try:
        parsed = Decimal(s)
    except (InvalidOperation, ValueError):
        return None
    # Decimal accepts 'NaN'/'Infinity' TEXT happily - neither is storable
    # money; refuse rather than stage a quiet non-number.
    return parsed if parsed.is_finite() else None


# D-06 / AUD-G1-002 + AUD-C7-001 (s107 follow-on 45): every money cell is
# quantized ONCE, here, to the 2dp the columns declare - ROUND_HALF_UP, the
# blessed rounding mode - so what the staging row STORES is what every reader
# sees (the ORM, a raw query, Postgres, an export). The client's float tail
# (422281.355932203) lives only in `raw`, as provenance. Before this the 2dp
# came from Django's SQLite read converter (HALF_EVEN, and only on the ORM
# path): a raw reader saw the tail, aggregates drifted paise by summing
# route, and the documented rounding mode was not the effective one.
MONEY_QUANTUM = Decimal('0.01')


def _store_money(value):
    """The stored form of a parsed money cell: 2dp, ROUND_HALF_UP (D-06).
    None stays None - absent is absent, never 0.00."""
    if value is None:
        return None
    return value.quantize(MONEY_QUANTUM, rounding=ROUND_HALF_UP)


def parse_date(value, date_format=''):
    """Best-effort date, or None. datetime/date pass through; strings try the
    unambiguous forms, then the D/M/Y reading rules in `read_dmy`.

    None means "no usable date" for BOTH reasons - unreadable, and readable
    two ways with nothing to say which. The front door needs to tell those
    apart, so it calls `date_problem` for the sentence; a caller that only
    wants a value can keep using this and gets a HOLD at calc time either
    way, never a fabricated date."""
    if value is None or value == '':
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    s = str(value).strip()
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    parsed, _problem = read_dmy(s, date_format)
    return parsed


def date_problem(value, date_format=''):
    """Why this cell yielded no date, as a sentence for the operator, or
    None when it did yield one (or was empty). AUD-E1-004."""
    if value is None or value == '' or isinstance(value, (datetime, date)):
        return None
    s = str(value).strip()
    if not s:
        return None
    if parse_date(s, date_format) is not None:
        return None
    _parsed, problem = read_dmy(s, date_format)
    m = _DMY_RE.match(s)
    if problem == DATE_AMBIGUOUS and m:
        a, b, year = m.group(1), m.group(2), m.group(3)
        return (
            'Ambiguous date %r - it reads as %s-%s-%s day-first or %s-%s-%s '
            'month-first and this source template declares neither, so the '
            'platform will not pick one. The issue date decides WHICH '
            "MONTH'S GRID the policy prices on. Declare the layout's "
            'date_format (Upload layouts - edit the layout - Dates in this '
            'file: Day first or Month first), then upload again.'
            % (s, a, b, year, b, a, year))
    if problem == DATE_CONTRADICTS and m:
        return (
            'Date %r contradicts this template\'s declared date_format (%s) '
            '- the value can only be read the other way round. Either the '
            'declaration is wrong or the file is not the layout it claims '
            'to be; nothing is guessed.' % (s, date_format))
    return (
        'Unreadable issue date %r - expected day-first (DD-MM-YYYY / '
        'DD/MM/YYYY) or ISO (YYYY-MM-DD). Fix the source cell and '
        're-upload.' % s)


def _template_date_format(template):
    """The layout's declared date order, or '' when it declares none.
    Tolerates a None template (the synthetic paths that build rows without
    one) rather than making every caller check."""
    return getattr(template, 'date_format', '') or ''


def parse_ppt(value):
    """Premium Paying Term in whole YEARS, or None. Strictly non-negative
    integral (7.0 from a number-formatted cell is 7; 7.5 is NOT binned to
    a neighbouring band - it stays None, surfaced via the raw cell, and
    the policy HOLDs at Life resolution). Never a rounded guess.
    (U-1: reused verbatim for PT - Policy Term - which shares the
    whole-years shape but keys nothing.)"""
    d = parse_decimal(value)
    if d is None or d < 0 or d != d.to_integral_value():
        return None
    return int(d)


def numeric_id_precision_lost(value):
    """GAP-S2d: True when an identifier cell arrived as an Excel NUMBER
    whose integer form exceeds 15 significant digits - past IEEE-754
    double precision, so the true trailing digits are unrecoverable
    upstream of us. Applies to int as well as float (Excel itself cannot
    hold >15 significant digits, so such an int is corrupted-at-source
    too). Conservative by design: the guard can only ERROR a row for a
    human to fix (re-export as TEXT), never corrupt an identity."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    if isinstance(value, float) and not value.is_integer():
        return False
    return len(str(abs(int(value)))) > 15


# S-0 (partner-load sprint): finance-confirmed segment -> product overrides
# (2026-08-03 answer mail ask 3, correspondence/2026-08-03-monday-mail-
# answers-RECEIVED.md). The closure book's TRAVEL segment variants take the
# TRAVEL grid. Keyed on the normalize_name key (case + whitespace folded;
# hyphens preserved, so 'Health-Travel' and 'Health - Travel' are distinct
# keys and BOTH are listed). The bare token 'Health' deliberately stays
# HEALTH (the mail's leading 'Health' is read as a clipped transcription; a
# read-back is queued - a contradiction is a NEW decision, not this table).
# Anything unlisted still returns None -> ERROR, never a defaulted product.
#
# 'health-pa' CHANGED 2026-08-27 (D-47), TRAVEL -> HEALTH. The 2026-08-03
# answer put all three variants on the travel grid. Pooja reversed that on
# 2026-08-26, answering our ask "which of the two applies - the travel grid,
# or the health grid's PA section?" with, verbatim, "when the policy segment
# is Health.  GPA falls under Segment SME." That is the health reading, and
# it agrees with finance 2026-07-10 C5 (all PA is the health block's Fresh
# 15 / Renewal 12) and with her own 2026-08-19 "PA takes the health policy" -
# three sources against the one 08-03 answer. NO FIGURE MOVES TODAY: the only
# Health-PA row in the July book is Tirupati's, which is in-house and takes
# no payout (D-04), so nothing was ever priced on the travel rate. What this
# changes is the NEXT such row from a paying partner. C-06 is settled by it.
# It re-points the product only; which health ROW a PA policy takes is
# pa_guard's job, and a row it cannot identify still HOLDs.
SEGMENT_PRODUCT_OVERRIDES = {
    'health-travel': models.ProductLine.TRAVEL.value,
    'health - travel': models.ProductLine.TRAVEL.value,
}
# PA-1 (D-60): the Health-PA spellings come from their ONE home in
# normalize, which the rate resolver reads too - the front door and the
# pricing path can never disagree about what the PA segment looks like.
SEGMENT_PRODUCT_OVERRIDES.update(
    {key: models.ProductLine.HEALTH.value
     for key in normalize.HEALTH_PA_SEGMENT_KEYS})


def map_product(value):
    """Raw segment/product cell -> a ProductLine VALUE, or None if unknown
    (unknown -> ERROR, never a defaulted product line). Finance-confirmed
    variant tokens map via SEGMENT_PRODUCT_OVERRIDES first."""
    key = normalize.normalize_name(value)
    if not key:
        return None
    override = SEGMENT_PRODUCT_OVERRIDES.get(key)
    if override:
        return override
    for choice in models.ProductLine:
        if key == choice.value.lower() or key == choice.label.lower():
            return choice.value
    return None


# s98 (2026-08-15): finance-confirmed TYPE-OF-POLICY -> product overrides.
#
# D-17 (Pooja, 2026-08-14, verbatim "It's Travel") rules that `B6366274` -
# Care Health, `Type Of Policy` = 'Asia' - is TRAVEL. The client's own book
# segments that row 'Sme', and that cell is not a typo we can correct at its
# own column: the SAME insurer's SAME plan family arrived as TRAVEL in the
# June book, so the two MONTHS disagree, not the cell. D-19 settles that
# `Type of Policy` is THE column to rely on going forward - so the
# correction belongs on THAT column, which is why this table sits alongside
# SEGMENT_PRODUCT_OVERRIDES instead of inside it.
#
# DISCIPLINE, identical to SEGMENT_PRODUCT_OVERRIDES:
#   - an UNLISTED type_of_policy leaves the product EXACTLY as the segment
#     cell mapped it. This table never guesses a product line.
#   - it only ever RE-POINTS a product the book already stated. A row whose
#     segment cell is blank or unrecognised still ERRORs for a human, so a
#     listed type can never rescue an unreadable row into a paying one.
#
# 'Europe' and 'WW excl US/CAN- Silver' arrive under SME in the July book
# and are the same class as 'Asia'. They were NOT listed until Pooja answered
# on them (F-5): 2026-09-09 item 6, verbatim "Yes" to "Should we read every
# Care Health travel-region plan as Travel, whatever the Segment says?"
# (D-66; correspondence/2026-09-09-pooja-answers-RAW.md). The rule is still
# a LIST, not a pattern: a region token not yet listed leaves the row on
# the segment's line, where it HOLDs on the SME sub-line and never pays -
# add the next one HERE, with its answer, never on a reading.
TYPE_OF_POLICY_PRODUCT_OVERRIDES = {
    'asia': models.ProductLine.TRAVEL.value,
    # D-66, Pooja 2026-09-09 item 6 "Yes" - normalised exactly as the
    # July book spells them (normalize.normalize_name of the cell).
    'europe': models.ProductLine.TRAVEL.value,
    'ww excl us/can- silver': models.ProductLine.TRAVEL.value,
    # D-23 as CORRECTED 2026-08-26 (Pooja, verbatim "There are 2 policies:
    # PA takes the health policy, GPA takes SME Grid"): a GROUP personal
    # accident policy is SME business and prices on the SME grid's
    # GMC/GPA/GTLI row through a sub-line entry - so it is NOT re-pointed
    # here (the 2026-08-19 entry that sent it to HEALTH read her "PA" as
    # covering group PA; it did not). An INDIVIDUAL personal accident
    # policy takes the health grid's PA block, but no individual PA row has
    # ever been observed, so its `Type of Policy` spelling is unknown and
    # no key is listed for it: an unlisted type keeps the file's product,
    # and core/pa_guard.py HOLDs any PA-looking HEALTH record that was not
    # priced on ROW_PA, so the unknown spelling can never price on an
    # insurer's ordinary row.
}


def apply_type_of_policy_product_override(product, attrs):
    """Re-point an ALREADY-MAPPED product line when finance has ruled that a
    `Type of Policy` value belongs to a different grid (D-17 / D-19).

    Returns `product` unchanged for a blank product or an unlisted type -
    never a guessed or defaulted product line."""
    if not product:
        return product
    key = normalize.normalize_name((attrs or {}).get('type_of_policy'))
    if not key:
        return product
    return TYPE_OF_POLICY_PRODUCT_OVERRIDES.get(key, product)


# ---------------------------------------------------------------------------
# Parse a workbook into raw source rows (column-map-driven)
# ---------------------------------------------------------------------------

def parse_workbook(fileobj, template, notes=None):
    """Return (header, rows) where rows is a list of
    (source_row_number, raw_dict). raw_dict keys are the source header labels.
    Fully-empty rows are skipped. The 24MB read cap is not our concern here
    (uploads are a single month's file); we still stream read_only.
    `notes` (optional list) receives one sentence per EMPTY duplicate column
    that was ignored (DUPCOL-1)."""
    wb = openpyxl.load_workbook(fileobj, read_only=True, data_only=True)
    try:
        if template.sheet_name:
            if template.sheet_name not in wb.sheetnames:
                raise ValueError(
                    'sheet %r not found in workbook (sheets: %s)' % (
                        template.sheet_name, ', '.join(wb.sheetnames)))
            ws = wb[template.sheet_name]
        else:
            ws = wb.worksheets[0]
        all_rows = list(ws.iter_rows(values_only=True))
    finally:
        wb.close()

    hi = template.header_row_index
    if hi >= len(all_rows):
        raise ValueError(
            'header_row_index %d is past the end of the sheet (%d rows)' % (
                hi, len(all_rows)))
    header = [('' if c is None else str(c).strip()) for c in all_rows[hi]]
    # A source header label that the template MAPS to must be unique, else the
    # per-row dict silently keeps only the last such column (a wrong value
    # feeding a real field). Surface it loudly instead of guessing.
    mapped_labels = {lbl for lbl in template.column_map.values() if lbl}
    # DUPCOL-1 (s109 follow-on 14): the client's real July book carries a
    # second 'GST' column - an empty template block, blank on every row - so
    # the refusal below turned away her file as sent, every month. A
    # duplicate of a mapped label is ambiguous only when two of its columns
    # CARRY values; when all but one are blank on every data row there is
    # nothing to choose between - the blank copies are ignored, and said so.
    data_rows = all_rows[hi + 1:]
    ignored = set()
    ambiguous = []
    for lbl in sorted({lbl for lbl in header
                       if lbl and lbl in mapped_labels
                       and header.count(lbl) > 1}):
        cols = [i for i, h in enumerate(header) if h == lbl]
        filled = [i for i in cols
                  if any(i < len(r) and r[i] is not None
                         and str(r[i]).strip() != '' for r in data_rows)]
        if len(filled) > 1:
            ambiguous.append(lbl)
            continue
        keep = filled[0] if filled else cols[0]
        for i in cols:
            if i != keep:
                ignored.add(i)
                if notes is not None:
                    notes.append(
                        'Ignored an empty duplicate %r column (column %d); '
                        'read column %d.' % (lbl, i + 1, keep + 1))
    if ambiguous:
        raise ValueError(
            'Duplicate source header(s) that the template maps to: %s - '
            'the column is ambiguous. Fix the source file or the template.'
            % ', '.join(ambiguous))
    rows = []
    for offset, r in enumerate(data_rows):
        if all(c is None or str(c).strip() == '' for c in r):
            continue
        raw = {}
        for i, label in enumerate(header):
            if label and i < len(r) and i not in ignored:
                val = r[i]
                raw[label] = val if val is not None else ''
        source_row_number = hi + 1 + offset + 1   # 1-based sheet row
        rows.append((source_row_number, raw))
    return header, rows


def _get(raw, template, canonical):
    """Value of a canonical field from a raw row via the template map."""
    label = template.column_map.get(canonical)
    if not label:
        return None
    return raw.get(label)


def _jsonable_raw(raw):
    """Coerce raw cell values to JSON-serialisable forms for provenance
    storage (datetimes -> ISO, Decimals -> str)."""
    out = {}
    for k, v in raw.items():
        if v is None or isinstance(v, (str, bool, int, float)):
            out[k] = v                      # JSON-native
        elif isinstance(v, (datetime, date)):
            out[k] = v.isoformat()
        else:
            # Decimal and any exotic openpyxl cell type (time, timedelta, ...)
            # -> string. A non-serialisable cell must never raise at the
            # JSONField write and abort the whole (atomic) batch.
            out[k] = str(v)
    return out


# ---------------------------------------------------------------------------
# Validate + resolve + de-duplicate -> staging rows
# ---------------------------------------------------------------------------

# F-9a (s107 follow-on 37): ONE required-field gate, driven by
# REQUIRED_FIELDS. The constant was dead at runtime - its only readers were
# template_edits and the tests, while the gate that actually ran was a
# hand-written if-chain that happened to agree with it. Each required field
# has exactly ONE check here, keyed by the constant's own member; the check
# returns the item string the ERROR reason carries (BYTE-IDENTICAL to what
# it always was - unresolved_names parses these strings for the client
# export) or None. The module REFUSES TO IMPORT if the two drift, so a field
# added to the constant without a check - or a check for a field the
# constant does not name - fails at boot, never at the front door.
def _required_policy_no(raw, template, fields):
    return None if fields['policy_no'] else 'policy_no'


def _required_product(raw, template, fields):
    if fields['product']:
        return None
    # NAME the offending value. map_product() discards its input, and
    # `raw` is not serialized to the UI, so a bare "unknown product line"
    # left the operator with a dash in the table and no way to discover
    # WHICH label failed (2026-07-30: 'Health-Travel' cost a support
    # round-trip). Blank and unrecognised are different fixes, so they
    # read differently.
    raw_product = _cell_str(_get(raw, template, 'product')).strip()
    if raw_product:
        return ('product (unrecognised product line %r - expected one of: %s)'
                % (raw_product,
                   ', '.join(c.label for c in models.ProductLine)))
    return 'product (no product line in the source column)'


def _required_insurer(raw, template, fields):
    return None if fields['insurer_raw'] else 'insurer'


def _required_partner(raw, template, fields):
    return None if fields['partner_raw'] else 'partner'


def _required_net_premium(raw, template, fields):
    if (_get(raw, template, 'net_premium') in (None, '')
            or fields['net_premium'] is None):
        return 'net_premium (missing or unparseable)'
    return None


REQUIRED_CHECKS = {
    'policy_no': _required_policy_no,
    'product': _required_product,
    'insurer': _required_insurer,
    'partner': _required_partner,
    'net_premium': _required_net_premium,
}
if set(REQUIRED_CHECKS) != set(REQUIRED_FIELDS):
    raise RuntimeError(
        'ingestion.REQUIRED_FIELDS and ingestion.REQUIRED_CHECKS disagree: '
        'fields %s vs checks %s. Every required field needs exactly one '
        'check, and every check must be for a required field.'
        % (sorted(REQUIRED_FIELDS), sorted(REQUIRED_CHECKS)))


def _classify_row(raw, template, seen_keys, cycle_month=None):
    """Return a dict of IngestionRow field values (status/reason + parsed +
    resolved) for one raw source row. Pure w.r.t. the DB except for the
    read-only master lookups; writes nothing. `seen_keys` maps a dedup_key
    already staged VALID in THIS batch -> its source row number."""
    attrs = {}
    for key in ATTRIBUTE_FIELDS:
        val = _cell_str(_get(raw, template, key)).strip()
        if val:
            attrs[key] = val
    described = DESCRIBED_REMARKS.get(
        normalize.normalize_name(attrs.get('remark_description') or ''))
    if described and described not in attrs:
        val = _cell_str(_get(raw, template, 'remark')).strip()
        if val:
            attrs[described] = val
    fields = dict(
        # AUD-P1-001: the client's book stores policy numbers with a leading
        # Excel TEXT marker. It is not part of the identifier (they do not see
        # it in their own cell and no insurer MIS carries it), so it is
        # stripped HERE, at the front door - what we store is what they see.
        # `raw` keeps the marked cell as untouched provenance.
        policy_no=normalize.strip_text_marker(
            _cell_str(_get(raw, template, 'policy_no'))),
        # PA-1 (D-60): `segment` is the raw segment string, and every
        # tracked layout reads that cell under the `product` key (the
        # product LINE is derived from it) and maps no `segment` key at
        # all - so this field was '' BY CONSTRUCTION on every policy ever
        # loaded, and nothing keyed on it could fire (the F-8 Remark scar,
        # recurring). It now FALLS BACK to the cell the product line was
        # read from when no `segment` column is mapped. An explicit
        # `segment` mapping still wins, even when its cell is blank.
        segment=_cell_str(
            _get(raw, template, 'segment')
            if template.column_map.get('segment')
            else _get(raw, template, 'product')).strip(),
        plan_type=_cell_str(_get(raw, template, 'plan_type')).strip(),
        insurer_raw=_cell_str(_get(raw, template, 'insurer')).strip(),
        partner_raw=_cell_str(_get(raw, template, 'partner')).strip(),
        net_premium=_store_money(parse_decimal(_get(raw, template, 'net_premium'))),
        sum_insured=_store_money(parse_decimal(_get(raw, template, 'sum_insured'))),
        # AUD-E1-004: the TEMPLATE says which way round its dates
        # go. Undeclared + ambiguous yields None here and a LOUD
        # ERROR at step 1b, never a silent day-first reading.
        issue_date=parse_date(_get(raw, template, 'issue_date'),
                              _template_date_format(template)),
        # The segment cell maps first; a finance-confirmed `Type of Policy`
        # (D-17/D-19) then RE-POINTS it. An unlisted type changes nothing.
        product=apply_type_of_policy_product_override(
            (map_product(_get(raw, template, 'product')) or ''), attrs),
        # S-1 grid-resolution keys (GAP-S2g). Unknown/missing stays ''/
        # NULL and the affected product HOLDs at resolution - never a
        # guessed vehicle class or a rounded PPT.
        vehicle_type=normalize.normalize_token(
            _cell_str(_get(raw, template, 'vehicle_type')).strip()),
        ppt=parse_ppt(_get(raw, template, 'ppt')),
        # U-1(i) A1 output-contract capture (capture-when-present; blank/
        # NULL = not supplied -> exported blank, never fabricated). The
        # CharFields are sliced to their max_length for Postgres safety;
        # `raw` keeps the full cell as provenance.
        od_amount=_store_money(parse_decimal(_get(raw, template, 'od_amount'))),
        tp_amount=_store_money(parse_decimal(_get(raw, template, 'tp_amount'))),
        gst_amount=_store_money(parse_decimal(_get(raw, template, 'gst_amount'))),
        customer_name=_cell_str(
            _get(raw, template, 'customer_name')).strip()[:200],
        login_date=parse_date(_get(raw, template, 'login_date'),
                              _template_date_format(template)),
        ncb=_cell_str(_get(raw, template, 'ncb')).strip()[:50],
        pt=parse_ppt(_get(raw, template, 'pt')),
        lead_status=_cell_str(
            _get(raw, template, 'lead_status')).strip()[:100],
        remark=_cell_str(_get(raw, template, 'remark')).strip()[:500],
        product_attributes=attrs,
    )

    def out(status, reason='', **extra):
        d = dict(fields, status=status, reason=reason)
        d.update(extra)
        return d

    # 0. GAP-S2d guard: a policy number that arrived as an Excel NUMBER
    #    with >15 significant digits has ALREADY lost precision at the
    #    source (IEEE double) - the parsed text is a corrupted identifier.
    #    ERROR with a fix-it message; NEVER de-duplicated on the corrupted
    #    number (the row stops here, before any dedup key is computed).
    if numeric_id_precision_lost(_get(raw, template, 'policy_no')):
        return out(
            models.IngestionRowStatus.ERROR,
            # LONG-POLICY-WORDS-1 (2026-10-29): plain words. Pooja read the
            # old text ("floating-point precision") as Concord refusing
            # long policy numbers; it refuses only the ones Excel cut.
            'This policy number is stored in Excel as a number, so Excel '
            'kept only its first 15 digits and turned the rest into zeros '
            '(it reads %s) - it is not the real policy number. Policy '
            'numbers longer than 15 digits are fine as text: in Excel, set '
            'the policy number column to Text, put in the real number, '
            'and upload this row again.' % fields['policy_no'])

    # 1. Required-field / parse errors (structure). F-9a: the gate walks
    #    REQUIRED_FIELDS in its own order and asks each field's ONE check
    #    (REQUIRED_CHECKS above) - the constant is the behaviour.
    missing = []
    for field in REQUIRED_FIELDS:
        problem = REQUIRED_CHECKS[field](raw, template, fields)
        if problem:
            missing.append(problem)
    if missing:
        return out(models.IngestionRowStatus.ERROR,
                   'Missing/invalid required field(s): %s.' % ', '.join(missing))

    # 1b. AUD-E1-003 (s87): a PRESENT but unreadable issue date is an
    #     ERROR, never silently dropped - the date drives rate-resolution
    #     as-of, and a US-format or garbled value must be fixed at source,
    #     not priced date-less. A genuinely EMPTY cell stays legitimate
    #     (issue_date is optional; the policy HOLDs at calc). login_date is
    #     DELIBERATELY not checked the same way: it is an output-contract
    #     capture field (blank exported blank), never a money input.
    #     A whitespace-only cell IS empty (it is stripped first) - the
    #     message must never name '' as unreadable.
    raw_issue = _cell_str(_get(raw, template, 'issue_date')).strip()
    if raw_issue and fields['issue_date'] is None:
        # AUD-E1-004: a value can be perfectly READABLE and still not say
        # which reading was meant. date_problem tells the three cases apart
        # - unreadable, ambiguous-and-undeclared, and contradicting the
        # layout's own declaration - because they need three different
        # fixes by three different people.
        return out(
            models.IngestionRowStatus.ERROR,
            date_problem(raw_issue, _template_date_format(template)))

    # 2-4. Resolution + de-dup classification - SHARED VERBATIM with
    #      revalidate_batch (the reasons + semantics live in
    #      _resolve_and_dedup so the two paths can never drift).
    return _resolve_and_dedup(fields, seen_keys, out, raw=raw,
                              template=template, cycle_month=cycle_month)


# AUD-C3-001 / AUD-C3-002 (s107 follow-on 45): the two front-door belts the
# June addendum block asked for.
#   - A SAME-NUMBER TWIN: the same insurer + policy number (normalized as
#     the identity key normalizes it) under a DIFFERENT partner, in the SAME
#     CYCLE, is NOTED on both VALID rows - suggest-only. No date window: the
#     run-site guard has none, and the note must promise exactly what the
#     run delivers (the second refuter round found a 45-day-apart pair the
#     run held and the note never mentioned). It consolidates; the run holds
#     the payable copy if the two premiums differ (core/twin_premium_guard).
#     Never an auto-merge: a renewal a year on is not a twin, and a
#     same-partner identical re-list is the DUPLICATE path below. The note
#     is written by ONE pass after the loop (_refresh_twin_notes), when
#     every row of the batch exists, so both rows of a pair carry it and
#     re-validation reproduces it exactly (a fixpoint).
#   - AN UNMAPPED DIFFERENCE: two rows identical in every MAPPED field and in
#     identity, whose source cells differ in a column NO layout maps (the
#     customer column is deliberately unmapped - OQ-9), are HELD, never called
#     'identical'. B6894857 arrived twice for two customers and read DUPLICATE
#     because the platform could not see the one cell that differed. Only
#     headers BOTH rows carry are compared, and 'no layout maps' means it: a
#     column ANY tracked layout reads (source_templates.TRACKED), or the
#     current layout, or - against an existing policy - the layout that
#     policy was staged under, is a mapped value, never an unmapped
#     difference ('Partner Name' under the July vs 25-Aug layouts, the
#     second refuter round's find). A batch remembers the layout it was
#     staged with (IngestionBatch.layout_snapshot): re-validation under an
#     edited layout is REFUSED - the staged fields were parsed under the old
#     one - and the file is uploaded again instead.
_TWIN_NOTE = ('NOTE: policy %s also appears in this cycle under another '
              'partner - %s. It consolidates as VALID; the calculation run '
              'holds the payable copy for review if the two premiums differ '
              '(AUD-C3-001).')
_LAYOUT_CHANGED = (
    'Batch %s was staged under an earlier version of layout %r: its parsed '
    'fields would not match the layout as it is now, so re-validation would '
    'compare stale values (the second refuter round showed a HELD two-customer '
    'pair re-reading as DUPLICATE this way). Upload the file again under the '
    'current layout instead.')
_UNMAPPED_CONFLICT = (
    'Same insurer/number/date/customer and identical mapped values as %s, '
    'but the source rows differ in a column no layout maps (%s). Two '
    'policies or one? If two, the differing column is an identity no layout '
    'captures (OQ-9) and both stay HELD until it is; if one, correct the '
    'source cell and re-upload. Never merged silently (AUD-C3-002).')


def _norm_cell(value):
    """A raw cell in comparison form: numbers by value (12446.44 == '12446.44'
    == 12446.440), text case- and whitespace-insensitive, blank as ''."""
    if value is None:
        return ''
    if isinstance(value, bool):
        return 'true' if value else 'false'
    if isinstance(value, (int, float, Decimal)):
        try:
            return format(Decimal(str(value)).normalize(), 'f')
        except InvalidOperation:
            return str(value)
    text = ' '.join(str(value).split())
    if text and text[0] in '0123456789+-.':
        try:
            return format(Decimal(text).normalize(), 'f')
        except InvalidOperation:
            pass
    return text.casefold()


def _tracked_headers():
    """Every source header some TRACKED layout reads. A column one layout
    maps and another leaves unread is a mapped value under the first - never
    an 'unmapped difference' anywhere."""
    return {v for spec in source_templates.TRACKED.values()
            for v in (spec.get('column_map') or {}).values() if v}


def _mapped_headers(template):
    """The source headers that count as MAPPED for the unmapped comparison:
    every tracked layout's, plus `template`'s own."""
    mapped = _tracked_headers()
    if template is not None:
        mapped |= {v for v in (template.column_map or {}).values() if v}
    return mapped


def _unmapped_cells(raw, mapped):
    """The cells of `raw` whose header is not in `mapped`, keyed by source
    header, in comparison form; blank cells and headerless columns are left
    out."""
    out = {}
    for header, value in _jsonable_raw(raw or {}).items():
        if not header or header in mapped:
            continue
        norm = _norm_cell(value)
        if norm != '':
            out[str(header)] = norm
    return out


def _unmapped_diff(prev, cand):
    """Headers present in BOTH sides whose values differ, sorted, capped."""
    if not prev or not cand:
        return []
    return sorted(h for h in prev if h in cand and prev[h] != cand[h])[:5]


def _policy_staged_raw(policy):
    """(raw, layout) of the staged row `policy` was consolidated from (its
    newest IngestionRow), or (None, None) when no staged row is on record."""
    row = (models.IngestionRow.objects.filter(policy=policy)
           .select_related('batch__source_template').order_by('-id').first())
    if row is None:
        return None, None
    return row.raw, row.batch.source_template


def _twin_index(rows, cycle_policies):
    """{(insurer_id, normalized number): [rows]} and the same for policies -
    built once per refresh so a 2,000-row batch against a 20,000-policy
    cycle is a dict lookup per row, not a scan (refuter round 2)."""
    by_row, by_policy = {}, {}
    for r in rows:
        by_row.setdefault(
            (r.resolved_insurer_id, normalize.normalize_policy_no(r.policy_no)),
            []).append(r)
    for p in cycle_policies:
        by_policy.setdefault(
            (p.insurer_ref_id, normalize.normalize_policy_no(p.policy_no)),
            []).append(p)
    return by_row, by_policy


def _twin_descriptions(row, by_row, by_policy):
    """The same-number twins of one VALID `row` under another partner: among
    this batch's VALID rows and among the consolidated policies of the
    batch's cycle. Short descriptions, in a stable order, capped."""
    key = (row.resolved_insurer_id, normalize.normalize_policy_no(row.policy_no))
    found = []
    for other in by_row.get(key, ()):
        if (other.pk != row.pk
                and other.resolved_partner_id != row.resolved_partner_id):
            found.append('row %d (%s, issued %s, net premium %s)' % (
                other.source_row_number,
                other.resolved_partner.name if other.resolved_partner else '?',
                other.issue_date, other.net_premium))
    for p in by_policy.get(key, ()):
        if p.partner_id != row.resolved_partner_id:
            found.append('policy %s (%s, issued %s, net premium %s)' % (
                p.pk, p.partner.name if p.partner else '?',
                p.issue_date, p.net_premium))
    return found[:3]


def _refresh_twin_notes(batch):
    """Put the same-number NOTE on every VALID row of `batch` that has a
    twin, and clear a stale one. Returns the pks of the rows changed. Runs
    AFTER the classification loop, so every row can see every other row -
    which is what makes it the same on staging and on re-validation (a
    fixpoint: the second pass with nothing changed writes nothing)."""
    rows = list(batch.rows
                .filter(status=models.IngestionRowStatus.VALID)
                .select_related('resolved_insurer', 'resolved_partner')
                .order_by('source_row_number', 'id'))
    insurer_ids = {r.resolved_insurer_id for r in rows}
    cycle_policies = list(
        models.Policy.objects
        .filter(ingestion_batch__cycle_month=batch.cycle_month,
                insurer_ref_id__in=insurer_ids)
        .select_related('partner')
        .order_by('pk')) if rows else []          # stable on Postgres too
    by_row, by_policy = _twin_index(rows, cycle_policies)
    changed = []
    for row in rows:
        found = _twin_descriptions(row, by_row, by_policy)
        note = ((_TWIN_NOTE % (row.policy_no, '; '.join(found)))[:500]
                if found else '')
        # Only a note is ever written or cleared here; any other reason on
        # a VALID row is not this pass's to touch.
        if row.reason == note or (row.reason and
                                  not row.reason.startswith('NOTE:')):
            continue
        row.reason = note
        row.save(update_fields=['reason'])
        changed.append(row.pk)
    return changed


# ---------------------------------------------------------------------------
# RELIST-GUARD-1 (2026-10-06): a policy listed again is not a new policy
# ---------------------------------------------------------------------------
# Finance re-lists pending policies in the next month's file. The identity
# key above is insurer + number + issue date + customer name, so a re-list
# is caught as a DUPLICATE only when all four agree - and two things break
# that quietly: a layout that maps the customer column when the earlier
# load did not (a blank name against a real one), and a re-list whose date
# moved. On the first real second-month file 40 of 190 rows were July
# policies and none was called a duplicate; 8 were payable in both months
# (Rs 29,782.69 twice).
#
# So: a row whose insurer + number already belongs to a policy of the SAME
# partner is HELD unless the two are PROVABLY different policies -
#   - issue dates at least RELIST_RENEWAL_GAP_DAYS apart (a renewal is the
#     same number in a new period), or
#   - finance's recorded word on the earlier policy that they are two
#     (policy_facts.CARRY_DISTINCT, one audited act).
# RELIST-GUARD-3 (2026-10-14): two different NAMED customers used to be a
# third proof (the 2026-07-15 amendment: real numbers collide across
# customers). It is not one any more: a customer RESPELT between two
# listings ('Amar Goenka' / 'Amar Goyenka') read as two named customers and
# loaded - one policy priced twice (normalize.policy_dedup_key names that
# trade-off). A real second policy on the same number is freed the same way
# as every other: finance's recorded word. Measured before the change: no
# layout in use maps the customer column, so no real row moves.
# A policy an approver REJECTED holds nothing (its corrected re-list is the
# way back in). If this guard is wrong it HOLDS a row a person can free; the
# thing it replaces PAID a policy twice.
#
# RELIST-GUARD-2 (2026-10-07): ANOTHER PARTNER'S SAME NUMBER.
#   - In the SAME month that is the twin rule above (AUD-C3-001): both rows
#     load, each carries the NOTE, and the calculation run holds the
#     payable copy if the premiums differ. Unchanged, and not judged here.
#   - In a DIFFERENT month the twin rule cannot help: its run-site guard
#     looks at one cycle, and the earlier month may already be paid. Until
#     now such a row loaded as a new policy whenever its date or its
#     customer spelling differed from the earlier listing (an identical
#     identity was already an "Identity conflict" hold at step 3b) - one
#     policy, priced for one partner in July and another in August. It is
#     now HELD here, on the same three proofs of difference as above, with
#     the sentence naming both partners.
# Measured on the real August file before building: 0 of its rows re-list a
# July policy under another partner - this closes a door nobody has yet
# walked through.

# A health or motor policy runs a year; a re-list arrives within weeks. The
# gap is deliberately generous to the HOLD side - a mid-term second policy
# on one number is rare, and one recorded fact frees it.
RELIST_RENEWAL_GAP_DAYS = 300

# Kept SHORT on purpose: a row reason is stored in 500 characters, and the
# way out at the end of this sentence must never be the part that is cut.
_RELISTED = (
    'RELIST-GUARD-1: policy %s is already in Concord on the %s sheet (%s, '
    'issued %s, net premium %s). Listed again here%s - loading it would '
    'price one policy twice. Same policy: nothing to do, that sheet pays '
    'it. A different policy: record carry_distinct on the earlier one '
    '(confirm_policy_fact.py), then re-check this batch.')
_RELISTED_PARTNER_CHARS = 40
_RELISTED_OTHER = (
    'RELIST-GUARD-2: policy %s is already in Concord on the %s sheet under '
    'another partner (%s, issued %s, net premium %s). This row lists it '
    'under %s - loading it would pay one policy to two partners. A '
    'different policy: record carry_distinct on the earlier one '
    '(confirm_policy_fact.py), then re-check this batch.')


def _relisted_policy(insurer, partner, fields, cycle_month=None):
    """The earlier Policy that this row lists again - the SAME partner's in
    any month, or (RELIST-GUARD-2) ANOTHER partner's in a DIFFERENT month -
    or None when no policy carries its number or every one that does is
    provably a different policy. An exact identity match never reaches
    here (step 3b took it). Another partner's copy in the SAME month is
    left to the twin rule, and so is every other-partner copy when the
    caller names no month."""
    prefix = normalize.policy_number_prefix(insurer.canonical_name,
                                            fields['policy_no'])
    cand_date = fields['issue_date']
    this_month = _month_of(cycle_month)
    for policy in (models.Policy.objects
                   .filter(dedup_key__startswith=prefix)
                   .select_related('ingestion_batch', 'partner')
                   .order_by('id')):
        if policy.partner_id != partner.id:
            batch = policy.ingestion_batch
            their_month = batch.cycle_month if batch is not None else None
            if (this_month is None or their_month is None
                    or (their_month.year, their_month.month)
                    == (this_month.year, this_month.month)):
                continue
        if policy_facts.carry_distinct(policy):
            continue
        if models.CommissionRecord.objects.filter(
                policy=policy,
                status=models.CommissionStatus.REJECTED).exists():
            continue
        if (policy.issue_date and cand_date
                and abs((cand_date - policy.issue_date).days)
                >= RELIST_RENEWAL_GAP_DAYS):
            continue
        return policy
    return None


def _relisted_reason(policy, fields, partner=None):
    batch = policy.ingestion_batch
    month = (batch.cycle_month.strftime('%B %Y')
             if batch is not None and batch.cycle_month else 'an earlier')
    if partner is not None and policy.partner_id != partner.id:
        return (_RELISTED_OTHER % (
            policy.policy_no, month,
            (policy.partner.name if policy.partner_id
             else 'no partner')[:_RELISTED_PARTNER_CHARS],
            policy.issue_date.isoformat() if policy.issue_date else 'undated',
            policy.net_premium,
            partner.name[:_RELISTED_PARTNER_CHARS]))[:500]
    differs = []
    if policy.issue_date != fields['issue_date']:
        differs.append('a new issue date')
    earlier = normalize.normalize_name(policy.customer_name)
    later = normalize.normalize_name(fields['customer_name'])
    if earlier != later:
        differs.append('a customer name the earlier load left blank'
                       if not earlier else
                       'no customer name' if not later else
                       'another customer spelling')
    partner = policy.partner.name if policy.partner_id else 'no partner'
    return (_RELISTED % (
        policy.policy_no, month, partner[:_RELISTED_PARTNER_CHARS],
        policy.issue_date.isoformat() if policy.issue_date else 'undated',
        policy.net_premium,
        (' with ' + ' and '.join(differs)) if differs else ''))[:500]


# RELIST-GUARD-3 (2026-10-14): the same number TWICE IN ONE FILE. Step 3a
# compares whole identities (insurer + number + date + customer) and the
# re-list check above only looks at policies already loaded - so two rows
# of one file with one number and one partner, differing in the date or
# the customer spelling, both loaded and both priced. The later row is now
# held unless the dates are a renewal apart. Measured before the change:
# no such pair in the July or the August file.
_LISTED_TWICE = (
    'LISTED-TWICE: policy %s is listed twice in this file for %s (row %d '
    'has it too, with a different date or customer). Loading both would '
    'price one policy twice. Same policy: nothing to do, row %d loads it. '
    'Two policies: after consolidating, upload this row in a new file and '
    'press Two different policies there.')


def _listed_twice_here(insurer, partner, fields, seen_keys):
    """The source row number of an earlier VALID row of THIS file with the
    same insurer + number and the same partner, under another identity -
    or None. seen_keys holds the file's VALID rows by dedup_key; the key
    carries the issue date in its third part."""
    prefix = normalize.policy_number_prefix(insurer.canonical_name,
                                            fields['policy_no'])
    for key, (row_number, sig, _unmapped) in seen_keys.items():
        if not key.startswith(prefix) or sig[0] != partner.id:
            continue
        theirs = key[len(prefix):].split('|', 1)[0]
        mine = fields['issue_date']
        if theirs and mine:
            gap = abs((mine - date.fromisoformat(theirs)).days)
            if gap >= RELIST_RENEWAL_GAP_DAYS:
                continue
        return row_number
    return None


# ---------------------------------------------------------------------------
# UPLOAD-MONTH-GUARD-1 (2026-10-06): a policy issued after the month ended is
# not that month's business
# ---------------------------------------------------------------------------
# The Business Closure screen opens on a fixed month, and an upload is
# stamped with whatever month the selector shows. On 2026-10-06 finance
# loaded the August testing file with the selector still on July: 152
# policies, every one issued in August, were consolidated INTO JULY. Every
# payout surface scopes on the month alone, so the next July calculation
# would have priced them as July business; and de-dup is global, so the
# same file under August came back all duplicates - no way out on screen.
#
# So: a row whose issue date falls AFTER the last day of the month the
# upload is for is HELD, saying which month it belongs to. An EARLIER date
# is not judged - business is reported late and pending policies are listed
# again (RELIST-GUARD-1 owns those) - and a blank date proves nothing.
# Measured on the real July book: 0 of its rows are dated later (169 in the
# month, 21 earlier); 306 of the misfiled upload's 350 are.
#
# It sits AFTER master resolution, so a row waiting on an unknown name still
# says so (and stays in the onboarding rollup), and BEFORE the identity
# check, so nothing dated in a later month can be called VALID - or stand in
# as the "existing" copy of itself. Re-check runs the same body: resolving a
# name frees the row only as far as this hold.
#
# The way out is the month the date says: a whole misfiled file is uploaded
# again under its own month; ONE stray row (the real August file carries six
# in-house rows dated 1 September) is loaded with the next month's file,
# which is where finance lists pending policies anyway. The sentence has to
# be right for both, so it does not say "this file".
_LATER_MONTH = (
    'UPLOAD-MONTH-GUARD-1: issued %s, after %s ended - not %s business. If '
    'the date is right, load this row under %s (the month is chosen at the '
    'top of the screen). If the date is wrong, correct it in the file and '
    'upload again. Nothing from this row is loaded.')


def _month_of(value):
    """A batch's month as a date. A batch built in memory with an ISO
    string (the ingest_workbook command, a script) keeps the string until
    it is re-read - Django coerces on load, not on create - and the guard
    must read it the same way rather than fail the whole upload."""
    if isinstance(value, str):
        return date.fromisoformat(value[:10])
    return value


def issued_after_month(issue_date, cycle_month):
    """True when the policy was issued after the month an upload is for
    ended. A missing date, or a batch with no month, proves nothing."""
    cycle_month = _month_of(cycle_month)
    return (issue_date is not None and cycle_month is not None
            and (issue_date.year, issue_date.month)
            > (cycle_month.year, cycle_month.month))


def _later_month_reason(issue_date, cycle_month):
    theirs = _month_of(cycle_month).strftime('%B %Y')
    return (_LATER_MONTH % (
        '%d %s' % (issue_date.day, issue_date.strftime('%B %Y')), theirs,
        theirs, issue_date.strftime('%B %Y')))[:500]


def _resolve_and_dedup(fields, seen_keys, make, raw=None, template=None,
                       cycle_month=None):
    """Steps 2-4 of row classification: resolve insurer + partner against the
    masters, then de-duplicate on the business identity. `make(status,
    reason, **extra)` builds the result - the _classify_row `out` closure at
    staging, a plain dict factory at re-validation (revalidate_batch). ONE
    body for both paths, so an onboarded master frees a HELD row through
    exactly the semantics (and reason wording) staging applied.

    s107 follow-on 45: `raw` + `template` let an 'identical' pair that
    differs in a column no layout maps be HELD instead of DUPLICATE (in the
    batch: the columns this layout does not map; against an existing policy:
    the columns NEITHER layout maps). Optional: a caller that passes neither
    gets the pre-45 semantics exactly. The same-number NOTE is not written
    here - _refresh_twin_notes puts it on the VALID rows after the loop."""
    mapped_here = _mapped_headers(template) if template is not None else None
    cand_unmapped = (_unmapped_cells(raw, mapped_here)
                     if (raw is not None and mapped_here is not None) else None)
    # 2. Resolve insurer + partner against the masters (HELD if unresolved).
    insurer = resolve_insurer(fields['insurer_raw'])
    if insurer is None:
        return make(models.IngestionRowStatus.HELD,
                    'Unresolved insurer %r - add it to the insurer master or '
                    'an alias, then re-ingest.' % fields['insurer_raw'])
    partner = resolve_partner(fields['partner_raw'])
    if partner is None:
        if inhouse_entities.is_in_house(fields['partner_raw']):
            return make(models.IngestionRowStatus.HELD,
                        IN_HOUSE_REASON % (inhouse_entities.matched_entity(
                            fields['partner_raw']) or fields['partner_raw']),
                        resolved_insurer=insurer)
        return make(models.IngestionRowStatus.HELD,
                    'Unresolved partner %r - add it to the partner master or '
                    'an alias, then re-ingest.' % fields['partner_raw'],
                    resolved_insurer=insurer)

    # 3. De-duplication identity (GAP-S2a + DR-4): canonical insurer +
    #    policy_no + issue_date + customer name. Renewals differ by date,
    #    and a different CUSTOMER on the same number/date is a DISTINCT
    #    policy (the 2026-07-15 amendment: real numbers collide across
    #    customers) -> distinct key -> allowed.
    dedup_key = normalize.policy_dedup_key(
        insurer.canonical_name, fields['policy_no'], fields['issue_date'],
        fields['customer_name'])

    # 2b. UPLOAD-MONTH-GUARD-1: issued after the month this upload is for.
    if issued_after_month(fields['issue_date'], cycle_month):
        return make(models.IngestionRowStatus.HELD,
                    _later_month_reason(fields['issue_date'], cycle_month),
                    resolved_insurer=insurer, resolved_partner=partner,
                    dedup_key=dedup_key)

    cand_sig = _content_sig(partner.id, fields)

    # 3a. Same identity as an earlier row in THIS batch. Identical content ->
    #     DUPLICATE (benign); ANY difference -> HELD conflict (surfaced, never
    #     swallowed as a duplicate).
    if dedup_key in seen_keys:
        prev_row, prev_sig, prev_unmapped = seen_keys[dedup_key]
        if cand_sig == prev_sig:
            differing = _unmapped_diff(prev_unmapped, cand_unmapped)
            if differing:
                return make(models.IngestionRowStatus.HELD,
                            (_UNMAPPED_CONFLICT
                             % ('row %d in this batch' % prev_row,
                                ', '.join(differing)))[:500],
                            resolved_insurer=insurer,
                            resolved_partner=partner, dedup_key=dedup_key)
            return make(models.IngestionRowStatus.DUPLICATE,
                        'Duplicate of row %d in this batch (identical).'
                        % prev_row,
                        resolved_insurer=insurer, resolved_partner=partner,
                        dedup_key=dedup_key)
        return make(models.IngestionRowStatus.HELD,
                    'Identity conflict with row %d in this batch - same '
                    'insurer/number/date/customer, different values.' % prev_row,
                    resolved_insurer=insurer, resolved_partner=partner,
                    dedup_key=dedup_key)

    # 3b. Same identity as an already-consolidated Policy.
    existing = models.Policy.objects.filter(dedup_key=dedup_key).first()
    if existing is not None:
        if _same_policy(existing, cand_sig):
            differing = []
            if cand_unmapped is not None:
                prev_raw, prev_template = _policy_staged_raw(existing)
                if prev_raw is not None:
                    mapped_both = mapped_here | _mapped_headers(prev_template)
                    differing = _unmapped_diff(
                        _unmapped_cells(prev_raw, mapped_both),
                        _unmapped_cells(raw, mapped_both))
            if differing:
                return make(models.IngestionRowStatus.HELD,
                            (_UNMAPPED_CONFLICT
                             % ('existing policy %s' % existing.policy_no,
                                ', '.join(differing)))[:500],
                            resolved_insurer=insurer,
                            resolved_partner=partner, dedup_key=dedup_key)
            return make(models.IngestionRowStatus.DUPLICATE,
                        'Duplicate of existing policy %s (identical).'
                        % existing.policy_no,
                        resolved_insurer=insurer, resolved_partner=partner,
                        dedup_key=dedup_key)
        return make(models.IngestionRowStatus.HELD,
                    'Identity conflict: policy %s already exists with the same '
                    'insurer/number/date/customer but different values - '
                    'resolve before consolidating.' % existing.policy_no,
                    resolved_insurer=insurer, resolved_partner=partner,
                    dedup_key=dedup_key)

    # 3c. RELIST-GUARD-1 / -2: not the same identity - but the same NUMBER,
    #     under the same partner (any month) or another partner (a different
    #     month), and nothing proves it is a different policy.
    relisted = _relisted_policy(insurer, partner, fields,
                                cycle_month=cycle_month)
    if relisted is not None:
        return make(models.IngestionRowStatus.HELD,
                    _relisted_reason(relisted, fields, partner),
                    resolved_insurer=insurer, resolved_partner=partner,
                    dedup_key=dedup_key)

    # 3d. RELIST-GUARD-3: the same number twice in THIS file for one partner.
    twin_row = _listed_twice_here(insurer, partner, fields, seen_keys)
    if twin_row is not None:
        return make(models.IngestionRowStatus.HELD,
                    (_LISTED_TWICE % (fields['policy_no'],
                                      partner.name[:_RELISTED_PARTNER_CHARS],
                                      twin_row, twin_row))[:500],
                    resolved_insurer=insurer, resolved_partner=partner,
                    dedup_key=dedup_key)

    # 4. Clean, unique, resolved -> VALID. (The same-number NOTE, when one
    #    applies, is put on the row by _refresh_twin_notes after the loop.)
    return make(models.IngestionRowStatus.VALID, '',
                resolved_insurer=insurer, resolved_partner=partner,
                dedup_key=dedup_key)


def _sig_money(value):
    """A money Decimal normalised to the PAISE resolution the 2dp DB columns
    store, for SIGNATURE COMPARISON only. s107 follow-on 45: ROUND_HALF_UP,
    the ONE mode this module rounds in (D-06, _store_money). By construction
    this is now the identity on both sides - a fresh value has passed
    _store_money before any signature is built, and a stored value is 2dp
    (Postgres by type; SQLite after the 0037 sweep) - so the mode here
    cannot change a verdict; it is aligned so the module carries one mode,
    not as a belt (the second refuter round proved it inert). A legacy
    SQLite row the sweep has not reached is read HALF_EVEN by the converter
    and a fresh HALF_UP store of the same .xx5 cell reads as a one-paisa
    conflict (HELD) until migrate runs. The original reasoning follows. Why:
    the sig tuples compare values from BOTH representations - freshly parsed
    full-precision Decimals and DB round-trips already quantized to 2dp.
    Unnormalised, a sub-paise artifact (a float-noise 11800.000000001, a
    3-decimal converted amount) manufactured a PHANTOM identity conflict
    against the stored Policy - a "difference" the columns cannot store, so
    consolidating would produce byte-identical data - and broke
    revalidate_batch's idempotency (the stored row reads back quantized, so
    a no-change re-run flipped the verdict). Nothing stored changes here;
    this normalises the COMPARISON, never the value."""
    if value is None:
        return None
    return value.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


def _content_sig(partner_id, fields):
    """The consolidatable content of a row. Two rows with the SAME identity
    (dedup_key) are a DUPLICATE only if ALL of this matches; any storable
    difference is a CONFLICT (surfaced, never silently swallowed) - money
    fields compare at the paise resolution the columns store (_sig_money),
    so an unstorable sub-paise artifact is not a difference. The S-1
    grid-resolution fields are part of the content on purpose: two
    re-uploads differing only in vehicle type / PPT / a variant
    discriminator are a conflict a human resolves, never a silent
    first-wins. (U-1: ditto the A1 output-contract columns - a re-upload
    changing OD/TP/GST or a remark is a conflict.) customer_name stays in
    the sig even though DR-4 folded it into the KEY: only case/whitespace
    respellings of the name can share a key, and such a difference in the
    stored PII is still a surfaced conflict (a human picks the casing),
    never a silent first-wins. s101: product_attributes compare through
    client_attributes() - a platform-authored `concord:` key is our note on
    the policy, not the client's row, and must not turn a duplicate upload
    into a conflict."""
    return (partner_id, fields['product'], fields['segment'] or '',
            fields['plan_type'] or '', _sig_money(fields['net_premium']),
            _sig_money(fields['sum_insured']), fields['vehicle_type'] or '',
            fields['ppt'], client_attributes(fields['product_attributes']),
            _sig_money(fields['od_amount']), _sig_money(fields['tp_amount']),
            _sig_money(fields['gst_amount']),
            fields['customer_name'] or '', fields['login_date'],
            fields['ncb'] or '', fields['pt'], fields['lead_status'] or '',
            fields['remark'] or '')


def _policy_sig(policy):
    """_content_sig computed from a persisted Policy (same tuple order +
    the same _sig_money normalisation, so a DB round-trip compares equal
    to the parse it came from)."""
    return (policy.partner_id, policy.product, policy.segment or '',
            policy.plan_type or '', _sig_money(policy.net_premium),
            _sig_money(policy.sum_insured),
            policy.vehicle_type or '', policy.ppt,
            client_attributes(policy.product_attributes),
            _sig_money(policy.od_amount), _sig_money(policy.tp_amount),
            _sig_money(policy.gst_amount),
            policy.customer_name or '', policy.login_date,
            policy.ncb or '', policy.pt, policy.lead_status or '',
            policy.remark or '')


def _row_sig(row):
    """_content_sig computed from a staged IngestionRow (same tuple order +
    _sig_money normalisation). A row links its partner via resolved_partner,
    not partner."""
    return (row.resolved_partner_id, row.product, row.segment or '',
            row.plan_type or '', _sig_money(row.net_premium),
            _sig_money(row.sum_insured),
            row.vehicle_type or '', row.ppt,
            client_attributes(row.product_attributes),
            _sig_money(row.od_amount), _sig_money(row.tp_amount),
            _sig_money(row.gst_amount),
            row.customer_name or '', row.login_date,
            row.ncb or '', row.pt, row.lead_status or '',
            row.remark or '')


def _same_policy(policy, cand_sig):
    """DUPLICATE vs CONFLICT against an existing Policy (identity already
    matched via dedup_key): identical on every consolidatable field."""
    return _policy_sig(policy) == cand_sig


@transaction.atomic
def stage_batch(batch, parsed_rows):
    """Classify every parsed row into an IngestionRow and mark the batch
    VALIDATED. Idempotent per call: clears any prior rows first so re-staging
    a batch is well-defined."""
    batch.rows.all().delete()
    seen_keys = {}
    created = []
    template = batch.source_template
    mapped = _mapped_headers(template)
    # The layout this batch is staged with, remembered: re-validation under
    # an edited layout is refused (its parsed fields would be stale).
    batch.layout_snapshot = (dict(template.column_map or {})
                             if template is not None else {})
    for source_row_number, raw in parsed_rows:
        result = _classify_row(raw, template, seen_keys,
                               cycle_month=batch.cycle_month)
        jraw = _jsonable_raw(raw)
        row = models.IngestionRow.objects.create(
            batch=batch,
            source_row_number=source_row_number,
            raw=jraw,
            **result)
        created.append(row)
        if row.status == models.IngestionRowStatus.VALID:
            seen_keys[row.dedup_key] = (source_row_number, _row_sig(row),
                                        _unmapped_cells(jraw, mapped))
    # s107 follow-on 45: the same-number NOTE, in one pass over the finished
    # batch (so both rows of a pair carry it, and re-validation reproduces it).
    _refresh_twin_notes(batch)
    batch.status = models.IngestionBatchStatus.VALIDATED
    batch.save(update_fields=['status', 'layout_snapshot', 'updated_at'])
    # U-2 audit coverage: the batch's arrival + validation outcome is a
    # compliance event (who brought which file in, and what it staged to).
    models.AuditLog.objects.create(
        actor=batch.uploaded_by, action='ingestion_batch_staged',
        entity_type='IngestionBatch', entity_id=str(batch.pk),
        before_values=None,
        after_values={
            'cycle_month': str(batch.cycle_month),
            'source': batch.source,
            'template': (batch.source_template.name
                         if batch.source_template else None),
            'original_filename': batch.original_filename,
            'counts': batch.counts(),
        })
    return created


# ---------------------------------------------------------------------------
# Unresolved-master rollup (a READ projection over the staged rows)
# ---------------------------------------------------------------------------

def unresolved_masters(batch):
    """The batch's HELD rows rolled up into the two ONBOARDING lists: which
    insurer spellings, and which partner spellings, the masters do not know -
    each with the number of rows waiting on it.

    Why this lives server-side, next to _classify_row: the classification is
    the FK pattern that function sets (an insurer hold leaves BOTH FKs null; a
    partner hold carries resolved_insurer and leaves resolved_partner null; an
    identity conflict carries both). A client rederiving that from the row
    payload would silently drift the day the branches change. The UI WORDS
    these numbers, it never recomputes them.

    Motivating incident (2026-07-30): a real 384-row upload produced 57
    near-identical issue cards - one per distinct spelling - which read as
    "the file is broken" instead of "these 30 insurers and 49 partners are
    not onboarded yet". See docs/UPLOAD_DIAGNOSIS_2026-07-30.md.
    """
    insurers = {}
    partners = {}
    in_house = {}
    rows = (batch.rows
            .filter(status=models.IngestionRowStatus.HELD)
            .values_list('insurer_raw', 'partner_raw',
                         'resolved_insurer_id', 'resolved_partner_id'))
    for insurer_raw, partner_raw, insurer_id, partner_id in rows:
        if insurer_id is None:
            # The insurer branch fires FIRST, so this row is held on the
            # insurer regardless of what the partner column says.
            name = (insurer_raw or '').strip()
            if name:
                insurers[name] = insurers.get(name, 0) + 1
        elif partner_id is None:
            name = (partner_raw or '').strip()
            # IN-HOUSE-TAG-1: BeyondSure's own business is not a name the
            # master is missing - it is listed apart, never offered a map.
            target = (in_house if inhouse_entities.is_in_house(name)
                      else partners)
            if name:
                target[name] = target.get(name, 0) + 1
        # both set = an identity conflict; not a master-onboarding problem,
        # so it stays in the per-reason issue list and out of these rollups.

    def listed(counter):
        return [{'name': n, 'rows': c}
                for n, c in sorted(counter.items(),
                                   key=lambda kv: (-kv[1], kv[0]))]

    return {'insurers': listed(insurers), 'partners': listed(partners),
            'in_house': [dict(e, entity=inhouse_entities.matched_entity(
                e['name'])) for e in listed(in_house)]}


def is_in_house_row(row):
    """IN-HOUSE-TAG-1: True for a staged row held ONLY because its partner
    is BeyondSure's own business - insurer resolved, partner not, and the
    spelling one of inhouse_entities'. The screen tags it In-house."""
    return (row.status == models.IngestionRowStatus.HELD
            and row.resolved_insurer_id is not None
            and row.resolved_partner_id is None
            and inhouse_entities.is_in_house(row.partner_raw))


def in_house_row_count(batch):
    """How many of the batch's held rows are in-house (is_in_house_row)."""
    names = (batch.rows
             .filter(status=models.IngestionRowStatus.HELD,
                     resolved_insurer__isnull=False,
                     resolved_partner__isnull=True)
             .values_list('partner_raw', flat=True))
    return sum(1 for n in names if inhouse_entities.is_in_house(n))


def month_check(batch):
    """How the batch's dated rows sit against the month it was uploaded for
    (UPLOAD-MONTH-GUARD-1) - a READ projection over the staged rows, of
    every status. `later` rows are the ones the guard holds; `later_months`
    says which month they belong to, so the screen can name it. A batch
    with nothing in its own month and everything earlier is not held (late
    business is real) - the screen says so and a person decides. The screen
    WORDS these numbers, it never re-reads a date."""
    cycle = _month_of(batch.cycle_month)
    out = {'in_month': 0, 'earlier': 0, 'later': 0, 'undated': 0}
    later = {}
    for issue_date in batch.rows.values_list('issue_date', flat=True):
        if issue_date is None or cycle is None:
            out['undated'] += 1
        elif issued_after_month(issue_date, cycle):
            out['later'] += 1
            key = issue_date.replace(day=1).isoformat()
            later[key] = later.get(key, 0) + 1
        elif (issue_date.year, issue_date.month) == (cycle.year, cycle.month):
            out['in_month'] += 1
        else:
            out['earlier'] += 1
    out['later_months'] = [{'month': m, 'rows': n}
                           for m, n in sorted(later.items())]
    return out


# ---------------------------------------------------------------------------
# Re-validate staged rows in place (master-onboarding task 3): the second
# half of the resolve-and-recheck loop. The held-row reason says "add it to
# the master or an alias, then re-ingest" - this IS the re-ingest, without a
# re-upload: IngestionRow retains raw + every parsed field, so only the
# RESOLUTION + de-dup step re-runs. Parsed values are never re-derived (the
# staged fields are the truth of what was parsed; the workbook is gone).
# ---------------------------------------------------------------------------

def _staged_fields(row):
    """The _classify_row `fields` view of a STORED staged row: the parsed
    values exactly as staged - read back, never re-derived from `raw`."""
    return dict(
        policy_no=row.policy_no, product=row.product, segment=row.segment,
        plan_type=row.plan_type, insurer_raw=row.insurer_raw,
        partner_raw=row.partner_raw, net_premium=row.net_premium,
        sum_insured=row.sum_insured, issue_date=row.issue_date,
        vehicle_type=row.vehicle_type, ppt=row.ppt,
        od_amount=row.od_amount, tp_amount=row.tp_amount,
        gst_amount=row.gst_amount, customer_name=row.customer_name,
        login_date=row.login_date, ncb=row.ncb, pt=row.pt,
        lead_status=row.lead_status, remark=row.remark,
        product_attributes=row.product_attributes or {})


@transaction.atomic
def revalidate_batch(batch, actor=None):
    """Re-run resolution + de-dup classification over the batch's staged
    rows, in place, and return the outcome summary. Audited per run.

    Contracts (docs/SPRINT_MASTER_ONBOARDING_PLAN.md task 3):
      - A VALIDATED batch re-checks its VALID / HELD / DUPLICATE rows.
      - A CONSOLIDATED batch re-checks ONLY the rows that never became a
        policy - HELD, and VALID left by an earlier re-check (RECHECK-
        AFTER-1, 2026-10-26: September was consolidated before its names
        were mapped, and the held rows had no way in but a re-upload).
        CONSOLIDATED rows are never touched - they are Policy records;
        DUPLICATE rows stay as they are. Rows freed here are promoted by a
        second Consolidate of the same batch.
      - ERROR rows are NOT re-run: they are broken source data (blank
        policy number, unrecognised product) - resolving a NAME cannot
        repair them, and re-validation must never quietly promote them.
      - Idempotent: with no master change, every row re-classifies to the
        same status/reason (the shared _resolve_and_dedup body), so
        `changed` is 0 and nothing is written to any row.
      - The audit row records the before -> after status counts; each RUN
        is audited (the re-check is itself a compliance-relevant act on
        the front-door dataset, even when it changes nothing).
    """
    if batch.status == models.IngestionBatchStatus.CONSOLIDATED:
        recheck = (models.IngestionRowStatus.VALID,
                   models.IngestionRowStatus.HELD)
    elif batch.status == models.IngestionBatchStatus.VALIDATED:
        recheck = (models.IngestionRowStatus.VALID,
                   models.IngestionRowStatus.HELD,
                   models.IngestionRowStatus.DUPLICATE)
    else:
        raise ValueError(
            'Batch %s is %s - only a staged or consolidated batch has rows '
            'to re-check.' % (batch.pk, batch.status))

    def factory(status, reason='', resolved_insurer=None,
                resolved_partner=None, dedup_key=''):
        return dict(status=status, reason=reason,
                    resolved_insurer=resolved_insurer,
                    resolved_partner=resolved_partner, dedup_key=dedup_key)

    template = batch.source_template
    if (batch.layout_snapshot and template is not None
            and batch.layout_snapshot != (template.column_map or {})):
        raise ValueError(_LAYOUT_CHANGED % (batch.pk, template.name))
    before_counts = batch.counts()
    seen_keys = {}
    transitions = {}
    changed_ids = set()
    mapped = _mapped_headers(template)
    for staged in batch.rows.order_by('source_row_number', 'id'):
        if staged.status not in recheck:
            continue
        fields = _staged_fields(staged)
        result = _resolve_and_dedup(fields, seen_keys, factory,
                                    raw=staged.raw, template=template,
                                    cycle_month=batch.cycle_month)
        if result['status'] == models.IngestionRowStatus.VALID:
            # A VALID row keeps the NOTE it carries through this pass; the
            # refresh below re-derives it against the finished batch.
            if not result['reason'] and staged.reason.startswith('NOTE:'):
                result['reason'] = staged.reason
            # Mirror stage_batch: only VALID rows join the in-batch de-dup
            # index, so a later identical row lands DUPLICATE, a differing
            # one a HELD conflict - exactly as at staging.
            seen_keys[result['dedup_key']] = (
                staged.source_row_number,
                _content_sig(result['resolved_partner'].pk, fields),
                _unmapped_cells(staged.raw, mapped))
        new_values = (result['status'], result['reason'],
                      result['resolved_insurer'].pk
                      if result['resolved_insurer'] else None,
                      result['resolved_partner'].pk
                      if result['resolved_partner'] else None,
                      result['dedup_key'])
        old_values = (staged.status, staged.reason,
                      staged.resolved_insurer_id, staged.resolved_partner_id,
                      staged.dedup_key)
        if new_values == old_values:
            continue
        if result['status'] != staged.status:
            key = '%s->%s' % (staged.status, result['status'])
            transitions[key] = transitions.get(key, 0) + 1
        staged.status = result['status']
        staged.reason = result['reason']
        staged.resolved_insurer = result['resolved_insurer']
        staged.resolved_partner = result['resolved_partner']
        staged.dedup_key = result['dedup_key']
        staged.save(update_fields=['status', 'reason', 'resolved_insurer',
                                   'resolved_partner', 'dedup_key'])
        changed_ids.add(staged.pk)

    # s107 follow-on 45: the same-number NOTEs, re-derived against the
    # re-classified batch (a row that became VALID in this pass is now
    # visible to its twin; a note that no longer applies is cleared).
    # `changed` counts ROWS, not writes: a row re-classified above and then
    # noted here is one changed row.
    changed_ids.update(_refresh_twin_notes(batch))
    changed = len(changed_ids)
    if changed:
        batch.save(update_fields=['updated_at'])
    after_counts = batch.counts()
    models.AuditLog.objects.create(
        actor=actor, action='ingestion_batch_revalidated',
        entity_type='IngestionBatch', entity_id=str(batch.pk),
        before_values={'counts': before_counts},
        after_values={'counts': after_counts, 'changed': changed,
                      'transitions': transitions})
    return {'changed': changed, 'transitions': transitions,
            'before_counts': before_counts, 'after_counts': after_counts}


# ---------------------------------------------------------------------------
# RELIST-CONFIRM-1 (2026-10-07): the SCREEN route out of the re-list hold
# ---------------------------------------------------------------------------
# RELIST-GUARD-1 / -2 hold a row whose number is already in Concord. When
# the two really are different policies - a second policy on one number, a
# monthly instalment listed every month, a policy that moved partner - the
# way out is finance's recorded word on the EARLIER policy
# (policy_facts.CARRY_DISTINCT). Until today that word could only be
# recorded by a developer command, so every such row waited for one. This
# puts the same act on the held row: Finance / Admin, a reason required,
# the one audited writer, and a re-check of the batch straight after.
#
# It frees a row to be PRICED, so it is the money tier's act, never the
# closure tier's: the person who uploaded the file does not also decide
# that its repeated number is a new policy.
DISTINCT_ROLES = (models.Role.FINANCE, models.Role.ADMIN)
_RELIST_PREFIX = 'RELIST-GUARD'


def can_confirm_distinct(user):
    """True if `user` may confirm that a held re-list is a different
    policy."""
    return bool(getattr(user, 'is_authenticated', False)
                and getattr(user, 'role', None) in DISTINCT_ROLES)


def _relisted_against(row):
    """The earlier Policy a staged row is held against by the re-list
    guard RIGHT NOW, or None (not such a row, or nothing holds it any
    more). The same lookup the guard itself runs - never a second one."""
    if (row.status != models.IngestionRowStatus.HELD
            or not (row.reason or '').startswith(_RELIST_PREFIX)
            or row.resolved_insurer_id is None
            or row.resolved_partner_id is None):
        return None
    return _relisted_policy(row.resolved_insurer, row.resolved_partner,
                            _staged_fields(row),
                            cycle_month=row.batch.cycle_month)


def relisted_rows(batch):
    """The batch's rows held as 'listed again', each with the earlier
    policy it is held against - a READ projection for the screen, which
    shows the two side by side and never re-derives the match."""
    if batch.status not in (models.IngestionBatchStatus.VALIDATED,
                            models.IngestionBatchStatus.CONSOLIDATED):
        return []
    out = []
    rows = (batch.rows
            .filter(status=models.IngestionRowStatus.HELD,
                    reason__startswith=_RELIST_PREFIX)
            .select_related('resolved_insurer', 'resolved_partner', 'batch')
            .order_by('source_row_number', 'id'))
    for row in rows:
        earlier = _relisted_against(row)
        if earlier is None:
            continue
        their = earlier.ingestion_batch
        record = models.CommissionRecord.objects.filter(
            policy=earlier).first()
        out.append({
            'row_id': row.pk,
            'source_row_number': row.source_row_number,
            'policy_no': row.policy_no,
            'partner': row.resolved_partner.name,
            'issue_date': (row.issue_date.isoformat()
                           if row.issue_date else None),
            'net_premium': (str(row.net_premium)
                            if row.net_premium is not None else None),
            'other_partner': earlier.partner_id != row.resolved_partner_id,
            'earlier': {
                'policy_id': earlier.pk,
                'policy_no': earlier.policy_no,
                'partner': (earlier.partner.name
                            if earlier.partner_id else None),
                'cycle_month': (their.cycle_month.isoformat()
                                if their is not None and their.cycle_month
                                else None),
                'issue_date': (earlier.issue_date.isoformat()
                               if earlier.issue_date else None),
                'net_premium': (str(earlier.net_premium)
                                if earlier.net_premium is not None
                                else None),
                'record_status': record.status if record else None,
            },
        })
    return out


@transaction.atomic
def confirm_distinct(row, actor, reason):
    """Record finance's word that this held row and the earlier policy it
    is held against are TWO DIFFERENT POLICIES, then re-check the batch.

    Writes policy_facts.CARRY_DISTINCT on the EARLIER policy (the one
    audited writer; the value carries who, when, the reason and which
    staged row prompted it) and calls revalidate_batch. LOUD ValueError -
    nothing written - when the batch is not staged, the row is not a
    re-list hold, no reason is given, or nothing holds the row any more.
    Returns (earlier_policy, revalidate summary)."""
    batch = row.batch
    if batch.status not in (models.IngestionBatchStatus.VALIDATED,
                            models.IngestionBatchStatus.CONSOLIDATED):
        raise ValueError(
            'Batch %s is %s - only a staged or consolidated batch has rows '
            'to confirm.' % (batch.pk, batch.status))
    if (row.status != models.IngestionRowStatus.HELD
            or not (row.reason or '').startswith(_RELIST_PREFIX)):
        raise ValueError(
            'Row %d is not held as a policy listed again - there is '
            'nothing to confirm on it.' % row.source_row_number)
    reason = (reason or '').strip()
    if not reason:
        raise ValueError(
            'Say why these are two different policies - it is kept on the '
            'earlier policy and on the audit record.')
    earlier = _relisted_against(row)
    if earlier is None:
        raise ValueError(
            'Nothing holds row %d any more - press Re-check.'
            % row.source_row_number)
    who = getattr(actor, 'username', None) or 'unknown'
    value = ('%s - confirmed on screen by %s on %s for row %d of batch %d'
             % (reason[:300], who, date.today().isoformat(),
                row.source_row_number, batch.pk))
    policy_facts.confirm(earlier, policy_facts.CARRY_DISTINCT, value, actor)
    summary = revalidate_batch(batch, actor=actor)
    return earlier, summary


# ---------------------------------------------------------------------------
# Consolidate VALID rows into Policy records (the Business-Closure dataset)
# ---------------------------------------------------------------------------

def consolidate_batch(batch, actor=None):
    """Promote every VALID staged row to a Policy (canonical insurer string,
    resolved partner, batch + insurer provenance). Each insert is guarded: a
    dedup_key collision (a race, or a duplicate that slipped staging) demotes
    the row to DUPLICATE rather than aborting the batch. Sets the batch to
    CONSOLIDATED. Idempotent: already-CONSOLIDATED rows are skipped.
    `actor` (U-2) is the user who triggered consolidation, for the audit
    row; None = system-initiated."""
    consolidated = 0
    for row in batch.rows.filter(status=models.IngestionRowStatus.VALID):
        # A resolved master removed AFTER staging (IngestionRow FKs are
        # SET_NULL, not PROTECT) would otherwise crash the create. Surface it
        # as a HELD, never crash the batch.
        if row.resolved_insurer is None or row.resolved_partner is None:
            row.status = models.IngestionRowStatus.HELD
            row.reason = ('Resolved insurer/partner master was removed after '
                          'staging - re-stage this batch.')
            row.save(update_fields=['status', 'reason'])
            continue
        # RELIST-GUARD-3 (2026-10-14): staging only saw the policies loaded
        # THEN. Two uploads of one month staged before either consolidates
        # each read the other's policy as absent - and both loaded. The
        # re-list check runs again here, against what is loaded now.
        fields = _staged_fields(row)
        relisted = _relisted_policy(row.resolved_insurer,
                                    row.resolved_partner, fields,
                                    cycle_month=batch.cycle_month)
        # The SAME identity is the insert guard's below (a duplicate or a
        # conflict, told apart by content) - not a re-list.
        if relisted is not None and relisted.dedup_key != row.dedup_key:
            row.status = models.IngestionRowStatus.HELD
            row.reason = _relisted_reason(relisted, fields,
                                          row.resolved_partner)
            row.save(update_fields=['status', 'reason'])
            continue
        try:
            with transaction.atomic():
                policy = models.Policy.objects.create(
                    policy_no=row.policy_no,
                    partner=row.resolved_partner,
                    insurer=row.resolved_insurer.canonical_name,
                    insurer_ref=row.resolved_insurer,
                    ingestion_batch=batch,
                    product=row.product,
                    segment=row.segment,
                    plan_type=row.plan_type,
                    net_premium=row.net_premium,
                    sum_insured=row.sum_insured,
                    issue_date=row.issue_date,
                    vehicle_type=row.vehicle_type,
                    ppt=row.ppt,
                    od_amount=row.od_amount,
                    tp_amount=row.tp_amount,
                    gst_amount=row.gst_amount,
                    customer_name=row.customer_name,
                    login_date=row.login_date,
                    ncb=row.ncb,
                    pt=row.pt,
                    lead_status=row.lead_status,
                    remark=row.remark,
                    product_attributes=row.product_attributes or {},
                    source=batch.source)
        except IntegrityError:
            # dedup_key collision with a Policy that did NOT exist at stage
            # time (two batches staged before either consolidated). Re-fetch
            # and content-compare so a genuine identity CONFLICT is HELD, not
            # mislabelled a benign DUPLICATE (NO SILENT WRONG PAYOUT).
            existing = models.Policy.objects.filter(
                dedup_key=row.dedup_key).first()
            if existing is not None and _policy_sig(existing) == _row_sig(row):
                row.status = models.IngestionRowStatus.DUPLICATE
                row.reason = ('Duplicate of existing policy %s (identical); '
                              'detected at consolidation.' % existing.policy_no)
            else:
                row.status = models.IngestionRowStatus.HELD
                row.reason = ('Identity conflict detected at consolidation: an '
                              'existing policy shares this insurer/number/'
                              'date/customer with different values - resolve '
                              'before consolidating.')
            row.save(update_fields=['status', 'reason'])
            continue
        row.policy = policy
        row.status = models.IngestionRowStatus.CONSOLIDATED
        row.save(update_fields=['policy', 'status'])
        consolidated += 1
    batch.status = models.IngestionBatchStatus.CONSOLIDATED
    batch.save(update_fields=['status', 'updated_at'])
    # U-2 audit coverage: consolidation creates the Business-Closure
    # policies real money is later computed on.
    models.AuditLog.objects.create(
        actor=actor, action='ingestion_batch_consolidated',
        entity_type='IngestionBatch', entity_id=str(batch.pk),
        before_values=None,
        after_values={
            'cycle_month': str(batch.cycle_month),
            'consolidated': consolidated,
            'counts': batch.counts(),
        })
    # M8 (U-8): STAGE a business-closure success notification. STAGED only - no
    # dispatch (seam (b)). A HELD/DUPLICATE tail is surfaced as a WARNING so a
    # partial consolidation is not read as fully clean (NO SILENT WRONG PAYOUT).
    counts = batch.counts()
    unresolved = counts.get('HELD', 0) + counts.get('ERROR', 0)
    notifications.emit(
        models.NotificationKind.INGEST_CONSOLIDATED,
        'Business closure consolidated: %d polic%s for %s'
        % (consolidated, 'y' if consolidated == 1 else 'ies',
           batch.cycle_month),
        body='Batch "%s": %d consolidated, %d duplicate, %d held, %d error.'
             % (batch.original_filename or 'upload', consolidated,
                counts.get('DUPLICATE', 0), counts.get('HELD', 0),
                counts.get('ERROR', 0)),
        severity=(models.NotificationSeverity.WARNING if unresolved
                  else models.NotificationSeverity.INFO),
        entity_type='IngestionBatch', entity_id=batch.pk,
        recipient_hint='Operations', actor=actor)
    return consolidated


def ingest_workbook(batch, fileobj):
    """Convenience: parse a workbook into `batch` and stage it. Returns the
    staged rows. On a parse-level failure the batch is marked FAILED (the
    file itself is unusable) and the error re-raised for the caller to surface.
    """
    try:
        parse_notes = []
        _header, parsed = parse_workbook(fileobj, batch.source_template,
                                         notes=parse_notes)
    except Exception as exc:
        batch.status = models.IngestionBatchStatus.FAILED
        batch.notes = ('Parse failed: %s' % exc)[:500]
        batch.save(update_fields=['status', 'notes', 'updated_at'])
        # AUD-E2-003 (s107 follow-on 48): a FAILED upload used to leave the
        # compliance timeline empty - only a notification, which is a feed
        # item and not a record. What was attempted, by whom, and why it
        # failed belongs on the audit trail like every other mutation.
        models.AuditLog.objects.create(
            actor=batch.uploaded_by, action='ingestion_batch_failed',
            entity_type='IngestionBatch', entity_id=str(batch.pk),
            before_values=None,
            after_values={'status': batch.status,
                          'original_filename': batch.original_filename,
                          'cycle_month': str(batch.cycle_month),
                          'reason': batch.notes})
        # M8 (U-8): STAGE a failure notification before re-raising so the feed
        # surfaces an unusable upload (WARNING). STAGED only - no dispatch
        # (seam (b)). The row carries the exact parse error for the operator.
        notifications.emit(
            models.NotificationKind.INGEST_FAILED,
            'Business closure upload failed: %s'
            % (batch.original_filename or 'upload'),
            body=batch.notes,
            severity=models.NotificationSeverity.WARNING,
            entity_type='IngestionBatch', entity_id=batch.pk,
            recipient_hint='Operations', actor=batch.uploaded_by)
        raise
    if parse_notes:
        batch.notes = ' '.join(parse_notes)[:500]
        batch.save(update_fields=['notes', 'updated_at'])
    return stage_batch(batch, parsed)
