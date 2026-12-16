"""VOLUME-GRIDS-1: declared shapes of the VOLUME partner books.

SOURCE FILES (client_data/grids_OND_2026-12-10/OND/Tanish OND grids/, opened
and dumped cell by cell 2026-12-14 / 15 WITH their hidden rows and columns,
md5-pinned below):
  - '85% BeyondSure_Health_Commitment_Slab_Grid_OND  approved.xlsx'
  - '85% BeyondSure_Motor_Commitment_Slab_Grid_OND approved.xlsx'
    Each carries ONE partner-facing sheet, 'Partner Slab Grid', and six
    hidden working sheets. Only the partner-facing sheet is parsed: its
    cells are what a partner is paid (each is a formula over the hidden
    input sheet x the 85% partner share; the cached value is read).
  - '85 % Referral Grids for for volumne partner Health port renewal
    2026.xlsx', sheet 'Health_Regular': the volume partner's PORTABILITY
    and RENEWAL rates. Its Fresh columns (C hidden, G collapsed) and rows
    8, 10, 13 and 28 are not shown and are NOT named here: the loader
    refuses a rate on a cell the sheet does not show (cell_not_shown).

THE SLAB AXIS IS A COLUMN FRAGMENT. Each slab rate column carries one
`commitment_slab` token (models.CommitmentSlab) next to the fragments the
standard books already use. The loader needs no change: parse_block merges
row and column fragments into the cell key, persist_draft stores it, and the
resolver derives the policy's slab through volume_slabs. Every slab cell is
formatted 0.0%, so under D-08 the stored rate is the one-decimal value shown
(0.206975 is 20.7). A PORTABILITY / RENEWAL cell carries NO slab token: it
prices whatever the month's slab is, and also when the slab is not known.

ONE HEALTH GRID, TWO FILES. A grid version is one block, and the volume
health rates sit in two books: FRESH in the slab book, PORTABILITY and
RENEWAL in the volume health book. VOLUME_HEALTH_PARTS names the two halves;
grid_join.join_parsed_blocks makes ONE parsed block of them before the draft
step, and refuses a rate key or an insurer the halves disagree on.

WHAT IS PARSED:
  - Health FRESH, four slabs: sum insured Rs 10 lakh and above, 13 rows;
    below Rs 10 lakh, 10 rows (D-102: 'go as per the grid shows').
  - Health PORTABILITY and RENEWAL, both sum insured bands, as the volume
    health sheet shows them (D-100, D-102), plus the HDFC deductibles rate
    its row label carries, the SBI / New India / United age rows and the
    Personal Accident RENEWAL rate.
  - Motor: 18 vehicle rows x Cat A / Cat B x four slabs. A dash is no cell.
    The partner-facing motor sheet hides no row and no column.
  - Life: the 'Life_Grids' sheet of the all-lines volume book ('85 %
    Referral Grids for for volumne partner Health Motor  Life, SME ,
    Travel, Pocket 6_11_2026.xlsx'), the ONE sheet that book shows. It is
    the standard 85% life block, cell for cell.

WHAT IS DELIBERATELY NOT HERE - and these shapes are NOT in
grid_parse_specs.REAL_BOOKS or DECLARED_SHAPES, so nothing loads them yet
(build plan G6, Rashi's approval):
  - Health FRESH below Rs 10 lakh on the three SBI / New India / United
    rows (slab book I17:L19). Two of those rows say 'SI 10L and above' and
    the third already covers 'SI below 10L' at its own rate, so the
    below-10-lakh columns contradict the row labels there. Left out: such a
    policy HOLDS, it is never read at a guessed cell.
  - SME and Travel for a volume partner: their sheets in the all-lines
    volume book are HIDDEN (so are its health, motor and Pocket sheets).
    They read cell for cell as the standard 85% book, but whether a volume
    partner is paid on them is the client's to say; until then such a
    policy has no grid and HOLDS.
  - Personal Accident FRESH: the slab book has no PA row and the volume
    health sheet hides its Fresh column. The rate is settled (15%, the
    client's 2026-07-10 answer) but no volume book SHOWS a cell for it, so
    a volume partner's fresh PA policy HOLDS (build plan G13).
  - 'Renewals for Ages 60 and above = 6%' (a note on both books): age is
    not a captured input, as on the standard grid.
  - WHO IS IN the HDFC, deductible, PSU and PA rows: the plan-name and age
    readings the standard grid declares in grid_name_maps, re-pointed at
    these rows; and the motor category lists, which sit behind a
    'CAT A  -  ' prefix the loader's list splitter does not strip.
  - The health rows are NEW tokens (VROW_*) under their own dimension and
    membership name, because the standard books' `rate_row` table is shared
    by every slab for a month: regrouping it here would re-point the 70%
    and 85% partners' rows.
"""
from core import models
from core.grid_parse_specs import (_HEALTH_DIMENSIONS, _MOTOR_DIMENSIONS,
                                   _MOTOR_ROWS_85, _health_block,
                                   _life_block)

