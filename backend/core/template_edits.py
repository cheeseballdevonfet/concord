"""OPERABILITY-1 slice D (s107 follow-on 24): editing an inbound column
layout as a PROPOSE -> REVIEW -> APPLY act.

WHY THIS EXISTS
---------------
A source template says which column of the client's export holds the
partner, the insurer, the net premium. Re-pointing one of them mis-prices a
whole book AND NOTHING DOWNSTREAM LOOKS WRONG - the rows still parse, still
resolve, still price; they just price off the wrong column. The project has
already measured both halves of that:

  * 'Partner Name' is column B in one July file (the CLEANED name) and
    column C in another (the RAW spelling). Reading C leaves 15 rows of
    already-known partners unresolved; reading the OTHER book's column C
    would have resolved 8 in-house SIBL rows onto a PAYABLE partner.
  * the column LABELLED 'insurer' in the June export holds CUSTOMER names;
    the insurer is column AA.

The CLI answer is `ensure_source_template --update-map`: a changed key
REFUSES unless the operator says the word, and every change prints
before -> after. THAT REFUSAL SHAPE IS THE PRODUCT, and this module is it
as a reviewable object rather than a terminal session:

  propose  - the FULL desired map + (optionally) the real file, linted
             against it. WRITES NOTHING to SourceTemplate.
  review   - the diff (added / repointed / unmapped / settings), the
             findings, and per changed column what the file actually holds.
  apply    - Finance/Admin, guarded and atomic, audited with the SAME
             action the CLI writes (source_template_created /
             source_template_map_updated) so a template's history reads as
             one story whoever changed it.
  discard  - closes a proposal with a reason.

WHAT IT WILL NOT DO
-------------------
- edit `source_templates.py`: the TRACKED layouts are reviewed code with
  first-hand provenance, and a screen cannot write provenance. A proposal
  changes the DATABASE ROW, and the report says when the row has drifted
  from its tracked twin.
- guess a label. Matching is byte-exact (ingestion._get), so a "tidied"
  label matches NOTHING and every row resolves that field to None. The
  screen offers the file's OWN header strings; it never normalises them.
- apply anything with a BLOCKING finding, or apply to a row that moved
  since the diff was computed.

Seam (a) untouched: no rate, no formula, no recomputation. This module
reads `ingestion` for the canonical vocabulary (the single source) and
never writes a policy.
"""
import hashlib
import io
import json

import openpyxl
from django.db import IntegrityError, transaction
from django.utils import timezone

from core import ingestion, models, source_templates, xlsx_safe

# ---------------------------------------------------------------------------
# Gates. PROPOSE is the operational-write tier (the person holding the file:
# ingestion.CLOSURE_ROLES, imported - never a second spelling). APPLY is the
# money-steering tier: a column map decides which figure the engine prices
# from, so it sits with calc config and grid activation (Finance/Admin).
# ---------------------------------------------------------------------------
TEMPLATE_PROPOSE_ROLES = ingestion.CLOSURE_ROLES
TEMPLATE_APPLY_ROLES = (models.Role.FINANCE, models.Role.ADMIN)

# The audit actions this module writes. Registered in audit.py's SCOPE
# docstring, types.ts AuditAction and auditActionMeta.ts (PROPAGATION_MAP).
TEMPLATE_AUDIT_ACTIONS = ('source_template_proposed',
                          'source_template_proposal_discarded',
                          'source_template_created',
                          'source_template_map_updated')

MAX_SAMPLE_BYTES = 12 * 1024 * 1024
NAME_MAX = 200
LABEL_MAX = 200
NOTE_MAX = 500
# Wide enough for any real export (the client's largest carries 46
# columns; Excel's own limit is 16384). A row that still exceeds it is
# SAID rather than silently compared short - ingestion's own duplicate
# check reads the row whole.
MAX_HEADER_CELLS = 2048
MAX_SHEETS = 60
SAMPLE_ROWS = 40              # data rows read below the header row
MAX_SAMPLE_ROWS = 1200        # hard stop, whatever the header index
SAMPLE_VALUES = 3             # distinct values shown per changed column
VALUE_CHARS = 60

SEV_BLOCKING = 'BLOCKING'
SEV_WARN = 'WARN'
SEV_INFO = 'INFO'
SEVERITIES = (SEV_BLOCKING, SEV_WARN, SEV_INFO)

# The four row fields that decide whether a template is USABLE AT ALL. The
# CLI treats them exactly like a changed key; so does this.
SETTING_FIELDS = ('source', 'sheet_name', 'header_row_index',
                  'date_format')


def can_propose_template(user):
    return bool(getattr(user, 'is_authenticated', False)
                and getattr(user, 'role', None) in TEMPLATE_PROPOSE_ROLES)


def can_apply_template(user):
    return bool(getattr(user, 'is_authenticated', False)
                and getattr(user, 'role', None) in TEMPLATE_APPLY_ROLES)


