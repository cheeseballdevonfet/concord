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

TABLE SCOPING (corrected s107 follow-on 48, AUD-G1-008 / AUD-G1-017 -
this docstring said "month" and that is where the error came from).
MembershipTables are per (product, name, effective_month) and the resolver
reads exactly ONE: rate_resolver._latest_active is
`filter(is_archived=False, effective_month__lte=as_of).order_by(
'-effective_month').first()`. So a July table keeps being selected for
every later as_of - August, and 2029 - until a NEWER table lands. Aliases
are scoped to their TABLE, not to a calendar month: they persist while that
table stays latest-effective, and stop applying only when a newer-effective
table supersedes it. Re-run the mapping command when a NEW TABLE IS LOADED,
not every month. The non-carry into a superseding table is still deliberate
and still not a silent auto-carry - and U-06 in docs/DECISIONS.md names the
sharp edge it leaves: after D-23, `health_rate_row` carries a generic entry
AND a PA refinement, so a rollover that loads a fresh table holding only the
generic entries drops the refinement - a WRONG RATE rather than a hold.
"""
import json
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
    existing = set()
    for entry in table.entries.all():
        existing.update(entry.member_values())
    return existing, 'the table\'s existing member values'


@transaction.atomic
def add_alias(product, table_name, source_key, member_value, as_of,
              actor=None, note='', match_attrs=None, alternatives=None):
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
        the same source_key with a different value - a SECOND plain entry
        is never the way to say "either row": that is what `alternatives`
        is for, declared in one place, on purpose.

    LEGAL, with a warning: same source_key, different member values,
    discriminated by match_attrs (the HDFC-variant shape MembershipEntry
    was built for). A policy MISSING the discriminating attribute then
    resolves UNDECIDABLE -> HOLD, which is fail-safe but must be seen, so
    it comes back in notes.

    s101 - CANDIDATE SETS. `alternatives` (a sequence of further member
    values) makes the ONE entry denote a SET: the token could be
    member_value or any alternative and nothing on the policy says which.
    Every value must be legal; the set is stored sorted and de-duplicated
    (member_value = the smallest, so two declarations of the same set are
    the same row). The resolver prices a policy on such an entry only when
    every candidate reading agrees on rate + basis, else it HOLDs naming
    each reading. It comes back in notes because it WILL hold wherever the
    rows disagree - which is the point, but must be seen."""
    source_key = _clean(source_key, 'source_key')
    member_value = _clean(member_value, 'member_value')
    match_attrs = dict(match_attrs or {})
    notes = []
    values = {member_value}
    for alt in (alternatives or ()):
        values.add(_clean(alt, 'alternative member_value'))
    values = tuple(sorted(values))
    member_value, alternatives = values[0], list(values[1:])

    table = _active_table(product, table_name, as_of)
    if table is None:
        raise ValueError(
            'no active MembershipTable %s.%s on-or-before %s - load the '
            'grid book first; a mapping never creates the table it maps '
            'into.' % (product, table_name, as_of))

    legal, legal_source = _legal_tokens(product, table_name, table)
    for value in values:
        if value not in legal:
            raise ValueError(
                'member_value %r is not a legal token for %s.%s - an alias '
                'points at an EXISTING rate row, it never mints one (legal '
                'per %s: %s).'
                % (value, product, table_name, legal_source,
                   sorted(legal) or '<none - the table is empty>'))

    member_universe = set()
    for entry in table.entries.all():
        member_universe.update(entry.member_values())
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
            if existing.member_values() == values:
                return AliasResult(entry=existing, created=False,
                                   table=table,
                                   notes=['identical pair already present '
                                          '- nothing written'])
            raise ValueError(
                '%r already maps to %r in %s.%s (same match_attrs) - this '
                'layer is APPEND-ONLY; supersede by loading a corrected '
                'table, never re-point in place.%s'
                % (source_key, '/'.join(existing.member_values()), product,
                   table_name,
                   (' A second plain entry is never the way to say "either '
                    'row": declare ONE entry with alternatives.')
                   if not match_attrs else ''))
    if siblings and match_attrs:
        notes.append(
            'attr-discriminated sibling: %r now maps to more than one token '
            'in %s.%s, decided by %s. A policy MISSING those attributes '
            'resolves UNDECIDABLE and HOLDs (fail-safe, but it will hold).'
            % (source_key, product, table_name, sorted(match_attrs)))
    if alternatives:
        notes.append(
            'CANDIDATE SET: %r denotes %s in %s.%s. A policy resolving here '
            'is priced only when every reading agrees on rate and basis; '
            'where the rows disagree it HOLDs naming each reading.'
            % (source_key, '/'.join(values), product, table_name))

    entry = models.MembershipEntry.objects.create(
        table=table, source_key=source_key, member_value=member_value,
        match_attrs=match_attrs, alternatives=alternatives)
    models.AuditLog.objects.create(
        actor=actor, action=ALIAS_AUDIT_ACTION,
        entity_type='MembershipEntry', entity_id=str(entry.pk),
        before_values=None,
        after_values={'product': str(product), 'table': table_name,
                      'table_id': table.pk,
                      'effective_month': table.effective_month.isoformat(),
                      'source_key': source_key,
                      'member_value': member_value,
                      'alternatives': list(alternatives),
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


def classify_pairs(pairs, as_of, actor=None, note=''):
    """PASS 1 of applying a declared set, writing NOTHING: each pair is
    run through add_alias in its own rolled-back transaction. Returns
    (plan, refusals, noops) - plan is [(pair, notes)] that would be added,
    refusals [(pair, why)], noops the pairs already present. `pairs` are
    grid_name_maps.NamePair-shaped (product, table, source_key,
    member_value, match_attrs, alternatives); this module still imports no
    declared policy. The ONE classification map_grid_names and the Grid
    Loads draft step both use."""
    plan, refusals, noops = [], [], []
    for pair in pairs:
        try:
            with transaction.atomic():
                result = add_alias(
                    pair.product, pair.table, pair.source_key,
                    pair.member_value, as_of=as_of, actor=actor, note=note,
                    match_attrs=pair.match_attrs,
                    alternatives=pair.alternatives)
                created = result.created
                notes = list(result.notes)
                # Never keep pass-1 writes: this pass only classifies.
                transaction.set_rollback(True)
        except ValueError as exc:
            refusals.append((pair, str(exc)))
            continue
        if created:
            plan.append((pair, notes))
        else:
            noops.append(pair)
    return plan, refusals, noops


@transaction.atomic
def apply_plan(plan, as_of, actor=None, note=''):
    """PASS 2: write a classified plan in ONE transaction (whole or
    nothing). Returns [(pair, AliasResult)] in plan order."""
    written = []
    for pair, _notes in plan:
        written.append((pair, add_alias(
            pair.product, pair.table, pair.source_key, pair.member_value,
            as_of=as_of, actor=actor, note=note,
            match_attrs=pair.match_attrs, alternatives=pair.alternatives)))
    return written


def alias_signature(source_key, member_value, alternatives, match_attrs):
    """The IDENTITY of one alias, for comparing a live entry against a
    declared pair.

    All four parts are load-bearing, and leaving any of them out makes the
    comparison a funnel (s106):
      - the value is a SET, because add_alias stores a candidate set as
        member_value (the smallest) plus `alternatives`;
      - match_attrs is part of it, because one source_key legitimately maps
        to several tokens discriminated by an attribute - Tata AIG maps to
        three different SME sub-lines by `type_of_policy`. Comparing on
        source_key alone would call all three declared once ONE of them
        was.
    """
    values = {str(member_value)}
    values.update(str(v) for v in (alternatives or ()))
    return (frozenset(values),
            tuple(sorted((str(k), str(v))
                         for k, v in (match_attrs or {}).items())))


def declared_signatures(pairs):
    """{(table, source_key, values, attrs)} for a sequence of declared
    NamePairs. Takes the pairs rather than importing grid_name_maps, so
    this module still decides nothing and stays free of policy - and so a
    caller can pass a different set (the tests do)."""
    return {(str(p.product), p.table, p.source_key)
            + alias_signature(p.source_key, p.member_value, p.alternatives,
                              p.match_attrs)
            for p in pairs}


def undeclared_live_aliases(declared):
    """Aliases a HUMAN applied that are LIVE right now and are NOT declared
    - i.e. answers that exist only as history and that a month rollover
    will silently drop.

    `declared` is {(product, table, source_key, values, attrs)} - built by
    the caller from grid_name_maps.PAIRS, so this module still decides
    nothing and imports no policy.

    PRODUCT IS PART OF THE KEY, and was not until s106 follow-on 5. A
    MembershipTable is unique per (product, name, month), so two products
    may legitimately hold a table of the SAME name. Without the product a
    HEALTH declaration silently vouched for a LIFE alias nobody had
    declared, and the gate reported green while a client answer was one
    book load from vanishing. Found by an independent sweep of this
    session's own work, demonstrated end-to-end, not by reading.

    WHY IT READS THE AUDIT TRAIL AND THE TABLES TOGETHER. A membership
    entry created by the BOOK load is legitimately undeclared: the next
    book brings it back by itself. Only an entry a human APPLIED
    (MEMBERSHIP_ALIAS_ADDED) needs a declaration, because only those have
    no other way back. Comparing the tables alone would flag every book
    row; comparing the audit trail alone would flag entries that have
    since been superseded into an archived table and no longer matter.

    Returns [(table_name, effective_month, source_key, member_value,
    match_attrs)] sorted, empty when everything applied is declared.
    """
    applied_pks = set()
    for entity_id in (models.AuditLog.objects
                      .filter(action=ALIAS_AUDIT_ACTION,
                              entity_type='MembershipEntry')
                      .values_list('entity_id', flat=True)):
        try:
            applied_pks.add(int(entity_id))
        except (TypeError, ValueError):
            continue
    if not applied_pks:
        return []
    out = []
    for entry in (models.MembershipEntry.objects
                  .filter(pk__in=applied_pks, table__is_archived=False)
                  .select_related('table')):
        sig = alias_signature(entry.source_key, entry.member_value,
                              entry.alternatives, entry.match_attrs)
        key = (str(entry.table.product), entry.table.name,
               entry.source_key) + sig
        if key not in declared:
            out.append((entry.table.name, entry.table.effective_month,
                        entry.source_key, entry.member_value,
                        dict(entry.match_attrs or {})))
    return sorted(out, key=lambda r: (r[0], str(r[1]), r[2], r[3]))


def list_entries(product, as_of, table_name=''):
    """READ: the in-force tables' entries, for authoring the next pairs
    against what is ACTUALLY loaded. Returns
    [(table_name, effective_month,
      [(source_key, member_value, attrs, alternatives)])] - alternatives is
    the (possibly empty) sorted tuple of further member values the entry
    denotes (s101 candidate sets). Reading real tables is part of the gated
    act - the caller decides."""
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
        # Sorted on a key that never compares two dicts (s101 review: two
        # refinements of one row differing only in match_attrs would
        # otherwise raise TypeError and take the operator listing down).
        rows = sorted(
            ((e.source_key, e.member_value, e.match_attrs or {},
              tuple(sorted(str(v) for v in (e.alternatives or []))))
             for e in table.entries.all()),
            key=lambda r: (r[0], r[1], json.dumps(r[2], sort_keys=True),
                           r[3]))
        out.append((name, table.effective_month, rows))
    return out
