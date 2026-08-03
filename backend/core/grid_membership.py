"""S-2 (RUN-SITE, s64): the canonical-name -> grid-token mapping service.

THE GAP THIS CLOSES. The D2 resolver matches a policy's value BYTE-EXACT
against MembershipEntry.source_key (rate_resolver._membership_lookup), and
the s62 book load stored the RATE BOOKS' own short spellings as source
keys. A real Policy carries the insurer master's CANONICAL name (or a
real-world plan spelling), so it matches nothing and HOLDs - correct and
fail-safe, but nothing is payable until the two vocabularies are bridged.
This module writes that bridge as versioned + audited DATA (the platform's
config-not-code rule): additional MembershipEntry rows pointing an extra
source spelling at an EXISTING member token.

WHAT IT DELIBERATELY DOES NOT DO:
  - it NEVER mints a token: member_value must already be legal (a
    dimension's closed vocabulary, or an existing member value in the
    table). An alias re-points a name at a rate row the book already
    grants; it can never invent a rate row;
  - it NEVER edits or deletes an existing entry (append-only, like every
    other config layer here) - a wrong pair is superseded by loading a
    corrected table, never patched in place;
  - it computes NO money and imports neither engine.py nor
    rate_resolver.py (seam (a) untouched);
  - it decides nothing itself: every ambiguity is a LOUD refusal at entry
    or an explicit NOTE on the result. The resolver's own ambiguity /
    undecidable holds stay the safety net behind it.

SEAM NOTE: the entries this writes STEER RATES. Applying real pairs to the
blessed July tables is a gated act (SPRINT_RUN_SITE_PLAN section 4) - the
service and its command are the mechanism, not the permission.

MONTH SCOPING: MembershipTables are per (product, name, effective_month)
and the resolver reads exactly ONE - the latest active on-or-before the
policy's as_of. Aliases therefore do NOT carry into a new month's table:
re-run the mapping command per month (an operating rule, documented in the
sprint plan, deliberately not a silent auto-carry).
"""
from dataclasses import dataclass, field

from django.db import transaction

from core import models

# The audit action for a platform-authored mapping row. DISTINCT from the
# loader's MEMBERSHIP_ENTRY_CREATED on purpose: 'this pair came from a
# rate book' and 'a human mapped this name in the platform' are different
# provenance, and the audit trail must be able to tell them apart.
ALIAS_AUDIT_ACTION = 'MEMBERSHIP_ALIAS_ADDED'


@dataclass
class AliasResult:
    """What add_alias did. created=False means the identical pair already
    existed (idempotent no-op - no row, no audit). notes carries
    non-fatal warnings the caller MUST surface (never swallow)."""
    entry: object
    created: bool
    table: object
    notes: list = field(default_factory=list)


def _active_table(product, table_name, as_of):
    return (models.MembershipTable.objects
            .filter(product=product, name=table_name, is_archived=False,
                    effective_month__lte=as_of)
            .order_by('-effective_month').first())


def _clean(value, label):
    text = '' if value is None else str(value).strip()
    if not text:
        raise ValueError('%s is blank - a mapping is never guessed from an '
                         'empty value.' % label)
    return text


def _legal_tokens(product, table_name, table):
    """(tokens, source) - the member values an alias may point at.

    A RateDimension whose source_ref names this table and which carries a
    closed token_vocabulary is the AUTHORITY (the grid's own declared
    vocabulary). With no such vocabulary, the table's existing member
    values are the fallback universe. Either way the token must already
    exist somewhere - an alias points, it never mints."""
    vocab = set()
    dims = models.RateDimension.objects.filter(
        product=product, source_ref=table_name, is_active=True)
    for dim in dims:
        vocab.update(dim.token_vocabulary or [])
    if vocab:
        return vocab, 'dimension vocabulary'
    existing = set(table.entries.values_list('member_value', flat=True))
    return existing, 'the table\'s existing member values'


