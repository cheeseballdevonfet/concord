"""M1 - Data ingestion & consolidation (Sprint 2).

Pipeline: parse an uploaded workbook (column-map-driven) -> validate + resolve
+ de-duplicate each row into an IngestionRow staging record -> consolidate the
VALID rows into Policy objects (the Business-Closure dataset).

SAFETY POSTURE (the module's whole point): a row is only ever consolidated
when its identity is fully resolved and unambiguous. Anything else is SURFACED
with a reason and left for a human - never coerced to a guess, never silently
dropped:
  - a missing / unparseable required field -> ERROR
  - an insurer or partner name that does not resolve to a master -> HELD
    (NEVER auto-create a partner - it drives tier % and payout)
  - the same business identity as an existing policy, differing values -> HELD
    (identity conflict); identical values -> DUPLICATE (skipped)
This is NO SILENT WRONG PAYOUT applied at the front door.

This module does NOT touch the commission engine (sign-off seam (a)); it only
prepares Policy rows the engine later reads. Insurer names are canonicalised
here so the engine's unchanged string join resolves rate grids correctly.
"""
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

import openpyxl
from django.db import IntegrityError, transaction

from core import models, normalize

# Canonical fields a SourceTemplate.column_map may address. S-1 (GAP-S2g,
# finance 1.3/2.1/2.4 approved 2026-07-13) adds the grid-resolution keys:
# vehicle_type (Master Payout col N), ppt (col R), and the HDFC variant
# discriminator columns (captured into product_attributes when present).
CANONICAL_FIELDS = (
    'policy_no', 'product', 'segment', 'plan_type', 'insurer', 'partner',
    'net_premium', 'sum_insured', 'issue_date',
    'vehicle_type', 'ppt',
) + tuple(sorted(
    ('type_of_policy', 'plan_sub_type', 'plan_name'),
))

# Optional source columns staged into product_attributes (finance 2.4: the
# HDFC five-variant discriminators arrive as Lead Sheet columns). A key is
# written ONLY when the template maps it AND the cell is non-empty - absent
# stays absent (the D2 resolver treats a missing attribute as underivable
# -> HOLD when it matters), never defaulted to ''.
ATTRIBUTE_FIELDS = ('type_of_policy', 'plan_sub_type', 'plan_name')

# Source fields that MUST be present/parseable for a row to become a policy.
# (segment / plan_type / sum_insured / issue_date are optional; a missing
# issue_date simply routes the policy to HOLD at calc time - never a guess.)
REQUIRED_FIELDS = ('policy_no', 'product', 'insurer', 'partner', 'net_premium')

_DATE_FORMATS = ('%Y-%m-%d', '%d-%m-%Y', '%d/%m/%Y', '%d.%m.%Y',
                 '%Y-%m-%d %H:%M:%S', '%Y/%m/%d')


# ---------------------------------------------------------------------------
# Normalisation / resolution against the masters
# ---------------------------------------------------------------------------

def resolve_insurer(raw):
    """Raw insurer string -> canonical Insurer, or None (UNRESOLVED -> HELD).
    Matches the canonical normalized_key first, then explicit aliases. Never
    auto-creates."""
    key = normalize.normalize_name(raw)
    if not key:
        return None
    ins = models.Insurer.objects.filter(
        normalized_key=key, is_active=True).first()
    if ins:
        return ins
    alias = (models.InsurerAlias.objects
             .filter(normalized_key=key)
             .select_related('insurer').first())
    if alias and alias.insurer.is_active:
        return alias.insurer
    return None


def resolve_partner(raw):
    """Raw partner string -> canonical Partner, or None (UNRESOLVED -> HELD).
    Matches the canonical normalized_key first, then explicit aliases
    ('MMPL - Naman Pansari' -> MMPL). Never auto-creates: a typo must not mint
    a new partner with a guessed tier."""
    key = normalize.normalize_name(raw)
    if not key:
        return None
    partner = models.Partner.objects.filter(normalized_key=key).first()
    if partner:
        return partner
    alias = (models.PartnerAlias.objects
             .filter(normalized_key=key)
             .select_related('partner').first())
    return alias.partner if alias else None


# ---------------------------------------------------------------------------
# Cell parsing (structure only - value judgments belong to the engine)
# ---------------------------------------------------------------------------

