"""S-3 (pre-bless groundwork): Excel -> D2 grid loader + machine lint.

GAP-S2i. Turns a referral-grid workbook into D2 rows (RateGridVersion in
DRAFT, never ACTIVE) behind a declarative PARSE SPEC, and machine-lints
what the resolver deliberately trusts as data. Built against the REAL
books' quirks verified first-hand s23/s24 + this session:

  - formula-derived cells carry exact FRACTIONS of 1 (0.29142857... =
    29.142857...%), while the PDFs display integer percents;
  - some rates live as TEXT inside labels ('Go Digit - 27%');
  - a dash/blank cell is an ABSENT cell (HOLD), NEVER a 0-cell; an
    explicit 0 is a real 0.00 payout;
  - hidden sheets (Life_Regular) are real grid content;
  - a hidden ROW or COLUMN inside a sheet is NOT (VOLUME-GRIDS-1, s116):
    the 85% volume health sheet keeps superseded insurer rows and its
    fresh columns hidden beside the live ones. A rate or an insurer list
    on a cell the sheet does not show is refused, never loaded;
  - per-product insurer CATEGORY LISTS live in header cells;
  - '#REF!' and other artifacts must surface as findings, not numbers.

SAFETY POSTURE:
  - parse/lint NEVER write the DB;
  - persist_draft() refuses any BLOCKING finding, creates the version
    DRAFT (activation is a separate explicit audited act), and lands
    EVERY grid-table write in AuditLog (GAP-S2i(e)/(f)). Real-book
    persistence is a seam-(c) act under session sign-off (the BLESS
    sprint; see correspondence/BLESS-signoff-ANSWER-LOG.md);
  - RATE REPRESENTATION (OQ-15(d), CLOSED 2026-07-28/29): the blessed
    stored rate under RATE_REPR_DISPLAYED is the cell's OWN rendering -
    HALF_UP at the decimals of its percent number format, captured per
    cell at parse time (display_decimals). The books format cells at
    0/1/2 decimals and the printed PDF cards carry exactly those values
    (29 / 11.5 / 0.75) - never a blanket integer quantize. The quantize
    is audited per cell (source_rate_pct + rate_repr), never silent.
    displayed_rate() is DELIBERATELY independent of
    grid_proof.represent_rate so the cell-by-cell proof cross-checks
    the two implementations;
  - nothing here computes money; engine.py untouched (seam (a)).

The GAP-S2i machine-lint set:
  (a) cell-token vocabulary cross-validation (orphan cell = unmatchable);
  (b) membership source_key / member_value disjointness (+ ambiguity);
  (c) the EMI/absolute RATE_DELTA must carry the HIGHEST delta priority
      (ties HOLD at resolve; surfaced at publish);
  (d) rule-basis guard: FORCE_RATE implies NET - refuse while the
      product carries OD-basis cells;
  (e) dimension edits are audited config changes (create/update ->
      AuditLog; lint verifies coverage);
  (f) every grid-table write lands in AuditLog;
  (g) the gross-premium rule-input proxy note (net + source GST, pending
      F2) rides every report.
Plus the S-2 tie-in: motor cell basis is cross-checked against the
finance-1.3 matrix (motor_basis.MATRIX_1_3 - pure, no DB needed).
"""
import hashlib
import json
import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

import openpyxl
from django.db import transaction
from openpyxl.utils import column_index_from_string
from openpyxl.utils.cell import coordinate_from_string

from core import models, motor_basis
# Representation VOCABULARY only (single source). The DISPLAYED math here
# (displayed_rate) is deliberately NOT shared with grid_proof - the proof
# must cross-check two independent implementations.
from core.grid_proof import (RATE_REPR_DISPLAYED, RATE_REPR_EXACT,
                             RATE_REPRESENTATIONS)

SEV_BLOCKING = 'BLOCKING'
SEV_WARN = 'WARN'
SEV_INFO = 'INFO'

# RateGridCell.rate is Decimal(9,4) percent. An exact-fraction rate that
# does not fit 4dp is flagged: a load precondition if OQ-15(d) lands on
# EXACT, merely informational if it lands on DISPLAYED.
RATE_QUANTUM = Decimal('0.0001')

_PERCENT_RE = re.compile(r'(\d+(?:\.\d+)?)\s*%')

# Spec-fragment control keys (popped before the merge becomes a cell key).
_BASIS_KEY = '_basis'
_MATRIX_KEY = '_matrix'   # [(MotorVehicleType, MotorPolicyType), ...]


@dataclass(frozen=True)
class Finding:
    severity: str
    code: str
    where: str
    message: str


@dataclass
class ParsedCell:
    key: dict
    rate_pct: Decimal
    basis: str
    source_cell: str
    raw_value: object
    from_text: bool = False
    matrix_refs: tuple = ()
    # Decimals of the source cell's percent number format (0 for '0%',
    # 1 for '0.0%', 2 for '0.00%'); None = unknown / not a percent
    # format / text-rate (a text rate IS its own display).
    display_decimals: object = None


@dataclass
class ParsedMembership:
    name: str
    source_field: str
    entries: list          # [(source_key, member_value, source_cell)]


@dataclass
class ParsedBlock:
    block_id: str
    sheet: str
    product: str
    title_found: str = ''
    parsed: bool = False
    skip_reason: str = ''
    cells: list = field(default_factory=list)
    memberships: list = field(default_factory=list)
    findings: list = field(default_factory=list)
    stats: dict = field(default_factory=dict)

    @property
    def blocking(self):
        return [f for f in self.findings if f.severity == SEV_BLOCKING]


@dataclass
class ParsedBook:
    label: str
    sheets: list = field(default_factory=list)
    hidden_sheets: list = field(default_factory=list)
    blocks: list = field(default_factory=list)
    findings: list = field(default_factory=list)


# ---------------------------------------------------------------------------
# Cell-level parsing (structure only; no value judgement, no defaults)
# ---------------------------------------------------------------------------