def _actor(user):
    return user if getattr(user, 'is_authenticated', False) else None


def _audit(actor, action, entity, pk, after, before=None):
    models.AuditLog.objects.create(
        actor=_actor(actor), action=action, entity_type=entity,
        entity_id=str(pk), before_values=before, after_values=after)


# ---------------------------------------------------------------------------
# Validation - LOUD AT ENTRY. Every rule here is the server's; the screen
# mirrors the messages, and a refusal names the field.
# ---------------------------------------------------------------------------

def _clean_text(value, what, max_len, required=True):
    text = '' if value is None else str(value).strip()
    if required and not text:
        raise ValueError('%s is required.' % what)
    if len(text) > max_len:
        raise ValueError('%s must be at most %d characters (got %d).'
                         % (what, max_len, len(text)))
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in text):
        raise ValueError('%s must not contain control characters.' % what)
    return text


def _clean_map(raw):
    """The proposed map, checked against the canonical vocabulary. A key
    outside `ingestion.CANONICAL_FIELDS` is refused rather than stored: an
    unknown key reads nothing and would sit in the row looking mapped."""
    if not isinstance(raw, dict):
        raise ValueError('column_map must be an object of '
                         'canonical field -> source header label.')
    known = set(ingestion.CANONICAL_FIELDS)
    out = {}
    for key, label in raw.items():
        field = str(key).strip()
        if field not in known:
            raise ValueError(
                '%r is not a canonical field. The vocabulary is '
                'core.ingestion.CANONICAL_FIELDS; it is sent with this '
                'screen and never invented here.' % field)
        text = _clean_text(label, 'the label for %r' % field, LABEL_MAX)
        out[field] = text
    if not out:
        raise ValueError('column_map is empty - a template that maps nothing '
                         'reads nothing.')
    return out


def _clean_header_row(value):
    try:
        index = int(value)
    except (TypeError, ValueError):
        raise ValueError('header_row_index must be a whole number '
                         '(0 = the first row of the sheet).')
    if index < 0 or index > 1000:
        raise ValueError('header_row_index must be between 0 and 1000.')
    return index


def _clean_source(value):
    text = str(value or '').strip()
    if text not in models.PolicySource.values:
        raise ValueError('source must be one of: %s.'
                         % ', '.join(models.PolicySource.values))
    return text


# ---------------------------------------------------------------------------
# The sample workbook - HEADERS ONLY (plus a few values of the columns being
# changed). No policy row is stored: the review needs to see what a column
# HOLDS, not the book.
# ---------------------------------------------------------------------------

def _clean_date_format(value):
    """'' (undeclared) or a SourceDateFormat - which way round this layout's
    D/M/Y dates are written (UPLOAD-LAYOUT-DATE-1)."""
    text = '' if value is None else str(value).strip()
    if text and text not in models.SourceDateFormat.values:
        raise ValueError('date_format must be blank or one of: %s.'
                         % ', '.join(models.SourceDateFormat.values))
    return text


def _cell_label(value):
    """Exactly what ingestion will match on: str() then .strip() - which
    also removes the leading U+00A0 the real net-premium header carries."""
    return '' if value is None else str(value).strip()


def read_sample(data, filename, header_row_index=0):
    """(inventory, finding). The inventory names every sheet and, per sheet,
    the rows the proposal needs: down to its OWN header row plus the data
    rows under it. `ingestion.parse_workbook` reads the sheet whole and has
    no row cap, so a fixed one here would refuse a header that legitimately
    sits low in the sheet (the Customer Report export already puts its
    header on row index 3). `finding` is non-None when the archive itself
    is refused - nothing was opened."""
    finding = xlsx_safe.archive_finding(data, filename)
    if finding is not None:
        return None, dict(finding, severity=SEV_BLOCKING)
    try:
        wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True,
                                    data_only=True)
    except Exception as exc:                       # noqa: BLE001 - LOUD
        return None, {'severity': SEV_BLOCKING, 'code': 'book_unreadable',
                      'where': filename,
                      'message': 'the file could not be opened as a workbook '
                                 '(%s)' % type(exc).__name__}
    last = min(max(0, int(header_row_index)) + SAMPLE_ROWS, MAX_SAMPLE_ROWS)
    try:
        sheets = list(wb.sheetnames)[:MAX_SHEETS]
        rows_by_sheet = {}
        widest = 0
        for name in sheets:
            ws = wb[name]
            rows = []
            for i, row in enumerate(ws.iter_rows(values_only=True)):
                if i > last:
                    break
                widest = max(widest, len(row))
                rows.append([_cell_label(c) for c in row[:MAX_HEADER_CELLS]])
            rows_by_sheet[name] = rows
    finally:
        wb.close()
    return {'sheets': sheets, 'rows': rows_by_sheet, 'read_to_row': last,
            'truncated_columns': widest > MAX_HEADER_CELLS}, None


