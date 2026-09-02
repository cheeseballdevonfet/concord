"""U-6 (omnibus): Calculation Config read + append-only write services.

The commission engine is CONFIG NOT CODE: GST %, TDS % (per basis), and the
other engine knobs are versioned CalcConfig DATA, never constants. This module
is the row-level history reader + the append-only, audited write path behind
the /calc-config screen (spec screen 14). The single-cycle RESOLVED snapshot
stays with engine.resolve_config (composed in the view); this module recomputes
NO money and imports NO engine - it only versions the DATA the engine reads.

Every value here feeds a real payout. Post-bless, changing a blessed GST/TDS %
in production is a seam-(a) sign-off event; this write path is the audited
MECHANISM (versioned + AuditLogged), never an exemption. Writes land in the dev
DB only this sprint (synthetic/dev config).

Scope-honest surfacing (NO FALSE PROVENANCE):
  - GST_PCT / TDS_PCT are READ every calc (the writable money rules).
  - RENEWAL_HOLD_PCT is consumed by the PAYOUT LAYER since E7 (s66): the
    50/50 HEALTH renewal hold derives at batch generation
    (payout_holds.py) - hold % of gross, GST/TDS on the paid half. The
    frozen ENGINE resolves but does not read it; the status says so
    (READ_PAYOUT, never 'engine live'). Writable, capped at 100.
  - TIER_PCT is RETAINED BUT UNREAD since the session-20 re-bless (the tier is
    baked into the per-partner-type grid rate); shown read-only.

GAP-S1f (validate the qualifier at ENTRY, mirrors the partner-alias GAP-S2f): a
  mis-keyed qualifier must fail LOUDLY here, never silently never-match and
  route the affected policy to a HOLD at calc time.
GAP-S1e (validate value precision at ENTRY): a value is capped at 2 decimal
  places so the engine's 2-dp explainability snapshots stay faithful (a >2dp
  config value could make a stored figure un-reproducible).
"""
from decimal import Decimal, InvalidOperation

from django.db import transaction

from core import models, motor_basis


# --- single-source role gate (server-enforced; the UI mirrors it) ----------
# Editing a money rule that feeds the payout engine is the tightest config
# action -> Finance / Admin only (a wrong role is a LOUD 403). Single source;
# the frontend nav/action visibility MIRRORS this, the server re-enforces.
CONFIG_EDIT_ROLES = (models.Role.FINANCE, models.Role.ADMIN)


def can_edit_config(user):
    """True if `user` may append a new calc-config version."""
    return bool(getattr(user, 'is_authenticated', False)
                and getattr(user, 'role', None) in CONFIG_EDIT_ROLES)


# --- per-key metadata: engine-read status + qualifier vocabulary -----------
# READ = consumed by the engine money path every calc; READ_PAYOUT =
# consumed by the PAYOUT layer (E7 - the 50/50 hold derivation at batch
# generation), NOT by the frozen engine money chain; RESOLVED_UNUSED =
# resolved into ResolvedConfig but not yet consumed; RETIRED = retained
# vocabulary the engine no longer resolves. Only CONSUMED keys (READ /
# READ_PAYOUT) are WRITABLE - writing an unread key is false provenance,
# and labelling a payout-layer key 'engine live' would be too.
READ = 'read'
READ_PAYOUT = 'read_payout'
RESOLVED_UNUSED = 'resolved_unused'
RETIRED = 'retired'

_ENGINE_STATUS = {
    models.ConfigKey.GST_PCT: (
        READ,
        'Read every calc - the GST-inclusive grid-rate divisor (required for '
        'every partner, registered or not).'),
    models.ConfigKey.TDS_PCT: (
        READ,
        'Read every calc - TDS on the gross referral, keyed by TDS basis.'),
    models.ConfigKey.RENEWAL_HOLD_PCT: (
        READ_PAYOUT,
        'Consumed by the PAYOUT layer since E7 (s66): a renewal-only-health '
        'partner has this % of each health-renewal GROSS withheld at batch '
        'generation, GST/TDS on the paid half (Pooja 2026-08-05). The '
        'frozen engine resolves but does not read it.'),
    models.ConfigKey.TIER_PCT: (
        RETIRED,
        'Retained but UNREAD since the session-20 re-bless - the partner tier '
        'is baked into the per-partner-type grid rate (no separate factor).'),
}

# Only CONSUMED money rules may be appended from the UI (READ = engine,
# READ_PAYOUT = payout layer).
WRITABLE_KEYS = tuple(k for k, (st, _n) in _ENGINE_STATUS.items()
                      if st in (READ, READ_PAYOUT))