def parse_rate_value(raw):
    """One source rate cell -> (kind, rate_pct, note).

    kind: 'rate' (a numeric fraction-of-1, converted to PERCENT at full
    precision), 'text_rate' (percent extracted from label text like
    'Go Digit - 27%'), 'absent' (blank / dash: NO cell, never 0), or
    'error' (surfaced, never guessed - '#REF!', a bool, a magnitude that
    is neither fraction nor labelled percent, unparseable text)."""
    if raw is None:
        return 'absent', None, ''
    if isinstance(raw, bool):
        return 'error', None, 'boolean cell is not a rate'
    if isinstance(raw, str):
        text = raw.strip()
        if text == '' or text == '-':
            return 'absent', None, ''
        if text.startswith('#'):
            return 'error', None, ('spreadsheet artifact %r (formula '
                                   'cache lost?)' % text)
        match = _PERCENT_RE.search(text)
        if match:
            return 'text_rate', Decimal(match.group(1)), (
                'extracted from text %r' % text)
        return 'error', None, ('text cell %r carries no NN%% rate'
                               % text[:80])
    try:
        number = Decimal(str(raw))
    except (InvalidOperation, ValueError):
        return 'error', None, 'unparseable cell value %r' % (raw,)
    if number < 0:
        return 'error', None, ('negative rate fraction %s - refusing'
                               % number)
    if number > 1:
        return 'error', None, (
            'value %s is neither a fraction-of-1 nor labelled percent '
            'text - refusing to guess the magnitude' % number)
    return 'rate', number * 100, ''


def split_insurer_list(raw):
    """A category-list header cell -> individual insurer tokens (comma /
    newline separated, trivially trimmed - content is never rewritten)."""
    if raw is None:
        return []
    parts = re.split(r'[,\n]', str(raw))
    return [p.strip() for p in parts if p.strip()]


def strip_list_prefix(raw, prefix):
    """(the list after `prefix`, True) when the cell starts with the
    declared words - compared word by word, so the spacing around them is
    free, as it is for an anchor - else (raw, False). The list itself is
    returned untouched."""
    text = '' if raw is None else str(raw)
    words = str(prefix).split()
    if not words:
        return raw, False
    pattern = r'\s*' + r'\s+'.join(re.escape(w) for w in words) + r'\s*'
    match = re.match(pattern, text)
    if match is None:
        return raw, False
    return text[match.end():], True


# Percent display formats actually observed in the real books: '0%',
# '0.0%', '0.00%'. Anything else is UNKNOWN (None) - a nonzero rate with
# an unknown display is refused at DISPLAYED persist, never guessed.
_PERCENT_FMT_RE = re.compile(r'^\s*[#0,]+(?:\.(0+))?\s*%\s*$')


def display_decimals_of(number_format):
    """A cell's number format -> decimals of its percent rendering, or
    None when the format is not a recognisable percent format."""
    if not number_format:
        return None
    # Use the positive/first section of a multi-section format.
    section = str(number_format).split(';')[0]
    match = _PERCENT_FMT_RE.match(section)
    if not match:
        return None
    return len(match.group(1) or '')


def displayed_rate(parsed):
    """The BLESSED stored rate for one parsed cell under OQ-15(d)
    DISPLAYED: the value the cell RENDERS - HALF_UP at its own percent
    format's decimals. A text-extracted rate ('Go Digit - 27%') is
    already its own display. A nonzero rate whose display precision is
    unknown is REFUSED (never a guessed quantize); an explicit 0 is 0 at
    any precision. This implementation is deliberately INDEPENDENT of
    grid_proof.represent_rate - the cell-by-cell bless proof compares
    engine money computed from THIS stored value against oracle money
    derived from the raw fraction via THAT function, so a bug in either
    turns the proof RED."""
    if parsed.from_text:
        return parsed.rate_pct
    if parsed.display_decimals is not None:
        quantum = Decimal(1).scaleb(-int(parsed.display_decimals))
        return parsed.rate_pct.quantize(quantum, rounding=ROUND_HALF_UP)
    if parsed.rate_pct == 0:
        return Decimal('0')
    raise ValueError(
        'cell %s: rate %s%% has no recognisable percent display format - '
        'the DISPLAYED representation cannot be derived; fix the source '
        'format or the spec (never guessed)' % (parsed.source_cell,
                                                parsed.rate_pct))


# ---------------------------------------------------------------------------
# Block parsing (declarative spec -> ParsedBlock)
# ---------------------------------------------------------------------------

# A column narrower than one character or a row under one point shows
# nothing: books collapse a column to hide it without setting the flag.
_MIN_SHOWN_WIDTH = 1
_MIN_SHOWN_HEIGHT = 1


def sheet_shown_state(ws):
    """What one worksheet does NOT show, read once: the column spans and
    the rows that are hidden or collapsed. Sheet-level hiding is a
    separate matter (parse_book reports it; a hidden sheet is content)."""
    columns = []
    for key, dim in ws.column_dimensions.items():
        low = dim.min or column_index_from_string(key)
        high = dim.max or low
        if dim.hidden:
            columns.append((low, high, 'a hidden column'))
        elif dim.width is not None and dim.width < _MIN_SHOWN_WIDTH:
            columns.append((low, high, 'a column collapsed to width %s'
                            % dim.width))
    rows = {}
    for number, dim in ws.row_dimensions.items():
        if dim.hidden:
            rows[number] = 'a hidden row'
        elif dim.height is not None and dim.height < _MIN_SHOWN_HEIGHT:
            rows[number] = 'a row collapsed to height %s' % dim.height
    return columns, rows


def not_shown_reason(shown_state, coord):
    """'' when the sheet shows this cell; else why it does not."""
    columns, rows = shown_state
    letter, row = coordinate_from_string(coord)
    index = column_index_from_string(letter)
    reasons = [why for low, high, why in columns if low <= index <= high]
    if row in rows:
        reasons.append(rows[row])
    return ' and '.join(reasons)


def _not_shown_finding(where, why, raw):
    return Finding(
        SEV_BLOCKING, 'cell_not_shown', where,
        'the sheet does not show this cell (it is on %s) but it holds %r '
        '- a value nobody can see on the sheet is never loaded; unhide it '
        'in the source file, or take the row / column out of the book '
        'shape' % (why, raw if not isinstance(raw, str) else raw[:60]))


