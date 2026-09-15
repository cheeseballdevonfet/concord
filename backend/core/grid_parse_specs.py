"""S-3: declarative parse specs for the REAL referral-grid books.

SOURCE FILES (re-pointed 2026-08-03, BLESS sprint): the two JULY books
finance re-attached 2026-08-03 (OQ-10 CLOSED - "the applicable grids for
July"), pinned by md5 at parse time (the May-June books remain on disk
beside them; filename-only identification was a silent-wrong-book risk).
Every anchor label, row number, and column below was verified FIRST-HAND
against the May-June books on 2026-07-14, and the July books were
value-diffed against them first-hand on 2026-08-03: the 70% July book is
VALUE-IDENTICAL (all 6 sheets); the 85% July book differs only in 6
deleted margin notes + 1 label cell (BM2, not an anchor) + 5 REMOVED
motor D-column cells (parse as ABSENT; motor is D-2-held). The Motor
sheet's row layout differs per book (the 70-book lacks the 'PCV', 'PCV -
3 Wheeler - Shriram' and 'CV- PCV - 3 Wheeler - Shriram' rows) - so
motor rows are PER-BOOK and every parsed row is pinned by an anchor
check (a moved label BLOCKS the block; nothing silently shifts a rate).

WHAT IS PARSED vs ENUMERATED: only the primary partner-grid blocks are
parsed (the blocks the bless loads). Every OTHER block present in the
books - the two 'Large Partner' Health blocks, the 'Feb Grid changes'
strip, the 85-book's second 'Partner Health Grid' (BE2, DIVERGING
values), the Life second matrix (O..Y) + delta strip (AB..AJ) + the
hidden Life_Regular duplicates, the Motor J..L partial block + the
85-book '70 %% grid' comparison strip, the 'Large Partner SME Grid' and
the 85-only 'Partner SME Grid' (Q2, the s24 finding) - is ENUMERATED
UNPARSED with its OQ-15 reason: WHICH secondary block is in force was
never answered, and this spec never guesses it. Loading is a seam-(c)
act under session sign-off (BLESS-signoff-ANSWER-LOG.md).

BAND SCHEMES: the SA / PPT band headers the anchors verify ARE part of
the grid - declared per block under 'band_schemes' and persisted as
audited versioned data. Boundaries pinned in writing: SA exactly 10L
falls GTE-side (domain review C1, 2026-07-15); Life PPT 1-4 bin NOWHERE
(deliberate gap -> HOLD). The Health age_sa_band (SBI/NI/United rows)
gets NO scheme ON PURPOSE: age is not a captured policy input, so those
cells stay blocked -> a SBI/NI/United health policy HOLDs, never guessed
into a band.
"""
import datetime as _dt

from core import models

_VT = models.MotorVehicleType
_PT = models.MotorPolicyType

_ALL_PT = (_PT.BUNDLE, _PT.OD, _PT.PACKAGE_COMPREHENSIVE, _PT.TP)


def _matrix(vt, *pts):
    return [(str(vt), str(pt)) for pt in pts]


# --------------------------------------------------------------------------
# HEALTH (identical layout in both books)
# --------------------------------------------------------------------------

_HEALTH_ROW_LABELS = {
    7: 'Manipal Cigna', 8: 'Iffco Tokio', 10: 'Tata AIG', 11: 'ICICI',
    13: 'Nivabupa', 14: 'Bajaj Allianze',
    16: 'HDFC  Optima Secure', 17: 'HDFC (Other than OS)',
    18: 'HDFC :Non Prefered(Deductibles) - 15%',
    19: 'Non Prefered(Non Deductibles) - Optima Secure',
    20: 'Non Prefered(Non Deductibles) -other than OS',
    22: ('Star Health, Kotak Universal Sampo, Go Digit, Chola, '
         'Magma,Zuno, Future Generali, Royal, Raheja'),
    24: 'Aditya Birla,Liberty', 25: 'Care',
}

_HEALTH_ROW_TOKENS = {
    7: 'ROW_MANIPAL_CIGNA', 8: 'ROW_IFFCO_TOKIO', 10: 'ROW_TATA_AIG', 11: 'ROW_ICICI',
    13: 'ROW_NIVABUPA', 14: 'ROW_BAJAJ_ALLIANZE',
    16: 'ROW_HDFC_OPTIMA_SECURE', 17: 'ROW_HDFC_OTHER_THAN_OS',
    19: 'ROW_HDFC_NONPREF_NONDEDUCT_OS', 20: 'ROW_HDFC_NONPREF_NONDEDUCT_OTHER',
    22: 'ROW_CLUSTER_9', 24: 'ROW_ADITYA_BIRLA_LIBERTY', 25: 'ROW_CARE',
}

_HEALTH_AGE_BANDS = ('AGE_LT45_SA_GTE_10L', 'AGE_GT60_OR_SA_LT_10L',
                     'AGE_45_59_SA_GTE_10L')

_HEALTH_DIMENSIONS = {
    'rate_row': {
        'match_kind': models.DimensionMatchKind.MEMBERSHIP,
        'source_ref': 'health_rate_row', 'weight': 4,
        'vocab': sorted(set(_HEALTH_ROW_TOKENS.values())
                        | {'ROW_HDFC_NONPREF_DEDUCT', 'ROW_PA',
                           'ROW_SBI_NI_UNITED'})},
    # source 'business_type' = the resolver's DERIVED canonical
    # transaction token (normalize_transaction_type over plan_type;
    # GAP-S1h) - the vocab members are canonical, never raw spellings.
    'business_type': {'weight': 1, 'source_ref': 'business_type',
                      'vocab': ['FRESH', 'PORTABILITY', 'RENEWAL'],
                      'required': True},
    'sa_band': {'match_kind': models.DimensionMatchKind.BAND,
                'weight': 2, 'vocab': ['SA_GTE_10L', 'SA_LT_10L']},
    'age_sa_band': {'match_kind': models.DimensionMatchKind.BAND,
                    'weight': 2, 'vocab': list(_HEALTH_AGE_BANDS)},
}