def _qualifier_choices(key):
    """The valid qualifier vocabulary for `key` (GAP-S1f single source):
    TDS_PCT keys by TdsBasis; TIER_PCT by PartnerType; the global keys take a
    BLANK qualifier. Returns (allowed_values, is_blank_key, label_for)."""
    if key == models.ConfigKey.TDS_PCT:
        return (list(models.TdsBasis.values), False,
                lambda q: models.TdsBasis(q).label)
    if key == models.ConfigKey.TIER_PCT:
        return (list(models.PartnerType.values), False,
                lambda q: models.PartnerType(q).label)
    # GST_PCT, RENEWAL_HOLD_PCT: one global value, blank qualifier.
    return ([''], True, lambda q: '')


def _qualifier_label(key, qualifier):
    _allowed, _blank, label_for = _qualifier_choices(key)
    try:
        return label_for(qualifier)
    except (ValueError, KeyError):
        return qualifier


# --- read: the versioned history as grouped timelines ----------------------

def _current_active_id(group_rows, as_of):
    """The pk of the ACTIVE row effective on-or-before `as_of` (the one the
    engine resolves), or None. `group_rows` is newest effective_month first, so
    the first non-archived row at or before as_of is the pick - identical to
    engine.resolve_config's rule (latest non-archived effective_month <= as_of)."""
    for r in group_rows:
        if not r.is_archived and r.effective_month <= as_of:
            return r.pk
    return None


def _row_dict(row, is_current):
    return {
        'id': row.pk,
        'value': str(row.value),
        'effective_month': str(row.effective_month),
        'is_archived': row.is_archived,
        'is_current': is_current,
        'note': row.note,
        'created_at': row.created_at.isoformat() if row.created_at else None,
    }


def history(as_of):
    """The full versioned calc-config as grouped timelines (NO money recomputed).
    Groups by (key, qualifier); within a group, versions are newest-first and
    exactly one ACTIVE row - the latest effective on-or-before `as_of` - is
    flagged is_current (the value the engine resolves). EVERY (key, qualifier)
    the vocabulary allows appears even with zero rows, so TIER_PCT /
    RENEWAL_HOLD_PCT show their retained/unused status honestly (a configured
    gap is visible, never papered over)."""
    rows = list(models.CalcConfig.objects
                .order_by('key', 'qualifier', '-effective_month', '-id'))
    buckets = {}
    for r in rows:
        buckets.setdefault((r.key, r.qualifier), []).append(r)

    groups = []
    for key in models.ConfigKey.values:
        status, note = _ENGINE_STATUS.get(key, (READ, ''))
        allowed, _blank, _label = _qualifier_choices(key)
        for qual in allowed:
            group_rows = buckets.get((key, qual), [])
            current_id = _current_active_id(group_rows, as_of)
            groups.append({
                'key': key,
                'key_label': models.ConfigKey(key).label,
                'qualifier': qual,
                'qualifier_label': _qualifier_label(key, qual),
                'engine_status': status,
                'engine_note': note,
                'writable': key in WRITABLE_KEYS,
                'versions': [_row_dict(r, r.pk == current_id)
                             for r in group_rows],
            })
    return groups


def motor_matrix(as_of):
    """The finance-1.3 motor OD/TP basis matrix, READ-ONLY (spec-pinned verbatim
    in writing; editing lands with the bless-adjacent config story - NOT this
    sprint, a deliberate conservative deviation from screen 14's edit state).
    Rendered from the pinned MATRIX_1_3 source, annotated per cell with whether
    it is currently LOADED as active config on-or-before `as_of` - an honest
    environment status. SINCE s107 the engine DOES read it (step-8 basis
    gate); the sentence below predates the release (motor stayed
    platform-held until the finance-gated bless sprint)."""
    cells = []
    for vt, pt, basis in motor_basis.MATRIX_1_3:
        loaded = (models.MotorBasisRule.objects
                  .filter(vehicle_type=vt, policy_type=pt, is_archived=False,
                          effective_month__lte=as_of).exists())
        cells.append({
            'vehicle_type': vt,
            'vehicle_type_label': models.MotorVehicleType(vt).label,
            'policy_type': pt,
            'policy_type_label': models.MotorPolicyType(pt).label,
            'basis': basis,
            'basis_label': models.RateBasis(basis).label,
            'loaded': loaded,
        })
    return {'source_ref': motor_basis.SOURCE_REF_1_3, 'cells': cells}


# --- write: append-only, audited ------------------------------------------

def _parse_value(raw):
    """Parse a percent value: a finite, non-negative Decimal with <= 2 decimal
    places (GAP-S1e). Rejects junk / non-finite / negative / >2dp LOUDLY."""
    try:
        value = Decimal(str(raw).strip())
    except (InvalidOperation, AttributeError, TypeError):
        raise ValueError('Value %r is not a number.' % (raw,))
    if not value.is_finite():
        raise ValueError('Value must be a finite number.')
    if value < 0:
        raise ValueError('A percentage cannot be negative (got %s).' % value)
    if value.normalize().as_tuple().exponent < -2:
        raise ValueError(
            'Value %s has more than 2 decimal places - config values are '
            'capped at 2 dp so the engine\'s 2-dp explainability snapshots '
            'stay faithful (GAP-S1e).' % value)
    # Domain guard: CalcConfig.value is DecimalField(max_digits=7,
    # decimal_places=4), so a value >= 1000 overflows the field and would raise
    # a bare decimal.InvalidOperation deep in .create() (NOT a ValueError, so
    # the view's 400 handler would miss it -> HTTP 500). Reject it LOUDLY at
    # entry instead (a >=1000% GST/TDS is a data-entry error regardless).
    if value >= Decimal(1000):
        raise ValueError(
            'Value %s exceeds the storable range for a config percentage '
            '(max 999.99) - check the entry.' % value)
    return value