def _merge_key(block, table, row_frag, col_frag, where, findings):
    row_frag = dict(row_frag)
    col_frag = dict(col_frag)
    basis = row_frag.pop(_BASIS_KEY, None) or col_frag.pop(
        _BASIS_KEY, None) or models.RateBasis.NET
    matrix_refs = tuple(row_frag.pop(_MATRIX_KEY, ()) or ())
    overlap = sorted(set(row_frag) & set(col_frag))
    if overlap:
        findings.append(Finding(
            SEV_BLOCKING, 'spec_key_collision', where,
            'row and column fragments both set dimension(s) %s - the '
            'spec is wrong, not the data' % overlap))
        return None, None, ()
    key = dict(col_frag)
    key.update(row_frag)
    return key, basis, matrix_refs


def parse_block(ws, spec_block):
    """Parse ONE spec block from an open worksheet -> ParsedBlock. Never
    touches the DB."""
    block = ParsedBlock(block_id=spec_block['block_id'],
                        sheet=spec_block['sheet'],
                        product=spec_block['product'])
    title_cell = spec_block.get('title_cell')
    if title_cell:
        block.title_found = str(ws[title_cell].value or '').strip()
        expect = spec_block.get('expect_title')
        if expect and block.title_found != expect:
            block.findings.append(Finding(
                SEV_BLOCKING, 'title_mismatch',
                '%s!%s' % (spec_block['sheet'], title_cell),
                'expected block title %r, found %r - the sheet layout '
                'moved; re-verify the spec before trusting ANY parsed '
                'cell' % (expect, block.title_found)))
            return block
    if not spec_block.get('parse', True):
        block.skip_reason = spec_block.get('skip_reason', 'not parsed')
        block.findings.append(Finding(
            SEV_INFO, 'block_enumerated_unparsed',
            '%s!%s' % (spec_block['sheet'], title_cell or '?'),
            '%s: %s' % (block.block_id, block.skip_reason)))
        return block

    # Anchor checks: every parsed row/header is pinned to the label text
    # verified first-hand when the spec was written (whitespace-collapsed
    # compare). The two real books ALREADY differ in motor row layout, so
    # a moved label means NOTHING in the block is trustworthy - BLOCKING
    # and no cells parsed, never a silently shifted rate.
    for coord, expected in spec_block.get('anchor_checks', ()):
        value = ws[coord].value
        # NOT `value or ''`: a numeric 0 header (the Life PPT '0' band)
        # is a real anchor, never collapsed to blank.
        actual = ' '.join(('' if value is None else str(value)).split())
        want = ' '.join(str(expected).split())
        if actual != want:
            block.findings.append(Finding(
                SEV_BLOCKING, 'anchor_mismatch',
                '%s!%s' % (spec_block['sheet'], coord),
                'expected anchor %r, found %r - the sheet layout moved; '
                're-verify the whole block spec' % (want, actual)))
            return block

    shown_state = sheet_shown_state(ws)
    absent = errors = not_shown = 0
    for table in spec_block.get('tables', ()):
        for row, row_frag in table['rows'].items():
            for col, col_frag in table['columns'].items():
                coord = '%s%d' % (col, row)
                where = '%s!%s' % (spec_block['sheet'], coord)
                cell_obj = ws[coord]
                raw = cell_obj.value
                kind, pct, note = parse_rate_value(raw)
                if kind == 'absent':
                    absent += 1
                    continue
                hidden_why = not_shown_reason(shown_state, coord)
                if hidden_why:
                    not_shown += 1
                    block.findings.append(
                        _not_shown_finding(where, hidden_why, raw))
                    continue
                if kind == 'error':
                    errors += 1
                    block.findings.append(Finding(
                        SEV_BLOCKING, 'cell_unparseable', where, note))
                    continue
                key, basis, matrix_refs = _merge_key(
                    spec_block, table, row_frag, col_frag, where,
                    block.findings)
                if key is None:
                    continue
                if kind == 'text_rate':
                    block.findings.append(Finding(
                        SEV_INFO, 'text_rate_extracted', where, note))
                block.cells.append(ParsedCell(
                    key=key, rate_pct=pct, basis=str(basis),
                    source_cell=where, raw_value=raw,
                    from_text=(kind == 'text_rate'),
                    matrix_refs=matrix_refs,
                    display_decimals=(
                        None if kind == 'text_rate'
                        else display_decimals_of(cell_obj.number_format))))

    for mspec in spec_block.get('memberships', ()):
        entries = []
        prefixes = mspec.get('strip_prefix') or {}
        for coord, member_value in mspec['cells'].items():
            where = '%s!%s' % (spec_block['sheet'], coord)
            raw_list = ws[coord].value
            if prefixes.get(coord):
                # A list cell that names its own group before the list
                # ('CAT A - Go Digit, Tata'). The DECLARED words are taken
                # off, word for word, or the cell is refused - the group's
                # name is never split into the list as an insurer.
                raw_list, found = strip_list_prefix(raw_list, prefixes[coord])
                if not found:
                    block.findings.append(Finding(
                        SEV_BLOCKING, 'membership_prefix_missing', where,
                        'the list cell does not start with %r (it reads '
                        '%r) - the group it lists is not the declared one; '
                        'no insurer is read from it'
                        % (prefixes[coord], str(ws[coord].value)[:120])))
                    continue
            tokens = split_insurer_list(raw_list)
            hidden_why = not_shown_reason(shown_state, coord)
            if tokens and hidden_why:
                not_shown += 1
                block.findings.append(_not_shown_finding(
                    where, hidden_why, ws[coord].value))
                continue
            for token in tokens:
                entries.append((token, member_value, where))
        block.memberships.append(ParsedMembership(
            name=mspec['name'], source_field=mspec['source_field'],
            entries=entries))

    block.parsed = True
    block.stats = {
        'cells': len(block.cells),
        'absent_cells': absent,
        'error_cells': errors,
        'not_shown_cells': not_shown,
        'text_rate_cells': sum(1 for c in block.cells if c.from_text),
        'membership_entries': sum(
            len(m.entries) for m in block.memberships),
    }
    if block.cells:
        rates = sorted(c.rate_pct for c in block.cells)
        block.stats['rate_min_pct'] = str(rates[0])
        block.stats['rate_max_pct'] = str(rates[-1])
    return block


def _book_md5(path):
    """md5 of the workbook bytes; accepts a filesystem path or a
    file-like (seekable) object."""
    if hasattr(path, 'read'):
        pos = path.tell()
        digest = hashlib.md5(path.read()).hexdigest()
        path.seek(pos)
        return digest
    with open(path, 'rb') as handle:
        return hashlib.md5(handle.read()).hexdigest()