def _cell_str(value):
    """String form of a cell for identifier / name fields. An INTEGRAL FLOAT
    (openpyxl returns a float for some numeric cells, e.g. 78701689.0 from a
    number-formatted or pandas-exported policy-number column) becomes its
    plain integer string, so a number-formatted policy number does not gain a
    spurious '.0' that would split its identity from the text-formatted
    spelling and create a duplicate Policy. (Precision Excel already lost for
    >15-digit numbers is upstream - GAP-S2d.)"""
    if value is None:
        return ''
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def parse_decimal(value):
    """Best-effort Decimal from a cell. Returns None if not parseable (the
    caller decides whether that is an ERROR). Strips thousands separators and
    currency noise; never guesses a magnitude."""
    if value is None:
        return None
    if isinstance(value, bool):        # openpyxl booleans are not amounts
        return None
    if isinstance(value, (int, float, Decimal)):
        try:
            return Decimal(str(value))
        except (InvalidOperation, ValueError):
            return None
    s = str(value).strip()
    if not s:
        return None
    # Strip thousands separators + currency noise (comma, INR, and the rupee
    # sign chr(0x20b9) - built via chr() so this file stays ASCII per the
    # gate). Only trivial noise is removed; an unrecognised format fails to
    # Decimal -> None (-> ERROR), never a guessed magnitude or flipped sign.
    s = (s.replace(',', '').replace('INR', '')
         .replace(chr(0x20b9), '').strip())
    try:
        return Decimal(s)
    except (InvalidOperation, ValueError):
        return None


def parse_date(value):
    """Best-effort date. datetime/date pass through; strings try a handful of
    Indian/ISO formats. Unparseable -> None (issue_date is optional; a policy
    with no date simply HOLDs at calc, never a fabricated date)."""
    if value is None or value == '':
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    s = str(value).strip()
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def parse_ppt(value):
    """Premium Paying Term in whole YEARS, or None. Strictly non-negative
    integral (7.0 from a number-formatted cell is 7; 7.5 is NOT binned to
    a neighbouring band - it stays None, surfaced via the raw cell, and
    the policy HOLDs at Life resolution). Never a rounded guess."""
    d = parse_decimal(value)
    if d is None or d < 0 or d != d.to_integral_value():
        return None
    return int(d)


def map_product(value):
    """Raw segment/product cell -> a ProductLine VALUE, or None if unknown
    (unknown -> ERROR, never a defaulted product line)."""
    key = normalize.normalize_name(value)
    if not key:
        return None
    for choice in models.ProductLine:
        if key == choice.value.lower() or key == choice.label.lower():
            return choice.value
    return None


# ---------------------------------------------------------------------------
# Parse a workbook into raw source rows (column-map-driven)
# ---------------------------------------------------------------------------

def parse_workbook(fileobj, template):
    """Return (header, rows) where rows is a list of
    (source_row_number, raw_dict). raw_dict keys are the source header labels.
    Fully-empty rows are skipped. The 24MB read cap is not our concern here
    (uploads are a single month's file); we still stream read_only."""
    wb = openpyxl.load_workbook(fileobj, read_only=True, data_only=True)
    try:
        if template.sheet_name:
            if template.sheet_name not in wb.sheetnames:
                raise ValueError(
                    'sheet %r not found in workbook (sheets: %s)' % (
                        template.sheet_name, ', '.join(wb.sheetnames)))
            ws = wb[template.sheet_name]
        else:
            ws = wb.worksheets[0]
        all_rows = list(ws.iter_rows(values_only=True))
    finally:
        wb.close()

    hi = template.header_row_index
    if hi >= len(all_rows):
        raise ValueError(
            'header_row_index %d is past the end of the sheet (%d rows)' % (
                hi, len(all_rows)))
    header = [('' if c is None else str(c).strip()) for c in all_rows[hi]]
    # A source header label that the template MAPS to must be unique, else the
    # per-row dict silently keeps only the last such column (a wrong value
    # feeding a real field). Surface it loudly instead of guessing.
    mapped_labels = {lbl for lbl in template.column_map.values() if lbl}
    dup_mapped = sorted({lbl for lbl in header
                         if lbl and lbl in mapped_labels
                         and header.count(lbl) > 1})
    if dup_mapped:
        raise ValueError(
            'Duplicate source header(s) that the template maps to: %s - '
            'the column is ambiguous. Fix the source file or the template.'
            % ', '.join(dup_mapped))
    rows = []
    for offset, r in enumerate(all_rows[hi + 1:]):
        if all(c is None or str(c).strip() == '' for c in r):
            continue
        raw = {}
        for i, label in enumerate(header):
            if label and i < len(r):
                val = r[i]
                raw[label] = val if val is not None else ''
        source_row_number = hi + 1 + offset + 1   # 1-based sheet row
        rows.append((source_row_number, raw))
    return header, rows


