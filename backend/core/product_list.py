"""PRODUCT-LIST-1: every insurer and product Concord prices, for IT to build
the Product Catalog from (partner integration BRD, section 4).

Concord has no product table: what it can price lives in the rate grids'
membership tables and declared rows. This reads them into one Excel, so IT
starts from Concord's names instead of matching them by hand later, and adds
the two ID columns IT fills in.

NAMES ONLY. It reads insurers, spellings and grid row labels. It never reads a
rate cell, a policy, a partner or a figure, so the file carries no money.

WHAT THE LIST SHOWS THEM. Concord does not price every line by product. Health
and Travel depend on the insurer (HDFC ERGO health is the exception), Motor on
the vehicle and policy type, Life on the plan name, SME on the line of cover.
The "What decides the rate" column says which, so IT knows where a product ID
matters and where one row per insurer is enough.

The insurer match here only places a name on a list. Nothing prices on it.
"""
from collections import defaultdict
from datetime import date

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from core import grid_parse_specs, models, motor_vehicle_rows, normalize

H, M, L, S, T = (models.ProductLine.HEALTH, models.ProductLine.MOTOR,
                 models.ProductLine.LIFE, models.ProductLine.SME,
                 models.ProductLine.TRAVEL)

# The table that says an insurer is priced on a line. Life has none: its
# table is keyed on plan names.
INSURER_TABLES = ((H, 'health_rate_row'), (M, 'motor_insurer_category'),
                  (S, 'sme_insurer_category'), (T, 'travel_insurer_allowlist'))
LINE_LABELS = {H: 'Health', M: 'Motor', L: 'Life', S: 'SME', T: 'Travel'}

ALL_INSURERS = 'All insurers'
ALL_PLANS = 'All plans'
LIFE_INSURERS = ('Axis Max', 'Bajaj Allianz', 'HDFC Life', 'ICICI Prudential',
                 'SBI Life', 'TATA AIG')

# How the rate books themselves spell these. Our spellings, read off the books:
# IT should not have to work them out. A list label only - pricing reads the
# books' tokens through grid_name_maps, never this.
GRID_SPELLINGS = {
    'Bajaj Allianze': 'Bajaj Allianz',
    'Chola': 'Cholamandalam',
    'Future Genarali': 'Future Generali',
    'Nivabupa': 'Niva Bupa',
    'SBI': 'SBI General',
    'Sbi General': 'SBI General',
    'Sriram': 'Shriram',
    'United': 'United India',
    'Universal Sampo': 'Universal Sompo',
}

DECIDES_HEALTH = 'Insurer, new or renewal, sum insured'
DECIDES_HEALTH_PLAN = 'Plan name, new or renewal, sum insured'
DECIDES_PA = 'Personal accident cover'
DECIDES_MOTOR = 'Vehicle type, policy type, insurer category'
DECIDES_LIFE = 'Plan name, premium paying term, new or renewal'
DECIDES_SME = 'Line of cover, insurer category'
DECIDES_TRAVEL = 'Insurer'

INSURER_HEADERS = ('Insurer', 'Other spellings Concord accepts', 'Health',
                   'Motor', 'SME', 'Travel', "In Concord's insurer list",
                   'Insurer ID (IT to fill)')
PRODUCT_HEADERS = ('Line', 'Insurer', 'Product or plan',
                   'What decides the rate', 'Product ID (IT to fill)')

READ_ME = (
    'Concord product list',
    '',
    "Every insurer and product Concord's rate grids can price. Names only: "
    'no rates, policies or partners.',
    '',
    'What we need: please fill the two ID columns, or send your own IDs for '
    'these names. The same IDs then go on every policy in the API, so names '
    'never have to match by spelling.',
    '',
    'Where a product ID matters: Life, SME, Motor and HDFC ERGO health price '
    'on the plan or cover. Other health and travel price on the insurer, so '
    'every plan of that insurer can carry the one ID.',
    '',
    '"No" under In Concord\'s insurer list: the name is in a rate grid but '
    'not in the insurer list, or is spelled differently there. Please tell '
    'us which insurer it is.',
)


def _entries(product, name):
    """The entries of the latest live version of one membership table. Older
    months and archived tables are history, not what prices today."""
    table = (models.MembershipTable.objects
             .filter(product=product, name=name, is_archived=False)
             .order_by('-effective_month').first())
    return list(table.entries.order_by('source_key')) if table else []


