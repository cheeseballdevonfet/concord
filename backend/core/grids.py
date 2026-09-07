"""M2 - Referral grid management (Sprint 2).

Upload a monthly referral-rate grid (the "agreed template" PROPOSAL assumes),
version it, and resolve a policy's rate for preview. Corrections follow the
archive-and-supersede rule already built into RateGrid: an active row is never
edited in place - it is archived and a fresh row inserted, so history survives
for audit.

Insurer names on the grid are canonicalised through the SAME master as M1
ingestion, so the ENGINE's unchanged string join (RateGrid.insurer ==
Policy.insurer) always compares canonical to canonical. This module does NOT
modify the engine (sign-off seam (a)): the preview resolves over the M2
screen's OWN legacy flat table (_resolve_rate_rows below - moved out of the
engine in the BLESS sprint; the engine money path is the D2 grid).

Banded / plan-type resolution is intentionally NOT added here: the engine's
resolver keys on (product, segment, insurer, partner_type, effective_month)
and ignores sum_insured_band (documented, session-6). Changing that keying is
a blessed-logic change (seam (a)) and is deferred - see GAP-S2c.
"""
from decimal import Decimal

import openpyxl
from django.db import transaction

from core import ingestion, models, normalize


# --- single-source role gate (server-enforced; the UI/matrix MIRROR it) -----
# A grid upload writes legacy RateGrid rows - still a money-steering config
# write (peer to a calc-config GST/TDS append, config_service.
# CONFIG_EDIT_ROLES) even though, since the BLESS sprint, the ENGINE money
# path resolves the D2 dimensional grid and this table feeds only the M2
# screen/preview (its D2 migration is a future slice). Finance / Admin only;
# a wrong role is a LOUD 403 at the view BEFORE any write. Single source:
# users.permission_matrix + any future upload UI mirror this, the server
# re-enforces. (Distinct from the D2 grid BLESS load, seam (a)+(c).)
GRID_UPLOAD_ROLES = (models.Role.FINANCE, models.Role.ADMIN)


def can_upload_grid(user):
    """True if `user` may upload / version a referral rate grid."""
    return bool(getattr(user, 'is_authenticated', False)
                and getattr(user, 'role', None) in GRID_UPLOAD_ROLES)


# The agreed long-format grid template: one row per rate cell. Header labels
# are matched case-insensitively; effective_month is supplied per upload
# (a monthly grid), not per row.
GRID_COLUMNS = ('product', 'segment', 'insurer', 'partner_type',
                'sum_insured_band', 'rate')
_GRID_HEADER_ALIASES = {
    'product': 'product',
    'segment': 'segment',
    'insurer': 'insurer',
    'insurer company': 'insurer',
    'company name': 'insurer',
    'partner type': 'partner_type',
    'partner_type': 'partner_type',
    'agent type': 'partner_type',
    'sum insured band': 'sum_insured_band',
    'sum_insured_band': 'sum_insured_band',
    'sum insured': 'sum_insured_band',
    'band': 'sum_insured_band',
    'rate': 'rate',
    'rate %': 'rate',
    'referral rate': 'rate',
}


def map_partner_type(value):
    """Raw partner-type cell -> a PartnerType VALUE, or None if unknown."""
    key = normalize.normalize_name(value)
    if not key:
        return None
    for choice in models.PartnerType:
        if key == choice.value.lower() or key == choice.label.lower():
            return choice.value
    # Accept the human short forms 'type 1' / 'type 2'.
    if key in ('type 1', 'type1', 'type_1'):
        return models.PartnerType.TYPE_1.value
    if key in ('type 2', 'type2', 'type_2'):
        return models.PartnerType.TYPE_2.value
    return None


# ---------------------------------------------------------------------------
# Parse a grid workbook into raw rate-cell dicts
# ---------------------------------------------------------------------------

def parse_grid_workbook(fileobj, sheet_name='', header_row_index=0):
    """Return a list of raw grid-cell dicts keyed by canonical GRID_COLUMNS.
    Header labels are matched via _GRID_HEADER_ALIASES (case-insensitive).
    Unmapped columns are ignored; missing canonical columns simply come back
    absent and are caught by validation."""
    wb = openpyxl.load_workbook(fileobj, read_only=True, data_only=True)
    try:
        if sheet_name:
            if sheet_name not in wb.sheetnames:
                raise ValueError('sheet %r not found (sheets: %s)' % (
                    sheet_name, ', '.join(wb.sheetnames)))
            ws = wb[sheet_name]
        else:
            ws = wb.worksheets[0]
        all_rows = list(ws.iter_rows(values_only=True))
    finally:
        wb.close()

    if header_row_index >= len(all_rows):
        raise ValueError('header_row_index %d past end of sheet (%d rows)' % (
            header_row_index, len(all_rows)))
    header = all_rows[header_row_index]
    col_for = {}
    for i, cell in enumerate(header):
        label = normalize.normalize_name(cell)
        canonical = _GRID_HEADER_ALIASES.get(label)
        if canonical and canonical not in col_for:
            col_for[canonical] = i

    rows = []
    for r in all_rows[header_row_index + 1:]:
        if all(c is None or str(c).strip() == '' for c in r):
            continue
        cell = {}
        for canonical, idx in col_for.items():
            cell[canonical] = r[idx] if idx < len(r) else None
        rows.append(cell)
    return rows