def _get(raw, template, canonical):
    """Value of a canonical field from a raw row via the template map."""
    label = template.column_map.get(canonical)
    if not label:
        return None
    return raw.get(label)


def _jsonable_raw(raw):
    """Coerce raw cell values to JSON-serialisable forms for provenance
    storage (datetimes -> ISO, Decimals -> str)."""
    out = {}
    for k, v in raw.items():
        if v is None or isinstance(v, (str, bool, int, float)):
            out[k] = v                      # JSON-native
        elif isinstance(v, (datetime, date)):
            out[k] = v.isoformat()
        else:
            # Decimal and any exotic openpyxl cell type (time, timedelta, ...)
            # -> string. A non-serialisable cell must never raise at the
            # JSONField write and abort the whole (atomic) batch.
            out[k] = str(v)
    return out


# ---------------------------------------------------------------------------
# Validate + resolve + de-duplicate -> staging rows
# ---------------------------------------------------------------------------

def _classify_row(raw, template, seen_keys):
    """Return a dict of IngestionRow field values (status/reason + parsed +
    resolved) for one raw source row. Pure w.r.t. the DB except for the
    read-only master lookups; writes nothing. `seen_keys` maps a dedup_key
    already staged VALID in THIS batch -> its source row number."""
    attrs = {}
    for key in ATTRIBUTE_FIELDS:
        val = _cell_str(_get(raw, template, key)).strip()
        if val:
            attrs[key] = val
    fields = dict(
        policy_no=_cell_str(_get(raw, template, 'policy_no')).strip(),
        segment=_cell_str(_get(raw, template, 'segment')).strip(),
        plan_type=_cell_str(_get(raw, template, 'plan_type')).strip(),
        insurer_raw=_cell_str(_get(raw, template, 'insurer')).strip(),
        partner_raw=_cell_str(_get(raw, template, 'partner')).strip(),
        net_premium=parse_decimal(_get(raw, template, 'net_premium')),
        sum_insured=parse_decimal(_get(raw, template, 'sum_insured')),
        issue_date=parse_date(_get(raw, template, 'issue_date')),
        product=(map_product(_get(raw, template, 'product')) or ''),
        # S-1 grid-resolution keys (GAP-S2g). Unknown/missing stays ''/
        # NULL and the affected product HOLDs at resolution - never a
        # guessed vehicle class or a rounded PPT.
        vehicle_type=normalize.normalize_token(
            _cell_str(_get(raw, template, 'vehicle_type')).strip()),
        ppt=parse_ppt(_get(raw, template, 'ppt')),
        product_attributes=attrs,
    )

    def out(status, reason='', **extra):
        d = dict(fields, status=status, reason=reason)
        d.update(extra)
        return d

    # 1. Required-field / parse errors (structure).
    missing = []
    if not fields['policy_no']:
        missing.append('policy_no')
    if not fields['product']:
        missing.append('product (unknown/blank product line)')
    if not fields['insurer_raw']:
        missing.append('insurer')
    if not fields['partner_raw']:
        missing.append('partner')
    if _get(raw, template, 'net_premium') in (None, '') \
            or fields['net_premium'] is None:
        missing.append('net_premium (missing or unparseable)')
    if missing:
        return out(models.IngestionRowStatus.ERROR,
                   'Missing/invalid required field(s): %s.' % ', '.join(missing))

    # 2. Resolve insurer + partner against the masters (HELD if unresolved).
    insurer = resolve_insurer(fields['insurer_raw'])
    if insurer is None:
        return out(models.IngestionRowStatus.HELD,
                   'Unresolved insurer %r - add it to the insurer master or '
                   'an alias, then re-ingest.' % fields['insurer_raw'])
    partner = resolve_partner(fields['partner_raw'])
    if partner is None:
        return out(models.IngestionRowStatus.HELD,
                   'Unresolved partner %r - add it to the partner master or '
                   'an alias, then re-ingest.' % fields['partner_raw'],
                   resolved_insurer=insurer)

    # 3. De-duplication identity (GAP-S2a): canonical insurer + policy_no +
    #    issue_date. Renewals differ by date -> distinct key -> allowed.
    dedup_key = normalize.policy_dedup_key(
        insurer.canonical_name, fields['policy_no'], fields['issue_date'])

    cand_sig = _content_sig(partner.id, fields)

    # 3a. Same identity as an earlier row in THIS batch. Identical content ->
    #     DUPLICATE (benign); ANY difference -> HELD conflict (surfaced, never
    #     swallowed as a duplicate).
    if dedup_key in seen_keys:
        prev_row, prev_sig = seen_keys[dedup_key]
        if cand_sig == prev_sig:
            return out(models.IngestionRowStatus.DUPLICATE,
                       'Duplicate of row %d in this batch (identical).'
                       % prev_row,
                       resolved_insurer=insurer, resolved_partner=partner,
                       dedup_key=dedup_key)
        return out(models.IngestionRowStatus.HELD,
                   'Identity conflict with row %d in this batch - same '
                   'insurer/number/date, different values.' % prev_row,
                   resolved_insurer=insurer, resolved_partner=partner,
                   dedup_key=dedup_key)

    # 3b. Same identity as an already-consolidated Policy.
    existing = models.Policy.objects.filter(dedup_key=dedup_key).first()
    if existing is not None:
        if _same_policy(existing, cand_sig):
            return out(models.IngestionRowStatus.DUPLICATE,
                       'Duplicate of existing policy %s (identical).'
                       % existing.policy_no,
                       resolved_insurer=insurer, resolved_partner=partner,
                       dedup_key=dedup_key)
        return out(models.IngestionRowStatus.HELD,
                   'Identity conflict: policy %s already exists with the same '
                   'insurer/number/date but different values - resolve before '
                   'consolidating.' % existing.policy_no,
                   resolved_insurer=insurer, resolved_partner=partner,
                   dedup_key=dedup_key)

    # 4. Clean, unique, resolved -> VALID.
    return out(models.IngestionRowStatus.VALID, '',
               resolved_insurer=insurer, resolved_partner=partner,
               dedup_key=dedup_key)


