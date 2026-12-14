"""OPERABILITY-1 slice C (s107 follow-on 22) - the MONTH LOAD as a staged,
audited surface: lint -> review -> DRAFT -> review -> ACTIVATE, each step
its own explicit act by a human, each gated by the PROPOSAL's RBAC
(Operations uploads and loads, Finance approves and activates).

WHAT THIS MODULE IS. A thin, honest wrapper around the loader's OWN acts:
grid_loader.parse_book + lint_parsed_block (the dry-run), persist_draft
(the DRAFT load) and activate_version (the activation) - the same three
calls grid_dryrun_lint / grid_load_books / grid_activate make from the
shell today. Nothing about parsing, linting, refusing, persisting or
activating is changed here (seam (a): the loader is SURFACED, not edited);
what it adds are the gates a screen needs and a shell has in a person's
head: WHO may act, WHICH bytes are being acted on, WHAT the reviewer saw
before saying yes, and that two people cannot say yes twice.

THE BATCH PINS ITS BYTES AND ITS SHAPE. A GridLoadBatch stores the exact
workbook that was linted, its md5, and a fingerprint of the declared shape
it was linted against; the DRAFT step re-parses THOSE bytes against THAT
shape (never a re-upload), refusing if either moved. The shape is declared
code (grid_parse_specs.DECLARED_SHAPES - the brief's "spec edits stay
code"); the provenance is the batch, and every persisted version's
source_ref names it. A book that does not fit its shape REFUSES exactly as
the pinned load would. A REFUSED or ABANDONED batch does not keep the
bytes (a wrong upload - a payout sheet - must not live in the row); an
ACTIVATED batch keeps them as the provenance of the month it priced.

EVERY TRANSITION IS GUARDED. Each act re-reads the batch row under lock
inside its transaction, checks the status it expects, and writes the
transition as a CONDITIONAL update - a stale page, a double click or two
reviewers acting at once end in one clear refusal, never a resurrected or
a half-done batch (the approvals check-then-act lesson, AUD-E5-003).

WHAT IT SURFACES THAT THE SHELL DID NOT SAY: per parsed block, whether the
(product, slab, month) key already holds a version (the DRAFT step will
SKIP it, as the command does); the U-06 / alias non-carry fact - the
entries of the latest PRIOR month's membership table that this book's
table will NOT carry; and that a DRAFT load already creates the MONTH'S
membership tables and band schemes, which the resolver picks BY MONTH,
not by version status (rate_resolver._latest_active) - so from the DRAFT
step a policy dated in that month reads them, while its cells still come
from the prior ACTIVE version until activation. Said in the report, and
undone by ABANDON for what the batch itself created.

WHAT IT NEVER DOES: activate on load; activate MOTOR without the second
explicit key (the CLI's --include-motor, kept - and applied to the WHOLE
batch: nothing in a batch activates until its motor is confirmed, where
the CLI activates the rest and leaves motor behind; a half-activated
batch has no honest status); recompute a payout; or touch a version,
table or scheme it did not create.
"""
import hashlib
import io
import json
import zipfile
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from core import (grid_join, grid_loader, grid_membership, grid_name_maps,
                  grid_parse_specs, grid_slab_specs, models)
# The SINGLE SOURCE of "this key already holds a version" (the load command
# and the hosted-real pin test import the same function).
from core.management.commands.grid_load_books import blocking_version_for

# PROPOSAL RBAC (SPRINT_OPERABILITY_BRIEF section 5): Operations upload /
# grids / runs; Finance approve / release. Single-source tuples the
# permission matrix (users.py) derives its rows from; the views gate on the
# helpers below and the screen only mirrors the server-sent flags.
GRID_LOAD_STAGE_ROLES = (models.Role.OPERATIONS, models.Role.FINANCE,
                         models.Role.ADMIN)
GRID_LOAD_ACTIVATE_ROLES = (models.Role.FINANCE, models.Role.ADMIN)

# The audit actions this module writes (the parallel-list single source:
# audit.py SCOPE, types.ts AuditAction, auditActionMeta.ts KNOWN and their
# tests iterate this tuple by name).
GRID_LOAD_AUDIT_ACTIONS = ('GRID_LOAD_STAGED', 'GRID_LOAD_DRAFTED',
                           'GRID_LOAD_ACTIVATED', 'GRID_LOAD_ABANDONED',
                           'MEMBERSHIP_TABLE_ARCHIVED')

# A real book is ~60 KB on disk and a few MB unpacked. The compressed cap
# keeps a wrong upload (a 30 MB payout sheet) out of the row; the UNPACKED
# caps (the misfile._MAX_UNWRAP_BYTES precedent) keep a crafted archive from
# being materialised by openpyxl before the shape is ever consulted.
MAX_BOOK_BYTES = 8 * 1024 * 1024
MAX_FILES = 4           # the most files one shape may read a grid from
MAX_UNCOMPRESSED_BYTES = 64 * 1024 * 1024
MAX_MEMBER_BYTES = 32 * 1024 * 1024
MAX_MEMBERS = 4000
NOTE_MAX = 500
CARRY_SAMPLE = 8

SEV = (grid_loader.SEV_BLOCKING, grid_loader.SEV_WARN, grid_loader.SEV_INFO)

# What a not-a-workbook upload raises inside openpyxl / zipfile. Anything
# else (a database error, a bug) is NOT a refusal and propagates.
try:  # openpyxl's own exception for a non-xlsx file
    from openpyxl.utils.exceptions import InvalidFileException
except Exception:  # pragma: no cover - openpyxl always has it
    InvalidFileException = ValueError
UNREADABLE_ERRORS = (zipfile.BadZipFile, zipfile.LargeZipFile,
                     InvalidFileException, KeyError, ValueError, TypeError,
                     OSError, EOFError, AttributeError)


def can_stage_grid_load(user):
    """May `user` stage (upload + lint), DRAFT-load, or abandon a month
    load? Operations, Finance, Admin."""
    return bool(getattr(user, 'is_authenticated', False)
                and getattr(user, 'role', None) in GRID_LOAD_STAGE_ROLES)


def can_activate_grid_load(user):
    """May `user` ACTIVATE a drafted load - the act that changes what the
    engine prices from? Finance, Admin."""
    return bool(getattr(user, 'is_authenticated', False)
                and getattr(user, 'role', None) in GRID_LOAD_ACTIVATE_ROLES)


