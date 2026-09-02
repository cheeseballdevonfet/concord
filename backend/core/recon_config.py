"""DR-1 reconciliation-layer config resolver (RECON-TOL + RECON-SLA).

The versioned, audited read/write layer over models.ReconConfig - the recon
analogue of engine.resolve_config, but DELIBERATELY SEPARATE from the engine
money path (seam (a)): these thresholds tune MATCHING + the hold-aging SLA, they
never compute or recompute a payout. Kept out of the engine ConfigKey vocabulary
so they can never be mistaken for an engine rule - never in the resolver,
never rendered as a money rule; they may share the Calc Config SCREEN
only as a visibly separate section (D-53, OPERABILITY-1).

CONFIG, NOT CODE: recon.py reads a tolerance / SLA from HERE, never a hardcoded
constant. Until finance sets a value (gating input D-4), a safe code DEFAULT
applies so behaviour is fully defined AND byte-identical to the pre-DR-1 engine:
  - PREMIUM_TOLERANCE default 0  -> exact premium match (today's Check 2)
  - HOLD_SLA_DAYS   default 7    -> the reviewer-recommended first-escalation SLA
Resolution mirrors engine.resolve_config: the latest non-archived row effective
on-or-before `as_of` wins; a superseded value survives only as history.
"""
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from django.db import transaction

from core import models

# Safe code defaults (used when no active ReconConfig row exists). Tolerance 0
# keeps Check 2 exact -> the pre-DR-1 behaviour is byte-identical until set.
DEFAULT_PREMIUM_TOLERANCE = Decimal('0')
DEFAULT_HOLD_SLA_DAYS = 7


def _resolve(key, as_of):
    """The active value for `key` effective on-or-before `as_of`, or None.
    Latest non-archived effective_month wins (engine.resolve_config's rule)."""
    return (models.ReconConfig.objects
            .filter(key=key, is_archived=False, effective_month__lte=as_of)
            .order_by('-effective_month', '-id')
            .values_list('value', flat=True)
            .first())


def premium_tolerance(as_of):
    """The absolute premium-match tolerance (rupees) effective at `as_of`.
    Defaults to 0 (exact match) when unset - so Check 2 stays byte-identical."""
    value = _resolve(models.ReconConfigKey.PREMIUM_TOLERANCE, as_of)
    return DEFAULT_PREMIUM_TOLERANCE if value is None else value


def hold_sla_days(as_of):
    """The hold-aging SLA in whole days effective at `as_of`. Defaults to 7."""
    value = _resolve(models.ReconConfigKey.HOLD_SLA_DAYS, as_of)
    return DEFAULT_HOLD_SLA_DAYS if value is None else int(value)


def _snapshot(row):
    """The audited shape of one ReconConfig row."""
    return {
        'key': row.key,
        'value': str(row.value),
        'effective_month': str(row.effective_month),
        'is_archived': row.is_archived,
        'note': row.note,
    }


# Entry validation (refuter s107 follow-on 20 - the first cut accepted any
# finite-or-not Decimal: an 11-digit tolerance was COMMITTED with its audit
# row and then every read of recon config, the reconciliation run included,
# raised InvalidOperation with no route to remove it). Bounds are DATA about
# the column and the domain, checked LOUDLY before anything is written.
SLA_MAX_DAYS = 3650                    # a decade; anything longer is a typo
TOLERANCE_MAX = Decimal('9999999999')  # DecimalField(14, 4): 10 integer digits
QUANTUM = Decimal('0.0001')            # the column's own scale
NOTE_MAX = 500


def _parse_value(key, value):
    """The stored Decimal for `value`, or a ValueError that names the rule.
    Accepts a number or a numeric string; refuses bool/list/dict, NaN and
    infinities, negatives, more than 4 decimal places, anything the column
    cannot hold, a fractional or absurd SLA. Returns the value QUANTIZED to
    the column's scale so the audit snapshot equals what the database holds."""
    if isinstance(value, bool) or not isinstance(value, (str, int, float, Decimal)):
        raise ValueError('A recon config value must be a number (got %s).'
                         % type(value).__name__)
    try:
        dec = Decimal(str(value).strip())
    except InvalidOperation:
        raise ValueError('A recon config value must be a number (got %r).' % (value,))
    if not dec.is_finite():
        raise ValueError('A recon config value must be a finite number (got %s).'
                         % value)
    if dec < 0:
        raise ValueError('A recon config value must be >= 0 (got %s).' % dec)
    exponent = dec.as_tuple().exponent
    if isinstance(exponent, int) and -exponent > 4:
        raise ValueError('A recon config value may carry at most 4 decimal '
                         'places (got %s).' % dec)
    if key == models.ReconConfigKey.HOLD_SLA_DAYS:
        if dec != dec.to_integral_value():
            raise ValueError('HOLD_SLA_DAYS must be a whole number of days '
                             '(got %s).' % dec)
        if dec > SLA_MAX_DAYS:
            raise ValueError('HOLD_SLA_DAYS must be at most %d days (got %s).'
                             % (SLA_MAX_DAYS, dec))
    elif dec > TOLERANCE_MAX:
        raise ValueError('PREMIUM_TOLERANCE must be at most %s (got %s).'
                         % (TOLERANCE_MAX, dec))
    # Exact by construction (<= 4 dp was just checked) - the explicit
    # rounding mode is D-1 discipline for anything stored beside money.
    return dec.quantize(QUANTUM, rounding=ROUND_HALF_UP)


