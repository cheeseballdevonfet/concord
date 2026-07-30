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

from core import models, normalize, notifications

# --- single-source role gate (server-enforced; the UI/matrix MIRROR it) -----
# Business Closure is the front door: an upload STAGES a cycle's rows and a
# consolidate PROMOTES them to the Policy records real money is later computed
# on. Both are write acts on the commission dataset, so they are Operations /
# Finance / Admin - a VIEWER may read a batch but not create one. A wrong role
# is a LOUD 403 at the view BEFORE any write (the s55 grid-gate pattern).
# Single source: users.permission_matrix + the Closure screen MIRROR this, the
# server re-enforces. (Peer to recon.MAPPING_EDIT_ROLES /
# partners.PARTNER_EDIT_ROLES - the operational-write tier, distinct from the
# money-steering Finance/Admin tier.)
CLOSURE_ROLES = (models.Role.OPERATIONS, models.Role.FINANCE,
                 models.Role.ADMIN)


def can_close_business(user):
    """True if `user` may stage or consolidate a Business-Closure batch."""
    return bool(getattr(user, 'is_authenticated', False)
                and getattr(user, 'role', None) in CLOSURE_ROLES)


# Optional source columns staged into product_attributes. A key is written
# ONLY when the template maps it AND the cell is non-empty - absent stays
# absent (the D2 resolver treats a missing attribute as underivable ->
# HOLD when it matters), never defaulted to ''. Members:
#   - the HDFC five-variant discriminators (finance 2.4, S-1/s25);
#   - U-1(i): the A1 vehicle-block provenance columns with no typed home
#     (Vehicle No / Make-Model / Fuel Type key NOTHING today - they are
#     output-contract provenance for the M6/M7 exports).
ATTRIBUTE_FIELDS = ('type_of_policy', 'plan_sub_type', 'plan_name',
                    'vehicle_no', 'vehicle_make_model', 'fuel_type')

# Canonical fields a SourceTemplate.column_map may address (the SINGLE
# SOURCE - SourceTemplate.column_map help_text points here). S-1 (GAP-S2g,
# finance 1.3/2.1/2.4 approved 2026-07-13) added the grid-resolution keys:
# vehicle_type (Master Payout col N), ppt (col R). U-1(i) adds the A1
# output-contract columns: the od/tp/gst money columns (GAP-S2g remaining
# scope) + the s21 columns with no typed home (customer_name is PII -
# OQ-9: dev/synthetic capture only until the client settles production
# capture/retention).
CANONICAL_FIELDS = (
    'policy_no', 'product', 'segment', 'plan_type', 'insurer', 'partner',
    'net_premium', 'sum_insured', 'issue_date',
    'vehicle_type', 'ppt',
    'od_amount', 'tp_amount', 'gst_amount',
    'customer_name', 'login_date', 'ncb', 'pt', 'lead_status', 'remark',
) + tuple(sorted(ATTRIBUTE_FIELDS))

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
    return resolve_partner_detail(raw)[0]