def parse_book(path, book_spec):
    """Parse a whole workbook against its spec -> ParsedBook. READ-ONLY:
    data_only cached values (the real books' formula cells resolve to
    their exact fractions), hidden sheets included. A spec 'md5' pin is
    asserted BEFORE anything parses - filename-only identification is a
    silent-wrong-book risk (the May-June books sit on disk beside the
    July ones); a mismatch BLOCKS the whole book."""
    book = ParsedBook(label=book_spec['label'])
    expected_md5 = book_spec.get('md5')
    if expected_md5:
        actual_md5 = _book_md5(path)
        if actual_md5 != expected_md5:
            book.findings.append(Finding(
                SEV_BLOCKING, 'book_md5_mismatch', book.label,
                'workbook md5 %s != pinned %s - this is NOT the pinned '
                'source file; nothing parsed (the wrong book must never '
                'be linted or loaded)' % (actual_md5, expected_md5)))
            return book
    wb = openpyxl.load_workbook(path, data_only=True)
    try:
        book.sheets = list(wb.sheetnames)
        book.hidden_sheets = [
            name for name in wb.sheetnames
            if wb[name].sheet_state != 'visible']
        expected = book_spec.get('expect_sheets')
        if expected and sorted(expected) != sorted(book.sheets):
            book.findings.append(Finding(
                SEV_BLOCKING, 'sheet_inventory_changed', book.label,
                'expected sheets %s, found %s - re-verify every spec '
                'anchor' % (sorted(expected), sorted(book.sheets))))
            return book
        for name in book.hidden_sheets:
            book.findings.append(Finding(
                SEV_INFO, 'hidden_sheet', '%s!%s' % (book.label, name),
                'sheet %r is HIDDEN but parsed like any other - hidden '
                'is not deleted' % name))
        for spec_block in book_spec['blocks']:
            ws = wb[spec_block['sheet']]
            book.blocks.append(parse_block(ws, spec_block))
    finally:
        wb.close()
    return book


# ---------------------------------------------------------------------------
# The GAP-S2i machine lints
# ---------------------------------------------------------------------------

def lint_vocabulary(block, spec_block):
    """(a) Every parsed cell token must exist in its dimension's declared
    vocabulary (closed lists; an empty/absent vocab = open). An orphan
    token would mint an unmatchable cell that silently reroutes policies
    to a broader cell - BLOCKING."""
    findings = []
    dims = spec_block.get('dimensions', {})
    for cell in block.cells:
        for name, token in cell.key.items():
            if name not in dims:
                findings.append(Finding(
                    SEV_BLOCKING, 'unknown_dimension', cell.source_cell,
                    'cell keys dimension %r which the block spec does '
                    'not declare' % name))
                continue
            vocab = dims[name].get('vocab') or ()
            if vocab and token not in vocab:
                findings.append(Finding(
                    SEV_BLOCKING, 'token_not_in_vocabulary',
                    cell.source_cell,
                    'token %r is not in the %s vocabulary %s'
                    % (token, name, sorted(vocab))))
    return findings


def lint_membership_disjoint(block):
    """(b) Per membership list: the source-token vocabulary and the
    member_value (group) vocabulary must be DISJOINT (the resolver HOLDs
    on collision), and one source token must not map to two groups."""
    findings = []
    for membership in block.memberships:
        sources = {}
        groups = set()
        for token, member_value, where in membership.entries:
            groups.add(member_value)
            sources.setdefault(token.casefold(), []).append(
                (token, member_value, where))
        for folded, rows in sources.items():
            values = sorted({mv for _t, mv, _w in rows})
            if len(values) > 1:
                findings.append(Finding(
                    SEV_BLOCKING, 'membership_ambiguous', rows[0][2],
                    'source token %r maps to MULTIPLE groups %s in %s'
                    % (rows[0][0], values, membership.name)))
        collision = {folded for folded in sources} & {
            g.casefold() for g in groups}
        if collision:
            findings.append(Finding(
                SEV_BLOCKING, 'membership_vocab_collision',
                membership.name,
                'source-token and group vocabularies overlap on %s - '
                'the resolver HOLDs on collision; fix the data'
                % sorted(collision)))
    return findings


def lint_delta_priority(product, as_of, absolute_delta_codes=('EMI',)):
    """(c) Among active RATE_DELTA rules: the EMI/absolute delta must
    carry the strictly HIGHEST priority (it applies LAST - design
    section 4 item 7), and no two deltas may tie (order is
    payout-relevant; the resolver HOLDs on ties)."""
    findings = []
    rows = (models.RateRule.objects
            .filter(product=product, is_archived=False,
                    effective_month__lte=as_of,
                    outcome_type=models.RateRuleOutcome.RATE_DELTA)
            .order_by('code', '-effective_month'))
    picked = {}
    for r in rows:
        if r.code not in picked:
            picked[r.code] = r
    deltas = list(picked.values())
    if not deltas:
        return findings
    by_priority = {}
    for r in deltas:
        by_priority.setdefault(r.priority, []).append(r.code)
    for priority, codes in sorted(by_priority.items()):
        if len(codes) > 1:
            findings.append(Finding(
                SEV_BLOCKING, 'delta_priority_tie',
                '%s rules' % product,
                'RATE_DELTA rules tied at priority %d: %s - modifier '
                'order is payout-relevant' % (priority, sorted(codes))))
    def is_absolute(rule):
        return any(rule.code.startswith(prefix)
                   for prefix in absolute_delta_codes)
    top = max(r.priority for r in deltas)
    for r in deltas:
        if is_absolute(r) and r.priority != top:
            findings.append(Finding(
                SEV_BLOCKING, 'absolute_delta_not_last',
                '%s.%s' % (product, r.code),
                'the absolute delta %s (priority %d) must carry the '
                'HIGHEST delta priority (applies LAST; top is %d)'
                % (r.code, r.priority, top)))
        if not is_absolute(r) and r.priority == top and any(
                is_absolute(x) for x in deltas if x is not r):
            findings.append(Finding(
                SEV_BLOCKING, 'delta_after_absolute',
                '%s.%s' % (product, r.code),
                'delta %s shares/exceeds the absolute delta\'s priority '
                '- the -5pp absolute must be applied last' % r.code))
    return findings