def _health_block():
    main_cols = {
        'C': {'business_type': 'FRESH', 'sa_band': 'SA_GTE_10L'},
        'D': {'business_type': 'PORTABILITY', 'sa_band': 'SA_GTE_10L'},
        'E': {'business_type': 'RENEWAL', 'sa_band': 'SA_GTE_10L'},
        'G': {'business_type': 'FRESH', 'sa_band': 'SA_LT_10L'},
        'H': {'business_type': 'PORTABILITY', 'sa_band': 'SA_LT_10L'},
        'I': {'business_type': 'RENEWAL', 'sa_band': 'SA_LT_10L'},
    }
    anchors = [('B2', 'Partner Health Grid'),
               ('B4', 'Insurer'), ('C4', 'Sum Assured'),
               ('C5', 'Rs.10 Lakhs & More'),
               ('G5', 'Rs. 10 Lakhs & Below'),
               ('C6', 'Fresh'), ('D6', 'Portability'), ('E6', 'Renewal'),
               ('G6', 'Fresh'), ('H6', 'Portability'), ('I6', 'Renewal'),
               ('B29', 'SBI, New India, United'),
               ('C29', 'AGE: LESS THAN 45 & SUM ASSURED: INR. 10 LAKHS '
                       '& ABOVE'),
               ('G29', 'AGE: ABOVE 60 AND/OR SUM ASSURED: BELOW INR. 10 '
                       'LAKHS'),
               ('C32', 'AGE: BETWEEN 45-59 & SUM ASSURED: INR. 10 LAKHS '
                       '& ABOVE'),
               ('B35', 'Personal Accident'), ('B36', 'PA'),
               ('C35', 'Fresh'), ('D35', 'Renewal')]
    anchors += [('B%d' % row, label)
                for row, label in sorted(_HEALTH_ROW_LABELS.items())]
    return {
        'block_id': 'health_main', 'sheet': 'Health_Regular',
        'product': models.ProductLine.HEALTH,
        'title_cell': 'B2', 'expect_title': 'Partner Health Grid',
        'anchor_checks': anchors,
        'dimensions': _HEALTH_DIMENSIONS,
        # C5/G5 headers = the SA bands; exactly-10L falls GTE-side
        # (domain review C1, 2026-07-15). age_sa_band deliberately has
        # NO scheme (age is not a captured input - SBI/NI/United HOLD).
        'band_schemes': [{
            'dimension_name': 'sa_band', 'source_field': 'sum_insured',
            'note': 'C5/G5 headers; C1: exactly-10L is GTE-side',
            'intervals': [
                {'label': 'SA_GTE_10L', 'lower': '1000000',
                 'lower_inclusive': True, 'upper': None,
                 'upper_inclusive': False},
                {'label': 'SA_LT_10L', 'lower': '0',
                 'lower_inclusive': True, 'upper': '1000000',
                 'upper_inclusive': False},
            ],
        }],
        'tables': [
            {'kind': 'row_matrix',
             'rows': {row: {'rate_row': token}
                      for row, token in _HEALTH_ROW_TOKENS.items()},
             'columns': main_cols},
            # The Deductibles row's 15% lives ONLY in the LABEL TEXT
            # (finance 2.4: 'It applies to both') - parsed as a single
            # text-rate cell with NO sa_band/business_type key (ANY).
            {'kind': 'row_matrix',
             'rows': {18: {'rate_row': 'ROW_HDFC_NONPREF_DEDUCT'}},
             'columns': {'B': {}}},
            # SBI/NewIndia/United: the DISJUNCTIVE age-SA matrix (design
            # section 7 fix 1) as explicit joint bands.
            {'kind': 'row_matrix',
             'rows': {30: {'rate_row': 'ROW_SBI_NI_UNITED',
                           'age_sa_band': 'AGE_LT45_SA_GTE_10L'}},
             'columns': {'C': {'business_type': 'FRESH'},
                         'D': {'business_type': 'PORTABILITY'},
                         'E': {'business_type': 'RENEWAL'}}},
            {'kind': 'row_matrix',
             'rows': {30: {'rate_row': 'ROW_SBI_NI_UNITED',
                           'age_sa_band': 'AGE_GT60_OR_SA_LT_10L'}},
             'columns': {'G': {'business_type': 'FRESH'},
                         'H': {'business_type': 'PORTABILITY'},
                         'I': {'business_type': 'RENEWAL'}}},
            {'kind': 'row_matrix',
             'rows': {33: {'rate_row': 'ROW_SBI_NI_UNITED',
                           'age_sa_band': 'AGE_45_59_SA_GTE_10L'}},
             'columns': {'C': {'business_type': 'FRESH'},
                         'D': {'business_type': 'PORTABILITY'},
                         'E': {'business_type': 'RENEWAL'}}},
            {'kind': 'row_matrix',
             'rows': {36: {'rate_row': 'ROW_PA'}},
             'columns': {'C': {'business_type': 'FRESH'},
                         'D': {'business_type': 'RENEWAL'}}},
        ],
        'memberships': [{
            'name': 'health_rate_row', 'source_field': 'insurer',
            'cells': {'B7': 'ROW_MANIPAL_CIGNA', 'B8': 'ROW_IFFCO_TOKIO',
                      'B10': 'ROW_TATA_AIG', 'B11': 'ROW_ICICI',
                      'B13': 'ROW_NIVABUPA', 'B14': 'ROW_BAJAJ_ALLIANZE',
                      'B22': 'ROW_CLUSTER_9', 'B24': 'ROW_ADITYA_BIRLA_LIBERTY',
                      'B25': 'ROW_CARE', 'B29': 'ROW_SBI_NI_UNITED'},
        }],
    }


# --------------------------------------------------------------------------
# TRAVEL (identical layout in both books)
# --------------------------------------------------------------------------

def _travel_block():
    # The flat rate applies ONLY to the C6-listed insurers. The allowlist
    # is a REQUIRED membership dimension keyed on the cell (added 2026-08-03,
    # BLESS): without it the {} wildcard cell would pay ANY travel insurer
    # the flat rate - an unlisted insurer must HOLD, never be paid a rate
    # the book does not grant it (the legacy path also HOLDs it).
    return {
        'block_id': 'travel_main', 'sheet': 'Travel_Grids',
        'product': models.ProductLine.TRAVEL,
        'title_cell': 'B2', 'expect_title': 'Partner Travel Grid',
        'anchor_checks': [
            ('B3', 'Domestic & International Travel Policy'),
            ('B5', 'Insurer'), ('D5', 'Flat Rates')],
        'dimensions': {
            'insurer_allowed': {
                'match_kind': models.DimensionMatchKind.MEMBERSHIP,
                'source_ref': 'travel_insurer_allowlist',
                'weight': 1, 'required': True,
                'vocab': ['ALLOWED']},
        },
        'tables': [{'kind': 'row_matrix', 'rows': {6: {}},
                    'columns': {'D': {'insurer_allowed': 'ALLOWED'}}}],
        'memberships': [{
            'name': 'travel_insurer_allowlist', 'source_field': 'insurer',
            'cells': {'C6': 'ALLOWED'},
        }],
    }


# --------------------------------------------------------------------------
# LIFE (visible Life_Grids; identical row layout in both books)
# --------------------------------------------------------------------------

_LIFE_PLAN_ROWS = {
    8: ('ICICI Prudential Term Plan (Ex. Online)',
        'ICICI_PRU_TERM_EX_ONLINE'),
    9: ('HDFC Life Term Plan', 'HDFC_LIFE_TERM'),
    10: ('TATA AIG Term Plan (Ex. Online)', 'TATA_AIG_TERM_EX_ONLINE'),
    11: ('Axis Max Term Plan', 'AXIS_MAX_TERM'),
    12: ('Bajaj Allianz Term Plan (SPG/SPG ROP/ETOUCH)',
         'BAJAJ_TERM_SPG_ROP_ETOUCH'),
    13: ('SBI Life Term Plan (Ex. Online)', 'SBI_LIFE_TERM_EX_ONLINE'),
    15: ('ICICI Prudential Par & Non-Par', 'ICICI_PRU_PAR_NONPAR'),
    16: ('ICICI Prudential GPP Flexi', 'ICICI_PRU_GPP_FLEXI'),
    17: ('HDFC Life Par & Non-Par', 'HDFC_LIFE_PAR_NONPAR'),
    18: ('HDFC Life GPP Flexi', 'HDFC_LIFE_GPP_FLEXI'),
    19: ('TATA AIG Par & Non-Par', 'TATA_AIG_PAR_NONPAR'),
    20: ('TATA AIG GPP Flexi', 'TATA_AIG_GPP_FLEXI'),
    21: ('Axis Max Par & Non-Par', 'AXIS_MAX_PAR_NONPAR'),
    22: ('Axis Max GPP Flexi', 'AXIS_MAX_GPP_FLEXI'),
    23: ('Bajaj Allianz Par & Non-Par', 'BAJAJ_PAR_NONPAR'),
    24: ('Bajaj Allianz GPP Flexi', 'BAJAJ_GPP_FLEXI'),
    25: ('SBI Life Par & Non-Par', 'SBI_LIFE_PAR_NONPAR'),
    26: ('SBI Life GPP Flexi', 'SBI_LIFE_GPP_FLEXI'),
    28: ('ICICI Prudential RP Annuity Products', 'ICICI_PRU_RP_ANNUITY'),
    29: ('HDFC Life RP Annuity Products', 'HDFC_LIFE_RP_ANNUITY'),
    30: ('TATA AIG RP Annuity Products', 'TATA_AIG_RP_ANNUITY'),
    31: ('Axis Max RP Annuity Products', 'AXIS_MAX_RP_ANNUITY'),
    32: ('Bajaj Allianz RP Annuity Products', 'BAJAJ_RP_ANNUITY'),
    33: ('SBI Life RP Annuity Products', 'SBI_LIFE_RP_ANNUITY'),
}