def _clean_text(value, what, max_len=NOTE_MAX):
    text = str(value or '').strip()
    if len(text) > max_len:
        raise ValueError('%s must be at most %d characters (got %d)'
                         % (what, max_len, len(text)))
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in text):
        raise ValueError('%s must not contain control characters' % what)
    return text


def _actor(user):
    return user if getattr(user, 'is_authenticated', False) else None


def _audit(actor, action, entity, pk, after, before=None):
    models.AuditLog.objects.create(
        actor=_actor(actor), action=action, entity_type=entity,
        entity_id=str(pk), before_values=before, after_values=after)


def _jsonable(value):
    if isinstance(value, Decimal):
        return format(value.normalize(), 'f')
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    return value


def _finding(f):
    return {'severity': f.severity, 'code': f.code, 'where': f.where,
            'message': f.message}


def shape_fingerprint(spec):
    """md5 of the declared shape as parsed (sheets + blocks + slab), so a
    spec edit between STAGE and DRAFT is detected: the reviewer approved a
    report of THIS shape, and the DRAFT must load the same one."""
    payload = {k: v for k, v in spec.items() if k != 'label'}
    return hashlib.md5(json.dumps(payload, sort_keys=True, default=str)
                       .encode('utf-8')).hexdigest()


# VOLUME-GRIDS-1 (2026-12-15): the volume grid type's shapes, offered
# beside the standard ones. A module attribute so a test can empty it.
VOLUME_SHAPES = grid_slab_specs.VOLUME_SHAPES

# A grid type that does not exist until its first grid is staged: the
# PartnerSlab row is made then, from this declaration, and said in the
# stage audit. Nothing prices on a slab with no ACTIVE grid.
SLAB_SEEDS = {grid_slab_specs.VOLUME_SLAB['code']: grid_slab_specs.VOLUME_SLAB}

SINGLE_FILE = ({'key': 'book', 'label': 'Rate book'},)


def offered_shapes(shapes=None):
    """Every shape the screen offers: the standard declared shapes, then
    the volume grid type's. `shapes` (tests) replaces the whole list."""
    if shapes is not None:
        return tuple(shapes)
    return tuple(grid_parse_specs.DECLARED_SHAPES) + tuple(VOLUME_SHAPES)


def shape_files(base):
    """The files a shape takes, in order: one rate book, or one per part
    of a grid that is read from several files."""
    parts = base.get('parts')
    if not parts:
        return [dict(f) for f in SINGLE_FILE]
    return [{'key': part['key'], 'label': part['label']} for part in parts]


def shape_choices(shapes=None):
    offered = offered_shapes(shapes)
    choices = grid_parse_specs.shape_choices(offered)
    for choice, (_code, _label, base) in zip(choices, offered):
        choice['files'] = shape_files(base)
    return choices


def _shape(shape_code, shapes):
    for choice in shape_choices(shapes):
        if choice['code'] == shape_code:
            return choice
    raise ValueError('unknown shape %r - a month loads only against a '
                     'declared shape' % (shape_code,))


def _spec_or_refuse(shape_code, label, shapes):
    try:
        spec = grid_parse_specs.shape_spec(shape_code, label,
                                           offered_shapes(shapes))
    except KeyError:
        raise ValueError('shape %r is no longer declared - re-stage this '
                         'book against a current shape' % (shape_code,))
    if spec.get('parts'):
        # Each part is its own book: the same provenance (path, md5 pin,
        # month) comes off it as comes off a single-book shape.
        spec['parts'] = [
            dict(part, book=dict(
                {k: v for k, v in part['book'].items()
                 if k not in grid_parse_specs._SHAPE_PROVENANCE_KEYS},
                label=part['label']))
            for part in spec['parts']]
    return spec


def _slab_for(choice):
    """(slab, created). A grid type declared in SLAB_SEEDS is made on its
    first stage; any other missing slab refuses, as before."""
    code = choice['slab_code']
    slab = models.PartnerSlab.objects.filter(code=code).first()
    if slab is not None:
        return slab, False
    seed = SLAB_SEEDS.get(code)
    if seed is None:
        raise ValueError('PartnerSlab %r is not seeded - the shape cannot '
                         'load' % code)
    slab = models.PartnerSlab.objects.create(
        code=seed['code'], label=seed['label'],
        slab_pct=Decimal(seed['slab_pct']), is_volume=seed['is_volume'],
        ordering=seed.get('ordering', 0))
    return slab, True


def _zip_guard(data, filename):
    """BLOCKING findings for an archive that must not be opened: not a zip
    at all, or one whose UNPACKED size / member count / single member
    exceeds the declared caps (a crafted archive can unpack a few KB into
    hundreds of MB before any shape check runs). Empty when fine."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            infos = zf.infolist()
    except (zipfile.BadZipFile, zipfile.LargeZipFile, OSError,
            EOFError, ValueError) as exc:
        return [{'severity': grid_loader.SEV_BLOCKING,
                 'code': 'book_unreadable', 'where': filename,
                 'message': ('the file is not an .xlsx workbook (%s)'
                             % type(exc).__name__)}]
    total = sum(i.file_size for i in infos)
    biggest = max((i.file_size for i in infos), default=0)
    if (len(infos) > MAX_MEMBERS or total > MAX_UNCOMPRESSED_BYTES
            or biggest > MAX_MEMBER_BYTES):
        return [{'severity': grid_loader.SEV_BLOCKING,
                 'code': 'book_too_large', 'where': filename,
                 'message': ('the archive unpacks to %d bytes in %d parts '
                             '(largest %d) - past the %d-byte limit; a '
                             'rate book is a fraction of that, so this is '
                             'not one' % (total, len(infos), biggest,
                                          MAX_UNCOMPRESSED_BYTES))}]
    return []


def _parse_joined(datas, spec):
    """ONE grid from several files (grid_join): each part is parsed from
    its own file against its own book shape, then the halves are joined
    into one block. The result is shaped like a parsed book with that one
    block, so the report, the lints and the DRAFT step read it as they
    read any other. A part whose book is refused refuses the join."""
    parts = spec['parts']
    data_of = {id(part['book']): data for part, data in zip(parts, datas)}
    block, joined_spec, books = grid_join.parse_and_join(
        spec['join_block_id'],
        [(part['book'], part['block_id']) for part in parts],
        lambda book_spec: io.BytesIO(data_of[id(book_spec)]))
    book = grid_loader.ParsedBook(label=spec['label'])
    for n, parsed in enumerate(books, start=1):
        book.sheets.extend('File %d: %s' % (n, s) for s in parsed.sheets)
        book.hidden_sheets.extend('File %d: %s' % (n, s)
                                  for s in parsed.hidden_sheets)
        book.findings.extend(parsed.findings)
    book.blocks.append(block)
    return book, {block.block_id: joined_spec}


def _parse_and_lint(datas, spec):
    """The dry-run as grid_dryrun_lint runs it - parse the whole book
    against the shape, then every DB-free lint per parsed block - plus the
    GRIDSHAPE-1 slab-signature check: an operator load DECLARES a slab, so
    a book whose rates contradict it is refused here (the pinned real-book
    loads carried their slab in an md5-pinned spec instead). `datas` is
    the shape's files in order - one for a single-book shape."""
    if spec.get('parts'):
        book, by_id = _parse_joined(datas, spec)
    else:
        book = grid_loader.parse_book(io.BytesIO(datas[0]), spec)
        by_id = {b['block_id']: b for b in spec['blocks']}
    for block in book.blocks:
        if block.parsed:
            grid_loader.lint_parsed_block(block, by_id[block.block_id])
    grid_loader.lint_slab_signature(book, spec)
    return book, by_id