def _header_of(inventory, sheet_name, header_row_index):
    """The header row the proposal points at, or None when the sheet or the
    row is not there."""
    if inventory is None:
        return None
    sheets = inventory['sheets']
    name = sheet_name or (sheets[0] if sheets else None)
    if name not in inventory['rows']:
        return None
    rows = inventory['rows'][name]
    if header_row_index >= len(rows):
        return None
    return rows[header_row_index]


def _column_texts(inventory, sheet_name, header_row_index, label):
    """EVERY non-empty cell text under `label` in the rows the sample
    kept - not the few distinct examples `_values_under` shows. The date
    check must count rows, and one ambiguous date among many is the case."""
    header = _header_of(inventory, sheet_name, header_row_index)
    if header is None or label not in header:
        return []
    col = header.index(label)
    sheets = inventory['sheets']
    name = sheet_name or (sheets[0] if sheets else None)
    out = []
    for row in inventory['rows'].get(name, [])[header_row_index + 1:]:
        if col < len(row) and row[col].strip():
            out.append(row[col].strip())
    return out


def _date_findings(add, proposed_map, settings, inventory):
    """UPLOAD-LAYOUT-DATE-1: dates in the sample this layout would refuse
    at upload - readable two ways with no order declared, or readable only
    the other way round from the declared order. A WARNING the reviewer
    sees BEFORE the layout exists, instead of 100 refused rows after."""
    label = proposed_map.get('issue_date')
    if inventory is None or not label:
        return
    texts = _column_texts(inventory, settings['sheet_name'],
                          settings['header_row_index'], label)
    fmt = settings['date_format']
    ambiguous, contradicts = [], []
    for text in texts:
        if ingestion.parse_date(text, fmt) is not None:
            continue
        _parsed, problem = ingestion.read_dmy(text, fmt)
        if problem == ingestion.DATE_AMBIGUOUS:
            ambiguous.append(text)
        elif problem == ingestion.DATE_CONTRADICTS:
            contradicts.append(text)
    if ambiguous:
        add(SEV_WARN, 'dates_need_an_order', label,
            '%d of the %d dates checked under %r can be read two ways (for '
            'example %r) and this layout declares no date order. Choose Day '
            'first or '
            'Month first for "Dates in this file", or every such row is '
            'refused at upload.'
            % (len(ambiguous), len(texts), label, ambiguous[0][:VALUE_CHARS]),
            rows=len(ambiguous), example=ambiguous[0][:VALUE_CHARS])
    if contradicts:
        add(SEV_WARN, 'dates_contradict_the_order', label,
            '%d of the %d dates checked under %r can only be read the other '
            'way round '
            'from the declared order (%s), for example %r. Either the order '
            'is wrong or the file is not this layout; those rows are '
            'refused at upload.'
            % (len(contradicts), len(texts), label, fmt,
               contradicts[0][:VALUE_CHARS]),
            rows=len(contradicts), example=contradicts[0][:VALUE_CHARS])


def _values_under(inventory, sheet_name, header_row_index, label):
    """Up to SAMPLE_VALUES distinct non-empty values of the column carrying
    `label`, from the rows after the header. This is what turns a diff of
    two strings into a decision: column B says 'Tirupati', column C says
    'SIBL Insurance Brokers'."""
    header = _header_of(inventory, sheet_name, header_row_index)
    if header is None or label not in header:
        return []
    col = header.index(label)
    sheets = inventory['sheets']
    name = sheet_name or (sheets[0] if sheets else None)
    out = []
    for row in inventory['rows'].get(name, [])[header_row_index + 1:]:
        if col >= len(row):
            continue
        text = row[col].strip()
        if text and text not in out:
            out.append(text[:VALUE_CHARS])
        if len(out) >= SAMPLE_VALUES:
            break
    return out


def peek(data, filename, sheet_name='', header_row_index=0):
    """READ a sample and return what a person needs to BUILD a map from it:
    the sheets, the header row the caller points at, and up to three
    distinct values under each header.

    This exists because the picker is the point: an operator must choose a
    column that is really there, not type a label that matches nothing
    (matching is byte-exact). It writes nothing, stores nothing and audits
    nothing - it is a read of bytes the caller already holds. Raises
    ValueError on a file that cannot be read, so the form can say so.
    """
    finding = xlsx_safe.archive_finding(data, filename)
    if finding is not None:
        raise ValueError(finding['message'])
    inventory, sample_finding = read_sample(data, filename, header_row_index)
    if inventory is None:
        raise ValueError((sample_finding or {}).get(
            'message', 'the file could not be read as a workbook'))
    sheets = inventory['sheets']
    resolved = sheet_name or (sheets[0] if sheets else '')
    header = _header_of(inventory, sheet_name, header_row_index) or []
    values = {}
    for label in header:
        if not label or label in values:
            continue
        found = _values_under(inventory, sheet_name, header_row_index, label)
        if found:
            values[label] = found
    return {
        'filename': filename,
        'md5': hashlib.md5(data).hexdigest(),
        'size': len(data),
        'sheets': sheets,
        'sheet': resolved,
        'sheet_found': (not sheet_name) or sheet_name in sheets,
        'header_row_index': header_row_index,
        'header': [h for h in header if h],
        'header_found': bool(header),
        'values': values,
        'duplicate_headers': sorted({h for h in header
                                     if h and header.count(h) > 1}),
        'rows_read': inventory.get('read_to_row', 0) + 1,
        'truncated_columns': bool(inventory.get('truncated_columns')),
    }