_LIFE_PPT_COLS = {
    'D': 'PPT_0', 'E': 'PPT_5', 'F': 'PPT_6', 'G': 'PPT_7', 'H': 'PPT_8',
    'I': 'PPT_9', 'J': 'PPT_10_14', 'K': 'PPT_15_PLUS',
}

_LIFE_DIMENSIONS = {
    'life_plan_key': {
        'match_kind': models.DimensionMatchKind.MEMBERSHIP,
        'source_ref': 'life_plan_alias', 'weight': 4,
        'vocab': sorted(t for _l, t in _LIFE_PLAN_ROWS.values())},
    # Derived canonical transaction token (see _HEALTH_DIMENSIONS note).
    'business_type': {'weight': 1, 'source_ref': 'business_type',
                      'vocab': ['FRESH', 'RENEWAL'],
                      'required': True},
    'ppt_band': {'match_kind': models.DimensionMatchKind.BAND,
                 'weight': 2, 'vocab': sorted(_LIFE_PPT_COLS.values())},
}


def _life_block():
    anchors = [('B6', 'Type of Plan'), ('D6', 'Fresh'),
               ('L6', 'Renewals'),
               ('D7', '0'), ('E7', '5'), ('F7', '6'), ('G7', '7'),
               ('H7', '8'), ('I7', '9'), ('J7', '10-14'), ('K7', '15+'),
               ('B8', 'Pure Term'), ('B15', 'Savings / Investment'),
               ('B28', 'Annuity / Pension')]
    anchors += [('C%d' % row, label)
                for row, (label, _t) in sorted(_LIFE_PLAN_ROWS.items())]
    fresh_cols = {col: {'business_type': 'FRESH', 'ppt_band': band}
                  for col, band in _LIFE_PPT_COLS.items()}
    return {
        'block_id': 'life_main', 'sheet': 'Life_Grids',
        'product': models.ProductLine.LIFE,
        'title_cell': 'B1', 'expect_title': 'Partner Life Grid',
        'anchor_checks': anchors,
        'dimensions': _LIFE_DIMENSIONS,
        # D7..K7 headers = the PPT bands (integral years, Policy.ppt).
        # PPT 1-4 take the PPT-5 slab: Pooja 2026-08-07 (grid numbered
        # answers item 2), "for all months INCLUDING July" - so PPT_5's
        # lower edge is OUR binning of her answer while the book column
        # header still reads '5' (the anchor check above pins the header;
        # LIFE-PPT-1, applied s107). PPT 0 keeps its own row. A value in
        # no interval still HOLDs (the gap mechanism is unchanged).
        'band_schemes': [{
            'dimension_name': 'ppt_band', 'source_field': 'ppt',
            'note': 'D7..K7 headers; PPT 1-4 take the PPT 5 slab '
                    '(Pooja 2026-08-07 item 2, LIFE-PPT-1)',
            'intervals': [
                {'label': 'PPT_0', 'lower': '0', 'lower_inclusive': True,
                 'upper': '0', 'upper_inclusive': True},
                {'label': 'PPT_5', 'lower': '1', 'lower_inclusive': True,
                 'upper': '5', 'upper_inclusive': True},
                {'label': 'PPT_6', 'lower': '6', 'lower_inclusive': True,
                 'upper': '6', 'upper_inclusive': True},
                {'label': 'PPT_7', 'lower': '7', 'lower_inclusive': True,
                 'upper': '7', 'upper_inclusive': True},
                {'label': 'PPT_8', 'lower': '8', 'lower_inclusive': True,
                 'upper': '8', 'upper_inclusive': True},
                {'label': 'PPT_9', 'lower': '9', 'lower_inclusive': True,
                 'upper': '9', 'upper_inclusive': True},
                {'label': 'PPT_10_14', 'lower': '10',
                 'lower_inclusive': True, 'upper': '14',
                 'upper_inclusive': True},
                {'label': 'PPT_15_PLUS', 'lower': '15',
                 'lower_inclusive': True, 'upper': None,
                 'upper_inclusive': False},
            ],
        }],
        'tables': [
            {'kind': 'row_matrix',
             'rows': {row: {'life_plan_key': token}
                      for row, (_l, token) in _LIFE_PLAN_ROWS.items()},
             'columns': fresh_cols},
            {'kind': 'row_matrix',
             'rows': {row: {'life_plan_key': token}
                      for row, (_l, token) in _LIFE_PLAN_ROWS.items()},
             'columns': {'L': {'business_type': 'RENEWAL'}}},
        ],
        'memberships': [{
            'name': 'life_plan_alias', 'source_field': 'plan_name',
            'cells': {'C%d' % row: token
                      for row, (_l, token) in _LIFE_PLAN_ROWS.items()},
        }],
    }


# --------------------------------------------------------------------------
# MOTOR (row layout DIFFERS per book - verified first-hand 2026-07-14)
# --------------------------------------------------------------------------

_MOTOR_COMMON_TOP = {
    6: ('4W-PVT(OD Policy , Bundle Policy, Comprehensive Policy)',
        'PVT4W_OD_BUNDLE_COMP', str(models.RateBasis.OD),
        _matrix(_VT.PVT_CAR, _PT.BUNDLE, _PT.OD,
                _PT.PACKAGE_COMPREHENSIVE)),
    7: ('4W-PVT(only TP policy)', 'PVT4W_TP_ONLY',
        str(models.RateBasis.NET), _matrix(_VT.PVT_CAR, _PT.TP)),
    9: ('2W-PVT (OD Policy , Bundle Policy, Comprehensive Policy)',
        'PVT2W_OD_BUNDLE_COMP', str(models.RateBasis.NET),
        _matrix(_VT.TWO_WHEELER, _PT.BUNDLE, _PT.OD,
                _PT.PACKAGE_COMPREHENSIVE)),
    10: ('2W-PVT(only TP policy)', 'PVT2W_TP_ONLY',
         str(models.RateBasis.NET), _matrix(_VT.TWO_WHEELER, _PT.TP)),
    11: ("2W-PVT(only TP 'Motor Bike' Policy - GO Digit)",
         'PVT2W_TP_MOTORBIKE_GODIGIT', str(models.RateBasis.NET),
         _matrix(_VT.TWO_WHEELER, _PT.TP)),
    # PVT-Misc: which 1.3 vehicle type this row is (PVT vs MISD) is NOT
    # written anywhere - no matrix annotation, basis stays NET (never a
    # guessed OD).
    13: ('PVT- Miscellenous', 'PVT_MISC', str(models.RateBasis.NET), []),
}