def _carry_check(block, effective_month):
    """U-06 and the alias non-carry, SURFACED: for each membership table
    this block declares, the entries of the latest PRIOR month's table that
    the new table will not carry - a prior entry counts as carried only
    when the book declares the same (source_key -> member_value) with no
    refinement (the book never declares match_attrs or alternatives)."""
    out = []
    for membership in block.memberships:
        prior = (models.MembershipTable.objects
                 .filter(product=block.product, name=membership.name,
                         is_archived=False,
                         effective_month__lt=effective_month)
                 .order_by('-effective_month', '-id').first())
        if prior is None:
            continue
        new_pairs = {(str(k), str(v)) for k, v, _cell in membership.entries}
        missing = []
        for entry in prior.entries.all().order_by('source_key', 'id'):
            plain = not entry.match_attrs and not entry.alternatives
            if plain and (entry.source_key, entry.member_value) in new_pairs:
                continue
            missing.append({
                'source_key': entry.source_key,
                'member_value': entry.member_value,
                'alternatives': list(entry.alternatives or []),
                'match_attrs': dict(entry.match_attrs or {}),
            })
        out.append({
            'table': membership.name,
            'prior_table_id': prior.pk,
            'prior_month': str(prior.effective_month),
            'prior_entries': prior.entries.count(),
            'new_entries': len(membership.entries),
            'not_carried': len(missing),
            'samples': missing[:CARRY_SAMPLE],
        })
    return out


def _month_tables(block, spec_block, effective_month):
    """The month-scoped rows a DRAFT of this block creates or joins: its
    membership tables and band schemes for (product, month), each with
    whether it already exists. The resolver picks these BY MONTH."""
    out = []
    for membership in block.memberships:
        exists = models.MembershipTable.objects.filter(
            product=block.product, name=membership.name,
            effective_month=effective_month, is_archived=False).exists()
        out.append({'kind': 'membership_table', 'name': membership.name,
                    'entries': len(membership.entries), 'exists': exists})
    for sspec in spec_block.get('band_schemes', ()):
        exists = models.BandScheme.objects.filter(
            product=block.product, dimension_name=sspec['dimension_name'],
            effective_month=effective_month, is_archived=False).exists()
        out.append({'kind': 'band_scheme', 'name': sspec['dimension_name'],
                    'entries': len(sspec.get('intervals', ())),
                    'exists': exists})
    return out


def _report(book, by_id, slab, effective_month):
    counts = {s: 0 for s in SEV}
    for f in book.findings:
        counts[f.severity] += 1
    blocks = []
    loadable = 0
    for block in book.blocks:
        findings = [_finding(f) for f in block.findings]
        for f in block.findings:
            counts[f.severity] += 1
        row = {
            'block_id': block.block_id,
            'sheet': block.sheet,
            'product': block.product,
            'product_label': models.ProductLine(block.product).label,
            'parsed': block.parsed,
            'skip_reason': block.skip_reason,
            'title_found': block.title_found,
            'stats': _jsonable(block.stats),
            'existing_version': None,
            'month_tables': [],
            'carry_check': [],
            'findings': findings,
        }
        if block.parsed:
            existing = blocking_version_for(block.product, slab,
                                            effective_month)
            if existing is not None:
                row['existing_version'] = {
                    'id': existing.pk, 'status': existing.status,
                    'source_ref': existing.source_ref}
                findings.append({
                    'severity': grid_loader.SEV_WARN,
                    'code': 'key_already_loaded',
                    'where': '%s/%s@%s' % (block.product, slab.code,
                                           effective_month),
                    'message': ('version %d is %s for this product, slab '
                                'and month - the DRAFT step will SKIP this '
                                'block; archive that version first to '
                                'reload it' % (existing.pk, existing.status)),
                })
                counts[grid_loader.SEV_WARN] += 1
            else:
                loadable += 1
            # Only a block the DRAFT step will actually LOAD creates the
            # month's tables. A block whose key already holds a version is
            # skipped whole (load_draft `continue`s before persist_draft),
            # so naming tables it will not write - and warning that they go
            # live - contradicts the `key_already_loaded` WARN one line
            # above it.
            if existing is None:
                row['month_tables'] = _month_tables(
                    block, by_id[block.block_id], effective_month)
            new_rows = [t for t in row['month_tables'] if not t['exists']]
            if new_rows:
                findings.append({
                    'severity': grid_loader.SEV_WARN,
                    'code': 'month_tables_go_live_at_draft',
                    'where': '%s@%s' % (block.product, effective_month),
                    'message': ('the DRAFT step creates this month\'s %s; '
                                'the resolver picks tables and bands by '
                                'MONTH, not by version status, so a policy '
                                'dated in %s reads them from the DRAFT '
                                'step on, while its cells still come from '
                                'the prior ACTIVE version until activation'
                                % (', '.join('%s %s' % (t['kind'].replace(
                                    '_', ' '), t['name']) for t in new_rows),
                                   effective_month)),
                })
                counts[grid_loader.SEV_WARN] += 1
            row['carry_check'] = _carry_check(block, effective_month)
            for check in row['carry_check']:
                if check['not_carried']:
                    findings.append({
                        'severity': grid_loader.SEV_WARN,
                        'code': 'membership_not_carried',
                        'where': '%s.%s@%s' % (block.product, check['table'],
                                               effective_month),
                        'message': ('%d of the %d entries in the prior '
                                    'table (%s) are not in this book - '
                                    'human aliases are re-applied per month '
                                    '(map_grid_names); refinements are U-06'
                                    % (check['not_carried'],
                                       check['prior_entries'],
                                       check['prior_month'])),
                    })
                    counts[grid_loader.SEV_WARN] += 1
        blocks.append(row)
    return {
        'label': book.label,
        'sheets': list(book.sheets),
        'hidden_sheets': list(book.hidden_sheets),
        'book_findings': [_finding(f) for f in book.findings],
        'blocks': blocks,
        'counts': counts,
        'blocking': counts[grid_loader.SEV_BLOCKING] > 0,
        'parsed_blocks': sum(1 for b in book.blocks if b.parsed),
        'loadable_blocks': loadable,
    }