Slab = models.CommitmentSlab

_RUPEE = chr(0x20b9)
_GTE = chr(0x2265)

COMMITMENT_SLAB_DIMENSION = {
    'weight': 1, 'source_ref': 'commitment_slab',
    'vocab': sorted(Slab.values),
}

_SLAB_HEADERS = (
    (Slab.NONE, 'No Net Premium Commitment'),
    (Slab.L2, _RUPEE + '2L Net Premium Commitment'),
    (Slab.L5, _RUPEE + '5L Net Premium Commitment'),
    (Slab.L10, _RUPEE + '10L Net Premium Commitment'),
)


def _slab_columns(letters, extra):
    """{column: fragment} for four consecutive slab columns."""
    return {col: dict(extra, commitment_slab=str(token))
            for col, (token, _label) in zip(letters, _SLAB_HEADERS)}


def _slab_anchors(letters, row):
    return [('%s%d' % (col, row), label)
            for col, (_token, label) in zip(letters, _SLAB_HEADERS)]


# --------------------------------------------------------------------------
# HEALTH
# --------------------------------------------------------------------------

_HEALTH_SLAB_ROWS = {
    6: ('Manipal Cigna, Iffco Tokio, Tata AIG, Raheja', 'VROW_PREFERRED'),
    7: ('ICICI', 'VROW_ICICI'),
    8: ('Bajaj Allianz', 'VROW_BAJAJ_ALLIANZ'),
    9: ('HDFC Optima Secure', 'VROW_HDFC_OPTIMA_SECURE'),
    10: ('HDFC (Other than OS)', 'VROW_HDFC_OTHER_THAN_OS'),
    11: ('Star Health, Kotak, Niva Bupa, Universal Sampo, Go Digit, Chola, '
         'Magma, Zuno, Future Generali, Royal , IndusInd', 'VROW_CLUSTER'),
    12: ('Aditya Birla, Liberty', 'VROW_ADITYA_BIRLA_LIBERTY'),
    13: ('Care', 'VROW_CARE'),
    # Static rows: one rate at every slab (the book's own note 3).
    15: ('Non Preferred (Non Deductibles) - Optima Secure',
         'VROW_HDFC_NONPREF_NONDEDUCT_OS'),
    16: ('Non Preferred (Non Deductibles) - other than OS',
         'VROW_HDFC_NONPREF_NONDEDUCT_OTHER'),
    17: ('SBI, New India, United - Age below 45, SI %s %s10L'
         % (_GTE, _RUPEE), 'VROW_SBI_NI_UNITED'),
    18: ('SBI, New India, United - Age 45 to 59, SI %s %s10L'
         % (_GTE, _RUPEE), 'VROW_SBI_NI_UNITED'),
    19: ('SBI, New India, United - Age 60+ and/or SI below %s10L' % _RUPEE,
         'VROW_SBI_NI_UNITED'),
}

HEALTH_STATIC_ROWS = (15, 16, 17, 18, 19)

# Below Rs 10 lakh the three SBI / New India / United rows are left out:
# see the module docstring.
HEALTH_PSU_ROWS = (17, 18, 19)
HEALTH_SLAB_LT_10L_ROWS = tuple(
    row for row in sorted(_HEALTH_SLAB_ROWS) if row not in HEALTH_PSU_ROWS)