# (label, token, basis, matrix) per row - 85 book.
_MOTOR_ROWS_85 = dict(_MOTOR_COMMON_TOP)
_MOTOR_ROWS_85.update({
    15: ('PCV', 'PCV', str(models.RateBasis.NET),
         _matrix(_VT.MISD_PCV, *_ALL_PT)),
    16: ('PCV School Bus', 'PCV_SCHOOL_BUS', str(models.RateBasis.NET),
         _matrix(_VT.MISD_PCV, *_ALL_PT)),
    17: ('PCV - 3 Wheeler - Shriram', 'PCV_3W_SHRIRAM',
         str(models.RateBasis.NET), _matrix(_VT.MISD_PCV, *_ALL_PT)),
    18: ('PCV - 3 Wheeler - Royal Sundaram', 'PCV_3W_ROYAL_SUNDARAM',
         str(models.RateBasis.NET), _matrix(_VT.MISD_PCV, *_ALL_PT)),
    20: ('CV-Non Carrier', 'CV_NON_CARRIER', str(models.RateBasis.NET),
         _matrix(_VT.COMMERCIAL_VEHICLE, *_ALL_PT)),
    22: ('CV - GCV (Other)', 'CV_GCV_OTHER', str(models.RateBasis.NET),
         _matrix(_VT.COMMERCIAL_VEHICLE, *_ALL_PT)),
    23: ('CV - GCV - Tata, Reliance', 'CV_GCV_TATA_RELIANCE',
         str(models.RateBasis.NET),
         _matrix(_VT.COMMERCIAL_VEHICLE, *_ALL_PT)),
    24: ('CV - GCV - Go Digit', 'CV_GCV_GO_DIGIT',
         str(models.RateBasis.NET),
         _matrix(_VT.COMMERCIAL_VEHICLE, *_ALL_PT)),
    25: ('CV - GCV - Royal Sundaram', 'CV_GCV_ROYAL_SUNDARAM',
         str(models.RateBasis.NET),
         _matrix(_VT.COMMERCIAL_VEHICLE, *_ALL_PT)),
    26: ('CV - GCV - HDFC', 'CV_GCV_HDFC', str(models.RateBasis.NET),
         _matrix(_VT.COMMERCIAL_VEHICLE, *_ALL_PT)),
    28: ('CV- PCV - 3 Wheeler - Shriram', 'CV_PCV_3W_SHRIRAM',
         str(models.RateBasis.NET), _matrix(_VT.MISD_PCV, *_ALL_PT)),
    29: ('CV- PCV(4 to 6 Passengers)', 'CV_PCV_4_6_PAX',
         str(models.RateBasis.NET), _matrix(_VT.MISD_PCV, *_ALL_PT)),
    30: ('CV- PCV(6 and above Passengers)', 'CV_PCV_6PLUS_PAX',
         str(models.RateBasis.NET), _matrix(_VT.MISD_PCV, *_ALL_PT)),
    31: ('CV - Miscelleneosus', 'CV_MISC', str(models.RateBasis.NET),
         _matrix(_VT.COMMERCIAL_VEHICLE, *_ALL_PT)),
})

# The 70 book LACKS the 'PCV', 'PCV - 3 Wheeler - Shriram' and 'CV- PCV -
# 3 Wheeler - Shriram' rows; later rows sit 1-2 rows higher.
_MOTOR_ROWS_70 = dict(_MOTOR_COMMON_TOP)
_MOTOR_ROWS_70.update({
    15: _MOTOR_ROWS_85[16],   # PCV School Bus
    16: _MOTOR_ROWS_85[18],   # PCV - 3 Wheeler - Royal Sundaram
    19: _MOTOR_ROWS_85[20],   # CV-Non Carrier
    21: _MOTOR_ROWS_85[22],   # CV - GCV (Other)
    22: _MOTOR_ROWS_85[23],   # CV - GCV - Tata, Reliance
    23: _MOTOR_ROWS_85[24],   # CV - GCV - Go Digit
    24: _MOTOR_ROWS_85[25],   # CV - GCV - Royal Sundaram
    25: _MOTOR_ROWS_85[26],   # CV - GCV - HDFC
    27: _MOTOR_ROWS_85[29],   # CV- PCV(4 to 6 Passengers)
    28: _MOTOR_ROWS_85[30],   # CV- PCV(6 and above Passengers)
    29: _MOTOR_ROWS_85[31],   # CV - Miscelleneosus
})

_MOTOR_DIMENSIONS = {
    # source_ref 'vehicle_row' = the DERIVED token (rate_resolver._raw_input
    # -> motor_vehicle_rows.derive_vehicle_row, the declared single-source
    # maps; s107 motor release). Before s107 this was '' and every motor
    # policy held on an underivable row.
    'vehicle_row': {'weight': 2, 'source_ref': 'vehicle_row',
                    'vocab': sorted(
        {token for _l, token, _b, _m in _MOTOR_ROWS_85.values()})},
    'category': {'match_kind': models.DimensionMatchKind.SCOPE,
                 'source_ref': 'motor_insurer_category',
                 'weight': 3, 'group_weight': 1,
                 'vocab': ['CAT_A', 'CAT_B']},
}


def _motor_block(rows):
    anchors = [('B4', 'Insurer'), ('B5', 'Vehicle Type'),
               ('C5', 'Cat A'), ('D5', 'Cat B')]
    anchors += [('B%d' % row, label)
                for row, (label, _t, _b, _m) in sorted(rows.items())]
    return {
        'block_id': 'motor_main', 'sheet': 'Motor_ Grids',
        'product': models.ProductLine.MOTOR,
        'title_cell': 'B2', 'expect_title': 'Partner Motor Grid',
        'anchor_checks': anchors,
        'dimensions': _MOTOR_DIMENSIONS,
        'tables': [{
            'kind': 'row_matrix',
            'rows': {row: {'vehicle_row': token, '_basis': basis,
                           '_matrix': matrix}
                     for row, (_l, token, basis, matrix)
                     in rows.items()},
            'columns': {'C': {'category': 'CAT_A'},
                        'D': {'category': 'CAT_B'}},
        }],
        'memberships': [{
            'name': 'motor_insurer_category', 'source_field': 'insurer',
            'cells': {'C4': 'CAT_A', 'D4': 'CAT_B'},
        }],
    }


# --------------------------------------------------------------------------
# SME (identical layout in both books; title lives at C2)
# --------------------------------------------------------------------------

_SME_ROWS = {
    7: ('Fire (Preferred/Referred)', 'FIRE_PREFERRED_REFERRED'),
    8: ('Fire (Decline)', 'FIRE_DECLINE'),
    9: ('Mega', 'MEGA'),
    10: ('IAR', 'IAR'),
    13: ('CAR/ EAR (SA < 500Cr)', 'CAR_EAR_SA_LT_500CR'),
    14: ('CAR/ EAR (SA > 500Cr)', 'CAR_EAR_SA_GT_500CR'),
    15: ('CPM (upto 10Cr)', 'CPM_UPTO_10CR'),
    16: ('CPM (> 10Cr)', 'CPM_GT_10CR'),
    19: ('GMC/GPA/GTLI', 'GMC_GPA_GTLI'),
    20: ('Tata AIG GMC', 'TATA_AIG_GMC'),
    21: ('HDFC GMC', 'HDFC_GMC'),
    24: ('Liability (ALL)', 'LIABILITY_ALL'),
    25: ('Aviation', 'AVIATION'),
    26: ('Trade Credit', 'TRADE_CREDIT'),
    29: ('Marine (Specific, Open, STOP)', 'MARINE_SPECIFIC_OPEN_STOP'),
    32: ('Burglary', 'BURGLARY'),
    33: ('Other Misc', 'OTHER_MISC'),
    34: ('Special (PET & others)', 'SPECIAL_PET_OTHERS'),
}