def _refused_report(label, book_findings):
    counts = {s: 0 for s in SEV}
    for f in book_findings:
        counts[f['severity']] += 1
    return {
        'label': label, 'sheets': [], 'hidden_sheets': [],
        'book_findings': book_findings, 'blocks': [], 'counts': counts,
        'blocking': counts[grid_loader.SEV_BLOCKING] > 0,
        'parsed_blocks': 0, 'loadable_blocks': 0,
    }


def _file_rows(files, uploads):
    """The report's own list of what was uploaded, one row per file."""
    return [{'key': f['key'], 'label': f['label'], 'filename': name,
             'md5': hashlib.md5(data).hexdigest(), 'size': len(data)}
            for f, (data, name) in zip(files, uploads)]


def stage(data, filename, shape_code, effective_month, note, actor,
          shapes=None, extra=()):
    """STEP 1 - upload + lint. Parses the uploaded bytes against the
    declared shape and runs the dry-run lints; writes NOTHING to any grid
    table. Returns the batch: LINTED (reviewable, bytes pinned) or REFUSED
    (a BLOCKING finding; terminal; bytes NOT kept). Audited GRID_LOAD_STAGED
    either way. Only a not-a-workbook failure is a refusal - a database
    error or a bug propagates (no batch row, the logs see it)."""
    uploads = [(data, filename)] + list(extra)
    for one, _name in uploads:
        if not isinstance(one, (bytes, bytearray)) or len(one) == 0:
            raise ValueError('the upload is empty')
        if len(one) > MAX_BOOK_BYTES:
            raise ValueError('the upload is %d bytes; a rate book is far '
                             'under the %d-byte limit - is this the right '
                             'file?' % (len(one), MAX_BOOK_BYTES))
    if effective_month.day != 1:
        raise ValueError('effective_month must be the first of a month')
    note = _clean_text(note, 'note')
    uploads = [(bytes(one), _clean_text(name, 'filename', 500)
                or 'upload.xlsx') for one, name in uploads]
    data, filename = uploads[0]
    choice = _shape(shape_code, shapes)
    files = choice['files']
    if len(uploads) != len(files):
        raise ValueError(
            'this layout takes %d file(s) - %s - and %d came'
            % (len(files), '; '.join(f['label'] for f in files),
               len(uploads)))
    md5 = hashlib.md5(data).hexdigest()
    label = '%s (%s)' % (' + '.join(name for _d, name in uploads),
                         shape_code)
    spec = _spec_or_refuse(shape_code, label, shapes)
    fingerprint = shape_fingerprint(spec)
    guard = [f for one, name in uploads for f in _zip_guard(one, name)]
    with transaction.atomic():
        slab, slab_created = _slab_for(choice)
        if guard:
            report = _refused_report(label, guard)
        else:
            try:
                book, by_id = _parse_and_lint([d for d, _n in uploads], spec)
            except UNREADABLE_ERRORS as exc:
                report = _refused_report(label, [{
                    'severity': grid_loader.SEV_BLOCKING,
                    'code': 'book_unreadable', 'where': filename,
                    'message': ('the file could not be opened as an .xlsx '
                                'workbook (%s: %s)'
                                % (type(exc).__name__, str(exc)[:200]))}])
            else:
                report = _report(book, by_id, slab, effective_month)
        report['files'] = _file_rows(files, uploads)
        status = (models.GridLoadStatus.REFUSED if report['blocking']
                  else models.GridLoadStatus.LINTED)
        keep_bytes = status == models.GridLoadStatus.LINTED
        batch = models.GridLoadBatch.objects.create(
            shape_code=shape_code, shape_label=choice['label'], slab=slab,
            shape_fingerprint=fingerprint,
            effective_month=effective_month, original_filename=filename,
            book_md5=md5, book_size=len(data),
            book_blob=data if keep_bytes else b'', note=note,
            status=status, lint_report=report, created_by=_actor(actor))
        if keep_bytes:
            for n, (row, (one, name)) in enumerate(
                    list(zip(report['files'], uploads))[1:], start=2):
                models.GridLoadBook.objects.create(
                    batch=batch, part=n, part_key=row['key'],
                    original_filename=name, book_md5=row['md5'],
                    book_size=len(one), book_blob=one)
        after = {
            'shape_code': shape_code, 'slab': slab.code,
            'effective_month': str(effective_month), 'filename': filename,
            'md5': md5, 'size': len(data), 'status': status,
            'bytes_kept': keep_bytes, 'counts': report['counts'],
            'loadable_blocks': report['loadable_blocks']}
        if len(uploads) > 1:
            after['files'] = [{k: row[k] for k in ('key', 'filename', 'md5',
                                                   'size')}
                              for row in report['files']]
        if slab_created:
            after['slab_created'] = {'code': slab.code, 'label': slab.label,
                                     'is_volume': slab.is_volume}
        _audit(actor, 'GRID_LOAD_STAGED', 'GridLoadBatch', batch.pk, after)
    return batch