# The three SBI / New India / United lines are ONE row of insurers split
# by the customer's age and sum insured - the standard grid's own joint
# band (core.health_age_band reads it off the policy). So they share one
# row token and each line keys on its band, exactly as the standard
# health block declares its B29 row.
VROW_PSU = 'VROW_SBI_NI_UNITED'
HEALTH_PSU_BANDS = {17: 'AGE_LT45_SA_GTE_10L',
                    18: 'AGE_45_59_SA_GTE_10L',
                    19: 'AGE_GT60_OR_SA_LT_10L'}


def _slab_row(row):
    fragment = {'volume_rate_row': _HEALTH_SLAB_ROWS[row][1]}
    if row in HEALTH_PSU_BANDS:
        fragment['age_sa_band'] = HEALTH_PSU_BANDS[row]
    return fragment

# The two rows only the volume health book carries a rate for.
VROW_DEDUCT = 'VROW_HDFC_NONPREF_DEDUCT'
VROW_PA = 'VROW_PA'

# ONE vocabulary and ONE dimension set for both halves of the health grid:
# the join refuses halves that declare a dimension differently.
_VOLUME_ROW_VOCAB = sorted(
    {token for _l, token in _HEALTH_SLAB_ROWS.values()}
    | {VROW_DEDUCT, VROW_PA})

_VOLUME_HEALTH_DIMENSIONS = {
    'volume_rate_row': {
        'match_kind': models.DimensionMatchKind.MEMBERSHIP,
        'source_ref': 'health_volume_row', 'weight': 4,
        'vocab': _VOLUME_ROW_VOCAB},
    'business_type': _HEALTH_DIMENSIONS['business_type'],
    'sa_band': _HEALTH_DIMENSIONS['sa_band'],
    'age_sa_band': _HEALTH_DIMENSIONS['age_sa_band'],
    'commitment_slab': COMMITMENT_SLAB_DIMENSION,
}

# The sum insured bands are the standard health grid's own scheme (exactly
# Rs 10 lakh is the upper band). It is shared per month across grid types:
# an identical scheme is a skip at the draft step, a differing one refuses.
_SA_BAND_SCHEMES = _health_block()['band_schemes']


def _health_slab_block():
    cols, lt_cols = ('D', 'E', 'F', 'G'), ('I', 'J', 'K', 'L')
    anchors = [('B5', 'Insurer / Group'), ('C5', 'Category'),
               ('D4', 'FRESH COMMISSION - Sum Assured %s10 Lakhs & More'
                % _RUPEE),
               ('I4', 'FRESH COMMISSION - Sum Assured Below %s10 Lakhs'
                % _RUPEE)]
    anchors += _slab_anchors(cols, 5) + _slab_anchors(lt_cols, 5)
    anchors += [('B%d' % row, label)
                for row, (label, _t) in sorted(_HEALTH_SLAB_ROWS.items())]
    # The deductibles rate is read ONCE, from the volume health book's row
    # label; this pins the slab book to the same words.
    anchors += [('B14', 'HDFC: Non Preferred (Deductibles) - 15%')]
    return {
        'block_id': 'health_slab_fresh', 'sheet': 'Partner Slab Grid',
        'product': models.ProductLine.HEALTH,
        'title_cell': 'B2', 'expect_title': 'Partner Health Grid',
        'anchor_checks': anchors,
        'dimensions': _VOLUME_HEALTH_DIMENSIONS,
        'band_schemes': _SA_BAND_SCHEMES,
        'tables': [{
            'kind': 'row_matrix',
            # The age 60+ line (row 19) keeps the column's own band: its
            # label also says 'SI below 10L', but the sheet prints a second,
            # lower figure for it under 'Below 10 Lakhs' - two answers, so
            # below 10 lakh that line is not read and the policy holds.
            'rows': {row: _slab_row(row) for row in _HEALTH_SLAB_ROWS},
            'columns': _slab_columns(cols, {'business_type': 'FRESH',
                                            'sa_band': 'SA_GTE_10L'}),
        }, {
            'kind': 'row_matrix',
            'rows': {row: {'volume_rate_row': _HEALTH_SLAB_ROWS[row][1]}
                     for row in HEALTH_SLAB_LT_10L_ROWS},
            'columns': _slab_columns(lt_cols, {'business_type': 'FRESH',
                                               'sa_band': 'SA_LT_10L'}),
        }],
        # The plain insurer rows, as the book lists them. The HDFC and PSU
        # rows are not a list of insurers (see the module docstring).
        'memberships': [{
            'name': 'health_volume_row', 'source_field': 'insurer',
            'cells': {'B6': 'VROW_PREFERRED', 'B7': 'VROW_ICICI',
                      'B8': 'VROW_BAJAJ_ALLIANZ', 'B11': 'VROW_CLUSTER',
                      'B12': 'VROW_ADITYA_BIRLA_LIBERTY',
                      'B13': 'VROW_CARE'},
        }],
    }