def lint_rule_basis_guard(product, as_of, has_od_cells):
    """(d) RateRule has NO basis column: FORCE_RATE implies NET, which is
    safe ONLY while nothing in the product multiplies OD. Refuse the
    combination until a rule-basis story is decided."""
    findings = []
    if not has_od_cells:
        return findings
    rows = (models.RateRule.objects
            .filter(product=product, is_archived=False,
                    effective_month__lte=as_of,
                    outcome_type=models.RateRuleOutcome.FORCE_RATE)
            .order_by('code', '-effective_month'))
    picked = {}
    for r in rows:
        if r.code not in picked:
            picked[r.code] = r
    for r in picked.values():
        findings.append(Finding(
            SEV_BLOCKING, 'force_rate_od_conflict',
            '%s.%s' % (product, r.code),
            'FORCE_RATE rule %s is active while the %s grid carries '
            'OD-basis cells - RateRule has no basis column (GAP-S2i(d)); '
            'decide the rule-basis story before this loads' % (
                r.code, product)))
    return findings


def lint_dimension_audit(product):
    """(e) Every active RateDimension row is versionless config the
    resolver trusts - each must have AuditLog coverage."""
    findings = []
    for dim in models.RateDimension.objects.filter(
            product=product, is_active=True):
        audited = models.AuditLog.objects.filter(
            entity_type='RateDimension', entity_id=str(dim.pk)).exists()
        if not audited:
            findings.append(Finding(
                SEV_BLOCKING, 'dimension_unaudited',
                '%s.%s' % (product, dim.name),
                'RateDimension %s has NO AuditLog coverage - dimension '
                'edits change future resolves and must be audited '
                'config changes (GAP-S2i(e))' % dim.name))
    return findings


def lint_grid_write_audit(version):
    """(f) Every grid-table row of a persisted version must have landed
    in AuditLog (write coverage was approvals-only before this sprint)."""
    findings = []
    if not models.AuditLog.objects.filter(
            entity_type='RateGridVersion',
            entity_id=str(version.pk)).exists():
        findings.append(Finding(
            SEV_BLOCKING, 'version_write_unaudited',
            'version %s' % version.pk,
            'RateGridVersion %s created without an AuditLog entry'
            % version.pk))
    for cell in version.cells.all():
        if not models.AuditLog.objects.filter(
                entity_type='RateGridCell',
                entity_id=str(cell.pk)).exists():
            findings.append(Finding(
                SEV_BLOCKING, 'cell_write_unaudited', cell.key_signature,
                'RateGridCell %s created without an AuditLog entry'
                % cell.pk))
    return findings


GROSS_PROXY_NOTE = (
    '(g) RULE-INPUT PROXY: gross_premium = net_premium + source-reported '
    'GST is a PROXY pending F2 (the true gross may carry non-GST '
    'components). The net-premium leg of the SME >=10L gate triggers '
    'independently, so the proxy can only OVER-hold, never under-hold '
    'below the net threshold.')


def lint_motor_basis_matrix(block):
    """S-2 tie-in: every motor cell whose spec row is annotated with its
    finance-1.3 (vehicle_type, policy_type) coordinates must carry
    exactly the basis the pinned matrix says. Pure check against
    motor_basis.MATRIX_1_3 - no DB needed (dry-run safe)."""
    findings = []
    matrix = {(vt, pt): basis for vt, pt, basis in motor_basis.MATRIX_1_3}
    for cell in block.cells:
        for vt, pt in cell.matrix_refs:
            want = matrix.get((vt, pt))
            if want is None:
                findings.append(Finding(
                    SEV_BLOCKING, 'matrix_ref_unknown', cell.source_cell,
                    'spec annotates (%s, %s) which is not a 1.3 matrix '
                    'cell' % (vt, pt)))
            elif str(want) != cell.basis:
                findings.append(Finding(
                    SEV_BLOCKING, 'basis_contradicts_matrix',
                    cell.source_cell,
                    'cell basis %s contradicts the finance-1.3 matrix '
                    '(%s, %s) -> %s' % (cell.basis, vt, pt, want)))
    return findings


def lint_rate_precision(block):
    """The D2 rate column is 4dp percent. An exact-fraction rate beyond
    4dp is a LOAD PRECONDITION if OQ-15(d) lands on EXACT (the column
    would need widening) and merely informational under DISPLAYED -
    surfaced either way, decided by finance, never silently truncated."""
    findings = []
    for cell in block.cells:
        if cell.rate_pct != cell.rate_pct.quantize(RATE_QUANTUM):
            findings.append(Finding(
                SEV_WARN, 'rate_exceeds_4dp', cell.source_cell,
                'rate %s%% does not fit the D2 4dp column - blocking for '
                'an EXACT-representation load (OQ-15(d)); informational '
                'for DISPLAYED' % cell.rate_pct))
    return findings


# ---------------------------------------------------------------------------
# GRIDSHAPE-1 (s109 follow-on 15): which SLAB's book is this, from the rates
# ---------------------------------------------------------------------------
# The books carry NO text naming their slab - the filename does, and a
# filename is not contents (WR-3). What the books themselves carry, measured
# on every real one (2026-09-21): the 70% (TYPE_1) book prints clean
# two-decimal percents on every cell (322 / 294 / 234 nonzero cells, zero
# exceptions), and the 85% (TYPE_2) book prints the base rate x 85/70, which
# lands off the two-decimal lattice on 93 / 76 of its cells
# (15.00% x 17/14 = 18.2142857...%). So a book's rates SIGN the slab that
# printed them, and a book staged under a shape whose slab its rates
# contradict is a BLOCKING finding - the wrong-slab load the reviewer's eye
# was the only thing stopping. A slab with no declared signature gets an
# INFO saying the check did not run; the tolerance clears float-repr noise
# (~1e-11) by five orders of magnitude while the nearest genuine x17/14
# off-lattice distance is >= 1/1400.

SLAB_RATE_SIGNATURES = {
    'TYPE_1': (1, 1),      # the base book: every rate clean at 2dp
    'TYPE_2': (17, 14),    # base x 85/70
}
SIGNATURE_CODE = 'slab_rate_signature'
SIGNATURE_SAMPLE = 3
_TWO_DP = Decimal('0.01')
_SIGNATURE_TOLERANCE = Decimal('0.000001')


def _near_2dp(pct):
    return abs(pct - pct.quantize(_TWO_DP)) <= _SIGNATURE_TOLERANCE