def _source_ref(batch, block_id, extra_md5s=()):
    md5 = '+'.join([batch.book_md5] + list(extra_md5s))
    tail = (' | GridLoadBatch %d: %s md5=%s shape=%s block=%s repr=DISPLAYED'
            % (batch.pk, batch.original_filename, md5,
               batch.shape_code, block_id))
    head = batch.note or 'grid load'
    room = 500 - len(tail)
    if room < 40:
        tail = (' | GridLoadBatch %d md5=%s block=%s'
                % (batch.pk, batch.book_md5, block_id))
        room = 500 - len(tail)
    return head[:room] + tail


def _month_rows(products, effective_month):
    """pk sets of the month-scoped rows a DRAFT can create for these
    products: (tables, entries, schemes)."""
    tables = set(models.MembershipTable.objects.filter(
        product__in=products, effective_month=effective_month)
        .values_list('pk', flat=True))
    entries = set(models.MembershipEntry.objects.filter(
        table_id__in=tables).values_list('pk', flat=True))
    schemes = set(models.BandScheme.objects.filter(
        product__in=products, effective_month=effective_month)
        .values_list('pk', flat=True))
    return tables, entries, schemes


def _transition(batch, expected, **fields):
    """The CONDITIONAL status transition: one UPDATE that only lands when
    the row is still in `expected`. Safe on SQLite (no row locks) and on
    Postgres alike; a stale handle gets a clear refusal, never a rewrite."""
    fields['updated_at'] = timezone.now()
    n = (models.GridLoadBatch.objects
         .filter(pk=batch.pk, status=expected).update(**fields))
    if n != 1:
        raise ValueError('batch %d is no longer %s - reload it and look '
                         'again' % (batch.pk, expected))
    batch.refresh_from_db()


def _apply_declared_names(batch, actor, loaded):
    """The declared insurer and plan names (grid_name_maps.PAIRS) for the
    membership tables the blocks just loaded wrote for this month - the
    same audited act `map_grid_names --apply` runs from a shell, and the
    same rule: whole or nothing. A new month's table holds only the
    book's own spellings; without this every policy carrying the master's
    name would hold until someone ran the command. On any refusal NOTHING
    is applied and each refusal is named in the report - the draft itself
    stands, exactly as before this step existed."""
    tables = sorted({(block.product, membership.name)
                     for block in loaded for membership in block.memberships})
    pairs = [p for p in grid_name_maps.PAIRS
             if (p.product, p.table) in tables]
    out = {'tables': ['%s.%s' % key for key in tables],
           'declared': len(pairs), 'added': 0, 'already_present': 0,
           'refused': []}
    if not pairs:
        return out
    note = ('grid load %d: declared names for %s'
            % (batch.pk, batch.effective_month))[:200]
    plan, refusals, noops = grid_membership.classify_pairs(
        pairs, batch.effective_month, actor=_actor(actor), note=note)
    out['already_present'] = len(noops)
    if refusals:
        out['refused'] = [{'table': '%s.%s' % (pair.product, pair.table),
                           'source_key': pair.source_key,
                           'member_value': pair.member_value,
                           'why': why[:400]}
                          for pair, why in refusals]
        return out
    written = grid_membership.apply_plan(
        plan, batch.effective_month, actor=_actor(actor), note=note)
    out['added'] = sum(1 for _pair, result in written if result.created)
    return out


def _table_rows(table):
    return {(e.source_key, e.member_value,
             json.dumps(e.match_attrs or {}, sort_keys=True),
             json.dumps(list(e.alternatives or [])))
            for e in table.entries.all()}


def _scheme_rows(scheme):
    return {(i.label, str(i.lower), i.lower_inclusive, str(i.upper),
             i.upper_inclusive) for i in scheme.intervals.all()}


def _refuse_shared_change(batch, created_tables, created_schemes,
                          joined_entries):
    """A layout marked `keeps_shared_tables` (the volume grid type) may
    not change a list or a band the OTHER grid types read. Insurer lists
    and bands are picked by MONTH for every grid type, so a volume file
    that brought a different life-plan list would re-price the standard
    partners from its month on. Checked on the rows as they stand after
    the declared names went on; raising here rolls the whole draft back.
    A table only this grid type uses has no earlier month and passes."""
    month = batch.effective_month
    changed = []
    for table in models.MembershipTable.objects.filter(pk__in=created_tables):
        prior = (models.MembershipTable.objects
                 .filter(product=table.product, name=table.name,
                         is_archived=False, effective_month__lt=month)
                 .order_by('-effective_month', '-id').first())
        if prior is None:
            continue
        differ = _table_rows(table) ^ _table_rows(prior)
        if differ:
            changed.append('%s list "%s": %d entr%s differ from %s'
                           % (table.product, table.name, len(differ),
                              'y' if len(differ) == 1 else 'ies',
                              prior.effective_month.strftime('%b %Y')))
    for scheme in models.BandScheme.objects.filter(pk__in=created_schemes):
        prior = (models.BandScheme.objects
                 .filter(product=scheme.product,
                         dimension_name=scheme.dimension_name,
                         is_archived=False, effective_month__lt=month)
                 .order_by('-effective_month', '-id').first())
        if prior is None:
            continue
        if _scheme_rows(scheme) != _scheme_rows(prior):
            changed.append('%s bands "%s" differ from %s'
                           % (scheme.product, scheme.dimension_name,
                              prior.effective_month.strftime('%b %Y')))
    if joined_entries:
        changed.append('%d new entr%s on a list already loaded for %s'
                       % (len(joined_entries),
                          'y' if len(joined_entries) == 1 else 'ies',
                          month.strftime('%b %Y')))
    if changed:
        raise ValueError(
            'Not loaded. This file would change what the standard grids '
            'read from %s: %s. A volume grid may not change it. Load the '
            'standard books for %s first, or send this to the Concord team.'
            % (month.strftime('%b %Y'), '; '.join(changed),
               month.strftime('%b %Y')))