# --------------------------------------------------------------------------
# HEALTH - portability and renewal, from the volume health book AS SHOWN.
# The same row groups as the slab book, so the same VROW_* tokens.
# --------------------------------------------------------------------------

_VOLUME_HEALTH_ROWS = {
    7: ('Manipal Cigna,Iffco Tokio,Tata AIG,Raheja', 'VROW_PREFERRED'),
    11: ('ICICI', 'VROW_ICICI'),
    14: ('Bajaj Allianze', 'VROW_BAJAJ_ALLIANZ'),
    16: ('HDFC  Optima Secure', 'VROW_HDFC_OPTIMA_SECURE'),
    17: ('HDFC (Other than OS)', 'VROW_HDFC_OTHER_THAN_OS'),
    19: ('Non Prefered(Non Deductibles) - Optima Secure',
         'VROW_HDFC_NONPREF_NONDEDUCT_OS'),
    20: ('Non Prefered(Non Deductibles) -other than OS',
         'VROW_HDFC_NONPREF_NONDEDUCT_OTHER'),
    22: ('Star Health, Kotak,NivaBupa Universal Sampo, Go Digit, Chola, '
         'Magma,Zuno, Future Generali, IndusInd, Royal', 'VROW_CLUSTER'),
    24: ('Aditya Birla,Liberty', 'VROW_ADITYA_BIRLA_LIBERTY'),
    25: ('Care', 'VROW_CARE'),
}

# Rows and columns the sheet does not show; a test pins the shape to them.
VOLUME_HEALTH_HIDDEN_ROWS = (8, 10, 13, 28)
VOLUME_HEALTH_HIDDEN_COLUMNS = ('C', 'G')


def _port_renewal(port, renewal, extra=None):
    extra = extra or {}
    return {port: dict(extra, business_type='PORTABILITY'),
            renewal: dict(extra, business_type='RENEWAL')}


def _health_volume_block():
    anchors = [('B4', 'Insurer'),
               ('C5', 'Rs.10 Lakhs & More'), ('G5', 'Rs. 10 Lakhs & Below'),
               ('D6', 'Portability'), ('E6', 'Renewal'),
               ('H6', 'Portability'), ('I6', 'Renewal'),
               ('B18', 'HDFC :Non Prefered(Deductibles) - 15%'),
               ('B26', 'Note: Renewals for Ages 60 and above = 6%'),
               ('B29', 'SBI, New India, United'),
               ('C29', 'AGE: LESS THAN 45 & SUM ASSURED: INR. 10 LAKHS '
                       '& ABOVE'),
               ('G29', 'AGE: ABOVE 60 AND/OR SUM ASSURED: BELOW INR. 10 '
                       'LAKHS'),
               ('C32', 'AGE: BETWEEN 45-59 & SUM ASSURED: INR. 10 LAKHS '
                       '& ABOVE'),
               ('B35', 'Personal Accident'), ('B36', 'PA'),
               ('D35', 'Renewal')]
    anchors += [('B%d' % row, label)
                for row, (label, _t) in sorted(_VOLUME_HEALTH_ROWS.items())]
    main_cols = _port_renewal('D', 'E', {'sa_band': 'SA_GTE_10L'})
    main_cols.update(_port_renewal('H', 'I', {'sa_band': 'SA_LT_10L'}))
    return {
        'block_id': 'health_volume_port_renewal', 'sheet': 'Health_Regular',
        'product': models.ProductLine.HEALTH,
        'title_cell': 'B2', 'expect_title': 'Partner Health Grid',
        'anchor_checks': anchors,
        'dimensions': _VOLUME_HEALTH_DIMENSIONS,
        'band_schemes': _SA_BAND_SCHEMES,
        'tables': [
            {'kind': 'row_matrix',
             'rows': {row: {'volume_rate_row': token}
                      for row, (_l, token) in _VOLUME_HEALTH_ROWS.items()},
             'columns': main_cols},
            # The deductibles row's 15% lives ONLY in its label, as on the
            # standard grid: one text-rate cell, any business type and band.
            {'kind': 'row_matrix',
             'rows': {18: {'volume_rate_row': VROW_DEDUCT}},
             'columns': {'B': {}}},
            # SBI / New India / United: the joint age and sum insured
            # bands, keyed as the standard health block keys its B29 row.
            {'kind': 'row_matrix',
             'rows': {30: {'volume_rate_row': VROW_PSU,
                           'age_sa_band': 'AGE_LT45_SA_GTE_10L'}},
             'columns': _port_renewal('D', 'E')},
            {'kind': 'row_matrix',
             'rows': {30: {'volume_rate_row': VROW_PSU,
                           'age_sa_band': 'AGE_GT60_OR_SA_LT_10L'}},
             'columns': _port_renewal('H', 'I')},
            {'kind': 'row_matrix',
             'rows': {33: {'volume_rate_row': VROW_PSU,
                           'age_sa_band': 'AGE_45_59_SA_GTE_10L'}},
             'columns': _port_renewal('D', 'E')},
            # Personal Accident: D is RENEWAL here (row 35's own headers).
            {'kind': 'row_matrix',
             'rows': {36: {'volume_rate_row': VROW_PA}},
             'columns': {'D': {'business_type': 'RENEWAL'}}},
        ],
        'memberships': [{
            'name': 'health_volume_row', 'source_field': 'insurer',
            'cells': {'B7': 'VROW_PREFERRED', 'B11': 'VROW_ICICI',
                      'B14': 'VROW_BAJAJ_ALLIANZ', 'B22': 'VROW_CLUSTER',
                      'B24': 'VROW_ADITYA_BIRLA_LIBERTY',
                      'B25': 'VROW_CARE'},
        }],
    }