@transaction.atomic
def add_alias(product, table_name, source_key, member_value, as_of,
              actor=None, note='', match_attrs=None):
    """Map ONE extra source spelling onto an EXISTING member token in the
    in-force MembershipTable. Returns an AliasResult; refuses LOUDLY
    rather than write anything ambiguous.

    Refusals (each would otherwise become a wrong rate or a resolver
    ambiguity hold nobody asked for):
      - no active table for (product, name) on-or-before as_of;
      - blank source_key / member_value;
      - member_value not already legal (see _legal_tokens);
      - source_key equal to any member value in the table (the resolver
        refuses that vocabulary collision at resolve time - refuse it at
        write time instead of shipping unusable data);
      - an entry with the SAME (source_key, match_attrs) signature already
        mapping to a DIFFERENT member value (append-only: supersede by
        re-loading a corrected table, never silently re-point);
      - a PLAIN (no match_attrs) entry beside an existing PLAIN entry for
        the same source_key with a different value - that IS the
        resolver's AMBIGUOUS hold, written by hand.

    LEGAL, with a warning: same source_key, different member values,
    discriminated by match_attrs (the HDFC-variant shape MembershipEntry
    was built for). A policy MISSING the discriminating attribute then
    resolves UNDECIDABLE -> HOLD, which is fail-safe but must be seen, so
    it comes back in notes."""
    source_key = _clean(source_key, 'source_key')
    member_value = _clean(member_value, 'member_value')
    match_attrs = dict(match_attrs or {})
    notes = []

    table = _active_table(product, table_name, as_of)
    if table is None:
        raise ValueError(
            'no active MembershipTable %s.%s on-or-before %s - load the '
            'grid book first; a mapping never creates the table it maps '
            'into.' % (product, table_name, as_of))

    legal, legal_source = _legal_tokens(product, table_name, table)
    if member_value not in legal:
        raise ValueError(
            'member_value %r is not a legal token for %s.%s - an alias '
            'points at an EXISTING rate row, it never mints one (legal '
            'per %s: %s).'
            % (member_value, product, table_name, legal_source,
               sorted(legal) or '<none - the table is empty>'))

    member_universe = set(table.entries.values_list('member_value',
                                                    flat=True))
    if source_key in member_universe:
        raise ValueError(
            'vocabulary collision: source_key %r is also a MEMBER value in '
            '%s.%s - the resolver refuses that shape (a concrete token that '
            'is also a group token); fix the mapping, not the data.'
            % (source_key, product, table_name))

    siblings = list(table.entries.filter(source_key=source_key))
    for existing in siblings:
        same_attrs = (existing.match_attrs or {}) == match_attrs
        if same_attrs:
            if existing.member_value == member_value:
                return AliasResult(entry=existing, created=False,
                                   table=table,
                                   notes=['identical pair already present '
                                          '- nothing written'])
            raise ValueError(
                '%r already maps to %r in %s.%s (same match_attrs) - this '
                'layer is APPEND-ONLY; supersede by loading a corrected '
                'table, never re-point in place.'
                % (source_key, existing.member_value, product, table_name))
    plain_conflict = [e for e in siblings
                      if not (e.match_attrs or {}) and not match_attrs
                      and e.member_value != member_value]
    if plain_conflict:
        raise ValueError(
            '%r would map to BOTH %r and %r in %s.%s with no discriminating '
            'match_attrs - that is exactly the resolver AMBIGUOUS hold; '
            'supply match_attrs or fix the pair.'
            % (source_key, plain_conflict[0].member_value, member_value,
               product, table_name))
    if siblings and match_attrs:
        notes.append(
            'attr-discriminated sibling: %r now maps to more than one token '
            'in %s.%s, decided by %s. A policy MISSING those attributes '
            'resolves UNDECIDABLE and HOLDs (fail-safe, but it will hold).'
            % (source_key, product, table_name, sorted(match_attrs)))

    entry = models.MembershipEntry.objects.create(
        table=table, source_key=source_key, member_value=member_value,
        match_attrs=match_attrs)
    models.AuditLog.objects.create(
        actor=actor, action=ALIAS_AUDIT_ACTION,
        entity_type='MembershipEntry', entity_id=str(entry.pk),
        before_values=None,
        after_values={'product': str(product), 'table': table_name,
                      'table_id': table.pk,
                      'effective_month': table.effective_month.isoformat(),
                      'source_key': source_key,
                      'member_value': member_value,
                      'match_attrs': match_attrs,
                      'note': note[:200]})
    return AliasResult(entry=entry, created=True, table=table, notes=notes)


@transaction.atomic
def create_mapping_table(product, name, source_field, effective_month,
                         actor=None, note=''):
    """Create a PLATFORM-authored MembershipTable (one the rate books do
    not carry - e.g. the SME segment -> sub-line map). Audited with the
    same action the loader uses for a book table: it IS one, and the
    entity/after payload records that a human created it.

    Refuses a duplicate live table for (product, name, month) and a blank
    source_field. effective_month must be a first-of-month (the calendar
    versioning rule every config layer here shares)."""
    name = _clean(name, 'name')
    source_field = _clean(source_field, 'source_field')
    models.require_first_of_month(effective_month, 'effective_month')
    live = models.MembershipTable.objects.filter(
        product=product, name=name, effective_month=effective_month,
        is_archived=False).first()
    if live is not None:
        raise ValueError(
            'MembershipTable %s.%s@%s already exists (id %s) - a mapping '
            'table is never silently replaced.'
            % (product, name, effective_month, live.pk))
    table = models.MembershipTable.objects.create(
        product=product, name=name, source_field=source_field,
        effective_month=effective_month)
    models.AuditLog.objects.create(
        actor=actor, action='MEMBERSHIP_TABLE_CREATED',
        entity_type='MembershipTable', entity_id=str(table.pk),
        before_values=None,
        after_values={'product': str(product), 'name': name,
                      'source_field': source_field,
                      'effective_month': effective_month.isoformat(),
                      'origin': 'platform-authored (not from a rate book)',
                      'note': note[:200]})
    return table


def list_entries(product, as_of, table_name=''):
    """READ: the in-force tables' entries, for authoring the next pairs
    against what is ACTUALLY loaded. Returns
    [(table_name, effective_month, [(source_key, member_value, attrs)])].
    Reading real tables is part of the gated act - the caller decides."""
    names = (models.MembershipTable.objects
             .filter(product=product, is_archived=False,
                     effective_month__lte=as_of)
             .values_list('name', flat=True).distinct())
    out = []
    for name in sorted(set(names)):
        if table_name and name != table_name:
            continue
        table = _active_table(product, name, as_of)
        if table is None:
            continue
        rows = sorted(
            (e.source_key, e.member_value, e.match_attrs or {})
            for e in table.entries.all())
        out.append((name, table.effective_month, rows))
    return out