# ---------------------------------------------------------------------------
# The diff + the findings
# ---------------------------------------------------------------------------

def live_fingerprint(template):
    """Digest of everything an apply would overwrite. A row that moved
    between the review and the confirm refuses, exactly as a moved shape
    refuses a grid load."""
    if template is None:
        return ''
    payload = json.dumps({
        'name': template.name,
        'column_map': dict(template.column_map or {}),
        'source': template.source,
        'sheet_name': template.sheet_name,
        'header_row_index': template.header_row_index,
        'date_format': template.date_format,
        'is_active': template.is_active,
    }, sort_keys=True)
    return hashlib.md5(payload.encode('utf-8')).hexdigest()


def _diff(template, proposed_map, settings):
    """added / repointed / unmapped / settings_changed, each listing what it
    was and what it becomes. `unmapped` is the UI's one power the CLI does
    not have (the CLI is additive), so it is stated the loudest."""
    live = dict((template.column_map or {}) if template else {})
    added, repointed, unmapped = {}, {}, {}
    for field, label in proposed_map.items():
        current = live.get(field)
        if current is None:
            added[field] = label
        elif current != label:
            repointed[field] = [current, label]
    for field, label in live.items():
        if field not in proposed_map:
            unmapped[field] = label
    settings_changed = {}
    if template is not None:
        for field in SETTING_FIELDS:
            have = getattr(template, field)
            want = settings[field]
            if have != want:
                settings_changed[field] = [have, want]
        if not template.is_active:
            settings_changed['is_active'] = [False, True]
    return {'added': added, 'repointed': repointed, 'unmapped': unmapped,
            'settings_changed': settings_changed}


def _consolidated_batches(template):
    if template is None:
        return 0
    return template.batches.filter(
        status=models.IngestionBatchStatus.CONSOLIDATED).count()


