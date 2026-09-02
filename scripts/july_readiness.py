"""READ-ONLY: how much of the July payout book can we actually price today?

Runs the PRODUCTION rate_resolver over the real July closure sheet and reports
what would pay and what would hold, grouped by the reason. Writes NOTHING -
it builds unsaved Policy objects in memory and never calls .save().

WHY IT EXISTS
-------------
docs/SPRINT_JULY_PREP_PLAN.md sets a measured target (33 of the 60 payable
non-motor rows, after the six acts that need no client input). A target nobody
can re-derive is a claim; this makes it a check. Re-run it after every act and
paste the table - the number should climb monotonically and stop at the target.

SCOPE, and why each exclusion is legitimate
-------------------------------------------
  - IN-HOUSE rows (Tirupati / Biki Banerjee) are excluded: the client
    confirmed in writing (2026-08-11 mail items 14+15) that their own book
    carries no partner payout.
  - MOTOR rows are excluded: this script predates the s107 motor release
    (engine.py step 1), not by anything we control.
What remains is the book we are actually trying to pay.

THE STAND-IN PARTNER
--------------------
Rate resolution needs a partner only for its SLAB (resolver STEP 0). To
measure RATE readiness independently of the partner-master gap, rows whose
partner already resolves are rated against a real slabbed TYPE_1 partner.
Rows whose partner does NOT resolve are reported as such and never rated -
so the two gaps stay separate instead of masking each other.

Usage:  .venv\\Scripts\\python scripts\\july_readiness.py [path-to-xlsx]
"""
import collections
import datetime
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_BOOK = os.path.join(
    ROOT, 'client_data', 'Tanish_July_test Files.xlsx')
SHEET = 'Master Final Sheet'

# Pooja named these as BeyondSure's own book (2026-08-11 mail items 14+15).
IN_HOUSE = {'tirupati', 'biki banerjee'}

# Segment token -> ProductLine, mirroring ingestion.SEGMENT_PRODUCT_OVERRIDES
# for the two Health-* tokens. Kept local: this is a probe, not a second
# source of truth - if it disagrees with ingestion, ingestion is right.
SEGMENT_PRODUCT = {
    'health': 'HEALTH', 'sme': 'SME', 'motor': 'MOTOR',
    'health-travel': 'TRAVEL', 'health-pa': 'TRAVEL',
}

# product -> the membership table its insurer row is keyed through.
GRID_TABLE = {
    'HEALTH': 'health_rate_row',
    'SME': 'sme_insurer_category',
    'TRAVEL': 'travel_insurer_allowlist',
}

# Spellings whose ENTITY is already in the master, so an alias (act 4 of the
# prep sprint) closes them with no client input. Listed rather than fuzzy
# matched: a fuzzy match is exactly the guess this codebase refuses to make.
ALIASABLE_PARTNERS = {
    'param investopedia (pipl)', 'plantrich consultancy',
    'kalparuksha (gm finance)', 'gnc online', 'bima first (bimafirs)',
}

ATTR_COLUMN = {
    'type_of_policy': 'Type Of Policy', 'plan_sub_type': 'Plan Sub Type',
    'plan_name': 'Plan Name', 'vehicle_no': 'Vehicle No',
    'vehicle_make_model': 'Vehicle Make/Model', 'fuel_type': 'Fuel Type',
}

DATE_FORMATS = ('%d-%m-%Y', '%Y-%m-%d', '%d/%m/%Y', '%d.%m.%Y')


def _parse_date(value):
    if isinstance(value, datetime.datetime):
        return value.date()
    if isinstance(value, datetime.date):
        return value
    if value is None:
        return None
    for fmt in DATE_FORMATS:
        try:
            return datetime.datetime.strptime(str(value).strip(), fmt).date()
        except ValueError:
            continue
    return None


def _header_index(worksheet):
    """First occurrence of each header label -> column number."""
    out = {}
    for col in range(1, worksheet.max_column + 1):
        value = worksheet.cell(1, col).value
        if value is None:
            continue
        label = str(value).strip()
        out.setdefault(label, col)
    return out