# --------------------------------------------------------------------------
# MOTOR - the row tokens, bases and vehicle matrix are the standard 85%
# book's (the same vehicle rows, relabelled and reordered); only the sheet
# positions differ. Not on this sheet: the Go Digit two-wheeler TP row and
# 'CV- PCV - 3 Wheeler - Shriram'.
# --------------------------------------------------------------------------

_MOTOR_SLAB_ROWS = {
    7: ('4W-PVT (OD Policy, Bundle Policy, Comprehensive Policy)', 6),
    8: ('4W-PVT (only TP policy)', 7),
    10: ('2W-PVT (OD Policy, Bundle Policy, Comprehensive Policy)', 9),
    11: ('2W-PVT (only TP policy)', 10),
    13: ('PVT - Miscellaneous', 13),
    15: ('School Bus', 16),
    17: ('PCV (Other than 3W)', 15),
    18: ('PCV - 3 Wheeler - Shriram', 17),
    19: ('PCV - 3 Wheeler - Royal Sundaram', 18),
    21: ('CV - Non Carrier', 20),
    22: ('CV - GCV (Other)', 22),
    23: ('CV - GCV - Go Digit', 24),
    24: ('CV - GCV - Royal Sundaram', 25),
    25: ('CV - GCV - HDFC', 26),
    26: ('CV - GCV - Tata, Reliance', 23),
    27: ('CV - PCV (4 to 6 Passengers)', 29),
    28: ('CV - PCV (6 and above Passengers)', 30),
    29: ('CV - Miscellaneous', 31),
}

MOTOR_STATIC_ROWS = (13, 15, 21, 29)

_MOTOR_SLAB_DIMENSIONS = {
    'vehicle_row': _MOTOR_DIMENSIONS['vehicle_row'],
    'volume_category': {
        'match_kind': models.DimensionMatchKind.SCOPE,
        'source_ref': 'motor_volume_category',
        'weight': 3, 'group_weight': 1, 'vocab': ['CAT_A', 'CAT_B']},
    'commitment_slab': COMMITMENT_SLAB_DIMENSION,
}


MOTOR_CAT_PREFIX = {'CAT_A': 'CAT A -', 'CAT_B': 'CAT B -'}
# The two list cells, word for word (C4 and H4). Anchors pin them; the
# name pairs in grid_name_maps are tested against them.
MOTOR_CAT_LISTS = {
    'CAT_A': ('Go Digit, Tata, Kotak, Reliance, HDFC, ICICI, Royal, '
              'Shriram,Bajaj,IndusInd, Zuno, Universal Sompo'),
    'CAT_B': ('Iffco Tokio, New India, United, Chola, Magma, '
              'Future Generali, National'),
}


