"""VOLUME-GRIDS-1: declared shapes of the two COMMITMENT SLAB books.

SOURCE FILES (client_data/grids_OND_2026-12-10/OND/Tanish OND grids/, opened
and dumped cell by cell 2026-12-14, md5-pinned below):
  - '85% BeyondSure_Health_Commitment_Slab_Grid_OND  approved.xlsx'
  - '85% BeyondSure_Motor_Commitment_Slab_Grid_OND approved.xlsx'
Each carries ONE partner-facing sheet, 'Partner Slab Grid', and six hidden
working sheets. Only the partner-facing sheet is parsed: its cells are what a
partner is paid (each is a formula over the hidden input sheet x the 85%
partner share; the cached value is read).

THE SLAB AXIS IS A COLUMN FRAGMENT. Each rate column carries one
`commitment_slab` token (models.CommitmentSlab) next to the fragments the
standard books already use. The loader needs no change: parse_block merges
row and column fragments into the cell key, persist_draft stores it, and the
resolver derives the policy's slab through volume_slabs. Every cell is
formatted 0.0%, so under D-08 the stored rate is the one-decimal value shown
(0.206975 is 20.7).

WHAT IS PARSED:
  - Health: FRESH, sum insured Rs 10 lakh and above, four slabs, 13 rows.
  - Motor: 18 vehicle rows x Cat A / Cat B x four slabs. A dash is no cell.

WHAT IS DELIBERATELY NOT HERE - so these shapes are NOT in
grid_parse_specs.REAL_BOOKS or DECLARED_SHAPES and nothing loads them yet:
  - Health below Rs 10 lakh (columns I-L): the slab book says 0.8 x the
    fresh rate, the 85% volume book says otherwise (build plan G9).
  - Health renewal and portability: they live in the regrouped 85% volume
    book, where Tata AIG and Niva Bupa sit in two rows (G8).
  - Who is IN each row. The health HDFC, deductible and SBI / New India /
    United rows need the same plan-name and age readings the standard grid
    declares, re-pointed at these rows; the motor category lists sit behind
    a 'CAT A  -  ' prefix the loader's list splitter does not strip. Both
    are declarations to add when G8 / G9 close and Rashi approves (G6).
  - The health rows are NEW tokens (VROW_*) under their own dimension and
    membership name, because the standard books' `rate_row` table is shared
    by every slab for a month: regrouping it here would re-point the 70%
    and 85% partners' rows.
"""
from core import models
from core.grid_parse_specs import (_HEALTH_DIMENSIONS, _MOTOR_DIMENSIONS,
                                   _MOTOR_ROWS_85)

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
         % (_GTE, _RUPEE), 'VROW_PSU_AGE_LT45'),
    18: ('SBI, New India, United - Age 45 to 59, SI %s %s10L'
         % (_GTE, _RUPEE), 'VROW_PSU_AGE_45_59'),
    19: ('SBI, New India, United - Age 60+ and/or SI below %s10L' % _RUPEE,
         'VROW_PSU_AGE_60_OR_SA_LT_10L'),
}

HEALTH_STATIC_ROWS = (15, 16, 17, 18, 19)

_HEALTH_SLAB_DIMENSIONS = {
    'volume_rate_row': {
        'match_kind': models.DimensionMatchKind.MEMBERSHIP,
        'source_ref': 'health_volume_row', 'weight': 4,
        'vocab': sorted(token for _l, token in _HEALTH_SLAB_ROWS.values())},
    'business_type': _HEALTH_DIMENSIONS['business_type'],
    'sa_band': _HEALTH_DIMENSIONS['sa_band'],
    'commitment_slab': COMMITMENT_SLAB_DIMENSION,
}


def _health_slab_block():
    cols = ('D', 'E', 'F', 'G')
    anchors = [('B5', 'Insurer / Group'), ('C5', 'Category'),
               ('D4', 'FRESH COMMISSION - Sum Assured %s10 Lakhs & More'
                % _RUPEE),
               ('I4', 'FRESH COMMISSION - Sum Assured Below %s10 Lakhs'
                % _RUPEE)]
    anchors += _slab_anchors(cols, 5)
    anchors += [('B%d' % row, label)
                for row, (label, _t) in sorted(_HEALTH_SLAB_ROWS.items())]
    return {
        'block_id': 'health_slab_fresh_gte_10l', 'sheet': 'Partner Slab Grid',
        'product': models.ProductLine.HEALTH,
        'title_cell': 'B2', 'expect_title': 'Partner Health Grid',
        'anchor_checks': anchors,
        'dimensions': _HEALTH_SLAB_DIMENSIONS,
        'tables': [{
            'kind': 'row_matrix',
            'rows': {row: {'volume_rate_row': token}
                     for row, (_l, token) in _HEALTH_SLAB_ROWS.items()},
            'columns': _slab_columns(cols, {'business_type': 'FRESH',
                                            'sa_band': 'SA_GTE_10L'}),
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


def _motor_slab_block():
    cat_a, cat_b = ('C', 'D', 'E', 'F'), ('H', 'I', 'J', 'K')
    anchors = [('B5', 'Vehicle Type'),
               ('C4', 'CAT A - Go Digit, Tata, Kotak, Reliance, HDFC, ICICI, '
                      'Royal, Shriram,Bajaj,IndusInd, Zuno, Universal Sompo'),
               ('H4', 'CAT B - Iffco Tokio, New India, United, Chola, Magma, '
                      'Future Generali, National')]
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
        'memberships': [],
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