def _findings(template, proposed_map, settings, diff, inventory,
              sample_finding):
    findings = []

    def add(severity, code, where, message, **extra):
        # `extra` carries STRUCTURED facts the screen reads directly (the
        # sample values under a repointed column). The message stays the
        # sentence a person reads; nothing parses it back apart.
        findings.append(dict({'severity': severity, 'code': code,
                              'where': where, 'message': message}, **extra))

    # -- the file itself ---------------------------------------------------
    if sample_finding is not None:
        findings.append(sample_finding)
    elif inventory is None:
        add(SEV_WARN, 'no_sample_attached', 'proposal',
            'this map was not checked against a real file - nothing here '
            'says the labels exist; attach the book to have every column '
            'checked against its header row')

    header = None
    if inventory is not None:
        header = _header_of(inventory, settings['sheet_name'],
                            settings['header_row_index'])
        if settings['sheet_name'] and settings['sheet_name'] not in inventory['sheets']:
            add(SEV_BLOCKING, 'sheet_not_in_sample', settings['sheet_name'],
                'the sample has no sheet of that name (it has: %s) - the '
                'sheet is pinned by NAME, never by order'
                % ', '.join(inventory['sheets']))
        elif header is None:
            add(SEV_BLOCKING, 'header_row_past_end',
                'header_row_index %d' % settings['header_row_index'],
                'that row is past the end of the sheet in the sample (it was '
                'read to row %d)' % (inventory.get('read_to_row', 0) + 1))

    # -- the map against the file's own header row -------------------------
    if header is not None:
        for field, label in sorted(proposed_map.items()):
            if label not in header:
                # A REQUIRED field with no column refuses the map: no row of
                # that file can become a policy. An OPTIONAL one is a WARN -
                # it simply reads nothing, which is what a forward-looking
                # map does when a month's file has not caught up (the
                # tracked July layout maps six MOTOR-PARAMS-1 columns the
                # July test file does not carry). Refusing those would make
                # that layout unchangeable for ever.
                required = field in ingestion.REQUIRED_FIELDS
                add(SEV_BLOCKING if required else SEV_WARN,
                    'label_not_in_sample', field,
                    'the sample%s header row has no column %r - matching is '
                    'byte-exact, so this field reads NOTHING on every row of '
                    'this file.%s'
                    % (chr(39) + 's', label,
                       ' A row cannot become a policy without it.' if required
                       else ' It is not required, so the load goes on without '
                            'it - but check the label against the file the '
                            'client actually sends.'))
            elif header.count(label) > 1:
                add(SEV_BLOCKING, 'duplicate_label_in_sample', field,
                    'the sample carries %r %d times - the front door refuses '
                    'a duplicate header the template maps to, because the '
                    'column is ambiguous' % (label, header.count(label)))
        if inventory.get('truncated_columns'):
            add(SEV_WARN, 'header_row_truncated', 'sample',
                'the sheet\'s rows run past %d columns; only the first %d '
                'were read, so the duplicate-header check is partial - the '
                'front door reads the row whole'
                % (MAX_HEADER_CELLS, MAX_HEADER_CELLS))
        unread = [lbl for lbl in header
                  if lbl and lbl not in set(proposed_map.values())]
        if unread:
            add(SEV_INFO, 'unmapped_headers', 'sample',
                '%d column(s) of the file no canonical field reads: %s'
                % (len(unread), ', '.join(repr(u) for u in unread[:12])
                   + (' ...' if len(unread) > 12 else '')))

    # -- two fields, one column -------------------------------------------
    by_label = {}
    for field, label in proposed_map.items():
        by_label.setdefault(label, []).append(field)
    for label, fields in sorted(by_label.items()):
        if len(fields) > 1:
            add(SEV_BLOCKING, 'two_fields_one_column', ', '.join(sorted(fields)),
                'these fields are mapped to the SAME column %r - one of them '
                'is reading a value meant for the other' % label)

    # -- the vocabulary's own requirement ----------------------------------
    for field in ingestion.REQUIRED_FIELDS:
        if field not in proposed_map:
            add(SEV_BLOCKING, 'required_field_unmapped', field,
                'a row cannot become a policy without it - every row of '
                'every future upload would be refused')

    # -- what the change means ---------------------------------------------
    for field, (before, after) in sorted(diff['repointed'].items()):
        values = _values_under(inventory, settings['sheet_name'],
                               settings['header_row_index'], after)
        seen = (' The sample\'s %r column holds: %s.'
                % (after, ', '.join(repr(v) for v in values))) if values else ''
        add(SEV_WARN, 'field_repointed', field,
            'reads %r instead of %r from now on - every FUTURE upload of '
            'this layout takes this field from a different column.%s'
            % (after, before, seen), values=values)
    for field, label in sorted(diff['unmapped'].items()):
        severity = (SEV_BLOCKING if field in ingestion.REQUIRED_FIELDS
                    else SEV_WARN)
        add(severity, 'field_unmapped', field,
            'was %r and is dropped: the field reads nothing from now on'
            % label)
    for field, (before, after) in sorted(diff['settings_changed'].items()):
        add(SEV_WARN, 'setting_changed', field,
            '%r -> %r - this decides whether the template can read the file '
            'at all' % (before, after))

    consolidated = _consolidated_batches(template)
    if consolidated and (diff['repointed'] or diff['unmapped']
                         or diff['settings_changed']):
        add(SEV_WARN, 'repoints_a_loaded_template', str(template.pk),
            '%d already-CONSOLIDATED batch(es) were parsed with this row. '
            'Their policies keep the values they were loaded with - this '
            'changes what the NEXT upload means, not the past.'
            % consolidated)

    # -- dates the layout would refuse --------------------------------------
    _date_findings(add, proposed_map, settings, inventory)

    # -- drift from the tracked twin ---------------------------------------
    tracked = source_templates.spec_for(settings['name'])
    if tracked is not None:
        differs = {f for f, lbl in tracked['column_map'].items()
                   if proposed_map.get(f) != lbl}
        differs |= {f for f in proposed_map
                    if f not in tracked['column_map']}
        # The CLI treats sheet / header row / source as load-bearing as any
        # key ("they decide whether the template is USABLE AT ALL"), so the
        # drift check covers them too.
        differs |= {f for f in SETTING_FIELDS
                    if f in tracked and tracked[f] != settings[f]}
        if differs:
            add(SEV_WARN, 'differs_from_tracked_layout', settings['name'],
                'core/source_templates.py tracks a layout of this name and '
                '%d field(s) would no longer match it (%s). The tracked copy '
                'carries the first-hand provenance; a lasting change belongs '
                'there too.'
                % (len(differs), ', '.join(sorted(differs)[:8])))

    return findings


def _counts(findings):
    counts = {s: 0 for s in SEVERITIES}
    for f in findings:
        counts[f['severity']] = counts.get(f['severity'], 0) + 1
    return counts


# ---------------------------------------------------------------------------
# PROPOSE
# ---------------------------------------------------------------------------