def resolve_partner_detail(raw):
    """resolve_partner + HOW it landed: (partner, basis) where basis is
    'name' (canonical normalized_key), 'alias', or '' (no match). The SINGLE
    SOURCE of name-resolution semantics - vendor_sync (DR-3) imports this so
    its match provenance can never drift from ingestion's."""
    key = normalize.normalize_name(raw)
    if not key:
        return None, ''
    partner = models.Partner.objects.filter(normalized_key=key).first()
    if partner:
        return partner, 'name'
    alias = (models.PartnerAlias.objects
             .filter(normalized_key=key)
             .select_related('partner').first())
    if alias:
        return alias.partner, 'alias'
    return None, ''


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
    the policy HOLDs at Life resolution). Never a rounded guess.
    (U-1: reused verbatim for PT - Policy Term - which shares the
    whole-years shape but keys nothing.)"""
    d = parse_decimal(value)
    if d is None or d < 0 or d != d.to_integral_value():
        return None
    return int(d)


def numeric_id_precision_lost(value):
    """GAP-S2d: True when an identifier cell arrived as an Excel NUMBER
    whose integer form exceeds 15 significant digits - past IEEE-754
    double precision, so the true trailing digits are unrecoverable
    upstream of us. Applies to int as well as float (Excel itself cannot
    hold >15 significant digits, so such an int is corrupted-at-source
    too). Conservative by design: the guard can only ERROR a row for a
    human to fix (re-export as TEXT), never corrupt an identity."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    if isinstance(value, float) and not value.is_integer():
        return False
    return len(str(abs(int(value)))) > 15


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
        # U-1(i) A1 output-contract capture (capture-when-present; blank/
        # NULL = not supplied -> exported blank, never fabricated). The
        # CharFields are sliced to their max_length for Postgres safety;
        # `raw` keeps the full cell as provenance.
        od_amount=parse_decimal(_get(raw, template, 'od_amount')),
        tp_amount=parse_decimal(_get(raw, template, 'tp_amount')),
        gst_amount=parse_decimal(_get(raw, template, 'gst_amount')),
        customer_name=_cell_str(
            _get(raw, template, 'customer_name')).strip()[:200],
        login_date=parse_date(_get(raw, template, 'login_date')),
        ncb=_cell_str(_get(raw, template, 'ncb')).strip()[:50],
        pt=parse_ppt(_get(raw, template, 'pt')),
        lead_status=_cell_str(
            _get(raw, template, 'lead_status')).strip()[:100],
        remark=_cell_str(_get(raw, template, 'remark')).strip()[:500],
        product_attributes=attrs,
    )

    def out(status, reason='', **extra):
        d = dict(fields, status=status, reason=reason)
        d.update(extra)
        return d

    # 0. GAP-S2d guard: a policy number that arrived as an Excel NUMBER
    #    with >15 significant digits has ALREADY lost precision at the
    #    source (IEEE double) - the parsed text is a corrupted identifier.
    #    ERROR with a fix-it message; NEVER de-duplicated on the corrupted
    #    number (the row stops here, before any dedup key is computed).
    if numeric_id_precision_lost(_get(raw, template, 'policy_no')):
        return out(
            models.IngestionRowStatus.ERROR,
            'Policy number arrived as an Excel NUMBER longer than 15 '
            'digits (%s) - Excel has already corrupted its trailing '
            'digits (floating-point precision). Re-export the policy '
            'number column as TEXT and re-upload.' % fields['policy_no'])

    # 1. Required-field / parse errors (structure).
    missing = []
    if not fields['policy_no']:
        missing.append('policy_no')
    if not fields['product']:
        # NAME the offending value. map_product() discards its input, and
        # `raw` is not serialized to the UI, so a bare "unknown product line"
        # left the operator with a dash in the table and no way to discover
        # WHICH label failed (2026-07-30: 'Health-Travel' cost a support
        # round-trip). Blank and unrecognised are different fixes, so they
        # read differently.
        raw_product = _cell_str(_get(raw, template, 'product')).strip()
        if raw_product:
            missing.append(
                'product (unrecognised product line %r - expected one of: %s)'
                % (raw_product,
                   ', '.join(c.label for c in models.ProductLine)))
        else:
            missing.append('product (no product line in the source column)')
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

    # 3. De-duplication identity (GAP-S2a + DR-4): canonical insurer +
    #    policy_no + issue_date + customer name. Renewals differ by date,
    #    and a different CUSTOMER on the same number/date is a DISTINCT
    #    policy (the 2026-07-15 amendment: real numbers collide across
    #    customers) -> distinct key -> allowed.
    dedup_key = normalize.policy_dedup_key(
        insurer.canonical_name, fields['policy_no'], fields['issue_date'],
        fields['customer_name'])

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
                   'insurer/number/date/customer, different values.' % prev_row,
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
                   'insurer/number/date/customer but different values - '
                   'resolve before consolidating.' % existing.policy_no,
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
    resolves, never a silent first-wins. (U-1: ditto the A1 output-contract
    columns - a re-upload changing OD/TP/GST or a remark is a conflict.)
    customer_name stays in the sig even though DR-4 folded it into the KEY:
    only case/whitespace respellings of the name can share a key, and such
    a difference in the stored PII is still a surfaced conflict (a human
    picks the casing), never a silent first-wins."""
    return (partner_id, fields['product'], fields['segment'] or '',
            fields['plan_type'] or '', fields['net_premium'],
            fields['sum_insured'], fields['vehicle_type'] or '',
            fields['ppt'], fields['product_attributes'] or {},
            fields['od_amount'], fields['tp_amount'], fields['gst_amount'],
            fields['customer_name'] or '', fields['login_date'],
            fields['ncb'] or '', fields['pt'], fields['lead_status'] or '',
            fields['remark'] or '')


def _policy_sig(policy):
    """_content_sig computed from a persisted Policy (same tuple order)."""
    return (policy.partner_id, policy.product, policy.segment or '',
            policy.plan_type or '', policy.net_premium, policy.sum_insured,
            policy.vehicle_type or '', policy.ppt,
            policy.product_attributes or {},
            policy.od_amount, policy.tp_amount, policy.gst_amount,
            policy.customer_name or '', policy.login_date,
            policy.ncb or '', policy.pt, policy.lead_status or '',
            policy.remark or '')


def _row_sig(row):
    """_content_sig computed from a staged IngestionRow (same tuple order).
    A row links its partner via resolved_partner, not partner."""
    return (row.resolved_partner_id, row.product, row.segment or '',
            row.plan_type or '', row.net_premium, row.sum_insured,
            row.vehicle_type or '', row.ppt,
            row.product_attributes or {},
            row.od_amount, row.tp_amount, row.gst_amount,
            row.customer_name or '', row.login_date,
            row.ncb or '', row.pt, row.lead_status or '',
            row.remark or '')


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
    # U-2 audit coverage: the batch's arrival + validation outcome is a
    # compliance event (who brought which file in, and what it staged to).
    models.AuditLog.objects.create(
        actor=batch.uploaded_by, action='ingestion_batch_staged',
        entity_type='IngestionBatch', entity_id=str(batch.pk),
        before_values=None,
        after_values={
            'cycle_month': str(batch.cycle_month),
            'source': batch.source,
            'template': (batch.source_template.name
                         if batch.source_template else None),
            'original_filename': batch.original_filename,
            'counts': batch.counts(),
        })
    return created


# ---------------------------------------------------------------------------
# Unresolved-master rollup (a READ projection over the staged rows)
# ---------------------------------------------------------------------------

def unresolved_masters(batch):
    """The batch's HELD rows rolled up into the two ONBOARDING lists: which
    insurer spellings, and which partner spellings, the masters do not know -
    each with the number of rows waiting on it.

    Why this lives server-side, next to _classify_row: the classification is
    the FK pattern that function sets (an insurer hold leaves BOTH FKs null; a
    partner hold carries resolved_insurer and leaves resolved_partner null; an
    identity conflict carries both). A client rederiving that from the row
    payload would silently drift the day the branches change. The UI WORDS
    these numbers, it never recomputes them.

    Motivating incident (2026-07-30): a real 384-row upload produced 57
    near-identical issue cards - one per distinct spelling - which read as
    "the file is broken" instead of "these 30 insurers and 49 partners are
    not onboarded yet". See docs/UPLOAD_DIAGNOSIS_2026-07-30.md.
    """
    insurers = {}
    partners = {}
    rows = (batch.rows
            .filter(status=models.IngestionRowStatus.HELD)
            .values_list('insurer_raw', 'partner_raw',
                         'resolved_insurer_id', 'resolved_partner_id'))
    for insurer_raw, partner_raw, insurer_id, partner_id in rows:
        if insurer_id is None:
            # The insurer branch fires FIRST, so this row is held on the
            # insurer regardless of what the partner column says.
            name = (insurer_raw or '').strip()
            if name:
                insurers[name] = insurers.get(name, 0) + 1
        elif partner_id is None:
            name = (partner_raw or '').strip()
            if name:
                partners[name] = partners.get(name, 0) + 1
        # both set = an identity conflict; not a master-onboarding problem,
        # so it stays in the per-reason issue list and out of these rollups.

    def listed(counter):
        return [{'name': n, 'rows': c}
                for n, c in sorted(counter.items(),
                                   key=lambda kv: (-kv[1], kv[0]))]

    return {'insurers': listed(insurers), 'partners': listed(partners)}


# ---------------------------------------------------------------------------
# Consolidate VALID rows into Policy records (the Business-Closure dataset)
# ---------------------------------------------------------------------------

def consolidate_batch(batch, actor=None):
    """Promote every VALID staged row to a Policy (canonical insurer string,
    resolved partner, batch + insurer provenance). Each insert is guarded: a
    dedup_key collision (a race, or a duplicate that slipped staging) demotes
    the row to DUPLICATE rather than aborting the batch. Sets the batch to
    CONSOLIDATED. Idempotent: already-CONSOLIDATED rows are skipped.
    `actor` (U-2) is the user who triggered consolidation, for the audit
    row; None = system-initiated."""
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
                    od_amount=row.od_amount,
                    tp_amount=row.tp_amount,
                    gst_amount=row.gst_amount,
                    customer_name=row.customer_name,
                    login_date=row.login_date,
                    ncb=row.ncb,
                    pt=row.pt,
                    lead_status=row.lead_status,
                    remark=row.remark,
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
                              'existing policy shares this insurer/number/'
                              'date/customer with different values - resolve '
                              'before consolidating.')
            row.save(update_fields=['status', 'reason'])
            continue
        row.policy = policy
        row.status = models.IngestionRowStatus.CONSOLIDATED
        row.save(update_fields=['policy', 'status'])
        consolidated += 1
    batch.status = models.IngestionBatchStatus.CONSOLIDATED
    batch.save(update_fields=['status', 'updated_at'])
    # U-2 audit coverage: consolidation creates the Business-Closure
    # policies real money is later computed on.
    models.AuditLog.objects.create(
        actor=actor, action='ingestion_batch_consolidated',
        entity_type='IngestionBatch', entity_id=str(batch.pk),
        before_values=None,
        after_values={
            'cycle_month': str(batch.cycle_month),
            'consolidated': consolidated,
            'counts': batch.counts(),
        })
    # M8 (U-8): STAGE a business-closure success notification. STAGED only - no
    # dispatch (seam (b)). A HELD/DUPLICATE tail is surfaced as a WARNING so a
    # partial consolidation is not read as fully clean (NO SILENT WRONG PAYOUT).
    counts = batch.counts()
    unresolved = counts.get('HELD', 0) + counts.get('ERROR', 0)
    notifications.emit(
        models.NotificationKind.INGEST_CONSOLIDATED,
        'Business closure consolidated: %d polic%s for %s'
        % (consolidated, 'y' if consolidated == 1 else 'ies',
           batch.cycle_month),
        body='Batch "%s": %d consolidated, %d duplicate, %d held, %d error.'
             % (batch.original_filename or 'upload', consolidated,
                counts.get('DUPLICATE', 0), counts.get('HELD', 0),
                counts.get('ERROR', 0)),
        severity=(models.NotificationSeverity.WARNING if unresolved
                  else models.NotificationSeverity.INFO),
        entity_type='IngestionBatch', entity_id=batch.pk,
        recipient_hint='Operations', actor=actor)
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
        # M8 (U-8): STAGE a failure notification before re-raising so the feed
        # surfaces an unusable upload (WARNING). STAGED only - no dispatch
        # (seam (b)). The row carries the exact parse error for the operator.
        notifications.emit(
            models.NotificationKind.INGEST_FAILED,
            'Business closure upload failed: %s'
            % (batch.original_filename or 'upload'),
            body=batch.notes,
            severity=models.NotificationSeverity.WARNING,
            entity_type='IngestionBatch', entity_id=batch.pk,
            recipient_hint='Operations', actor=batch.uploaded_by)
        raise
    return stage_batch(batch, parsed)