def lint_slab_signature(book, spec):
    """BOOK-level finding when the parsed rates contradict the shape's
    declared slab (GRIDSHAPE-1). Pure and DB-free, like every lint here."""
    slab = spec.get('slab_code')
    factor = SLAB_RATE_SIGNATURES.get(slab)
    where = '%s (slab %s)' % (book.label, slab)
    if factor is None:
        book.findings.append(Finding(
            SEV_INFO, SIGNATURE_CODE, where,
            'slab %r declares no rate signature - the wrong-slab check '
            'did not run for this book' % slab))
        return
    num, den = factor
    clean_nonzero = 0
    off_lattice = []
    grossed = 0
    for block in book.blocks:
        for cell in block.cells:
            pct = cell.rate_pct
            if pct == 0:
                continue
            if _near_2dp(pct):
                clean_nonzero += 1
                continue
            if _near_2dp(pct * 14 / 17):
                grossed += 1
            off_lattice.append('%s = %s%%' % (cell.source_cell, pct))
    if (num, den) == (1, 1):
        if off_lattice:
            book.findings.append(Finding(
                SEV_BLOCKING, SIGNATURE_CODE, where,
                '%d nonzero rate cell(s) are not clean two-decimal percents '
                '(%s%s)%s. Every real 70%% (TYPE_1) book prints clean '
                'percents on every cell, so this looks like another slab\'s '
                'grossed book staged under a TYPE_1 shape - pick the '
                'matching shape, or the right file. A book is never loaded '
                'onto the wrong slab on the strength of its filename.'
                % (len(off_lattice), '; '.join(off_lattice[:SIGNATURE_SAMPLE]),
                   ', ...' if len(off_lattice) > SIGNATURE_SAMPLE else '',
                   (' - %d of them are exactly a clean rate x 17/14, the '
                    '85%% book\'s grossing' % grossed) if grossed else '')))
        return
    if grossed == 0 and clean_nonzero > 0:
        book.findings.append(Finding(
            SEV_BLOCKING, SIGNATURE_CODE, where,
            'every one of the %d nonzero rate cells is a clean two-decimal '
            'percent and none carries the x%d/%d grossing the %s book '
            'prints (the real 85%% books carry 76-93 such cells) - this '
            'looks like the 70%% base book staged under a %s shape. Pick '
            'the matching shape, or the right file.'
            % (clean_nonzero, num, den, slab, slab)))


def lint_parsed_block(block, spec_block):
    """All DB-free lints for one parsed block (the dry-run set)."""
    findings = []
    if block.parsed:
        findings.extend(lint_vocabulary(block, spec_block))
        findings.extend(lint_membership_disjoint(block))
        findings.extend(lint_motor_basis_matrix(block))
        findings.extend(lint_rate_precision(block))
    block.findings.extend(findings)
    return findings


# ---------------------------------------------------------------------------
# Persist (synthetic/test data ONLY this sprint; DRAFT only; fully audited)
# ---------------------------------------------------------------------------

def _audit(actor, action, entity, pk, after):
    models.AuditLog.objects.create(
        actor=actor, action=action, entity_type=entity, entity_id=str(pk),
        before_values=None, after_values=after)


def _band_edge(value):
    return None if value is None else Decimal(str(value))


def ensure_band_scheme(actor, product, effective_month, sspec):
    """Create (or verify) THE active BandScheme for one declared spec
    entry. Returns (scheme, created). An existing identical scheme is a
    skip (scheme, False); a differing one is a LOUD refusal - the
    declared spec and the database disagree and a load must never
    overwrite silently. Extracted from persist_draft (LIFE-PPT-1) so a
    supersede-then-recreate act runs the SAME code as a book load."""
    want_intervals = [
        (i['label'], _band_edge(i.get('lower')),
         bool(i.get('lower_inclusive', True)),
         _band_edge(i.get('upper')), bool(i.get('upper_inclusive', False)))
        for i in sspec['intervals']]
    scheme = models.BandScheme.objects.filter(
        product=product, dimension_name=sspec['dimension_name'],
        effective_month=effective_month, is_archived=False).first()
    if scheme is not None:
        have_intervals = [
            (i.label, _band_edge(i.lower), i.lower_inclusive,
             _band_edge(i.upper), i.upper_inclusive)
            for i in scheme.intervals.all()]

        def _canon(rows):
            return sorted(
                (label,
                 None if lo is None else str(lo.normalize()),
                 lo_inc,
                 None if hi is None else str(hi.normalize()),
                 hi_inc)
                for label, lo, lo_inc, hi, hi_inc in rows)
        if (scheme.source_field != sspec['source_field']
                or _canon(have_intervals) != _canon(want_intervals)):
            raise ValueError(
                'band scheme %s.%s@%s already exists with DIFFERENT '
                'source/intervals - the books disagree; resolve the '
                'data, never overwrite silently'
                % (product, sspec['dimension_name'], effective_month))
        return scheme, False
    scheme = models.BandScheme.objects.create(
        product=product,
        dimension_name=sspec['dimension_name'],
        source_field=sspec['source_field'],
        effective_month=effective_month,
        note=sspec.get('note', ''))
    for label, lower, lower_inc, upper, upper_inc in want_intervals:
        models.BandInterval.objects.create(
            scheme=scheme, label=label,
            lower=None if lower is None else Decimal(lower),
            lower_inclusive=lower_inc,
            upper=None if upper is None else Decimal(upper),
            upper_inclusive=upper_inc)
    _audit(actor, 'BAND_SCHEME_CREATED', 'BandScheme', scheme.pk,
           {'product': product,
            'dimension_name': sspec['dimension_name'],
            'source_field': sspec['source_field'],
            'effective_month': str(effective_month),
            'intervals': [
                [label, None if lo is None else str(lo), lo_inc,
                 None if hi is None else str(hi), hi_inc]
                for label, lo, lo_inc, hi, hi_inc
                in want_intervals]})
    return scheme, True