class Names:
    """Grid spellings -> the insurer list. Exact key, then a recorded alias,
    then the one master whose name holds every word of the spelling ('Care'
    -> 'Care Health Insurance Ltd'). Two candidates, or none, is no match.
    These tables are general and health business, so a Life company is no
    candidate: 'HDFC' here is HDFC ERGO, never HDFC Life."""

    def __init__(self):
        self.masters = sorted(models.Insurer.objects.filter(is_active=True)
                              .values_list('canonical_name', flat=True))
        self.by_key = {normalize.normalize_name(n): n for n in self.masters}
        self.spellings = defaultdict(list)
        for owner, raw in (models.InsurerAlias.objects
                           .order_by('raw_name')
                           .values_list('insurer__canonical_name', 'raw_name')):
            self.spellings[owner].append(raw)
            self.by_key.setdefault(normalize.normalize_name(raw), owner)

    def resolve(self, spelling):
        key = normalize.normalize_name(GRID_SPELLINGS.get(spelling, spelling))
        if key in self.by_key:
            return self.by_key[key]
        words = set(key.split())
        hits = [n for n in self.masters
                if words <= set(normalize.normalize_name(n).split())
                and 'life' not in normalize.normalize_name(n).split()]
        return hits[0] if len(hits) == 1 else ''

    def label(self, spelling):
        """The insurer on the list, else the book's name, tidied."""
        return (self.resolve(spelling)
                or GRID_SPELLINGS.get(spelling, spelling))


def insurer_rows():
    names = Names()
    lines, unmatched = defaultdict(set), defaultdict(set)
    for product, table in INSURER_TABLES:
        for entry in _entries(product, table):
            owner = names.resolve(entry.source_key)
            if owner:
                lines[owner].add(product)
            else:
                unmatched[names.label(entry.source_key)].add(product)

    def flags(held):
        return ['Yes' if product in held else ''
                for product, _table in INSURER_TABLES]

    rows = [[name, ', '.join(names.spellings[name])] + flags(lines[name])
            + ['Yes', ''] for name in names.masters]
    rows += [[name, ''] + flags(unmatched[name]) + ['No', '']
             for name in sorted(unmatched)]
    return rows


def _health_rows(names):
    rows = {}
    for entry in _entries(H, 'health_rate_row'):
        owner = names.label(entry.source_key)
        attrs = entry.match_attrs or {}
        if attrs.get('plan_name'):
            rows[(owner, attrs['plan_name'])] = DECIDES_HEALTH_PLAN
        elif attrs.get('health_pa_segment'):
            rows[(owner, 'Personal accident')] = DECIDES_PA
        elif not attrs:
            rows[(owner, ALL_PLANS)] = DECIDES_HEALTH
    return [[LINE_LABELS[H], owner, plan, why, '']
            for (owner, plan), why in sorted(rows.items())]


def _motor_rows():
    rows = [[LINE_LABELS[M], ALL_INSURERS, 'Vehicle type: %s' % v, DECIDES_MOTOR, '']
            for v in motor_vehicle_rows.RAW_VEHICLE_TYPES]
    rows += [[LINE_LABELS[M], ALL_INSURERS, 'Policy type: %s' % p,
              DECIDES_MOTOR, ''] for p in motor_vehicle_rows.RAW_POLICY_TYPES]
    return rows


def _life_rows():
    rows = []
    for entry in _entries(L, 'life_plan_alias'):
        owner = next((i for i in LIFE_INSURERS
                      if entry.source_key.startswith(i)), '')
        rows.append([LINE_LABELS[L], owner, entry.source_key, DECIDES_LIFE, ''])
    return rows


def _sme_rows():
    labels = [label for _row, (label, _token)
              in sorted(grid_parse_specs._SME_ROWS.items())]
    return [[LINE_LABELS[S], ALL_INSURERS, label, DECIDES_SME, '']
            for label in labels + ['Jewellers Block Policy']]


def _travel_rows(names):
    owners = sorted({names.label(e.source_key)
                     for e in _entries(T, 'travel_insurer_allowlist')})
    return [[LINE_LABELS[T], owner, ALL_PLANS, DECIDES_TRAVEL, '']
            for owner in owners]


def product_rows():
    names = Names()
    return (_health_rows(names) + _motor_rows() + _life_rows() + _sme_rows()
            + _travel_rows(names))


def _sheet(book, title, headers, rows, widths):
    sheet = book.create_sheet(title)
    sheet.append(list(headers))
    for cell in sheet[1]:
        cell.font = Font(bold=True, color='FFFFFF')
        cell.fill = PatternFill('solid', fgColor='1F3A5F')
        cell.alignment = Alignment(vertical='center', wrap_text=True)
    for row in rows:
        sheet.append(row)
    for column, width in zip('ABCDEFGH', widths):
        sheet.column_dimensions[column].width = width
    sheet.freeze_panes = 'A2'
    sheet.auto_filter.ref = sheet.dimensions


def build_workbook(today=None):
    book = Workbook()
    readme = book.active
    readme.title = 'Read me'
    readme.column_dimensions['A'].width = 100
    for line in READ_ME + ('', 'Date: %s' % (today or date.today()).isoformat()):
        readme.append([line])
    for row in readme.iter_rows():
        row[0].alignment = Alignment(wrap_text=True, vertical='top')
    readme['A1'].font = Font(bold=True, size=14)
    _sheet(book, 'Insurers', INSURER_HEADERS, insurer_rows(),
           (50, 50, 9, 9, 9, 9, 16, 22))
    _sheet(book, 'Products', PRODUCT_HEADERS, product_rows(),
           (10, 50, 46, 44, 22))
    return book
