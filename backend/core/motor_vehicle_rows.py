"""MOTOR release (s107): derive the grid `vehicle_row` token - and the
basis-matrix cell - from a policy. THE single reading of the motor source
tokens: the resolver's `vehicle_row` input and the engine's OD/TP basis
lookup both come through here, so a policy can never be one vehicle to
the rate and another to the basis.

DECLARED DATA, measured 2026-08-31 on the live July book (116 motor
policies) before a line of logic was written:
- raw `vehicle_type` carries exactly 3 spellings: 'PVT - 4W' (49),
  'PVT - 2W' (64), 'CV - GCV' (2), plus 1 blank;
- raw `type_of_policy` carries exactly 8 spellings (one only by a double
  space, which normalize_token collapses).
An unmapped spelling is ABSENT -> the policy HOLDs naming the token.
NOTHING here guesses: the two known ambiguities hold with their reasons
(NO SILENT WRONG PAYOUT):
- Go Digit + two-wheeler + TP: the book carries BOTH '2W-PVT(only TP
  policy)' and "2W-PVT(only TP 'Motor Bike' Policy - GO Digit)", and no
  July policy carries a plan name / make to pick one (measured: all 6
  such policies have plan_name=None, vehicle_make_model=None);
- IndusInd + CV-GCV: the book's 'CV - GCV - Tata, Reliance' row may or
  may not mean IndusInd (the ex-Reliance book, D-51 is about the
  STATEMENT file only) - routing it to 'CV - GCV (Other)' could
  silently mis-rate it, so it holds pending Pooja's motor-category
  answer (the 2026-09-01 mail).

The row tokens are grid_parse_specs' own (anchor-verified against the
book at load); the vehicle/policy-type members are the models.py single
sources.

PASSENGER VEHICLES (D-86, 2026-10-08). The August file is the first with
passenger-carrying vehicles: two Shriram policies, vehicle type 'CV - PCV'
and 'PCV'. Asked which passenger row each takes, finance answered "4
passenger each" - and her own sheet pays them 12% (70% book) and 35% (85%
book), which is the book's 'CV- PCV(4 to 6 Passengers)' cell on each.
So both spellings read the PASSENGER rows, picked by the Total Passengers
figure:
  4 or 5      -> 'CV- PCV(4 to 6 Passengers)'
  7 or more   -> 'CV- PCV(6 and above Passengers)'
  exactly 6   -> BOTH labels claim it; offered as a closed candidate set
                 and priced only if the two rows agree (they do not on any
                 book loaded today, so it holds and names both)
  under 4, blank or not a whole number -> HOLD, naming the column.
STILL UNREACHABLE, on purpose: the school-bus row, the plain 'PCV' row and
the insurer-named three-wheeler rows. No file has carried a spelling for
any of them, and a three-wheeler cannot be told from a taxi by a passenger
count - it must arrive as its own vehicle-type spelling, which then holds
until it is declared here.
"""
from core import models, normalize

_VT = models.MotorVehicleType
_PT = models.MotorPolicyType

# Raw vehicle_type spelling (normalize_token'd) -> canonical member.
RAW_VEHICLE_TYPES = {
    'PVT - 4W': str(_VT.PVT_CAR),
    'PVT - 2W': str(_VT.TWO_WHEELER),
    'CV - GCV': str(_VT.COMMERCIAL_VEHICLE),
    # D-86: the two passenger-vehicle spellings of the August file.
    'CV - PCV': str(_VT.MISD_PCV),
    'PCV': str(_VT.MISD_PCV),
}

# Raw type_of_policy spelling (normalize_token'd) -> canonical member.
RAW_POLICY_TYPES = {
    'BUNDLE': str(_PT.BUNDLE),
    'OD': str(_PT.OD),
    'OWN DAMAGE - 1 YEAR OD': str(_PT.OD),
    'COMPREHENSIVE': str(_PT.PACKAGE_COMPREHENSIVE),
    'COMPREHENSIVE - 1 YEAR OD AND 1 YEAR TP': str(
        _PT.PACKAGE_COMPREHENSIVE),
    'TP': str(_PT.TP),
    'THIRD PARTY - 1 YEAR TP': str(_PT.TP),
}

GO_DIGIT = 'Go Digit General Insurance Limited'
INDUSIND = 'IndusInd General Insurance'

