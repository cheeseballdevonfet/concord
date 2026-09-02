"""OPERABILITY-1 slice B (s107 follow-on 20) - a READ-ONLY projection of the
grid the ENGINE actually prices from.

Until this module the dimensional grid (RateGridVersion / RateGridCell /
BandScheme / MembershipTable / MotorBasisRule) had no API surface at all: the
/rate-grids screen rendered the LEGACY flat RateGrid table the engine does
not read, and its two write buttons were disabled stubs. This projection is
what the screen must show instead - every figure with its provenance, the
RESOLVING version per product x slab flagged by the resolver's own rule
(latest ACTIVE effective on-or-before the cycle - rate_resolver STEP 1), and
the month's band schemes / membership tables / motor matrix beside it.

READ-ONLY BY CONSTRUCTION: nothing here writes, activates, archives or
recomputes. Loading and activating a month stay the audited CLI acts
(grid_load_books / grid_activate / map_grid_names) until slice C surfaces
them behind their own staged confirms.
"""
from core import config_service, models


def _plain(value):
    """A Decimal as the plain string a human reads: no exponent, no stored
    trailing zeros ('1E+6' -> '1000000', '17.5000' -> '17.5'). The NUMBER is
    untouched - this is presentation of the stored value, never rounding."""
    if value is None:
        return None
    text = format(value.normalize(), 'f')
    return text


def _label(enum, value):
    try:
        return enum(value).label
    except ValueError:
        return str(value)


def _resolving_version_ids(as_of):
    """{(product, slab_id): pk} of the version the resolver would pick at
    `as_of` - the SAME rule as rate_resolver (latest ACTIVE, effective on-or-
    before as_of), restated here read-only rather than imported so this
    module never touches the money path."""
    picks = {}
    qs = (models.RateGridVersion.objects
          .filter(status=models.GridVersionStatus.ACTIVE,
                  effective_month__lte=as_of)
          .order_by('product', 'partner_slab_id', '-effective_month', '-id'))
    for v in qs:
        picks.setdefault((v.product, v.partner_slab_id), v.pk)
    return picks


def _latest_active_ids(rows, key_fn, as_of):
    """{key: pk} of the latest non-archived row effective on-or-before as_of,
    per key (the band-scheme / membership-table analogue of the version pick)."""
    picks = {}
    for r in sorted(rows, key=lambda r: (r.effective_month, r.pk), reverse=True):
        if r.is_archived or r.effective_month > as_of:
            continue
        picks.setdefault(key_fn(r), r.pk)
    return picks


def _version_row(v, resolving, counts):
    return {
        'id': v.pk,
        'product': v.product,
        'product_label': _label(models.ProductLine, v.product),
        'slab_code': v.partner_slab.code,
        'slab_label': v.partner_slab.label,
        # A RETIRED slab never resolves - the resolver HOLDs every partner on
        # it at STEP 0, before the version pick. The flag below is the version
        # pick alone; the screen must show the retirement beside it.
        'slab_is_active': v.partner_slab.is_active,
        'effective_month': str(v.effective_month),
        'status': v.status,
        'status_label': _label(models.GridVersionStatus, v.status),
        'cell_count': counts.get(v.pk, (0, 0))[0],
        'archived_cell_count': counts.get(v.pk, (0, 0))[1],
        'source_ref': v.source_ref,
        'note': v.note,
        'resolving': resolving,
        'created_at': v.created_at.isoformat() if v.created_at else None,
    }