def main(argv):
    book = argv[1] if len(argv) > 1 else DEFAULT_BOOK
    if not os.path.exists(book):
        print('NOT FOUND: %s' % book)
        return 2

    sys.path.insert(0, os.path.join(ROOT, 'backend'))
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'concord.settings')
    import django
    django.setup()
    import openpyxl
    from core import models, normalize
    # PRODUCTION's own number parser, imported rather than re-implemented.
    # See the sum_insured note in main() - a local isinstance() check made
    # this probe disagree with the real run on the client's real file.
    from core.ingestion import parse_decimal
    from core.rate_resolver import resolve_rate

    partner_by_key = {
        normalize.normalize_name(p.name): p
        for p in models.Partner.objects.all()}
    for alias in models.PartnerAlias.objects.select_related('partner'):
        partner_by_key.setdefault(alias.normalized_key, alias.partner)
    insurer_by_key = {
        normalize.normalize_name(i.canonical_name): i
        for i in models.Insurer.objects.all()}
    for alias in models.InsurerAlias.objects.select_related('insurer'):
        insurer_by_key.setdefault(alias.normalized_key, alias.insurer)

    grid_keys = collections.defaultdict(set)
    for entry in models.MembershipEntry.objects.select_related('table'):
        if not entry.table.is_archived:
            grid_keys[entry.table.name].add(entry.source_key)

    stand_in = None
    for partner in models.Partner.objects.filter(partner_type='TYPE_1'):
        if models.PartnerSlabAssignment.objects.filter(partner=partner).exists():
            stand_in = partner
            break
    if stand_in is None:
        print('REFUSED: no TYPE_1 partner with a slab assignment exists, so '
              'rate readiness cannot be measured independently of the slab '
              'gap. Assign a slab first, or the numbers would be a guess.')
        return 2

    workbook = openpyxl.load_workbook(book, data_only=True)
    if SHEET not in workbook.sheetnames:
        print('REFUSED: %r has no sheet %r (has: %s)'
              % (os.path.basename(book), SHEET, workbook.sheetnames))
        return 2
    sheet = workbook[SHEET]
    cols = _header_index(sheet)

    rows = counts = collections.Counter()
    money = collections.Counter()
    scope = 0

    for rnum in range(2, sheet.max_row + 1):
        if sheet.cell(rnum, cols['Policy No.']).value is None:
            continue
        partner_raw = str(
            sheet.cell(rnum, cols['Partner Name']).value or '').strip()
        segment = str(sheet.cell(rnum, cols['Segment']).value or '').strip()
        product = SEGMENT_PRODUCT.get(segment.lower())
        if partner_raw.lower() in IN_HOUSE or product in (None, 'MOTOR'):
            continue
        scope += 1

        try:
            net = float(sheet.cell(rnum, cols['Net Premium Paid']).value)
        except (TypeError, ValueError):
            net = 0.0

        def record(bucket):
            counts[bucket] += 1
            money[bucket] += net

        issue = _parse_date(sheet.cell(rnum, cols['Policy Issue Date']).value)
        if issue is None:
            record('HOLD  unreadable issue date (hard ingestion ERROR)')
            continue

        key = normalize.normalize_name(partner_raw)
        if key not in partner_by_key and partner_raw.lower() not in ALIASABLE_PARTNERS:
            record('HOLD  partner must be CREATED (client owes commercials)')
            continue

        insurer_raw = str(
            sheet.cell(rnum, cols['Company Name']).value or '').strip()
        insurer = insurer_by_key.get(normalize.normalize_name(insurer_raw))
        name = insurer.canonical_name if insurer else insurer_raw

        table = GRID_TABLE.get(product)
        if table and name not in grid_keys.get(table, set()):
            record('HOLD  %s no grid mapping for %s' % (product, name))
            continue

        attrs = {}
        for attr, column in ATTR_COLUMN.items():
            if column in cols:
                value = sheet.cell(rnum, cols[column]).value
                if value is not None and str(value).strip():
                    attrs[attr] = str(value).strip()
        # CORRECTED s91, against the first REAL July run. This read
        #     sum_insured if isinstance(sum_insured, (int, float)) else None
        # which called a TEXT cell missing - and the client's file stores two
        # health Sum Assured values as Indian-formatted STRINGS ('10,00,000',
        # '15,00,000'). The probe therefore predicted 33 payable rows where
        # the real run produced 35: production parses those correctly through
        # ingestion.parse_decimal and both rows band as SA_GTE_10L.
        # The RUN was right and the PROBE was wrong, so the probe now calls
        # the same parser instead of a weaker local copy - a measurement that
        # does not use the production reader is measuring something else.
        sum_insured = parse_decimal(sheet.cell(rnum, cols['Sum Assured']).value)

        policy = models.Policy(
            policy_no=str(sheet.cell(rnum, cols['Policy No.']).value).strip(),
            product=product, insurer=name, partner=stand_in, issue_date=issue,
            net_premium=net,
            sum_insured=sum_insured,
            plan_type=str(sheet.cell(rnum, cols['Plan Type']).value or '').strip(),
            product_attributes=attrs)
        try:
            resolution = resolve_rate(policy)
        except Exception as exc:            # a probe must not hide a crash
            record('HOLD  resolver raised %s' % type(exc).__name__)
            continue
        if resolution.status == 'RESOLVED':
            record('PAYS')
        else:
            record('HOLD  %s %s' % (product, resolution.hold_category or '?'))

    workbook.close()

    print('JULY READINESS - %s, sheet %r' % (os.path.basename(book), SHEET))
    print('scope: payable-partner, NON-MOTOR rows = %d' % scope)
    print('  (in-house rows and MOTOR rows excluded - see the module '
          'docstring for why)')
    print('stand-in partner for rate resolution: %s (%s)'
          % (stand_in.name, stand_in.partner_type))
    print()
    width = max([len(k) for k in counts] + [10])
    for bucket, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])):
        print('   %-*s %3d rows   Rs %12s'
              % (width, bucket, n, format(round(money[bucket], 2), ',')))
    print()
    print('   %-*s %3d rows   Rs %12s'
          % (width, 'TOTAL', sum(counts.values()),
             format(round(sum(money.values()), 2), ',')))
    print()
    print('TARGET: PAYS = 35 of 60. The s89 brief predicted 33; the first '
          'REAL July run (s91) produced 35, and the investigation found the '
          'PROBE was wrong, not the run - see the sum_insured note in this '
          'file. Still the rule: a different number means investigate, never '
          'adjust the target to match.')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