def propose(payload, actor, sample=None, sample_filename=''):
    """Stage a proposal. Writes NOTHING to SourceTemplate. Raises ValueError
    (a LOUD 400) on anything malformed; a book that cannot be read is a
    BLOCKING FINDING on a real proposal, not an exception - the reviewer
    needs to see which file was refused and why."""
    template = None
    template_id = payload.get('template_id')
    if isinstance(template_id, (dict, list, tuple, set, bool)):
        # A JSON body can carry anything here; the ORM would raise TypeError
        # deep in get_prep_value and the view would 500.
        raise ValueError('template_id must be the id of a template.')
    if template_id not in (None, ''):
        try:
            template = models.SourceTemplate.objects.filter(
                pk=template_id).first()
        except (TypeError, ValueError):
            raise ValueError('template_id must be the id of a template.')
        if template is None:
            raise ValueError('No such source template (id %s).' % template_id)

    name = _clean_text(payload.get('name') or (template.name if template else ''),
                       'name', NAME_MAX)
    if template is not None and name != template.name:
        # Renaming is a different act from re-pointing, and the name is the
        # key `ensure_source_template` and every upload picker match on.
        raise ValueError('A proposal cannot rename a template. Propose the '
                         'new layout as its own template instead.')
    if template is None:
        clash = models.SourceTemplate.objects.filter(name=name).first()
        if clash is not None:
            raise ValueError('A template named %r already exists (id %d) - '
                             'edit that one, or choose another name.'
                             % (name, clash.pk))

    settings = {
        'name': name,
        'source': _clean_source(payload.get('source')
                                or (template.source if template else '')),
        'sheet_name': _clean_text(payload.get('sheet_name', ''), 'sheet_name',
                                  NAME_MAX, required=False),
        'header_row_index': _clean_header_row(payload.get('header_row_index', 0)),
        # An edit that does not mention the date order keeps the layout's
        # own (an older screen must not blank a declared order).
        'date_format': _clean_date_format(
            payload['date_format'] if 'date_format' in payload
            else (template.date_format if template else '')),
    }
    proposed_map = _clean_map(payload.get('column_map'))
    note = _clean_text(payload.get('note', ''), 'note', NOTE_MAX,
                       required=False)

    inventory, sample_finding = (None, None)
    md5 = ''
    size = 0
    filename = ''
    if sample is not None:
        if len(sample) > MAX_SAMPLE_BYTES:
            raise ValueError('the sample is %d bytes; the limit is %d.'
                             % (len(sample), MAX_SAMPLE_BYTES))
        filename = _clean_text(sample_filename or 'sample.xlsx', 'filename',
                               500, required=False)
        md5 = hashlib.md5(sample).hexdigest()
        size = len(sample)
        if not sample:
            # A file WAS attached and arrived empty (a dropped upload). Say
            # that, with its name - never the "you attached nothing" line.
            sample_finding = {
                'severity': SEV_BLOCKING, 'code': 'sample_empty',
                'where': filename,
                'message': 'the attached file is empty (0 bytes) - nothing '
                           'could be checked against it'}
        else:
            inventory, sample_finding = read_sample(
                sample, filename, settings['header_row_index'])

    diff = _diff(template, proposed_map, settings)
    findings = _findings(template, proposed_map, settings, diff, inventory,
                         sample_finding)
    counts = _counts(findings)
    report = {
        'diff': diff,
        'findings': findings,
        'counts': counts,
        'blocking': counts[SEV_BLOCKING] > 0,
        'live': _live_snapshot(template),
        'sample': _sample_report(inventory, settings),
        'consolidated_batches': _consolidated_batches(template),
    }
    with transaction.atomic():
        proposal = models.TemplateProposal.objects.create(
            template=template, name=name, source=settings['source'],
            sheet_name=settings['sheet_name'],
            header_row_index=settings['header_row_index'],
            date_format=settings['date_format'],
            column_map=proposed_map,
            live_fingerprint=live_fingerprint(template),
            sample_filename=filename, sample_md5=md5, sample_size=size,
            report=report, created_by=_actor(actor), note=note)
        _audit(actor, 'source_template_proposed', 'TemplateProposal',
               proposal.pk, {
                   'template_id': template.pk if template else None,
                   'name': name, 'counts': counts,
                   'blocking': report['blocking'],
                   'added': sorted(diff['added']),
                   'repointed': sorted(diff['repointed']),
                   'unmapped': sorted(diff['unmapped']),
                   'settings_changed': sorted(diff['settings_changed']),
                   'sample_md5': md5, 'note': note})
    return proposal


def _live_snapshot(template):
    if template is None:
        return None
    return {'id': template.pk, 'name': template.name,
            'source': template.source, 'sheet_name': template.sheet_name,
            'header_row_index': template.header_row_index,
            'date_format': template.date_format,
            'column_map': dict(template.column_map or {}),
            'is_active': template.is_active}


def _sample_report(inventory, settings):
    """What the reviewer is shown about the file: its sheets and the header
    row the proposal points at. The rows themselves are NOT kept."""
    if inventory is None:
        return None
    header = _header_of(inventory, settings['sheet_name'],
                        settings['header_row_index'])
    return {'sheets': inventory['sheets'],
            'header': [h for h in (header or []) if h],
            'header_found': header is not None}


# ---------------------------------------------------------------------------
# APPLY / DISCARD - guarded transitions (the slice C shape)
# ---------------------------------------------------------------------------