# CV-GCV insurer-specific rows, from the book's own row labels. Any OTHER
# canonical insurer takes the book's own catch-all row - EXCEPT IndusInd
# (see module docstring).
_CV_GCV_BY_INSURER = {
    GO_DIGIT: 'CV_GCV_GO_DIGIT',
    'Tata AIG General Insurance Company Limited': 'CV_GCV_TATA_RELIANCE',
    'Royal Sundaram General Insurance Company Limited':
        'CV_GCV_ROYAL_SUNDARAM',
    'HDFC ERGO General Insurance Company Limited': 'CV_GCV_HDFC',
}
_CV_GCV_OTHER = 'CV_GCV_OTHER'

_OD_FAMILY = {str(_PT.BUNDLE), str(_PT.OD), str(_PT.PACKAGE_COMPREHENSIVE)}

# D-86: the passenger rows (module docstring). The attribute is the closure
# file's own 'Total Passengers' figure (ingestion.ATTRIBUTE_FIELDS).
PASSENGER_ATTR = 'total_passengers'
PCV_4_6_ROW = 'CV_PCV_4_6_PAX'
PCV_6_PLUS_ROW = 'CV_PCV_6PLUS_PAX'
PCV_SIX_ROWS = (PCV_4_6_ROW, PCV_6_PLUS_ROW)
PCV_SIX_WHY = (
    "a passenger vehicle with exactly 6 passengers fits TWO book rows - "
    "'CV- PCV(4 to 6 Passengers)' and 'CV- PCV(6 and above Passengers)'. "
    'Both readings are priced; the policy pays only if they agree.')


def passenger_count(policy):
    """(count, reason). count is a whole number of passengers or None with
    the reason - a blank, a fraction or a word is never read as a number."""
    raw = (policy.product_attributes or {}).get(PASSENGER_ATTR)
    text = '' if raw is None else str(raw).strip()
    if not text:
        return None, ('the Total Passengers figure is missing - a passenger '
                      'vehicle takes its grid row from it (4 to 6, or 6 and '
                      'above)')
    try:
        number = float(text)
    except ValueError:
        return None, ('Total Passengers %r is not a number - the passenger '
                      'row cannot be picked from it' % text)
    if number != int(number) or number < 0:
        return None, ('Total Passengers %r is not a whole number of '
                      'passengers' % text)
    return int(number), ''


def _pcv_row(policy):
    """(present, token, reason) for a passenger vehicle."""
    count, why = passenger_count(policy)
    if count is None:
        return False, None, why
    if count < 4:
        return False, None, (
            'a passenger vehicle with %d passenger(s) fits no passenger row '
            '(the book starts at 4); its three-wheeler rows are named per '
            'insurer and no vehicle-type spelling for one is declared'
            % count)
    if count == 6:
        return False, None, PCV_SIX_WHY
    if count < 6:
        return True, PCV_4_6_ROW, ''
    return True, PCV_6_PLUS_ROW, ''


def derive_matrix_cell(policy):
    """(vehicle_type_member, policy_type_member, reason). Members are None
    with a naming reason when a raw token is missing or unmapped - the
    caller HOLDs, never guesses."""
    vt_raw = normalize.normalize_token(policy.vehicle_type)
    if not vt_raw:
        return None, None, 'vehicle_type is blank - a motor policy cannot ' \
                           'pick a grid row or a basis without it'
    vt = RAW_VEHICLE_TYPES.get(vt_raw)
    if vt is None:
        return None, None, ('vehicle_type %r is not a declared motor '
                            'spelling (%s) - unmapped tokens hold, never '
                            'guess' % (vt_raw,
                                       ', '.join(sorted(RAW_VEHICLE_TYPES))))
    attrs = policy.product_attributes or {}
    top_raw = normalize.normalize_token(attrs.get('type_of_policy'))
    if not top_raw:
        return None, None, 'type_of_policy is blank - cannot pick the ' \
                           'OD/TP basis column'
    pt = RAW_POLICY_TYPES.get(top_raw)
    if pt is None:
        return None, None, ('type_of_policy %r is not a declared motor '
                            'spelling (%s)'
                            % (top_raw, ', '.join(sorted(RAW_POLICY_TYPES))))
    return vt, pt, ''


