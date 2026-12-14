"""VOLUME-GRIDS-1: ONE grid version from blocks that sit in different books.

A RateGridVersion is one parsed block, and exactly one version is ACTIVE per
(product, grid type, month). The volume health rates sit in two files (FRESH
in the slab book, PORTABILITY and RENEWAL in the volume health book), so two
separate loads would archive each other. join_parsed_blocks makes ONE parsed
block and ONE block spec of the halves BEFORE the draft step; the loader's
lint, draft and activate steps then run on it unchanged.

It adds nothing and guesses nothing. It REFUSES (a BLOCKING finding, and the
joined block is not parsed, so persist_draft refuses it too):
  - a half that did not parse or carries a BLOCKING finding of its own;
  - halves of different products;
  - a rate key both halves carry (two rates for one policy);
  - a dimension, membership source field or band scheme the halves declare
    differently;
  - an insurer the halves put in different rows.
Engine-free: never imports engine, rate_resolver or calc_runs.
"""
from core import grid_loader

Finding = grid_loader.Finding
SEV_BLOCKING = grid_loader.SEV_BLOCKING


def _key_signature(key):
    return tuple(sorted((str(k), str(v)) for k, v in key.items()))


def _refuse(code, where, message):
    return Finding(SEV_BLOCKING, code, where, message)


def join_parsed_blocks(block_id, parts):
    """[(ParsedBlock, spec_block), ...] -> (ParsedBlock, spec_block).

    The joined spec carries what the lint and draft steps read: dimensions,
    band schemes and the membership declarations. On any refusal the joined
    block has parsed=False and the reasons in its findings."""
    if len(parts) < 2:
        raise ValueError('a join needs at least two blocks')
    first_block, _first_spec = parts[0]
    joined = grid_loader.ParsedBlock(
        block_id=block_id,
        sheet=' + '.join(block.sheet for block, _spec in parts),
        product=first_block.product,
        title_found=first_block.title_found)
    refusals = []
    dimensions, schemes, membership_specs = {}, {}, []
    seen_keys, members, source_fields = {}, {}, {}
    merged_entries = {}

    for block, spec in parts:
        if not block.parsed or block.blocking:
            refusals.append(_refuse(
                'join_part_not_clean', block.block_id,
                'block %s did not parse cleanly (%d BLOCKING finding(s)) - '
                'a grid is never joined from a half that was refused'
                % (block.block_id, len(block.blocking))))
        if block.product != joined.product:
            refusals.append(_refuse(
                'join_product_mismatch', block.block_id,
                'block %s is %s, the grid being joined is %s'
                % (block.block_id, block.product, joined.product)))
        joined.findings.extend(block.findings)

        for name, dspec in sorted(spec.get('dimensions', {}).items()):
            if name in dimensions and dimensions[name] != dspec:
                refusals.append(_refuse(
                    'join_dimension_conflict', block.block_id,
                    'dimension %r is declared differently in block %s - '
                    'the halves of one grid must read a policy the same way'
                    % (name, block.block_id)))
            dimensions.setdefault(name, dspec)
        for sspec in spec.get('band_schemes', ()):
            name = sspec['dimension_name']
            if name in schemes and schemes[name] != sspec:
                refusals.append(_refuse(
                    'join_band_scheme_conflict', block.block_id,
                    'the %r bands are declared differently in block %s'
                    % (name, block.block_id)))
            schemes.setdefault(name, sspec)
        membership_specs.extend(spec.get('memberships', ()))

        for cell in block.cells:
            signature = _key_signature(cell.key)
            if signature in seen_keys:
                refusals.append(_refuse(
                    'join_duplicate_key', cell.source_cell,
                    'the rate key %s is carried by %s and by %s - one '
                    'policy would have two rates; take it out of one half'
                    % (dict(signature), seen_keys[signature],
                       cell.source_cell)))
                continue
            seen_keys[signature] = cell.source_cell
            joined.cells.append(cell)

        for membership in block.memberships:
            field = source_fields.setdefault(membership.name,
                                             membership.source_field)
            if field != membership.source_field:
                refusals.append(_refuse(
                    'join_membership_conflict', membership.name,
                    'list %r reads %r in one half and %r in another'
                    % (membership.name, field, membership.source_field)))
                continue
            entries = merged_entries.setdefault(membership.name, [])
            for token, member_value, where in membership.entries:
                folded = (membership.name, token.casefold())
                known = members.get(folded)
                if known is None:
                    members[folded] = (member_value, where)
                    entries.append((token, member_value, where))
                elif known[0] != member_value:
                    refusals.append(_refuse(
                        'join_membership_conflict', where,
                        '%r is in row %s at %s and in row %s at %s - the '
                        'two books disagree on where this insurer sits'
                        % (token, known[0], known[1], member_value, where)))
                elif not any(t == token for t, _v, _w in entries):
                    # The same insurer, spelled another way, same row.
                    entries.append((token, member_value, where))

    joined.memberships = [
        grid_loader.ParsedMembership(name=name,
                                     source_field=source_fields[name],
                                     entries=entries)
        for name, entries in merged_entries.items()]
    joined.findings.extend(refusals)
    joined.parsed = not refusals
    joined.stats = {
        'cells': len(joined.cells),
        'parts': [block.block_id for block, _spec in parts],
        'text_rate_cells': sum(1 for c in joined.cells if c.from_text),
        'membership_entries': sum(len(m.entries)
                                  for m in joined.memberships),
    }
    joined_spec = {
        'block_id': block_id, 'sheet': joined.sheet,
        'product': joined.product,
        'dimensions': dimensions,
        'band_schemes': list(schemes.values()),
        'memberships': membership_specs,
    }
    return joined, joined_spec


def parse_and_join(block_id, parts, path_of):
    """Parse each (book spec, block id) half from its own file and join
    them. `path_of(book_spec)` gives the file. Returns (block, spec,
    books) - `books` are the ParsedBooks, for their own findings (md5 pin,
    sheet list, hidden sheets)."""
    parsed, books = [], []
    for book_spec, part_id in parts:
        book = grid_loader.parse_book(path_of(book_spec), book_spec)
        books.append(book)
        spec = next(b for b in book_spec['blocks']
                    if b['block_id'] == part_id)
        block = next((b for b in book.blocks if b.block_id == part_id), None)
        if block is None:
            # The book itself was refused (md5 / sheet list): no block.
            block = grid_loader.ParsedBlock(
                block_id=part_id, sheet=spec['sheet'],
                product=spec['product'])
            block.findings.extend(
                f for f in book.findings if f.severity == SEV_BLOCKING)
        parsed.append((block, spec))
    block, spec = join_parsed_blocks(block_id, parts=parsed)
    return block, spec, books