def _transition(proposal, expected, **fields):
    """Conditional UPDATE: the row moves only if it is still in `expected`,
    so two open tabs cannot apply the same proposal twice."""
    updated = (models.TemplateProposal.objects
               .filter(pk=proposal.pk, status=expected).update(**fields))
    if not updated:
        raise ValueError('This proposal is no longer %s - reload it.'
                         % expected)
    proposal.refresh_from_db()
    return proposal


def apply_proposal(proposal, actor):
    """Write the proposed layout to the SourceTemplate row. Finance/Admin.
    Refuses a proposal with a BLOCKING finding, one already closed, and one
    whose live row moved since the diff was computed."""
    with transaction.atomic():
        fresh = (models.TemplateProposal.objects.select_for_update()
                 .filter(pk=proposal.pk).first())
        if fresh is None:
            raise ValueError('This proposal no longer exists.')
        if fresh.status != models.TemplateProposalStatus.PROPOSED:
            raise ValueError('This proposal is %s - only a PROPOSED one can '
                             'be applied.' % fresh.status)
        report = fresh.report or {}
        if report.get('blocking'):
            raise ValueError(
                'REFUSED, nothing written: this proposal has %d BLOCKING '
                'finding(s). A template pointing at a column the file does '
                'not have reads nothing on every row.'
                % (report.get('counts', {}).get(SEV_BLOCKING, 0)))

        template = None
        if fresh.template_id is not None:
            template = (models.SourceTemplate.objects.select_for_update()
                        .filter(pk=fresh.template_id).first())
            if template is None:
                raise ValueError('The template this proposal edits no longer '
                                 'exists.')
            if live_fingerprint(template) != fresh.live_fingerprint:
                raise ValueError(
                    'REFUSED, nothing written: this template changed since '
                    'the proposal was reviewed. Propose it again against the '
                    'row as it stands now.')
            before = _live_snapshot(template)
            template.column_map = dict(fresh.column_map)
            template.source = fresh.source
            template.sheet_name = fresh.sheet_name
            template.header_row_index = fresh.header_row_index
            template.date_format = fresh.date_format
            template.is_active = True
            template.save(update_fields=['column_map', 'source', 'sheet_name',
                                         'header_row_index', 'date_format',
                                         'is_active'])
            action = 'source_template_map_updated'
            after = {'column_map': dict(template.column_map),
                     'added': (report.get('diff') or {}).get('added', {}),
                     'changed': (report.get('diff') or {}).get('repointed', {}),
                     'unmapped': (report.get('diff') or {}).get('unmapped', {}),
                     'settings_changed': (report.get('diff') or {}).get(
                         'settings_changed', {}),
                     'proposal_id': fresh.pk, 'note': fresh.note}
            _audit(actor, action, 'SourceTemplate', template.pk, after,
                   before={'column_map': (before or {}).get('column_map'),
                           'settings': {f: (before or {}).get(f)
                                        for f in SETTING_FIELDS}})
        else:
            clash = models.SourceTemplate.objects.filter(
                name=fresh.name).first()
            if clash is not None:
                raise ValueError(
                    'A template named %r now exists (id %d) - it was created '
                    'after this proposal. Nothing written.'
                    % (fresh.name, clash.pk))
            try:
                with transaction.atomic():
                    template = models.SourceTemplate.objects.create(
                        name=fresh.name, source=fresh.source,
                        sheet_name=fresh.sheet_name,
                        header_row_index=fresh.header_row_index,
                        date_format=fresh.date_format,
                        column_map=dict(fresh.column_map), is_active=True)
            except IntegrityError:
                # Two applies of the same new name in the same instant: the
                # unique index holds, and the loser gets the same refusal
                # the sequential case gets (the ingestion.consolidate_batch
                # precedent) instead of a 500.
                raise ValueError(
                    'A template named %r now exists - it was created while '
                    'this proposal was being applied. Nothing written.'
                    % fresh.name)
            _audit(actor, 'source_template_created', 'SourceTemplate',
                   template.pk, {
                       'name': template.name, 'source': template.source,
                       'sheet_name': template.sheet_name,
                       'header_row_index': template.header_row_index,
                       'date_format': template.date_format,
                       'column_map': dict(template.column_map),
                       'proposal_id': fresh.pk, 'note': fresh.note})
        _transition(proposal, models.TemplateProposalStatus.PROPOSED,
                    status=models.TemplateProposalStatus.APPLIED,
                    template=template, closed_by=_actor(actor),
                    closed_at=timezone.now())
    return proposal


def discard(proposal, actor, reason):
    reason = _clean_text(reason, 'reason', NOTE_MAX)
    with transaction.atomic():
        fresh = (models.TemplateProposal.objects.select_for_update()
                 .filter(pk=proposal.pk).first())
        if fresh is None:
            raise ValueError('This proposal no longer exists.')
        if fresh.status != models.TemplateProposalStatus.PROPOSED:
            raise ValueError('This proposal is already %s.' % fresh.status)
        _transition(proposal, models.TemplateProposalStatus.PROPOSED,
                    status=models.TemplateProposalStatus.DISCARDED,
                    closed_by=_actor(actor), closed_at=timezone.now(),
                    close_reason=reason)
        _audit(actor, 'source_template_proposal_discarded',
               'TemplateProposal', proposal.pk,
               {'reason': reason, 'name': proposal.name})
    return proposal