def _content_sig(partner_id, fields):
    """The consolidatable content of a row. Two rows with the SAME identity
    (dedup_key) are a DUPLICATE only if ALL of this matches; any difference is
    a CONFLICT (surfaced, never silently swallowed). The S-1 grid-resolution
    fields are part of the content on purpose: two re-uploads differing only
    in vehicle type / PPT / a variant discriminator are a conflict a human
    resolves, never a silent first-wins."""
    return (partner_id, fields['product'], fields['segment'] or '',
            fields['plan_type'] or '', fields['net_premium'],
            fields['sum_insured'], fields['vehicle_type'] or '',
            fields['ppt'], fields['product_attributes'] or {})


def _policy_sig(policy):
    """_content_sig computed from a persisted Policy (same tuple order)."""
    return (policy.partner_id, policy.product, policy.segment or '',
            policy.plan_type or '', policy.net_premium, policy.sum_insured,
            policy.vehicle_type or '', policy.ppt,
            policy.product_attributes or {})


def _row_sig(row):
    """_content_sig computed from a staged IngestionRow (same tuple order).
    A row links its partner via resolved_partner, not partner."""
    return (row.resolved_partner_id, row.product, row.segment or '',
            row.plan_type or '', row.net_premium, row.sum_insured,
            row.vehicle_type or '', row.ppt,
            row.product_attributes or {})


def _same_policy(policy, cand_sig):
    """DUPLICATE vs CONFLICT against an existing Policy (identity already
    matched via dedup_key): identical on every consolidatable field."""
    return _policy_sig(policy) == cand_sig