# ---------------------------------------------------------------------------
# Upload / version rate cells
# ---------------------------------------------------------------------------

def _validate_cell(cell):
    """Return (clean_dict, error). clean_dict has canonical insurer + mapped
    product/partner_type + Decimal rate; error is a reason string or None."""
    if not isinstance(cell, dict):
        return None, 'cell is not an object (expected a mapping of columns)'
    product = ingestion.map_product(cell.get('product'))
    if not product:
        return None, 'unknown/blank product %r' % cell.get('product')
    partner_type = map_partner_type(cell.get('partner_type'))
    if not partner_type:
        return None, ('unknown/blank partner_type %r'
                      % cell.get('partner_type'))
    insurer = ingestion.resolve_insurer(cell.get('insurer'))
    if insurer is None:
        return None, ('unresolved insurer %r - add it to the insurer master '
                      'or an alias first' % cell.get('insurer'))
    rate = ingestion.parse_decimal(cell.get('rate'))
    if rate is None:
        return None, 'missing/unparseable rate %r' % cell.get('rate')
    if rate < 0:
        return None, 'negative rate %s (rates are never negative)' % rate
    segment = str(cell.get('segment') or '').strip()
    band = str(cell.get('sum_insured_band') or '').strip()
    return dict(product=product, segment=segment,
                insurer=insurer.canonical_name, partner_type=partner_type,
                sum_insured_band=band, rate=rate), None


@transaction.atomic
def upload_grid(cells, effective_month, actor=None):
    """Version a set of rate cells for `effective_month`. Each valid cell:
      - if an ACTIVE row for its version key exists with the SAME rate -> kept
        (no-op, reported unchanged);
      - if it exists with a DIFFERENT rate -> the old row is archived and a
        fresh row inserted (archive-and-supersede);
      - if none exists -> inserted.
    Two cells with the same version key in one upload are a CONFLICT (the
    second is rejected - an upload must not encode two rates for one cell).
    Returns a report dict. Rejections never abort the batch; they are surfaced.
    `actor` (U-2) is the uploading user, for the audit row.
    """
    report = dict(inserted=0, superseded=0, unchanged=0, rejected=[])
    seen_keys = {}
    for idx, cell in enumerate(cells):
        clean, error = _validate_cell(cell)
        if error:
            report['rejected'].append((idx, error))
            continue
        vkey = (clean['product'], clean['segment'], clean['insurer'],
                clean['partner_type'], clean['sum_insured_band'])
        if vkey in seen_keys:
            report['rejected'].append(
                (idx, 'duplicate version key in this upload (also row %d)'
                 % seen_keys[vkey]))
            continue
        seen_keys[vkey] = idx

        active = models.RateGrid.objects.filter(
            is_archived=False, effective_month=effective_month,
            product=clean['product'], segment=clean['segment'],
            insurer=clean['insurer'], partner_type=clean['partner_type'],
            sum_insured_band=clean['sum_insured_band']).first()
        if active is not None:
            if active.rate == clean['rate']:
                report['unchanged'] += 1
                continue
            active.is_archived = True
            active.save(update_fields=['is_archived'])
            report['superseded'] += 1
        models.RateGrid.objects.create(
            product=clean['product'], segment=clean['segment'],
            insurer=clean['insurer'], partner_type=clean['partner_type'],
            sum_insured_band=clean['sum_insured_band'], rate=clean['rate'],
            effective_month=effective_month)
        report['inserted'] += 1
    # U-2 audit coverage: a legacy (M2) grid upload changes the rates the
    # engine resolves - the event lands on the compliance timeline. One row
    # per upload (the per-cell history lives in the archive-and-supersede
    # rows themselves).
    if report['inserted'] or report['superseded'] or report['rejected']:
        models.AuditLog.objects.create(
            actor=actor, action='rate_grid_uploaded',
            entity_type='RateGrid', entity_id=str(effective_month),
            before_values=None,
            after_values={
                'effective_month': str(effective_month),
                'inserted': report['inserted'],
                'superseded': report['superseded'],
                'unchanged': report['unchanged'],
                'rejected': len(report['rejected']),
            })
    return report


# ---------------------------------------------------------------------------
# Rate resolution preview over the LEGACY flat RateGrid (M2 screen only)
# ---------------------------------------------------------------------------