_SME_DIMENSIONS = {
    # RE-DECLARED s64 (RUN-SITE S-3), was EXACT over the
    # product_attributes key 'sme_sub_line': a MEMBERSHIP dimension over
    # the platform-authored `sme_sub_line_map` table, whose source_field
    # is the policy's raw `segment`. WHY THE CHANGE: the original design
    # (spec comment + RATE_GRID_MODEL_DESIGN.md) expected an
    # INGESTION-time normaliser to WRITE the attribute, but nothing ever
    # wrote it, so every real SME policy HOLDs; deriving at RESOLVE time
    # from versioned membership DATA needs no resolver code, keeps the
    # mapping re-editable without re-consolidating policies, and reuses
    # the membership ambiguity/undecidable discipline. The mapping DATA
    # itself is still owed by finance (which segment -> which sub-line;
    # Fire preferred-vs-decline and the CAR/CPM size splits need
    # match_attrs or their explicit 1:1 word) - until it lands, SME
    # policies HOLD exactly as before. NOTE: the live dimension row flips
    # only when the books are RE-LOADED (persist_draft is the only
    # RateDimension writer) - a gated act, see SPRINT_RUN_SITE_PLAN s4.
    'sub_line': {'match_kind': models.DimensionMatchKind.MEMBERSHIP,
                 'weight': 2, 'source_ref': 'sme_sub_line_map',
                 'vocab': sorted(
                     {t for _l, t in _SME_ROWS.values()}
                     | {'JEWELLERS_BLOCK'})},
    'category': {'match_kind': models.DimensionMatchKind.SCOPE,
                 'source_ref': 'sme_insurer_category',
                 'weight': 3, 'group_weight': 1,
                 'vocab': ['CAT_A', 'CAT_B']},
    # The jewellers row's columns are NAMED insurers; the raw policy
    # insurer string must literally equal a vocab token to derive (a
    # spelling mapping is future data) - else jewellers-row policies
    # HOLD, other SME rows are unaffected (their cells mismatch on
    # sub_line before the blocked insurer dim can matter).
    'insurer': {'weight': 4, 'source_ref': 'insurer',
                'vocab': ['IFFCO_TOKIO', 'ICICI_LOMBARD']},
}


def _sme_block():
    anchors = [('B5', 'Category'), ('C5', 'Cat A'), ('D5', 'Cat B'),
               ('B6', 'PROPERTY (%)'), ('B12', 'ENGINEERING (%)'),
               ('B18', 'EMPLOYEE BENEFIT (%)'), ('B23', 'LIABILITY (%)'),
               ('B28', 'MARINE (%)'), ('B31', 'MISCELLANEOUS (%)'),
               ('B36', 'Jewellers Block Policy'),
               ('C36', 'Iffco Tokio'), ('D36', 'ICICI lombard'),
               ('B37', 'Jewellers Block Policy*')]
    anchors += [('B%d' % row, label)
                for row, (label, _t) in sorted(_SME_ROWS.items())]
    return {
        'block_id': 'sme_main', 'sheet': 'SME Grids',
        'product': models.ProductLine.SME,
        'title_cell': 'C2', 'expect_title': 'Partner SME Grid',
        'anchor_checks': anchors,
        'dimensions': _SME_DIMENSIONS,
        'tables': [
            {'kind': 'row_matrix',
             'rows': {row: {'sub_line': token}
                      for row, (_l, token) in _SME_ROWS.items()},
             'columns': {'C': {'category': 'CAT_A'},
                         'D': {'category': 'CAT_B'}}},
            # Jewellers: the C/D columns are NAMED INSURERS here, not
            # Cat A/B (and the Cat B > Cat A inversion is source data).
            {'kind': 'row_matrix',
             'rows': {37: {'sub_line': 'JEWELLERS_BLOCK'}},
             'columns': {'C': {'insurer': 'IFFCO_TOKIO'},
                         'D': {'insurer': 'ICICI_LOMBARD'}}},
        ],
        'memberships': [{
            'name': 'sme_insurer_category', 'source_field': 'insurer',
            'cells': {'C4': 'CAT_A', 'D4': 'CAT_B'},
        }],
    }


# --------------------------------------------------------------------------
# Enumerated-unparsed blocks (OQ-15 territory - never guessed in force)
# --------------------------------------------------------------------------

def _enumerated(block_id, sheet, product, title_cell, expect_title,
                reason):
    return {'block_id': block_id, 'sheet': sheet, 'product': product,
            'title_cell': title_cell, 'expect_title': expect_title,
            'parse': False, 'skip_reason': reason}


_OQ15 = ('in-force choice is OQ-15 (follow-up with finance, sent by '
         'Tanish) - never guessed here')


def _common_enumerated():
    H, L, M, S = (models.ProductLine.HEALTH, models.ProductLine.LIFE,
                  models.ProductLine.MOTOR, models.ProductLine.SME)
    return [
        _enumerated('health_large_n', 'Health_Regular', H, 'N2',
                    'Large Partner Health Grid',
                    'Large Partner block #1; %s' % _OQ15),
        _enumerated('health_large_w', 'Health_Regular', H, 'W2',
                    'Large Partner Health Grid',
                    'Large Partner block #2 (duplicate title); %s'
                    % _OQ15),
        _enumerated('health_feb_changes', 'Health_Regular', H, 'AM2',
                    'Feb Grid changes',
                    'the "Feb Grid changes" strip (incl. the HDFC "all" '
                    'sub-blocks AK/AU); month-applicability is OQ-15(a)'),
        _enumerated('life_second_matrix', 'Life_Grids', L, None, None,
                    'second Life matrix at O..Y (higher rates, '
                    'unlabelled ownership) + the AB..AJ delta strip; '
                    '%s' % _OQ15),
        _enumerated('life_plus_additive', 'Life_Grids', L, 'B36',
                    'PLUS (INCREMENTAL BENEFITS)',
                    'the Life PLUS quarterly additive is a RATE_DELTA '
                    'rule family, not grid cells; finance 3.2: may be '
                    'scrapped - deliberately not modelled yet'),
        _enumerated('life_hidden_regular', 'Life_Regular', L, 'B1',
                    'Partner Life Grid',
                    'HIDDEN sheet duplicating Life_Grids with DIVERGING '
                    'values (e.g. Term PPT-5 differs); %s' % _OQ15),
        _enumerated('motor_second_block', 'Motor_ Grids', M, 'J4',
                    'Insurer',
                    'partial second motor block at J..L (own Cat A/B '
                    'lists incl. Bajaj/Oriental); %s' % _OQ15),
        _enumerated('sme_large', 'SME Grids', S, 'F2',
                    'Large Partner SME Grid',
                    'Large Partner SME block; %s' % _OQ15),
    ]