def _motor_slab_block():
    cat_a, cat_b = ('C', 'D', 'E', 'F'), ('H', 'I', 'J', 'K')
    anchors = [('B5', 'Vehicle Type'),
               ('C4', '%s %s' % (MOTOR_CAT_PREFIX['CAT_A'],
                                 MOTOR_CAT_LISTS['CAT_A'])),
               ('H4', '%s %s' % (MOTOR_CAT_PREFIX['CAT_B'],
                                 MOTOR_CAT_LISTS['CAT_B']))]
    anchors += _slab_anchors(cat_a, 5) + _slab_anchors(cat_b, 5)
    anchors += [('B%d' % row, label)
                for row, (label, _s) in sorted(_MOTOR_SLAB_ROWS.items())]
    rows = {}
    for row, (_label, std_row) in _MOTOR_SLAB_ROWS.items():
        _l, token, basis, matrix = _MOTOR_ROWS_85[std_row]
        rows[row] = {'vehicle_row': token, '_basis': basis,
                     '_matrix': matrix}
    columns = _slab_columns(cat_a, {'volume_category': 'CAT_A'})
    columns.update(_slab_columns(cat_b, {'volume_category': 'CAT_B'}))
    return {
        'block_id': 'motor_slab', 'sheet': 'Partner Slab Grid',
        'product': models.ProductLine.MOTOR,
        'title_cell': 'B2', 'expect_title': 'Partner Motor Grid',
        'anchor_checks': anchors,
        'dimensions': _MOTOR_SLAB_DIMENSIONS,
        'tables': [{'kind': 'row_matrix', 'rows': rows, 'columns': columns}],
        # The sheet's own two lists. Each cell names its category first
        # ('CAT A - Go Digit, Tata ...'); the loader takes those words off
        # or refuses the cell.
        'memberships': [{
            'name': 'motor_volume_category', 'source_field': 'insurer',
            'cells': {'C4': 'CAT_A', 'H4': 'CAT_B'},
            'strip_prefix': {'C4': MOTOR_CAT_PREFIX['CAT_A'],
                             'H4': MOTOR_CAT_PREFIX['CAT_B']},
        }],
    }


_SLAB_SHEETS = ['Read Me', 'Standard Grid', 'Master Controls',
                'Insurer Commitment Input', 'Partner Slab Grid',
                'Margin Check', 'Notes and Conditions']
_DIR = 'client_data/grids_OND_2026-12-10/OND/Tanish OND grids/'

SLAB_BOOK_HEALTH = {
    'label': 'Health commitment slab book (OND, approved, md5-pinned)',
    'path_rel': _DIR + ('85% BeyondSure_Health_Commitment_Slab_Grid_OND  '
                        'approved.xlsx'),
    'md5': '7a8eb9512486663cd8f016f097268d79',
    'expect_sheets': _SLAB_SHEETS,
    'blocks': [_health_slab_block()],
}

SLAB_BOOK_MOTOR = {
    'label': 'Motor commitment slab book (OND, approved, md5-pinned)',
    'path_rel': _DIR + ('85% BeyondSure_Motor_Commitment_Slab_Grid_OND '
                        'approved.xlsx'),
    'md5': '5b1399716d85cc9bcf2434654c98f742',
    'expect_sheets': _SLAB_SHEETS,
    'blocks': [_motor_slab_block()],
}

SLAB_BOOKS = (SLAB_BOOK_HEALTH, SLAB_BOOK_MOTOR)

VOLUME_BOOK_HEALTH = {
    'label': 'Volume partner health book, portability and renewal (OND, '
             'md5-pinned)',
    'path_rel': _DIR + ('85 % Referral Grids for for volumne partner '
                        'Health port renewal 2026.xlsx'),
    'md5': '142604729c0967d735ec70b1b3a26508',
    'expect_sheets': ['Health_Regular', 'Life_Regular', 'Pocket Insurance'],
    'blocks': [_health_volume_block()],
}