def _clean_note(note):
    text = '' if note is None else str(note).strip()
    if len(text) > NOTE_MAX:
        raise ValueError('The note must be at most %d characters (got %d).'
                         % (NOTE_MAX, len(text)))
    if any(ord(ch) < 32 for ch in text):
        raise ValueError('The note must not contain control characters.')
    return text


def append_config(key, value, effective_month, actor=None, note=''):
    """Append a new versioned recon-config value and audit it (append-only,
    like CalcConfig: a later effective_month supersedes at resolve time; no row
    is mutated). Validates the key against the single-source ReconConfigKey
    vocabulary and refuses a negative value LOUDLY (a negative tolerance / SLA
    is nonsense, never silently coerced). Returns the created row."""
    if key not in models.ReconConfigKey.values:
        raise ValueError(
            'Unknown recon config key %r - the keys are: %s.'
            % (key, ', '.join(models.ReconConfigKey.values)))
    value = _parse_value(key, value)
    note = _clean_note(note)
    # ONE transaction (refuter s107 follow-on 20): the audit row IS the
    # value's provenance - a crash between the two creates must not leave
    # an effective, unaudited threshold (config_service does the same).
    with transaction.atomic():
        row = models.ReconConfig.objects.create(
            key=key, value=value, effective_month=effective_month, note=note)
        models.AuditLog.objects.create(
            actor=actor if getattr(actor, 'pk', None) else None,
            action='recon_config_created',
            entity_type='ReconConfig', entity_id=str(row.pk),
            before_values=None, after_values=_snapshot(row))
    return row


# --- OPERABILITY-1 (s107 follow-on 20): the write surface's gate + the
# --- versioned read the screen renders. Before this, append_config had NO
# --- production caller at all - the tolerance finance may want to set (the
# --- RECON-1 Re 1 question) could not be set by anyone.

# WHO may set a reconciliation threshold: it tunes what MATCHES (and so what
# HOLDs) - a finance-authority call, mirroring config_service.CONFIG_EDIT_ROLES.
# Single source: the view imports this; the permission matrix derives from it.
RECON_CONFIG_EDIT_ROLES = (models.Role.FINANCE, models.Role.ADMIN)

# Presentation facts per key (label unit + the code default in force when no
# row exists) - DATA about the vocabulary, next to the vocabulary.
KEY_UNITS = {
    models.ReconConfigKey.PREMIUM_TOLERANCE: 'rupees (absolute)',
    models.ReconConfigKey.HOLD_SLA_DAYS: 'days',
}


def can_edit_recon_config(user):
    """True if `user` may append a recon-config value (Finance / Admin)."""
    return bool(getattr(user, 'is_authenticated', False)
                and getattr(user, 'role', None) in RECON_CONFIG_EDIT_ROLES)


def _plain(value):
    """A Decimal as the plain string a human reads (no exponent, no stored
    trailing zeros) - presentation only, the number is untouched."""
    return format(Decimal(str(value)).normalize(), 'f')


def _default_for(key):
    return {models.ReconConfigKey.PREMIUM_TOLERANCE: DEFAULT_PREMIUM_TOLERANCE,
            models.ReconConfigKey.HOLD_SLA_DAYS: DEFAULT_HOLD_SLA_DAYS}[key]


def _row_dict(row, is_current):
    return {
        'id': row.pk,
        'value': _plain(row.value),
        'effective_month': str(row.effective_month),
        'is_archived': row.is_archived,
        'is_current': is_current,
        'note': row.note,
        'created_at': row.created_at.isoformat() if row.created_at else None,
    }


def history(as_of):
    """Every ReconConfigKey as a versioned timeline (newest first), exactly
    ONE row flagged is_current - the one `_resolve` picks at `as_of` - and,
    when no row is in force, the code DEFAULT stated as such (a default is
    visible as a default, never dressed up as a configured value)."""
    rows = list(models.ReconConfig.objects.order_by(
        'key', '-effective_month', '-id'))
    buckets = {}
    for r in rows:
        buckets.setdefault(r.key, []).append(r)
    groups = []
    for key in models.ReconConfigKey.values:
        group_rows = buckets.get(key, [])
        current_id = next((r.pk for r in group_rows
                           if not r.is_archived and r.effective_month <= as_of),
                          None)
        groups.append({
            'key': key,
            'key_label': models.ReconConfigKey(key).label,
            'unit': KEY_UNITS[key],
            'default': _plain(_default_for(key)),
            'in_force': ('configured' if current_id is not None else 'default'),
            'versions': [_row_dict(r, r.pk == current_id) for r in group_rows],
        })
    return groups


def resolved(as_of):
    """The two values reconciliation actually applies at `as_of`, each with
    whether it came from a row or from the code default."""
    tol = _resolve(models.ReconConfigKey.PREMIUM_TOLERANCE, as_of)
    sla = _resolve(models.ReconConfigKey.HOLD_SLA_DAYS, as_of)
    return {
        'premium_tolerance': {'value': _plain(premium_tolerance(as_of)),
                              'is_default': tol is None},
        'hold_sla_days': {'value': _plain(hold_sla_days(as_of)),
                          'is_default': sla is None},
    }