def _book_85_enumerated():
    H, M, S = (models.ProductLine.HEALTH, models.ProductLine.MOTOR,
               models.ProductLine.SME)
    return [
        _enumerated('health_second_partner_grid', 'Health_Regular', H,
                    'BE2', 'Partner Health Grid',
                    '85-book-only SECOND "Partner Health Grid" with '
                    'DIVERGING values (e.g. Manipal Fresh>=10L 24pct vs '
                    'the B-block 29.14pct); ' + _OQ15),
        _enumerated('motor_70pct_comparison', 'Motor_ Grids', M, 'U3',
                    '70 % grid',
                    '85-book-only "70 % grid" comparison strip; '
                    'reference only, not this book\'s grid'),
        _enumerated('sme_partner_sme_grid_q', 'SME Grids', S, 'Q2',
                    'Partner SME Grid',
                    '85-book-only second "Partner SME Grid" block '
                    '(Q2:R37, hardcoded values) - the s24 NEW FINDING, '
                    'asked in OQ-15(b)'),
    ]


EXPECT_SHEETS = ['Health_Regular', 'Travel_Grids', 'Life_Grids',
                 'Life_Regular', 'Motor_ Grids', 'SME Grids']

# The JULY books (OQ-10 CLOSED 2026-08-03: finance re-attached the
# in-force files; md5s recorded in the RECEIVED log + the ANSWER LOG and
# ASSERTED at parse time - the May-June books remain on disk beside
# these, so filename-only identification is a silent-wrong-book risk).
# Filenames EXACTLY as on disk: the 85% file has a DOUBLE space before
# '85%' and no '2026_07' token; the 70% file has the '2026_07' token.
# Load inputs pinned declaratively (never typed free-hand at load time):
# slab mapping = the s24-pinned OQ-10 direction re-confirmed 2026-08-03
# (Regular = TYPE_1 = the 70% book; SAAS = TYPE_2 = the 85% book);
# effective month = the July cycle finance named.
_JULY = _dt.date(2026, 7, 1)

_JULY_LOAD_REF = 'BLESS load 2026-08-03'

BOOK_85 = {
    'label': '85pct book (JULY, concod Tanish, md5-pinned)',
    'path_rel': ('client_data/Referral Grids July for Health, Motor, '
                 'Life, SME , Travel  85% _concod Tanish.xlsx'),
    'md5': 'f21131e5ac7ca8c2a23f586212da87fc',
    'load_ref': _JULY_LOAD_REF,
    'slab_code': 'TYPE_2',
    'effective_month': _JULY,
    'expect_sheets': EXPECT_SHEETS,
    'blocks': ([_health_block(), _travel_block(), _life_block(),
                _motor_block(_MOTOR_ROWS_85), _sme_block()]
               + _common_enumerated() + _book_85_enumerated()),
}

BOOK_70 = {
    'label': '70pct book (JULY, 2026_07 concod Tanish, md5-pinned)',
    'path_rel': ('client_data/Referral Grids July for Health, Motor, '
                 'Life, SME , Travel 2026_07 _ 70% concod Tanish.xlsx'),
    'md5': '0e6de6ee9b02de67cb9aa7b12234ab38',
    'load_ref': _JULY_LOAD_REF,
    'slab_code': 'TYPE_1',
    'effective_month': _JULY,
    'expect_sheets': EXPECT_SHEETS,
    'blocks': ([_health_block(), _travel_block(), _life_block(),
                _motor_block(_MOTOR_ROWS_70), _sme_block()]
               + _common_enumerated()),
}

# --------------------------------------------------------------------------
# The MAY-JUNE books (GRID-1, 2026-08-27). Pooja, 2026-08-26 (D-43/D-48):
# "we will apply the grids as per the month policy" - a May or June policy
# must price on the May-June book, not July's. ONE version set at
# 2026-05-01 covers BOTH months: rate_resolver picks the latest ACTIVE
# version with effective_month <= as_of, and as_of is the POLICY ISSUE
# DATE (rate_resolver.resolve_rate: as_of or policy.issue_date or
# policy.start_date), so a June policy resolves the May version. A
# 2026-06-01 set would be provenance only and is deliberately NOT created.
#
# THE BOOKS MATCH JULY on every cell this spec parses - two independent
# type-sensitive cell-by-cell diffs of all six sheets' used ranges: the
# 70% pair is 0 differing cells of 8,587; the 85% pair is 12 of 9,682,
# and all 12 sit outside the parsed blocks (1 gutter label + 6 handwritten
# margin notes in parse:False Health columns + the 5 motor cells below).
#
# WHY THE MOTOR BLOCK IS ENUMERATED, NEVER PARSED, IN THESE TWO ENTRIES:
# see _MAYJUN_MOTOR_SKIP. Measured first-hand 2026-08-27.
_MAYJUN = _dt.date(2026, 5, 1)
_MAYJUN_LOAD_REF = 'GRID-1 load 2026-08-27 (D-43: grids apply per policy month)'

_MAYJUN_MOTOR_SKIP = (
    'MAY-JUNE-ONLY HAZARD - deliberately NOT parsed. The 85% May-June '
    'book Cat B column carries five LIVE FORMULAS that July deleted: '
    'D18 =V18*(85/70) and D23..D26 =V23..V26*(85/70). Columns U/V are the '
    '"70 % grid" COMPARISON STRIP, not this book grid, so those five '
    'formulas gross a Cat A rate up into the Cat B column (cached 22/30/'
    '27/25, equal to this book own Cat A figures). Worse, V18 is BLANK, '
    'so D18 cached value is 0 - and openpyxl data_only reads that cached '
    '0, which grid_loader would store as an EXPLICIT 0.00 payout rate for '
    'PCV - 3 Wheeler - Royal Sundaram, exactly the "a blank is ABSENT '
    '(HOLD), never a 0-cell" rule inverted (D11 does the same over a '
    'blank V11, as July does). These whole-book specs leave motor '
    'enumerated; the May-June motor block loads through '
    'BOOK_85_MAYJUN_MOTOR / BOOK_70_MAYJUN_MOTOR (s109 follow-on 10), '
    'which leave the five cells July left blank undeclared.')


def _mayjun_blocks(book_85):
    """The May-June blocks: every July block EXCEPT motor, which is
    enumerated-unparsed instead (_MAYJUN_MOTOR_SKIP). The four parsed
    block builders are the SAME functions the July entries call, so the
    dimension declarations are byte-identical - which is what makes the
    load safe: RateDimension is keyed on (product, name, is_active) with
    NO effective_month, and grid_loader re-syncs token_vocabulary,
    match_kind and source_ref IN PLACE on the live row. Identical
    declarations mean zero writes, so loading May cannot retroactively
    change how July resolves. Never hand-copy these declarations."""
    blocks = [_health_block(), _travel_block(), _life_block(),
              _sme_block(),
              _enumerated('motor_main', 'Motor_ Grids',
                          models.ProductLine.MOTOR, 'B2',
                          'Partner Motor Grid', _MAYJUN_MOTOR_SKIP)]
    blocks += _common_enumerated()
    if book_85:
        blocks += _book_85_enumerated()
    return blocks


BOOK_85_MAYJUN = {
    'label': '85pct book (MAY-JUNE, md5-pinned)',
    'path_rel': ('client_data/85%  Referral Grids May June for Health, '
                 'Motor, Life, SME , Travel 2026_07 (1).xlsx'),
    'md5': '57bfc2a5a16dbe67e1e86b194e65b24f',
    'load_ref': _MAYJUN_LOAD_REF,
    'slab_code': 'TYPE_2',
    'effective_month': _MAYJUN,
    'expect_sheets': EXPECT_SHEETS,
    'blocks': _mayjun_blocks(book_85=True),
}

