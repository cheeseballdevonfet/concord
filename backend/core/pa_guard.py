"""s102 / D-23: a PERSONAL ACCIDENT policy priced on something other than
the health grid's own Personal Accident row.

THE RULE (Pooja, 2026-08-19 "PA policy will take health Grid PA section in
the end of the Grid"; 2026-08-26 "There are 2 policies: PA takes the health
policy, GPA takes SME Grid"): an INDIVIDUAL personal accident policy prices
on the HEALTH grid's PA block (ROW_PA - TYPE_1 FRESH 12 / RENEWAL 10, TYPE_2
15 / 12), whatever the insurer; a GROUP personal accident policy is SME
business on the SME grid's GMC/GPA/GTLI row. The SME half needs nothing
here: an insurer with no sub-line entry HOLDs on its own. The HEALTH half is
the gap this module guards. `health_rate_row` maps every insurer to its
ORDINARY row unconditionally, so a PA policy that lands on HEALTH with no
PA-conditioned entry prices on that ordinary row - a plausible number, no
hold, nothing to look at (the s99 finding, and still true). No
PA-conditioned entry exists on any live table, and the spelling an
individual PA row will carry in `Type of Policy` has never been observed
(every July row typed 'Group Personal Accident' is SME business), so the
entry cannot be written correctly yet. Until it can, a PA policy priced off
the PA row must HOLD.

WHAT THIS MODULE IS. The multi_year_guard shape: a read-only predicate over
records the engine has ALREADY computed. It recomputes nothing, imports no
engine, decides no rate. It answers one question - "when this policy is
personal accident business, did its figure come from the PA row?" - and the
run site turns a no into a HOLD.

WHAT COUNTS AS PERSONAL ACCIDENT BUSINESS. Fail-safe, the way
normalize.is_multi_year is: 'accident' anywhere in the policy's type of
policy, plan name, plan type, plan sub type or segment, or the bare token
PA / GPA as a whole word. Over-matching holds a record a human then
releases; under-matching pays on the wrong row with nothing to look at.

WHAT COUNTS AS THE PA ROW. The record's rate cell carries
`rate_row == PA_ROW_TOKEN`. An agreed candidate reading or a rule-priced
record (rate_cell None) is NOT the PA row: no candidate set names PA, and
the client named one row, not a set of readings.

RETIRED FROM THE HAPPY PATH, KEPT AS THE BACKSTOP (PA-1 / D-60,
2026-09-06). The spelling arrived by answer rather than by policy: Pooja,
2026-09-03, "PA policy in health will always come as health -PA as a
segment". So the identifier is the SEGMENT, and every declared health
insurer now carries a `health_rate_row` entry conditioned on the derived
boolean `health_pa_segment` (grid_name_maps._HEALTH_PA_SOURCES) that puts
such a policy on ROW_PA - where this guard finds it settled and stays
silent. What this guard still catches, and why it stays: a PA policy from
an insurer with no declared pair (it prices on nothing, holds on 'no
membership entry' - and this guard adds nothing); a PA policy whose
segment cell is BLANK or spelled a third way (it prices on the ordinary
row, and THIS guard holds it off the naming fields); and any row that
looks like PA business but was priced by a rule or an agreed reading
instead of the PA cell. The predicate is deliberately unchanged - it reads
the segment among the naming fields it always read.
"""
import re

from core import models

# grid_parse_specs health block, B36 'PA' - the row token the client circled.
PA_ROW_TOKEN = 'ROW_PA'

# 'accident' anywhere, or PA / GPA as a WHOLE word ('Sarvah Param' and
# 'Health QuBE' must not match; 'PA', 'Individual PA', 'GPA cover' must).
_PA_RE = re.compile(r'accident|\b(?:g?pa)\b', re.IGNORECASE)
_ATTR_FIELDS = ('type_of_policy', 'plan_name', 'plan_sub_type')


def is_personal_accident_policy(policy):
    """The ONE reading of 'personal accident business' for a stored policy."""
    attrs = policy.product_attributes or {}
    values = [policy.plan_type or '', policy.segment or '']
    values += [str(attrs.get(k) or '') for k in _ATTR_FIELDS]
    return any(_PA_RE.search(v) for v in values)


def priced_on_pa_row(record):
    """True only when the record's rate cell IS the health PA row."""
    cell = record.rate_cell
    if cell is None:
        return False
    return (cell.key or {}).get('rate_row') == PA_ROW_TOKEN


def flag_for(record):
    """None when the record is not a finding, else the verdict.

    A FINDING is a record that (a) asserts a payable figure, (b) belongs to a
    HEALTH policy, (c) is personal accident business and (d) was not priced
    on the PA row. All four are required: a HOLD is already loud, an SME
    policy's gate is its sub-line entry (a GROUP PA policy with no entry
    holds there), ordinary health business has no PA question, and a record
    already on ROW_PA is the settled case."""
    if record.status not in models.MONEY_REQUIRED_STATUSES:
        return None
    # A record that asserts a ZERO rate pays nothing on any row: the zero
    # sweep owns explained/unexplained zeros (a code-change NIL is the
    # blessed C6 rule, not a wrong row). Found by the s102 silent-pay lens:
    # a code-change PA renewal was re-held here with a reason naming "an
    # agreed candidate reading or a rule" when the provenance was the
    # transaction gate.
    if record.rate_used is not None and record.rate_used == 0:
        return None
    policy = record.policy
    if policy.product != models.ProductLine.HEALTH:
        return None
    if not is_personal_accident_policy(policy):
        return None
    if priced_on_pa_row(record):
        return None
    cell = record.rate_cell
    row = (cell.key or {}).get('rate_row') if cell is not None else None
    if row:
        priced_on = 'row %s' % row
    elif cell is not None:
        priced_on = 'a cell with no rate row'
    else:
        priced_on = 'an agreed candidate reading or a rule, not a grid cell'
    return {
        'rate_row': row,
        # Authored HERE so the hold reason, any chip and any report word the
        # same fact once.
        'note': (
            'This is a PERSONAL ACCIDENT policy priced on %s, not the '
            'health grid\'s Personal Accident row (D-23: "PA takes the '
            'health policy" grid section, the PA block at the foot of the '
            'grid). No PA entry names this insurer\'s PA business yet, so '
            'the ordinary row was used. Confirm the row before approving.'
            % priced_on),
    }


def sweep(records):
    """Findings over an already-scoped iterable - the reporting projection of
    the SAME predicate, so a screen and the run site can never disagree."""
    rows = []
    for record in records:
        flag = flag_for(record)
        if flag is None:
            continue
        policy = record.policy
        rows.append({
            'record_id': record.id,
            'policy_no': policy.policy_no,
            'partner': policy.partner.name,
            'insurer': policy.insurer,
            'rate_row': flag['rate_row'],
            'rate_used': record.rate_used,
            'net_payable': record.net_payable,
            'note': flag['note'],
        })
    rows.sort(key=lambda r: (r['partner'], r['policy_no']))
    return {'rows': rows, 'totals': {'policies': len(rows)}}
