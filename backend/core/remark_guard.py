"""F-4: the Fire Preferred-vs-Decline flag the resolver CANNOT READ.

THE GAP, in one sentence: D-22 settles that a Fire policy is Preferred unless
the **Remark** column says otherwise (Pooja, WhatsApp 2026-08-14: "Let's keep
it as a column 'Remark '; it will be convenient for the operations team") -
and nothing in the rate path can see that column.

WHY IT CANNOT. `rate_resolver._membership_lookup` matches `match_attrs`
against `policy.product_attributes` ONLY. `Policy.remark` is a plain model
field, and the July book's product_attributes carry `fuel_type`, `plan_name`,
`plan_sub_type`, `type_of_policy`, `vehicle_make_model`, `vehicle_no` - no
remark. Nor can the condition be inverted: an entry requiring `remark: ''`
is treated as MISSING -> UNDECIDABLE by the resolver, which is not the same
statement as "the remark is blank".

So `sme_sub_line_map` (applied 2026-08-14) maps Fire to
FIRE_PREFERRED_REFERRED **unconditionally**. On the July book that is exactly
right and it is measured, not assumed: 0 of 142 policies carry any remark at
all. In a later cycle a Decline would price 12.0/15.0 instead of 4.0/5.0 -
THREE TIMES TOO HIGH, with nothing on any screen to say so. That is the one
failure shape this product exists to prevent.

WHAT THIS MODULE IS. The narrowest possible guard: a read-only predicate over
records the engine has ALREADY computed. It recomputes nothing, imports no
engine, and decides no rate. It answers one question - "was this priced on the
Preferred row while carrying a remark nobody has read?" - and the run site
turns a yes into a HOLD. An explicit refusal beats a plausible guess.

WHY A GUARD RATHER THAN THE REAL FIX. The real fix is for ingestion to derive
a token from the Remark column so the mapping can price both rows. It is NOT
built, deliberately: the column was decided on 2026-08-14 and NO remark value
has ever reached us, so a parser written today would be guessing at strings
("Decline", "declined", "Fire (Decline)", "DEC"). A parser that guesses wrong
is worse than none, because it looks like it worked. This guard fails LOUDLY
on the first real remark instead - which is what turns the guess into a
measurement.

DELIBERATE OVER-HOLD. If operations later use Remark for unrelated notes,
Fire policies carrying them will hold too. That is accepted and it is the
house rule, stated in payout_holds: an over-hold is recoverable at release, an
over-pay is not. Narrowing belongs with the real fix, against real values.

SCOPE. Keyed on the RESOLVED sub-line token, not on a `type_of_policy` string
- what actually priced the record, never a spelling we hoped for. Only
FIRE_PREFERRED_REFERRED, the row we assume by DEFAULT, is guarded: a record
that resolved FIRE_DECLINE was decided by something, not assumed, and must not
be second-guessed here.
"""
from core import models

# The sub-line the Preferred/Referred assumption prices on. FIRE_DECLINE is
# deliberately NOT here - see SCOPE above.
ASSUMED_FIRE_SUB_LINE = 'FIRE_PREFERRED_REFERRED'


def resolved_sub_lines(record):
    """EVERY sub-line token the resolver priced this record on, as a tuple.
    Read from the stored `applied_rules` provenance snapshot - never
    re-derived, and never parsed out of the cell signature string when a
    structured field carries the same fact. Normally one token; under an
    s101 CANDIDATE SET the record priced because every candidate row agreed,
    so each candidate is a row it was priced on and the assumed Fire row
    counts if it is among them (the same reading the resolver took)."""
    applied = record.applied_rules or {}
    dims = applied.get('dimensions') or {}
    sub = dims.get('sub_line') or {}
    tokens = list(sub.get('tokens') or [])
    if not tokens:
        tokens = list(sub.get('candidates') or [])
    return tuple(tokens)


def resolved_sub_line(record):
    """The single sub-line token the resolver landed on, or None (the
    pre-s101 reading, kept for callers that want exactly one)."""
    tokens = resolved_sub_lines(record)
    return tokens[0] if len(tokens) == 1 else None


def _remark(record):
    return (record.policy.remark or '').strip()


def flag_for(record):
    """None when the record is not a finding, else the verdict.

    A FINDING is a record that (a) asserts a payable figure, (b) was priced on
    the ASSUMED Fire row, and (c) carries a remark no part of the rate path
    can read. All three are required: a HOLD is already loud, a non-Fire row
    has no Preferred/Decline split to get wrong, and a blank remark IS the
    blessed Preferred case (D-15/D-22) and must be left alone."""
    if record.status not in models.MONEY_REQUIRED_STATUSES:
        return None
    if ASSUMED_FIRE_SUB_LINE not in resolved_sub_lines(record):
        return None
    remark = _remark(record)
    if not remark:
        return None
    return {
        'sub_line': ASSUMED_FIRE_SUB_LINE,
        'remark': remark,
        # Authored HERE so the hold reason, any future chip and any report
        # word the same fact once.
        'note': (
            'This Fire policy was priced on the Preferred/Referred row by '
            'DEFAULT, but it carries a Remark the rate rules cannot read: '
            '"%s". The Remark column is what decides Preferred vs Decline '
            '(finance, 2026-08-14), and Decline pays a different rate. '
            'Confirm which line applies before approving.' % remark[:200]),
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
            'remark': flag['remark'],
            'rate_used': record.rate_used,
            'net_payable': record.net_payable,
            'note': flag['note'],
        })
    rows.sort(key=lambda r: (r['partner'], r['policy_no']))
    return {'rows': rows, 'totals': {'policies': len(rows)}}