def _pinned_files(batch, spec):
    """The batch's own bytes, every file, md5-checked: [bytes] in the
    shape's file order. A moved md5 or a missing file refuses."""
    pinned = (models.GridLoadBatch.objects
              .only('status', 'book_blob', 'book_md5').get(pk=batch.pk))
    if pinned.status != models.GridLoadStatus.LINTED:
        raise ValueError('batch %d is no longer LINTED (now %s)'
                         % (batch.pk, pinned.status))
    data = bytes(pinned.book_blob)
    if hashlib.md5(data).hexdigest() != batch.book_md5:
        raise ValueError('the pinned bytes of batch %d no longer match their '
                         'md5 - refusing to load' % batch.pk)
    datas, md5s = [data], []
    for book in models.GridLoadBook.objects.filter(batch=batch).order_by(
            'part'):
        one = bytes(book.book_blob)
        if hashlib.md5(one).hexdigest() != book.book_md5:
            raise ValueError('the pinned bytes of batch %d, file %d, no '
                             'longer match their md5 - refusing to load'
                             % (batch.pk, book.part))
        datas.append(one)
        md5s.append(book.book_md5)
    wanted = len(spec.get('parts') or SINGLE_FILE)
    if len(datas) != wanted:
        raise ValueError('batch %d holds %d file(s) and its shape takes %d '
                         '- re-stage it' % (batch.pk, len(datas), wanted))
    return datas, md5s


def load_draft(batch, actor, shapes=None):
    """STEP 2 - the DRAFT load. Re-parses the batch's OWN pinned bytes
    against ITS pinned shape (a moved md5 or a changed shape refuses),
    re-lints, then persists every parsed block whose key is still free
    through grid_loader.persist_draft - DRAFT only, DISPLAYED representation
    (the blessed one), every write audited by the loader itself. Skips a
    key that already holds a version exactly as grid_load_books does. One
    transaction, the batch row locked and re-checked inside it: all blocks
    or none, and never twice. Records the month-scoped tables / entries /
    schemes the draft created so ABANDON can undo exactly those."""
    if batch.status != models.GridLoadStatus.LINTED:
        raise ValueError('only a LINTED batch can be loaded as DRAFT '
                         '(batch %d is %s)' % (batch.pk, batch.status))
    label = '%s (%s)' % (batch.original_filename, batch.shape_code)
    spec = _spec_or_refuse(batch.shape_code, label, shapes)
    if shape_fingerprint(spec) != batch.shape_fingerprint:
        raise ValueError('the declared shape %r changed since this book was '
                         'linted - re-stage it so the review matches what '
                         'loads' % batch.shape_code)
    # A fresh read first: a stale page's handle may be LINTED while the
    # row moved on (abandoned, drafted by someone else) - say THAT, not
    # "bytes mismatch" (an abandoned batch has dropped its bytes).
    datas, extra_md5s = _pinned_files(batch, spec)
    book, by_id = _parse_and_lint(datas, spec)
    blocking = ([f for f in book.findings
                 if f.severity == grid_loader.SEV_BLOCKING]
                + [f for b in book.blocks for f in b.blocking])
    if blocking:
        raise ValueError('BLOCKING finding(s) at load time: %s - nothing '
                         'persisted' % sorted({f.code for f in blocking}))
    parsed = [b for b in book.blocks if b.parsed]
    products = sorted({b.product for b in parsed})
    with transaction.atomic():
        locked = (models.GridLoadBatch.objects.select_for_update()
                  .only('id', 'status').get(pk=batch.pk))
        if locked.status != models.GridLoadStatus.LINTED:
            raise ValueError('batch %d is no longer LINTED (now %s)'
                             % (batch.pk, locked.status))
        # Serialise loads per slab so two drafts cannot both find a key
        # free (DRAFT keys carry no unique constraint - only ACTIVE does).
        models.PartnerSlab.objects.select_for_update().get(pk=batch.slab_id)
        free = [b for b in parsed
                if blocking_version_for(b.product, batch.slab,
                                        batch.effective_month) is None]
        if not free:
            raise ValueError('every parsed block already holds a version '
                             'for %s - nothing to load (archive those '
                             'versions first to reload)'
                             % batch.effective_month)
        before = _month_rows(products, batch.effective_month)
        ids, skipped, loaded = [], [], []
        for block in parsed:
            existing = blocking_version_for(block.product, batch.slab,
                                            batch.effective_month)
            if existing is not None:
                skipped.append({'block_id': block.block_id,
                                'product': block.product,
                                'version_id': existing.pk,
                                'status': existing.status})
                continue
            version = grid_loader.persist_draft(
                block, by_id[block.block_id], batch.slab,
                batch.effective_month, actor=_actor(actor),
                source_ref=_source_ref(batch, block.block_id, extra_md5s),
                rate_repr=grid_loader.RATE_REPR_DISPLAYED)
            ids.append(version.pk)
            loaded.append(block)
        # Measured BEFORE the names go on, so the rows below stay what the
        # BOOK brought; the names are reported on their own.
        after = _month_rows(products, batch.effective_month)
        names = _apply_declared_names(batch, actor, loaded)
        created_tables = sorted(after[0] - before[0])
        created_schemes = sorted(after[2] - before[2])
        joined_entries = sorted(
            pk for pk in (after[1] - before[1])
            if models.MembershipEntry.objects.filter(
                pk=pk, table_id__in=before[0]).exists())
        if spec.get('keeps_shared_tables'):
            _refuse_shared_change(batch, created_tables, created_schemes,
                                  joined_entries)
        report = dict(batch.lint_report)
        report['draft'] = {
            'version_ids': ids, 'skipped': skipped,
            'created_tables': created_tables,
            'created_schemes': created_schemes,
            # Entries this draft added to a table that ALREADY existed for
            # the month (a second book of the same month): ABANDON leaves
            # them and says so - they may be the other book's too.
            'entries_added_to_existing_tables': joined_entries,
            'names': names,
            'at': timezone.now().isoformat(),
        }
        _transition(batch, models.GridLoadStatus.LINTED,
                    status=models.GridLoadStatus.DRAFTED,
                    version_ids=ids, lint_report=report,
                    drafted_by=_actor(actor), drafted_at=timezone.now())
        _audit(actor, 'GRID_LOAD_DRAFTED', 'GridLoadBatch', batch.pk, {
            'version_ids': ids, 'skipped': skipped, 'md5': batch.book_md5,
            'created_tables': created_tables,
            'created_schemes': created_schemes,
            'entries_added_to_existing_tables': len(joined_entries),
            'names_added': names['added'],
            'names_refused': len(names['refused']),
            'effective_month': str(batch.effective_month)})
    return batch