@transaction.atomic
def stage_batch(batch, parsed_rows):
    """Classify every parsed row into an IngestionRow and mark the batch
    VALIDATED. Idempotent per call: clears any prior rows first so re-staging
    a batch is well-defined."""
    batch.rows.all().delete()
    seen_keys = {}
    created = []
    for source_row_number, raw in parsed_rows:
        result = _classify_row(raw, batch.source_template, seen_keys)
        row = models.IngestionRow.objects.create(
            batch=batch,
            source_row_number=source_row_number,
            raw=_jsonable_raw(raw),
            **result)
        created.append(row)
        if row.status == models.IngestionRowStatus.VALID:
            seen_keys[row.dedup_key] = (source_row_number, _row_sig(row))
    batch.status = models.IngestionBatchStatus.VALIDATED
    batch.save(update_fields=['status', 'updated_at'])
    return created


# ---------------------------------------------------------------------------
# Consolidate VALID rows into Policy records (the Business-Closure dataset)
# ---------------------------------------------------------------------------

def consolidate_batch(batch):
    """Promote every VALID staged row to a Policy (canonical insurer string,
    resolved partner, batch + insurer provenance). Each insert is guarded: a
    dedup_key collision (a race, or a duplicate that slipped staging) demotes
    the row to DUPLICATE rather than aborting the batch. Sets the batch to
    CONSOLIDATED. Idempotent: already-CONSOLIDATED rows are skipped."""
    consolidated = 0
    for row in batch.rows.filter(status=models.IngestionRowStatus.VALID):
        # A resolved master removed AFTER staging (IngestionRow FKs are
        # SET_NULL, not PROTECT) would otherwise crash the create. Surface it
        # as a HELD, never crash the batch.
        if row.resolved_insurer is None or row.resolved_partner is None:
            row.status = models.IngestionRowStatus.HELD
            row.reason = ('Resolved insurer/partner master was removed after '
                          'staging - re-stage this batch.')
            row.save(update_fields=['status', 'reason'])
            continue
        try:
            with transaction.atomic():
                policy = models.Policy.objects.create(
                    policy_no=row.policy_no,
                    partner=row.resolved_partner,
                    insurer=row.resolved_insurer.canonical_name,
                    insurer_ref=row.resolved_insurer,
                    ingestion_batch=batch,
                    product=row.product,
                    segment=row.segment,
                    plan_type=row.plan_type,
                    net_premium=row.net_premium,
                    sum_insured=row.sum_insured,
                    issue_date=row.issue_date,
                    vehicle_type=row.vehicle_type,
                    ppt=row.ppt,
                    product_attributes=row.product_attributes or {},
                    source=batch.source)
        except IntegrityError:
            # dedup_key collision with a Policy that did NOT exist at stage
            # time (two batches staged before either consolidated). Re-fetch
            # and content-compare so a genuine identity CONFLICT is HELD, not
            # mislabelled a benign DUPLICATE (NO SILENT WRONG PAYOUT).
            existing = models.Policy.objects.filter(
                dedup_key=row.dedup_key).first()
            if existing is not None and _policy_sig(existing) == _row_sig(row):
                row.status = models.IngestionRowStatus.DUPLICATE
                row.reason = ('Duplicate of existing policy %s (identical); '
                              'detected at consolidation.' % existing.policy_no)
            else:
                row.status = models.IngestionRowStatus.HELD
                row.reason = ('Identity conflict detected at consolidation: an '
                              'existing policy shares this insurer/number/date '
                              'with different values - resolve before '
                              'consolidating.')
            row.save(update_fields=['status', 'reason'])
            continue
        row.policy = policy
        row.status = models.IngestionRowStatus.CONSOLIDATED
        row.save(update_fields=['policy', 'status'])
        consolidated += 1
    batch.status = models.IngestionBatchStatus.CONSOLIDATED
    batch.save(update_fields=['status', 'updated_at'])
    return consolidated


def ingest_workbook(batch, fileobj):
    """Convenience: parse a workbook into `batch` and stage it. Returns the
    staged rows. On a parse-level failure the batch is marked FAILED (the
    file itself is unusable) and the error re-raised for the caller to surface.
    """
    try:
        _header, parsed = parse_workbook(fileobj, batch.source_template)
    except Exception as exc:
        batch.status = models.IngestionBatchStatus.FAILED
        batch.notes = ('Parse failed: %s' % exc)[:500]
        batch.save(update_fields=['status', 'notes', 'updated_at'])
        raise
    return stage_batch(batch, parsed)