# ---------------------------------------------------------------------------
# Read payloads (the screen renders these; nothing is recomputed)
# ---------------------------------------------------------------------------

def _user(user):
    if user is None:
        return None
    full = user.get_full_name().strip() if hasattr(user, 'get_full_name') else ''
    return {'id': user.pk, 'username': user.username,
            'name': full or user.username}


def _when(value):
    return timezone.localtime(value).isoformat() if value else None


def is_stale(proposal):
    """The layout moved since this proposal's diff was computed - another
    proposal applied, or the CLI ran. The apply would refuse, so the screen
    is told BEFORE the confirm rather than at it."""
    if proposal.template_id is None:
        # A create-path proposal: another proposal (or the CLI) may have
        # taken the name since. The apply would refuse; say so first.
        return models.SourceTemplate.objects.filter(
            name=proposal.name).exists()
    template = proposal.template
    if template is None:
        return True
    return live_fingerprint(template) != proposal.live_fingerprint


def allowed_actions(proposal, user):
    open_now = proposal.status == models.TemplateProposalStatus.PROPOSED
    return {
        'apply': (open_now and not (proposal.report or {}).get('blocking')
                  and not is_stale(proposal) and can_apply_template(user)),
        'discard': open_now and can_propose_template(user),
    }


def proposal_row(proposal, user=None):
    report = proposal.report or {}
    diff = report.get('diff') or {}
    return {
        'id': proposal.pk,
        'template_id': proposal.template_id,
        'name': proposal.name,
        'source': proposal.source,
        'sheet_name': proposal.sheet_name,
        'header_row_index': proposal.header_row_index,
        'date_format': proposal.date_format,
        'creates_template': proposal.template_id is None,
        'status': proposal.status,
        'status_label': models.TemplateProposalStatus(proposal.status).label,
        'counts': report.get('counts', {}),
        'blocking': bool(report.get('blocking')),
        'stale': (proposal.status == models.TemplateProposalStatus.PROPOSED
                  and is_stale(proposal)),
        'change_counts': {
            'added': len(diff.get('added') or {}),
            'repointed': len(diff.get('repointed') or {}),
            'unmapped': len(diff.get('unmapped') or {}),
            'settings': len(diff.get('settings_changed') or {}),
        },
        'sample_filename': proposal.sample_filename,
        'sample_md5': proposal.sample_md5,
        'sample_size': proposal.sample_size,
        'note': proposal.note,
        'created_by': _user(proposal.created_by),
        'created_at': _when(proposal.created_at),
        'closed_by': _user(proposal.closed_by),
        'closed_at': _when(proposal.closed_at),
        'close_reason': proposal.close_reason,
        'actions': allowed_actions(proposal, user),
    }


def proposal_detail(proposal, user=None):
    row = proposal_row(proposal, user)
    row['report'] = proposal.report or {}
    row['column_map'] = dict(proposal.column_map or {})
    return row


def _template_row(template):
    return {
        'id': template.pk,
        'name': template.name,
        'source': template.source,
        'source_label': models.PolicySource(template.source).label,
        'sheet_name': template.sheet_name,
        'header_row_index': template.header_row_index,
        'date_format': template.date_format,
        'column_map': dict(template.column_map or {}),
        'is_active': template.is_active,
        'batches': template.batches.count(),
        'consolidated_batches': _consolidated_batches(template),
        'tracked': source_templates.spec_for(template.name) is not None,
    }


def index(user):
    """Everything the screen opens on: the canonical vocabulary (the single
    source), the live templates with their maps, and every proposal."""
    templates = (models.SourceTemplate.objects.all()
                 .prefetch_related('batches').order_by('name'))
    proposals = (models.TemplateProposal.objects
                 .select_related('template', 'created_by', 'closed_by')
                 .order_by('-id'))
    return {
        'canonical_fields': list(ingestion.CANONICAL_FIELDS),
        'required_fields': list(ingestion.REQUIRED_FIELDS),
        # Which of them are ATTRIBUTE fields (captured when the sheet
        # carries them, never priced on). The screen marks them; it must
        # not re-derive the split from a name pattern.
        'attribute_fields': sorted(ingestion.ATTRIBUTE_FIELDS),
        'sources': [{'code': s.value, 'label': s.label}
                    for s in models.PolicySource],
        'tracked_names': source_templates.names(),
        'max_sample_bytes': MAX_SAMPLE_BYTES,
        'can_propose': can_propose_template(user),
        'can_apply': can_apply_template(user),
        'templates': [_template_row(t) for t in templates],
        'proposals': [proposal_row(p, user) for p in proposals],
    }
