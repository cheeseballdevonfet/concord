"""DR-1 reconciliation-layer config resolver (RECON-TOL + RECON-SLA).

The versioned, audited read/write layer over models.ReconConfig - the recon
analogue of engine.resolve_config, but DELIBERATELY SEPARATE from the engine
money path (seam (a)): these thresholds tune MATCHING + the hold-aging SLA, they
never compute or recompute a payout. Kept out of the engine ConfigKey vocabulary
so they never surface on the Calc Config screen or the engine resolver.

CONFIG, NOT CODE: recon.py reads a tolerance / SLA from HERE, never a hardcoded
constant. Until finance sets a value (gating input D-4), a safe code DEFAULT
applies so behaviour is fully defined AND byte-identical to the pre-DR-1 engine:
  - PREMIUM_TOLERANCE default 0  -> exact premium match (today's Check 2)
  - HOLD_SLA_DAYS   default 7    -> the reviewer-recommended first-escalation SLA
Resolution mirrors engine.resolve_config: the latest non-archived row effective
on-or-before `as_of` wins; a superseded value survives only as history.
"""
from decimal import Decimal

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
    value = Decimal(str(value))
    if value < 0:
        raise ValueError('A recon config value must be >= 0 (got %s).' % value)
    row = models.ReconConfig.objects.create(
        key=key, value=value, effective_month=effective_month, note=note or '')
    models.AuditLog.objects.create(
        actor=actor if getattr(actor, 'pk', None) else None,
        action='recon_config_created',
        entity_type='ReconConfig', entity_id=str(row.pk),
        before_values=None, after_values=_snapshot(row))
    return row