# The ONE health grid of the volume type: (book, block_id) per half, in the
# order grid_join.join_parsed_blocks takes them.
VOLUME_HEALTH_BLOCK_ID = 'health_volume'
VOLUME_HEALTH_PARTS = (
    (SLAB_BOOK_HEALTH, 'health_slab_fresh'),
    (VOLUME_BOOK_HEALTH, 'health_volume_port_renewal'),
)

VOLUME_BOOK_LINES = {
    'label': 'Volume partner all-lines book, life (OND, md5-pinned)',
    'path_rel': _DIR + ('85 % Referral Grids for for volumne partner '
                        'Health Motor  Life, SME , Travel, Pocket '
                        '6_11_2026.xlsx'),
    'md5': '430c80fa17df055718ab625edfaf57c6',
    'expect_sheets': ['Health_Regular', 'Travel_Grids', 'Life_Grids',
                      'Life_Regular', 'Motor_ Grids', 'SME Grids',
                      'Pocket Insurance'],
    'blocks': [_life_block()],
}
# The one sheet that book shows; a test pins it.
VOLUME_LINES_SHOWN_SHEETS = ('Life_Grids',)

VOLUME_BOOKS = SLAB_BOOKS + (VOLUME_BOOK_HEALTH, VOLUME_BOOK_LINES)


# --------------------------------------------------------------------------
# THE SHAPES THE GRID LOADS SCREEN OFFERS for the volume grid type. Loading
# is the client's own act on that screen: Operations stages and drafts,
# Finance or Admin activates - the approval a grid needs is that step, on
# their server, by their people. Still NOT in grid_parse_specs.REAL_BOOKS
# or DECLARED_SHAPES: nothing here is a pinned load of ours.
#
# A shape with 'parts' is ONE grid read from several files (grid_join):
# the health grid's fresh rates are in the slab book and its portability
# and renewal rates in the volume health book.
# --------------------------------------------------------------------------
# `ordering` puts it after the two standard grid types wherever grid
# types are listed (the partner drawer).
VOLUME_SLAB = {'code': 'VOL_85', 'label': 'Volume partners (85%)',
               'slab_pct': '85', 'is_volume': True, 'ordering': 3}

# D-105 (Pooja, 2026-12-16): "all Travel, SME, Life rates will be as per
# the 85% for SAAS ... Only change was in Health (fresh), Motor". The grid
# type a volume grid type reads Life, SME and Travel from when it has no
# grid of its own for the month: TYPE_2, the 85% (SaaS) book. Read by
# volume_slabs.base_grid_slab, which refuses a base whose share differs.
BASE_SLAB_CODES = {VOLUME_SLAB['code']: 'TYPE_2'}

# `keeps_shared_tables`: a volume file may not change a list or a band
# the standard grids also read (grid_month_load refuses the draft).
VOLUME_SHAPE_HEALTH = {
    'slab_code': VOLUME_SLAB['code'],
    'keeps_shared_tables': True,
    'join_block_id': VOLUME_HEALTH_BLOCK_ID,
    'parts': [
        {'key': 'slab', 'label': 'Health commitment slab grid (fresh)',
         'book': SLAB_BOOK_HEALTH, 'block_id': 'health_slab_fresh'},
        {'key': 'port_renewal',
         'label': 'Volume partner health grid (portability and renewal)',
         'book': VOLUME_BOOK_HEALTH,
         'block_id': 'health_volume_port_renewal'},
    ],
    'expect_sheets': [],
    'blocks': [{'block_id': VOLUME_HEALTH_BLOCK_ID,
                'product': models.ProductLine.HEALTH}],
}

VOLUME_SHAPES = (
    ('VOLUME_HEALTH', 'Volume partners (85%), health: the slab grid and '
                      'the portability and renewal grid (two files)',
     VOLUME_SHAPE_HEALTH),
    ('VOLUME_MOTOR', 'Volume partners (85%), motor: the commitment slab '
                     'grid',
     dict(SLAB_BOOK_MOTOR, slab_code=VOLUME_SLAB['code'],
          keeps_shared_tables=True)),
    ('VOLUME_LIFE', 'Volume partners (85%), life: the all-lines volume '
                    'book (life sheet only)',
     dict(VOLUME_BOOK_LINES, slab_code=VOLUME_SLAB['code'],
          keeps_shared_tables=True)),
)