def _resolve_rate_rows(policy, as_of):
    """LEGACY flat-RateGrid resolution - the M2 upload/preview screen's
    view of ITS OWN table. Moved here from engine.py in the BLESS sprint
    (step 6): the ENGINE money path resolves via the D2 dimensional grid
    only, so this helper serves the preview screen alone until the M2
    screen's own D2 migration (explicitly out of the bless scope).
    Returns a list: 0 = not found, 1 = resolved, >1 = ambiguous."""
    qs = models.RateGrid.objects.filter(
        is_archived=False,
        product=policy.product,
        segment=policy.segment,
        insurer=policy.insurer,
        partner_type=policy.partner.partner_type,
        effective_month__lte=as_of,
    )
    latest = qs.order_by('-effective_month').values_list(
        'effective_month', flat=True).first()
    if latest is None:
        return []
    return list(qs.filter(effective_month=latest))


def resolve_rate_preview(policy, as_of=None):
    """PAY-9 / AUD-P6-003: preview what the ENGINE'S OWN RESOLVER would
    apply to `policy`, plus - clearly labelled and clearly secondary - what
    the legacy flat M2 table says.

    SCOPE, stated exactly (corrected s107 follow-on 48, AUD-A2-005 site 11 -
    this line used to say "what the ENGINE would actually apply", which is
    more than it does). This calls `rate_resolver.resolve_rate`, the same
    resolver the blessed engine calls, so where the calc REACHES the
    resolver the answer here is word-for-word the calc's. The engine runs
    gates of its own BEFORE it gets there (engine.py:246-265: the motor
    OD/TP basis, the transaction-type gate, the renewal hold), so a policy
    can be RESOLVED here and still HOLD in the calc for a reason this
    preview never saw. That difference is HOLD-DIRECTIONAL by construction -
    an earlier gate can only add a hold, never invent a rate the resolver
    refused - so this screen can overstate what will pay, never understate
    it. Both halves are pinned in tests_grids.ResolvePreviewTests.

    THE DEFECT THIS REPLACES. Since the BLESS sprint the engine resolves via
    the D2 dimensional grid (rate_resolver), while this preview still read the
    legacy flat RateGrid table. The two disagreed completely: measured
    2026-08-12 the screen answered HOLD for ALL 35 July policies the engine
    prices, with a reason ('No active referral-grid rate for ...') that was
    perfectly true of a table nothing pays from - and read, by anyone looking
    at it, as the platform being unable to price the book.

    The answer under `rate` / `status` is now the REAL resolver's. The legacy
    read survives under `legacy` because the M2 upload screen still manages
    that table and needs to see it; it is named, not merged, so the two can
    never again be mistaken for one another. Computes NO money either way
    (seam (a) untouched - this only READS the resolver's verdict)."""
    from core import rate_resolver          # local: grids is imported early
    as_of = as_of or policy.issue_date or policy.start_date
    resolution = rate_resolver.resolve_rate(policy, as_of=as_of)
    legacy = _legacy_rate_preview(policy, as_of)
    return {
        'status': ('HOLD' if resolution.is_hold else 'RESOLVED'),
        'reason': resolution.hold_reason,
        'hold_category': resolution.hold_category,
        'rate': resolution.rate,
        'base_rate': resolution.base_rate,
        'basis': resolution.basis,
        'source': 'D2 dimensional grid (the engine\'s own resolver)',
        'rate_grid_id': legacy.get('rate_grid_id'),
        # The legacy flat table, named as what it is. The M2 screen manages
        # this table, so it stays visible - but it is never the answer to
        # "what would we pay".
        'legacy': dict(legacy, source='legacy flat M2 RateGrid table - '
                                      'managed on this screen, NOT the money '
                                      'path since the 2026-08-03 bless'),
    }


def _legacy_rate_preview(policy, as_of=None):
    """The pre-PAY-9 preview, unchanged, over the LEGACY flat RateGrid."""
    as_of = as_of or policy.issue_date or policy.start_date
    if as_of is None:
        return dict(status='HOLD',
                    reason='No policy issue/start date - cannot resolve a grid '
                           'version.', rate=None, rate_grid_id=None)
    rows = _resolve_rate_rows(policy, as_of)
    if len(rows) == 0:
        return dict(status='HOLD',
                    reason='No active referral-grid rate for product=%s '
                           'segment=%s insurer=%s partner_type=%s on-or-before '
                           '%s.' % (policy.product, policy.segment,
                                    policy.insurer, policy.partner.partner_type,
                                    as_of),
                    rate=None, rate_grid_id=None)
    if len(rows) > 1:
        return dict(status='HOLD',
                    reason='Ambiguous grid match (%d active rows) - resolve '
                           'before calculating.' % len(rows),
                    rate=None, rate_grid_id=None)
    row = rows[0]
    return dict(status='RESOLVED', reason='', rate=row.rate,
                rate_grid_id=row.id)