def catalog(as_of):
    """Everything the engine can resolve against at `as_of`, read back from
    the database: versions (every status, the resolving one flagged), the
    dimensions declared per product, the month's band schemes and membership
    tables (entry counts, not entries - a table can be thousands of rows), and
    the finance-1.3 motor matrix with its loaded flags."""
    versions = list(models.RateGridVersion.objects
                    .select_related('partner_slab')
                    .order_by('product', 'partner_slab__code',
                              '-effective_month', '-id'))
    counts = {}
    for version_id, archived in (models.RateGridCell.objects
                                 .values_list('version_id', 'is_archived')):
        live, arch = counts.get(version_id, (0, 0))
        counts[version_id] = (live + (0 if archived else 1),
                              arch + (1 if archived else 0))
    resolving = _resolving_version_ids(as_of)

    schemes = list(models.BandScheme.objects.prefetch_related('intervals')
                   .order_by('product', 'dimension_name', '-effective_month'))
    scheme_pick = _latest_active_ids(
        schemes, lambda s: (s.product, s.dimension_name), as_of)
    tables = list(models.MembershipTable.objects
                  .order_by('product', 'name', '-effective_month'))
    table_pick = _latest_active_ids(
        tables, lambda t: (t.product, t.name), as_of)
    entry_counts = {}
    for table_id in models.MembershipEntry.objects.values_list(
            'table_id', flat=True):
        entry_counts[table_id] = entry_counts.get(table_id, 0) + 1

    return {
        'cycle': as_of.strftime('%Y-%m'),
        # WHAT 'resolving' MEANS: the pick for a policy dated as_of (the first
        # of the cycle). Production resolves each policy at its OWN issue date
        # (engine as_of = issue_date or start_date), so a June-issued policy in
        # the July cycle may price on June's version. Stated, not hidden.
        'resolving_at': str(as_of),
        # The product UNIVERSE (the ProductLine choice set, imported - never
        # redeclared on the screen), sorted by code: the order the versions
        # below already use. A product with NOTHING loaded still appears, so
        # the screen can say its policies HOLD rather than omit it.
        'products': [{'code': p.value, 'label': p.label}
                     for p in sorted(models.ProductLine, key=lambda p: p.value)],
        'versions': [
            _version_row(
                v, resolving.get((v.product, v.partner_slab_id)) == v.pk,
                counts)
            for v in versions],
        'dimensions': [{
            'product': d.product,
            'product_label': _label(models.ProductLine, d.product),
            'name': d.name,
            'match_kind': d.match_kind,
            'match_kind_label': _label(models.DimensionMatchKind, d.match_kind),
            'source_ref': d.source_ref,
            'is_required': d.is_required,
            'weight': d.specificity_weight,
            'vocabulary_size': len(d.token_vocabulary or []),
        } for d in models.RateDimension.objects.filter(is_active=True)
            .order_by('product', 'ordering', 'name')],
        'band_schemes': [{
            'id': s.pk,
            'product': s.product,
            'dimension_name': s.dimension_name,
            'source_field': s.source_field,
            'effective_month': str(s.effective_month),
            'is_archived': s.is_archived,
            'resolving': scheme_pick.get((s.product, s.dimension_name)) == s.pk,
            'note': s.note,
            'intervals': [{
                'label': i.label,
                'lower': _plain(i.lower),
                'lower_inclusive': i.lower_inclusive,
                'upper': _plain(i.upper),
                'upper_inclusive': i.upper_inclusive,
            } for i in sorted(s.intervals.all(),
                              key=lambda i: (i.ordering, i.pk))],
        } for s in schemes],
        'membership_tables': [{
            'id': t.pk,
            'product': t.product,
            'name': t.name,
            'source_field': t.source_field,
            'effective_month': str(t.effective_month),
            'is_archived': t.is_archived,
            'resolving': table_pick.get((t.product, t.name)) == t.pk,
            'entry_count': entry_counts.get(t.pk, 0),
            'note': t.note,
        } for t in tables],
        'motor_basis': config_service.motor_matrix(as_of),
    }


def version_detail(pk, as_of):
    """One version with its cells (live first, archived after), each cell as
    the key it matches on + the DISPLAYED rate the loader stored (D-08) + its
    basis + specificity. None when no such version."""
    v = (models.RateGridVersion.objects.select_related('partner_slab')
         .filter(pk=pk).first())
    if v is None:
        return None
    cells = list(models.RateGridCell.objects.filter(version=v)
                 .order_by('is_archived', '-specificity', 'key_signature'))
    counts = {v.pk: (sum(1 for c in cells if not c.is_archived),
                     sum(1 for c in cells if c.is_archived))}
    resolving = _resolving_version_ids(as_of)
    row = _version_row(
        v, resolving.get((v.product, v.partner_slab_id)) == v.pk, counts)
    row['resolving_at'] = str(as_of)
    row['cells'] = [{
        'id': c.pk,
        'key': c.key,
        'key_signature': c.key_signature,
        'rate': _plain(c.rate),
        'basis': c.basis,
        'basis_label': _label(models.RateBasis, c.basis),
        'specificity': c.specificity,
        'is_archived': c.is_archived,
        'note': c.note,
    } for c in cells]
    return row