def activate(batch, actor, include_motor=False):
    """STEP 3 - ACTIVATE (Finance). Turns the batch's DRAFT versions ACTIVE
    through grid_loader.activate_version (archive-then-activate, atomic,
    audited by the loader). MOTOR needs the SECOND explicit key
    (include_motor) and the rule is per BATCH: nothing activates until the
    motor in it is confirmed. A batch whose versions were all activated
    OUTSIDE it (the CLI) reconciles to ACTIVATED, said in the audit."""
    if batch.status != models.GridLoadStatus.DRAFTED:
        raise ValueError('only a DRAFTED batch can be activated (batch %d '
                         'is %s)' % (batch.pk, batch.status))
    with transaction.atomic():
        locked = (models.GridLoadBatch.objects.select_for_update()
                  .only('id', 'status').get(pk=batch.pk))
        if locked.status != models.GridLoadStatus.DRAFTED:
            raise ValueError('batch %d is no longer DRAFTED (now %s)'
                             % (batch.pk, locked.status))
        versions = list(models.RateGridVersion.objects.select_for_update()
                        .filter(pk__in=batch.version_ids)
                        .select_related('partner_slab')
                        .order_by('product', 'pk'))
        drafts = [v for v in versions
                  if v.status == models.GridVersionStatus.DRAFT]
        if not drafts:
            if versions and all(v.status == models.GridVersionStatus.ACTIVE
                                for v in versions):
                _transition(batch, models.GridLoadStatus.DRAFTED,
                            status=models.GridLoadStatus.ACTIVATED,
                            activated_by=_actor(actor),
                            activated_at=timezone.now())
                _audit(actor, 'GRID_LOAD_ACTIVATED', 'GridLoadBatch',
                       batch.pk, {
                           'version_ids': [], 'activated_outside_batch': True,
                           'already_active': [v.pk for v in versions],
                           'include_motor': bool(include_motor),
                           'effective_month': str(batch.effective_month)})
                return batch
            raise ValueError('batch %d has no DRAFT version left to activate '
                             '- they were archived or activated outside this '
                             'batch' % batch.pk)
        motor = [v for v in drafts if v.product == models.ProductLine.MOTOR]
        if motor and not include_motor:
            raise ValueError('this load includes MOTOR version(s) %s - '
                             'activating motor is a second explicit key; '
                             'confirm include_motor to proceed (nothing in '
                             'the batch activates until then)'
                             % [v.pk for v in motor])
        activated = []
        for version in drafts:
            grid_loader.activate_version(version, actor=_actor(actor))
            activated.append(version.pk)
        _transition(batch, models.GridLoadStatus.DRAFTED,
                    status=models.GridLoadStatus.ACTIVATED,
                    activated_by=_actor(actor), activated_at=timezone.now())
        _audit(actor, 'GRID_LOAD_ACTIVATED', 'GridLoadBatch', batch.pk, {
            'version_ids': activated, 'include_motor': bool(include_motor),
            'not_draft': [v.pk for v in versions if v not in drafts],
            'effective_month': str(batch.effective_month)})
    return batch


def abandon(batch, actor, reason):
    """Close a LINTED or DRAFTED batch without activating. A DRAFTED batch's
    OWN still-DRAFT versions are archived (audited per version, the
    retire_dev_fixtures act), the month-scoped membership tables and band
    schemes the draft CREATED are archived too (audited), and entries it
    added to a table that already existed are LEFT and named - so the key
    is free for a corrected load and nothing another load owns is touched.
    The pinned bytes are dropped. A reason is required."""
    reason = _clean_text(reason, 'reason')
    if not reason:
        raise ValueError('a reason is required to abandon a load')
    if batch.status not in (models.GridLoadStatus.LINTED,
                            models.GridLoadStatus.DRAFTED):
        raise ValueError('a %s batch cannot be abandoned' % batch.status)
    why = 'grid load %d abandoned: %s' % (batch.pk, reason)
    with transaction.atomic():
        locked = (models.GridLoadBatch.objects.select_for_update()
                  .only('id', 'status').get(pk=batch.pk))
        if locked.status not in (models.GridLoadStatus.LINTED,
                                 models.GridLoadStatus.DRAFTED):
            raise ValueError('batch %d is no longer open (now %s)'
                             % (batch.pk, locked.status))
        archived, archived_tables, archived_schemes, left = [], [], [], []
        if locked.status == models.GridLoadStatus.DRAFTED:
            drafts = (models.RateGridVersion.objects.select_for_update()
                      .filter(pk__in=batch.version_ids,
                              status=models.GridVersionStatus.DRAFT)
                      .select_related('partner_slab').order_by('pk'))
            for version in drafts:
                n = (models.RateGridVersion.objects
                     .filter(pk=version.pk,
                             status=models.GridVersionStatus.DRAFT)
                     .update(status=models.GridVersionStatus.ARCHIVED,
                             updated_at=timezone.now()))
                if n != 1:
                    continue
                _audit(actor, 'RATE_GRID_VERSION_ARCHIVED',
                       'RateGridVersion', version.pk, {
                           'product': version.product,
                           'slab': version.partner_slab.code,
                           'effective_month': str(version.effective_month),
                           'status': str(models.GridVersionStatus.ARCHIVED),
                           'reason': why})
                archived.append(version.pk)
            draft = (batch.lint_report or {}).get('draft', {})
            for pk in draft.get('created_tables', []):
                table = (models.MembershipTable.objects.select_for_update()
                         .filter(pk=pk, is_archived=False).first())
                if table is None:
                    continue
                models.MembershipTable.objects.filter(pk=pk).update(
                    is_archived=True)
                _audit(actor, 'MEMBERSHIP_TABLE_ARCHIVED', 'MembershipTable',
                       pk, {'product': table.product, 'name': table.name,
                            'effective_month': str(table.effective_month),
                            'entries': table.entries.count(),
                            'reason': why})
                archived_tables.append(pk)
            for pk in draft.get('created_schemes', []):
                scheme = models.BandScheme.objects.filter(
                    pk=pk, is_archived=False).first()
                if scheme is None:
                    continue
                live = models.BandScheme.objects.filter(
                    product=scheme.product,
                    dimension_name=scheme.dimension_name,
                    effective_month=scheme.effective_month,
                    is_archived=False).first()
                if live is None or live.pk != pk:
                    continue   # not ours any more; never touch another act's
                # The loader's own supersede act (the ONE BandScheme
                # is_archived writer), audited with the outgoing intervals.
                grid_loader.supersede_band_scheme(
                    _actor(actor), scheme.product, scheme.dimension_name,
                    scheme.effective_month, why)
                archived_schemes.append(pk)
            left = list(draft.get('entries_added_to_existing_tables', []))
        _transition(batch, locked.status,
                    status=models.GridLoadStatus.ABANDONED,
                    closed_by=_actor(actor), closed_at=timezone.now(),
                    close_reason=reason, book_blob=b'')
        models.GridLoadBook.objects.filter(batch=batch).update(book_blob=b'')
        _audit(actor, 'GRID_LOAD_ABANDONED', 'GridLoadBatch', batch.pk, {
            'reason': reason, 'archived_versions': archived,
            'archived_tables': archived_tables,
            'archived_schemes': archived_schemes,
            'entries_left_in_existing_tables': left,
            'bytes_kept': False})
    return batch