def supersede_band_scheme(actor, product, dimension_name, effective_month,
                          reason):
    """The ONE writer of BandScheme.is_archived (LIFE-PPT-1: before this,
    NO code path could retire an active scheme, so a client-corrected
    band could never land - the loader refuses a differing scheme and
    nothing could clear the way). Archives the ACTIVE scheme for
    (product, dimension, month) with a before/after audit row carrying
    the outgoing intervals, so the corrected scheme can then be created
    from the current declared spec via ensure_band_scheme. Refuses when
    nothing is active, and refuses a blank reason - an unexplained
    supersede of a rate-selection key is what the trail exists to stop.
    A band steers which cell prices a policy: seam-(a) discipline, only
    ever run under a recorded sign-off."""
    if not (reason or '').strip():
        raise ValueError(
            'supersede_band_scheme needs a non-empty reason (the client '
            'answer / sign-off the change lands under).')
    scheme = models.BandScheme.objects.filter(
        product=product, dimension_name=dimension_name,
        effective_month=effective_month, is_archived=False).first()
    if scheme is None:
        raise ValueError(
            'no ACTIVE BandScheme for %s.%s@%s - nothing to supersede.'
            % (product, dimension_name, effective_month))
    intervals = [
        [i.label, None if i.lower is None else str(i.lower),
         i.lower_inclusive,
         None if i.upper is None else str(i.upper), i.upper_inclusive]
        for i in scheme.intervals.all()]
    with transaction.atomic():
        scheme.is_archived = True
        scheme.save(update_fields=['is_archived'])
        models.AuditLog.objects.create(
            actor=actor, action='BAND_SCHEME_SUPERSEDED',
            entity_type='BandScheme', entity_id=str(scheme.pk),
            before_values={'is_archived': False, 'intervals': intervals},
            after_values={'is_archived': True, 'reason': reason})
    return scheme


@transaction.atomic
def persist_draft(block, spec_block, slab, effective_month, actor=None,
                  source_ref='', rate_repr=RATE_REPR_EXACT):
    """Persist ONE lint-clean parsed block as a DRAFT RateGridVersion +
    dimensions + memberships + band schemes + cells, every write audited
    (GAP-S2i(e)/(f)). Refuses BLOCKING findings and NEVER activates:
    activation is a separate explicit audited act (activate_version).

    rate_repr (OQ-15(d)):
      - RATE_REPR_EXACT (default): rates are quantized to the 4dp column
        ONLY when lossless; a lossy rate is refused (the WARN from
        lint_rate_precision escalates to a hard stop - never silently
        truncate a payout rate);
      - RATE_REPR_DISPLAYED (the BLESSED representation, closed in
        writing 2026-07-28/29): each cell stores displayed_rate() - its
        own format's rendering - and the quantize is AUDITED per cell
        (source_rate_pct + rate_repr on the AuditLog row), never silent.

    Memberships and band schemes are shared per (product, name/dimension,
    month) across slabs: re-persisting the second book's identical
    content is idempotent; DIFFERING content refuses LOUDLY (a silent
    merge would resolve policies ambiguously or wrongly)."""
    blocking = block.blocking
    if blocking:
        raise ValueError(
            'refusing to persist block %s: %d BLOCKING finding(s): %s'
            % (block.block_id, len(blocking),
               sorted({f.code for f in blocking})))
    if not block.parsed:
        raise ValueError('block %s was not parsed' % block.block_id)
    if rate_repr not in RATE_REPRESENTATIONS:
        raise ValueError('unknown rate representation %r (legal: %s)'
                         % (rate_repr, list(RATE_REPRESENTATIONS)))

    for name, dspec in sorted(spec_block.get('dimensions', {}).items()):
        vocab = sorted(dspec.get('vocab') or ())
        dim, created = models.RateDimension.objects.get_or_create(
            product=block.product, name=name, is_active=True,
            defaults=dict(
                match_kind=dspec.get('match_kind',
                                     models.DimensionMatchKind.EXACT),
                source_ref=dspec.get('source_ref', ''),
                token_vocabulary=vocab,
                specificity_weight=dspec.get('weight', 1),
                group_specificity_weight=dspec.get('group_weight'),
                is_required=dspec.get('required', False)))
        if created:
            _audit(actor, 'RATE_DIMENSION_CREATED', 'RateDimension',
                   dim.pk, {'product': block.product, 'name': name,
                            'source_ref': dspec.get('source_ref', ''),
                            'vocabulary': vocab})
        else:
            if (dim.token_vocabulary or []) != vocab:
                before = list(dim.token_vocabulary or [])
                dim.token_vocabulary = vocab
                dim.save(update_fields=['token_vocabulary'])
                models.AuditLog.objects.create(
                    actor=actor, action='RATE_DIMENSION_VOCAB_CHANGED',
                    entity_type='RateDimension', entity_id=str(dim.pk),
                    before_values={'vocabulary': before},
                    after_values={'vocabulary': vocab})
            spec_kind = dspec.get('match_kind',
                                  models.DimensionMatchKind.EXACT)
            if dim.match_kind != spec_kind:
                # A dimension's KIND decides HOW its token derives (raw
                # field vs membership table vs band vs scope) - a
                # re-declaration must land on the live row, audited, or
                # the resolver keeps deriving the old way while the spec
                # claims otherwise (s64 RUN-SITE S-3: the SME sub_line
                # EXACT -> MEMBERSHIP flip).
                before = dim.match_kind
                dim.match_kind = spec_kind
                dim.save(update_fields=['match_kind'])
                models.AuditLog.objects.create(
                    actor=actor, action='RATE_DIMENSION_KIND_CHANGED',
                    entity_type='RateDimension', entity_id=str(dim.pk),
                    before_values={'match_kind': before},
                    after_values={'match_kind': spec_kind})
            spec_source = dspec.get('source_ref', '')
            if dim.source_ref != spec_source:
                # A dimension's SOURCE decides what its tokens derive
                # from - changing it changes future resolves, so the
                # update is audited config, never silent (GAP-S2i(e)).
                before = dim.source_ref
                dim.source_ref = spec_source
                dim.save(update_fields=['source_ref'])
                models.AuditLog.objects.create(
                    actor=actor, action='RATE_DIMENSION_SOURCE_CHANGED',
                    entity_type='RateDimension', entity_id=str(dim.pk),
                    before_values={'source_ref': before},
                    after_values={'source_ref': spec_source})

    for membership in block.memberships:
        table, created = models.MembershipTable.objects.get_or_create(
            product=block.product, name=membership.name,
            effective_month=effective_month, is_archived=False,
            defaults=dict(source_field=membership.source_field))
        if created:
            _audit(actor, 'MEMBERSHIP_TABLE_CREATED', 'MembershipTable',
                   table.pk, {'product': block.product,
                              'name': membership.name,
                              'effective_month': str(effective_month)})
        elif table.source_field != membership.source_field:
            raise ValueError(
                'membership table %s.%s@%s already exists with source '
                'field %r != %r - refusing to repoint it silently'
                % (block.product, membership.name, effective_month,
                   table.source_field, membership.source_field))
        for token, member_value, where in membership.entries:
            # The table is SHARED across slabs (unique per product+name+
            # month): the second book's identical entry is idempotent; a
            # different group for the same token is a cross-book CONFLICT
            # (LOUD - a silent second row would resolve ambiguously).
            signature = '%s|%s' % (token, json.dumps(
                {}, sort_keys=True, separators=(',', ':')))
            existing = models.MembershipEntry.objects.filter(
                table=table, entry_signature=signature).first()
            if existing is not None:
                if existing.member_value != member_value:
                    raise ValueError(
                        'membership CONFLICT in %s.%s@%s: source token %r '
                        'already maps to %r but this block maps it to %r '
                        '(at %s) - the books disagree; resolve the data, '
                        'never merge silently'
                        % (block.product, membership.name, effective_month,
                           token, existing.member_value, member_value,
                           where))
                continue
            entry = models.MembershipEntry(
                table=table, source_key=token, member_value=member_value)
            entry.save()
            _audit(actor, 'MEMBERSHIP_ENTRY_CREATED', 'MembershipEntry',
                   entry.pk, {'table': membership.name,
                              'source_key': token,
                              'member_value': member_value,
                              'source_cell': where})

    for sspec in spec_block.get('band_schemes', ()):
        # Band schemes are part of the GRID's meaning (the SA / PPT band
        # headers the anchors verify) - versioned, audited data the
        # resolver bins against. Shared per (product, dimension, month):
        # the second book's identical scheme is a skip; a differing one
        # refuses LOUDLY (ensure_band_scheme, extracted for LIFE-PPT-1 so
        # a supersede-then-recreate act runs the SAME code as a load).
        ensure_band_scheme(actor, block.product, effective_month, sspec)

    version = models.RateGridVersion.objects.create(
        product=block.product, partner_slab=slab,
        effective_month=effective_month,
        status=models.GridVersionStatus.DRAFT,
        source_ref=source_ref or ('loader: %s' % block.block_id))
    _audit(actor, 'RATE_GRID_VERSION_DRAFTED', 'RateGridVersion',
           version.pk,
           {'product': block.product, 'slab': slab.code,
            'effective_month': str(effective_month),
            'status': str(models.GridVersionStatus.DRAFT),
            'rate_repr': rate_repr,
            'block': block.block_id})

    for parsed in block.cells:
        if rate_repr == RATE_REPR_DISPLAYED:
            # The BLESSED act (OQ-15(d)): store the cell's own rendering.
            # Refuses (in displayed_rate) when the display is unknowable.
            shown = displayed_rate(parsed)
            quantized = shown.quantize(RATE_QUANTUM)
            if quantized != shown:   # defence: >4dp display precision
                raise ValueError(
                    'displayed rate %s%% at %s does not fit the 4dp rate '
                    'column - refusing' % (shown, parsed.source_cell))
        else:
            quantized = parsed.rate_pct.quantize(RATE_QUANTUM)
            if quantized != parsed.rate_pct:
                raise ValueError(
                    'rate %s%% at %s does not fit the 4dp rate column - '
                    'never silently truncated; widen the column or bless '
                    'DISPLAYED (OQ-15(d))'
                    % (parsed.rate_pct, parsed.source_cell))
        cell = models.RateGridCell(
            version=version, key=parsed.key, rate=quantized,
            basis=parsed.basis,
            note=('from %s%s' % (parsed.source_cell,
                                 ' (text-rate)' if parsed.from_text
                                 else '')))
        cell.save()
        _audit(actor, 'RATE_GRID_CELL_LOADED', 'RateGridCell', cell.pk,
               {'version': version.pk, 'key': parsed.key,
                'rate_pct': str(quantized), 'basis': parsed.basis,
                'rate_repr': rate_repr,
                'source_rate_pct': str(parsed.rate_pct),
                'source_cell': parsed.source_cell})
    return version