BOOK_70_MAYJUN = {
    'label': '70pct book (MAY-JUNE, md5-pinned)',
    'path_rel': ('client_data/Referral Grids May June for Health, Motor, '
                 'Life, SME , Travel 2026_07 _ 70% (1).xlsx'),
    'md5': '1a5c103d780e13991268a657c8659f9b',
    'load_ref': _MAYJUN_LOAD_REF,
    'slab_code': 'TYPE_1',
    'effective_month': _MAYJUN,
    'expect_sheets': EXPECT_SHEETS,
    'blocks': _mayjun_blocks(book_85=False),
}

# --------------------------------------------------------------------------
# THE APRIL book (s109, 2026-09-10). Pooja, 2026-09-09 item 4, verbatim
# "April Alone" (D-64), on "does the AMJ book govern April alone, or May
# too?" - so the AMJ file is April's grid and the May-June book applies
# from 1 May. With D-43 (a policy takes its own month's grid) April is a
# THIRD version month, and per her 03-Sep "at that time we had only regular
# partners(70%) grid" there is ONE April book - TYPE_1 - and no April TYPE_2
# version by design.
#
# MEASURED 2026-09-03 (the answer log) and re-measured 2026-09-10: the
# book's Travel, Life and SME blocks are CELL-IDENTICAL to the May-June 70%
# book (0 differing cells in each sheet), so those three parse through the
# SAME block builders and load as the 2026-04-01 TYPE_1 versions. Its
# HEALTH block is NOT the May-June shape (no Portability column - Fresh /
# Renewal only; Manipal Cigna + Iffco Tokio on ONE row; no Bajaj Allianze
# and no HDFC rows; PA Fresh only) and its MOTOR block differs too (four
# Cat A / four Cat B insurers, 4W-PVT only-TP 32%, three rows absent) -
# both are ENUMERATED, never parsed here: an April health or motor policy
# HOLDs for want of a version until each block gets its own spec, read
# WITH the client. No April policy of either line exists on any book.
_APRIL = _dt.date(2026, 4, 1)
_APRIL_LOAD_REF = 's109 load 2026-09-10 (D-64: the AMJ book is April alone)'

_APRIL_HEALTH_SKIP = (
    'APRIL-ONLY SHAPE - deliberately NOT parsed. The AMJ health block '
    'has NO Portability column (Fresh / Renewal per sum-insured band), '
    'carries Manipal Cigna and Iffco Tokio on ONE row at 18%, has no '
    'Bajaj Allianze and no HDFC rows, and its PA block is Fresh-only - '
    'so the May-June/July health spec BLOCKS on it (anchor_mismatch at '
    'Health_Regular!G5, measured 2026-09-03). It needs its own spec, '
    'read with the client, the day an April health policy exists - none '
    'does. An April health policy HOLDs for want of a version, never '
    'prices on a later month.')

_APRIL_MOTOR_SKIP = (
    'APRIL-ONLY SHAPE - deliberately NOT parsed. The AMJ motor block lists '
    'four Cat A insurers (Go Digit, Tata, Kotak, Reliance) and four Cat B '
    '(Iffco Tokio, New India, United, Chola), prices 4W-PVT only-TP at 32% '
    'against 30%, and lacks three rows the later books carry - the July '
    'motor spec BLOCKS on it (Motor_ Grids!B16). No April motor policy '
    'exists; one would HOLD for want of a version.')


def _april_blocks():
    """The April blocks: travel, life and SME through the SAME builders as
    July and May-June (identical dimension declarations - zero writes on
    the live RateDimension rows, see _mayjun_blocks); health and motor
    enumerated-unparsed with their own reasons."""
    blocks = [_travel_block(), _life_block(), _sme_block(),
              _enumerated('health_main', 'Health_Regular',
                          models.ProductLine.HEALTH, 'B2',
                          'Partner Health Grid', _APRIL_HEALTH_SKIP),
              _enumerated('motor_main', 'Motor_ Grids',
                          models.ProductLine.MOTOR, 'B2',
                          'Partner Motor Grid', _APRIL_MOTOR_SKIP)]
    blocks += _april_enumerated()
    return blocks


def _april_enumerated():
    """The April book's OWN enumerated strips: the health sheet is
    narrower (30 x 42), so its two 'Large Partner Health Grid' blocks and
    the 'Feb Grid changes' strip sit at L2 / U2 / AK2, not N2 / W2 / AM2 -
    measured 2026-09-10 (row 2 non-empty cells: B, H, L, U, AC, AK). The
    July list's other five entries hold at the same cells in this book."""
    H, L, M, S = (models.ProductLine.HEALTH, models.ProductLine.LIFE,
                  models.ProductLine.MOTOR, models.ProductLine.SME)
    return [
        _enumerated('health_large_l', 'Health_Regular', H, 'L2',
                    'Large Partner Health Grid',
                    'April book: Large Partner block #1 (at L2 here); %s'
                    % _OQ15),
        _enumerated('health_large_u', 'Health_Regular', H, 'U2',
                    'Large Partner Health Grid',
                    'April book: Large Partner block #2 (at U2 here); %s'
                    % _OQ15),
        _enumerated('health_feb_changes', 'Health_Regular', H, 'AK2',
                    'Feb Grid changes',
                    'April book: the "Feb Grid changes" strip (at AK2 '
                    'here); month-applicability is OQ-15(a)'),
        _enumerated('life_second_matrix', 'Life_Grids', L, None, None,
                    'second Life matrix + delta strip; %s' % _OQ15),
        _enumerated('life_plus_additive', 'Life_Grids', L, 'B36',
                    'PLUS (INCREMENTAL BENEFITS)',
                    'the Life PLUS quarterly additive is a RATE_DELTA '
                    'rule family, not grid cells'),
        _enumerated('life_hidden_regular', 'Life_Regular', L, 'B1',
                    'Partner Life Grid',
                    'HIDDEN sheet duplicating Life_Grids; %s' % _OQ15),
        _enumerated('motor_second_block', 'Motor_ Grids', M, 'J4',
                    'Insurer',
                    'partial second motor block at J..L; %s' % _OQ15),
        _enumerated('sme_large', 'SME Grids', S, 'F2',
                    'Large Partner SME Grid',
                    'Large Partner SME block; %s' % _OQ15),
    ]


BOOK_70_APRIL = {
    'label': '70pct book (APRIL, the AMJ file, md5-pinned)',
    'path_rel': ('client_data/Referral Grids AMJ for Health, Motor, Life, '
                 'SME , Travel 2026_07.xlsx'),
    'md5': '79fb61724cc5a4d4716cd83ffe4c5ef6',
    'load_ref': _APRIL_LOAD_REF,
    'slab_code': 'TYPE_1',
    'effective_month': _APRIL,
    'expect_sheets': EXPECT_SHEETS,
    'blocks': _april_blocks(),
}