# ---------------------------------------------------------------------------
# The ONE closed ambiguity (s107 follow-on 31)
# ---------------------------------------------------------------------------
# Go Digit's book carries TWO two-wheeler TP-only rows and nothing on the
# policy picks between them. That is not "underivable" - the set of rows it
# could be is KNOWN, CLOSED and read off the book. So the derivation NAMES
# BOTH and the resolver's s101 candidate machinery does the rest: it resolves
# the cell lookup once per reading and prices ONLY if every reading resolves
# to the same rate and basis, holding and naming each otherwise.
#
# MEASURED 2026-09-05 on the loaded books, which is why the set is safe to
# offer: TYPE_1 CAT_A reads 22 vs 23 (disagree -> HOLD, unchanged behaviour),
# TYPE_2 CAT_A reads 27 vs 27 (agree -> price), TYPE_2 CAT_B reads 2 vs 0 -
# the MOTOR-ZERO-1 landmine - which DISAGREES and therefore holds rather than
# paying the 0. Every one of the four is NET basis, so agreement on the rate
# is agreement on the pair.
#
# This is deliberately the ONLY candidate set here. IndusInd CV-GCV stays a
# flat refusal: its question is whether a NAMED row ('CV - GCV - Tata,
# Reliance') covers this insurer at all, not a choice between two rows the
# book already offers it - an open set is not a candidate set.
GO_DIGIT_2W_TP_ROWS = ('PVT2W_TP_ONLY', 'PVT2W_TP_MOTORBIKE_GODIGIT')

GO_DIGIT_2W_TP_WHY = (
    'Go Digit two-wheeler TP fits TWO book rows - '
    "'2W-PVT(only TP policy)' and \"2W-PVT(only TP 'Motor Bike' Policy - "
    "GO Digit)\" - and nothing on the policy (no plan name, no make) picks "
    'one. Both readings are priced; the policy pays only if they agree.')


def vehicle_row_candidates(policy):
    """(candidates, reason) - the CLOSED set of grid rows this policy could
    take when `derive_vehicle_row` cannot narrow it to ONE, else ((), '').

    A candidate set is only ever returned where the book itself offers the
    rows and the ambiguity is which of THOSE applies. Anything else - an
    unknown vehicle type, a blank cell, an insurer that may not be on a
    named row at all - stays a refusal, because an open set cannot be
    priced by agreement.
    """
    vt, pt, _why = derive_matrix_cell(policy)
    if vt is None:
        return (), ''
    if (vt == str(_VT.TWO_WHEELER) and pt not in _OD_FAMILY
            and policy.insurer == GO_DIGIT):
        return GO_DIGIT_2W_TP_ROWS, GO_DIGIT_2W_TP_WHY
    if vt == str(_VT.MISD_PCV) and passenger_count(policy)[0] == 6:
        # D-86: exactly 6 passengers - the two labels overlap there.
        return PCV_SIX_ROWS, PCV_SIX_WHY
    return (), ''


def derive_vehicle_row(policy):
    """(present, token, reason). present=False carries the WHY - including
    the two deliberate ambiguity holds."""
    vt, pt, reason = derive_matrix_cell(policy)
    if vt is None:
        return False, None, reason
    if vt == str(_VT.PVT_CAR):
        if pt == str(_PT.TP):
            return True, 'PVT4W_TP_ONLY', ''
        return True, 'PVT4W_OD_BUNDLE_COMP', ''
    if vt == str(_VT.TWO_WHEELER):
        if pt in _OD_FAMILY:
            return True, 'PVT2W_OD_BUNDLE_COMP', ''
        # TP: the Go Digit Motor-Bike split (module docstring). NOT one
        # row - a CLOSED SET of two, offered to the resolver by
        # vehicle_row_candidates below.
        if policy.insurer == GO_DIGIT:
            return False, None, GO_DIGIT_2W_TP_WHY
        return True, 'PVT2W_TP_ONLY', ''
    if vt == str(_VT.COMMERCIAL_VEHICLE):
        if policy.insurer == INDUSIND:
            return False, None, (
                "IndusInd CV-GCV: whether the book's 'CV - GCV - Tata, "
                "Reliance' row covers IndusInd (the ex-Reliance book) is "
                'exactly the open motor-category question; routing it to '
                "'CV - GCV (Other)' could silently mis-rate it. Held for "
                "Pooja's answer.")
        token = _CV_GCV_BY_INSURER.get(policy.insurer, _CV_GCV_OTHER)
        return True, token, ''
    if vt == str(_VT.MISD_PCV):
        return _pcv_row(policy)
    return False, None, ('vehicle type %s has no derivable grid row on '
                         'the data the sheet carries today' % vt)