@transaction.atomic
def activate_version(version, actor=None):
    """DRAFT -> ACTIVE: the explicit, audited activation act (BLESS step
    5). Archives the superseded ACTIVE version for the same (product,
    slab, effective_month) inside the SAME transaction - the partial-
    unique `uniq_active_rategridversion_key` allows exactly one ACTIVE
    per key, so archive-then-activate is atomic or not at all. Only a
    DRAFT may activate (re-activating an ARCHIVED grid would resurrect
    superseded rates silently - re-load it instead)."""
    if version.status != models.GridVersionStatus.DRAFT:
        raise ValueError(
            'only a DRAFT version may be activated (version %s is %s) - '
            're-load superseded content rather than resurrecting it'
            % (version.pk, version.status))
    superseded = (models.RateGridVersion.objects
                  .filter(product=version.product,
                          partner_slab=version.partner_slab,
                          effective_month=version.effective_month,
                          status=models.GridVersionStatus.ACTIVE)
                  .exclude(pk=version.pk).first())
    if superseded is not None:
        superseded.status = models.GridVersionStatus.ARCHIVED
        superseded.save(update_fields=['status', 'updated_at'])
        _audit(actor, 'RATE_GRID_VERSION_ARCHIVED', 'RateGridVersion',
               superseded.pk,
               {'product': superseded.product,
                'slab': superseded.partner_slab.code,
                'effective_month': str(superseded.effective_month),
                'status': str(models.GridVersionStatus.ARCHIVED),
                'superseded_by': version.pk})
    version.status = models.GridVersionStatus.ACTIVE
    version.save(update_fields=['status', 'updated_at'])
    _audit(actor, 'RATE_GRID_VERSION_ACTIVATED', 'RateGridVersion',
           version.pk,
           {'product': version.product,
            'slab': version.partner_slab.code,
            'effective_month': str(version.effective_month),
            'status': str(models.GridVersionStatus.ACTIVE),
            'source_ref': version.source_ref,
            'superseded_version': (superseded.pk if superseded is not None
                                   else None)})
    return version