# --------------------------------------------------------------------------
# THE MAY-JUNE MOTOR LOADS (s109 follow-on 10, 2026-09-15). The July cycle
# carries May- and June-dated motor policies, and D-43 prices each on its own
# month's grid - but the May-June motor block was never parsed
# (_MAYJUN_MOTOR_SKIP), so every one HOLDs, while finance's own July sheet
# pays them. Measured first-hand the same day, cell by cell against the
# JULY books (and pinned by tests_grid_mayjun):
#   * the 70% May-June motor block equals the July 70% block on every cell;
#   * the 85% May-June motor block equals the July 85% block on every cell
#     EXCEPT five Cat B cells where May-June keeps a formula over the book's
#     own "70 % grid" comparison strip (=V*(85/70)) that July deleted:
#     D18 caches 0 over a blank V18 (a real 0.00 rate to any reader) and
#     D23..D26 gross a Cat A rate up into Cat B. (D11 caches 0 in BOTH
#     books - July stores that cell too, MOTOR-ZERO-1 - so it loads as
#     July's does and the zero sweep holds any policy that reads it.)
# So these specs parse the motor block ONLY (the other products loaded
# 2026-08-27 as the May-June versions and stay enumerated here), and on the
# 85% book those five Cat B cells are simply NOT DECLARED - absent, so a
# policy that would read one HOLDs, exactly as it does on July, where the
# same cells are blank. Every other cell loads as the book prints it.
# --------------------------------------------------------------------------
_MAYJUN_MOTOR_LOAD_REF = ('MAYJUN-MOTOR load 2026-09-15 (s109 follow-on 10; '
                          "D-43: a policy takes its own month's grid)")

MAYJUN_85_CAT_B_HAZARD_ROWS = (18, 23, 24, 25, 26)


def _mayjun_motor_block(rows, cat_b_absent_rows=()):
    """The July motor block over `rows`, with the Cat B column left
    undeclared on `cat_b_absent_rows` (their Cat A cells still load)."""
    block = _motor_block(rows)
    table = block['tables'][0]
    tables = [dict(table, rows={r: v for r, v in table['rows'].items()
                                if r not in cat_b_absent_rows})]
    cat_a_only = {r: v for r, v in table['rows'].items()
                  if r in cat_b_absent_rows}
    if cat_a_only:
        tables.append(dict(table, rows=cat_a_only,
                           columns={'C': table['columns']['C']}))
    block['tables'] = tables
    return block


def _mayjun_motor_only_blocks(book_85):
    """Motor parsed; the four other main blocks enumerated-unparsed (they
    are already the ACTIVE May-June versions - a second load would be a
    second version of the same month)."""
    H, T, L, S = (models.ProductLine.HEALTH, models.ProductLine.TRAVEL,
                  models.ProductLine.LIFE, models.ProductLine.SME)
    loaded = ('loaded 2026-08-27 as the May-June version (GRID-1); the '
              'May-June motor act parses the motor block only')
    blocks = [
        _mayjun_motor_block(_MOTOR_ROWS_85 if book_85 else _MOTOR_ROWS_70,
                            MAYJUN_85_CAT_B_HAZARD_ROWS if book_85 else ()),
        _enumerated('health_main', 'Health_Regular', H, 'B2',
                    'Partner Health Grid', loaded),
        _enumerated('travel_main', 'Travel_Grids', T, 'B2',
                    'Partner Travel Grid', loaded),
        _enumerated('life_main', 'Life_Grids', L, 'B1',
                    'Partner Life Grid', loaded),
        _enumerated('sme_main', 'SME Grids', S, 'C2',
                    'Partner SME Grid', loaded),
    ]
    blocks += _common_enumerated()
    if book_85:
        blocks += _book_85_enumerated()
    return blocks


BOOK_85_MAYJUN_MOTOR = dict(
    BOOK_85_MAYJUN,
    label='85pct book (MAY-JUNE MOTOR, md5-pinned)',
    load_ref=_MAYJUN_MOTOR_LOAD_REF,
    blocks=_mayjun_motor_only_blocks(book_85=True))

BOOK_70_MAYJUN_MOTOR = dict(
    BOOK_70_MAYJUN,
    label='70pct book (MAY-JUNE MOTOR, md5-pinned)',
    load_ref=_MAYJUN_MOTOR_LOAD_REF,
    blocks=_mayjun_motor_only_blocks(book_85=False))

REAL_BOOKS = (BOOK_85, BOOK_70, BOOK_85_MAYJUN, BOOK_70_MAYJUN,
              BOOK_70_APRIL)

# Kept OUT of REAL_BOOKS on purpose: they re-read the May-June FILES (same
# path and md5 as BOOK_*_MAYJUN) for one block, and REAL_BOOKS' invariants -
# one entry per (slab, month), unique paths and pins, the whole-book loads -
# stay true. scripts/s109_mayjun_motor.py loads them.
MAYJUN_MOTOR_BOOKS = (BOOK_85_MAYJUN_MOTOR, BOOK_70_MAYJUN_MOTOR)


# --------------------------------------------------------------------------
# OPERABILITY-1 slice C (s107 follow-on 22): the declared SHAPES an operator
# may load a NEW month's book against, from the Grid Loads screen. A shape is
# one of the pinned real-book specs above MINUS its per-load provenance (the
# path, the md5 pin, the effective month, the load_ref) - the shape (sheet
# inventory + blocks) stays code by design (SPRINT_OPERABILITY_BRIEF slice
# C: "the spec edits stay code"); the provenance comes from the load act
# itself - the uploaded file's own md5, the operator's month and note - and
# is recorded on the GridLoadBatch and in every version's source_ref. A book
# that does not fit its shape refuses exactly as the pinned load would
# (sheet inventory, anchors, vocabulary, every GAP-S2i lint), and the
# resolver's rule that only an ACTIVE version prices is untouched.
DECLARED_SHAPES = (
    ('JULY_85', '85% book, July 2026 layout (motor parsed)', BOOK_85),
    ('JULY_70', '70% book, July 2026 layout (motor parsed)', BOOK_70),
    ('MAYJUN_85', '85% book, May-June 2026 layout (motor enumerated, '
                  'not parsed)', BOOK_85_MAYJUN),
    ('MAYJUN_70', '70% book, May-June 2026 layout (motor enumerated, '
                  'not parsed)', BOOK_70_MAYJUN),
    ('APRIL_70', '70% book, April 2026 layout (travel, life, SME parsed; '
                 'health and motor enumerated, not parsed)', BOOK_70_APRIL),
)

_SHAPE_PROVENANCE_KEYS = ('path_rel', 'md5', 'load_ref', 'effective_month')


def shape_spec(code, label, shapes=None):
    """The parse spec for a declared shape: the base book's sheets + blocks
    + slab, with NO md5 pin, path, month or load_ref (those are the load
    act's own). Unknown code -> KeyError (the caller refuses loudly).
    `shapes` defaults to DECLARED_SHAPES; the tests pass a synthetic one."""
    for shape_code, _shape_label, base in (shapes or DECLARED_SHAPES):
        if shape_code == code:
            spec = {k: v for k, v in base.items()
                    if k not in _SHAPE_PROVENANCE_KEYS}
            spec['label'] = label
            spec['shape_code'] = code
            return spec
    raise KeyError(code)


def shape_choices(shapes=None):
    """What the screen offers: code, label, slab, and which blocks the shape
    PARSES vs merely enumerates (an operator sees up front that a May-June
    shape never loads motor)."""
    out = []
    for code, label, base in (shapes or DECLARED_SHAPES):
        parsed = [b['block_id'] for b in base['blocks'] if b.get('parse', True)
                  and not b.get('skip_reason')]
        enumerated = [b['block_id'] for b in base['blocks']
                      if b['block_id'] not in parsed]
        out.append({'code': code, 'label': label,
                    'slab_code': base['slab_code'],
                    'expect_sheets': list(base['expect_sheets']),
                    'parsed_blocks': parsed,
                    'enumerated_blocks': enumerated})
    return out