def _effective_value_at(key, qualifier, as_of):
    """The value effective on-or-before `as_of` for (key, qualifier) - the
    latest active row resolving at that month, read BEFORE any change at
    `as_of` (used only for the audit before->after)."""
    row = (models.CalcConfig.objects
           .filter(key=key, qualifier=qualifier, is_archived=False,
                   effective_month__lte=as_of)
           .order_by('-effective_month').first())
    return row.value if row is not None else None


@transaction.atomic
def append_config(key, qualifier, value, effective_month, actor=None, note=''):
    """Append ONE new effective-dated calc-config version, audited (append-only:
    NEVER edits a row in place). If an ACTIVE row already exists at the exact
    (key, qualifier, effective_month), it is SUPERSEDED - archived in the same
    transaction so the partial-unique active key holds and history is retained.
    The single AuditLog row carries the value that WAS effective at that month
    (before) and the new value (after) for a faithful before->after diff.

    Validation is LOUD-at-entry (ValueError -> 400 upstream), never a silent
    accept that HOLDs later:
      - key must be a known, WRITABLE money rule (TIER_PCT / RESOLVED_UNUSED
        keys are read-only - writing an unconsumed key is false provenance;
        RENEWAL_HOLD_PCT became writable with E7, consumed payout-side);
      - qualifier must be valid for the key (GAP-S1f);
      - value must be a finite, non-negative Decimal with <= 2 dp (GAP-S1e);
      - effective_month must be the first of a month (calendar-month keyed)."""
    key = (key or '').strip()
    if key not in models.ConfigKey.values:
        raise ValueError('Unknown config key %r.' % (key,))
    if key not in WRITABLE_KEYS:
        _status, note_txt = _ENGINE_STATUS.get(key, (READ, ''))
        raise ValueError('%s is not editable this sprint: %s'
                         % (models.ConfigKey(key).label, note_txt))

    qualifier = (qualifier or '').strip()
    allowed, is_blank_key, _label = _qualifier_choices(key)
    if is_blank_key:
        if qualifier != '':
            raise ValueError(
                '%s is a single global value - it takes no qualifier '
                '(got %r).' % (models.ConfigKey(key).label, qualifier))
    elif qualifier not in allowed:
        raise ValueError(
            'Qualifier %r is not valid for %s - expected one of: %s. A '
            'mis-keyed qualifier would never match and silently HOLD the '
            'affected policy.' % (qualifier, models.ConfigKey(key).label,
                                  ', '.join(allowed)))

    value = _parse_value(value)
    # E7 domain guard: a hold percentage over 100 would pay a NEGATIVE
    # figure - reject at entry (GST/TDS carry no such semantic cap).
    if key == models.ConfigKey.RENEWAL_HOLD_PCT and value > Decimal(100):
        raise ValueError(
            'A renewal-hold percentage cannot exceed 100 (got %s) - holding '
            'more than the whole gross would pay a negative figure.' % value)
    models.require_first_of_month(effective_month, 'CalcConfig')

    # The value that was in effect at this month BEFORE this change (may be an
    # earlier month's active row) - for the audit before->after.
    before_value = _effective_value_at(key, qualifier, effective_month)

    # Supersede an existing ACTIVE row at the EXACT key -> archive it (retain
    # history; the partial-unique active index then admits the new row).
    same_month = (models.CalcConfig.objects
                  .filter(key=key, qualifier=qualifier,
                          effective_month=effective_month, is_archived=False)
                  .first())
    superseded_id = None
    if same_month is not None:
        same_month.is_archived = True
        same_month.save(update_fields=['is_archived'])
        superseded_id = same_month.pk

    row = models.CalcConfig.objects.create(
        key=key, qualifier=qualifier, value=value,
        effective_month=effective_month, note=note or '')

    models.AuditLog.objects.create(
        actor=actor, action='calc_config_created',
        entity_type='CalcConfig', entity_id=str(row.pk),
        before_values=({'key': key, 'qualifier': qualifier,
                        'value': str(before_value)}
                       if before_value is not None else None),
        after_values={'key': key, 'qualifier': qualifier,
                      'value': str(value),
                      'effective_month': str(effective_month),
                      'note': note or '', 'superseded_row_id': superseded_id})
    return row