# ---- read payloads (the screen renders these; nothing is recomputed) -------

def _user(user):
    if user is None:
        return None
    # The person's name as the directory shows it (first + last), the
    # username only when none is on record - never the bare login.
    full = user.get_full_name().strip() if hasattr(user, 'get_full_name') else ''
    return {'id': user.pk, 'username': user.username,
            'name': full or user.username}


def _when(value):
    """An act's time in the INSTALLATION's timezone (settings.TIME_ZONE),
    the way approvals / ledger / payouts already send theirs. Django hands
    back UTC-aware datetimes, and the screen renders the clock digits it is
    given: without this conversion a load staged at 11:22 IST reads 05:52
    beside the same act in the Audit Log."""
    return timezone.localtime(value).isoformat() if value else None


def _version_status_counts(version_ids, status_by_pk):
    counts = {'draft': 0, 'active': 0, 'archived': 0}
    for pk in version_ids or []:
        status = status_by_pk.get(pk)
        if status == models.GridVersionStatus.DRAFT:
            counts['draft'] += 1
        elif status == models.GridVersionStatus.ACTIVE:
            counts['active'] += 1
        elif status == models.GridVersionStatus.ARCHIVED:
            counts['archived'] += 1
    return counts


def allowed_actions(batch, user, version_counts):
    """The server-sent capability flags per batch; the screen mirrors these,
    never a client-side role list. Activate is offered only while a DRAFT
    of the batch is left (or every version went ACTIVE outside it, which
    reconciles)."""
    stage = can_stage_grid_load(user)
    activatable = (version_counts['draft'] > 0
                   or (bool(batch.version_ids)
                       and version_counts['active'] == len(batch.version_ids)))
    return {
        'draft': batch.status == models.GridLoadStatus.LINTED and stage,
        'activate': (batch.status == models.GridLoadStatus.DRAFTED
                     and can_activate_grid_load(user) and activatable),
        'abandon': batch.status in (models.GridLoadStatus.LINTED,
                                    models.GridLoadStatus.DRAFTED) and stage,
    }


def _status_map(version_ids):
    return dict(models.RateGridVersion.objects
                .filter(pk__in=version_ids).values_list('pk', 'status'))


def batch_row(batch, user=None, status_by_pk=None):
    report = batch.lint_report or {}
    if status_by_pk is None:
        status_by_pk = _status_map(batch.version_ids or [])
    counts = _version_status_counts(batch.version_ids, status_by_pk)
    return {
        'id': batch.pk,
        'shape_code': batch.shape_code,
        'shape_label': batch.shape_label,
        'shape_fingerprint': batch.shape_fingerprint,
        'slab_code': batch.slab.code,
        'slab_label': batch.slab.label,
        'effective_month': str(batch.effective_month),
        'original_filename': batch.original_filename,
        'book_md5': batch.book_md5,
        'book_size': batch.book_size,
        # Every file of the load, in the shape's order (one for a
        # single-book shape; a load staged before 2026-12-15 has no list
        # in its report and is shown from its own row).
        'files': report.get('files') or [{
            'key': 'book', 'label': 'Rate book',
            'filename': batch.original_filename, 'md5': batch.book_md5,
            'size': batch.book_size}],
        'note': batch.note,
        'status': batch.status,
        'status_label': models.GridLoadStatus(batch.status).label,
        'counts': report.get('counts', {}),
        'blocking': bool(report.get('blocking')),
        'parsed_blocks': report.get('parsed_blocks', 0),
        'loadable_blocks': report.get('loadable_blocks', 0),
        'version_ids': list(batch.version_ids or []),
        'version_counts': counts,
        'created_by': _user(batch.created_by),
        'created_at': _when(batch.created_at),
        'drafted_by': _user(batch.drafted_by),
        'drafted_at': _when(batch.drafted_at),
        'activated_by': _user(batch.activated_by),
        'activated_at': _when(batch.activated_at),
        'closed_by': _user(batch.closed_by),
        'closed_at': _when(batch.closed_at),
        'close_reason': batch.close_reason,
        'actions': allowed_actions(batch, user, counts),
    }


def batch_detail(batch, user=None):
    row = batch_row(batch, user)
    row['lint_report'] = batch.lint_report or {}
    versions = (models.RateGridVersion.objects
                .filter(pk__in=batch.version_ids or [])
                .select_related('partner_slab').order_by('product', 'pk'))
    row['versions'] = [{
        'id': v.pk, 'product': v.product,
        'product_label': models.ProductLine(v.product).label,
        'slab_code': v.partner_slab.code,
        'effective_month': str(v.effective_month), 'status': v.status,
        'status_label': models.GridVersionStatus(v.status).label,
        'cell_count': v.cells.count(), 'source_ref': v.source_ref,
    } for v in versions]
    return row


def index_queryset():
    """Every batch newest first, the pinned bytes DEFERRED - a list of
    batches must never drag a workbook per row through the connection."""
    return (models.GridLoadBatch.objects
            .defer('book_blob')
            .select_related('slab', 'created_by', 'drafted_by',
                            'activated_by', 'closed_by')
            .order_by('-created_at', '-id'))


def index(user, shapes=None):
    batches = list(index_queryset())
    all_ids = [pk for b in batches for pk in (b.version_ids or [])]
    status_by_pk = _status_map(all_ids) if all_ids else {}
    return {
        'shapes': shape_choices(shapes),
        'can_stage': can_stage_grid_load(user),
        'can_activate': can_activate_grid_load(user),
        'max_book_bytes': MAX_BOOK_BYTES,
        'batches': [batch_row(b, user, status_by_pk) for b in batches],
    }
