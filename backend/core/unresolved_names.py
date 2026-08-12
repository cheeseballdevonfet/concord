"""W-2 (BUILDABLE-NOW sprint) - what a staged batch is REALLY blocked on.

THE ARTIFACT THE CLIENT HAS TO ANSWER DOES NOT EXIST. `ingestion.
unresolved_masters` feeds the Closure screen with names and row counts and
nothing else - no export, and NO MONEY - while the run-week fallback plan
depends on being able to say "your sheet is blocking N rows carrying Rs X".
That number was computed nowhere.

TWO THINGS THIS DOES THAT THE SCREEN ROLLUP CANNOT, both deliberate:

  1. THE MASKED LAYER. A staged row records ONE reason. `_resolve_and_dedup`
     checks the insurer first and returns, so where the insurer fails the
     partner column is NEVER EVALUATED and that partner spelling appears in
     no list anywhere in the product. Measured on the real hosted batch: the
     visible list is 42 names / 148 rows, while a FURTHER 192 rows are held
     on an insurer whose partner would ALSO fail, across 30 more distinct
     partner spellings. Fixing the insurers UNCOVERS a second wave rather
     than clearing the queue. An export reporting only the surfaced reason
     understates the work by roughly half - and would be quoted at a
     planning meeting as if it were complete. So this module resolves BOTH
     columns on every row and flags the names it found underneath.

  2. LIVE RESOLUTION. `IngestionRow.reason` is frozen at upload time and
     goes stale the moment an alias is added. Every name here is re-resolved
     against the master AS IT IS NOW, through `ingestion.resolve_insurer` /
     `resolve_partner` themselves - never a re-implementation of matching,
     so this can never disagree with what the next re-validate will do.

FILE DEFECTS ARE KEPT SEPARATE. A blank product or a missing policy number
is not a naming question and a different person fixes it; folding them in
would inflate the name count the client is asked to work through.

Read-only: writes nothing, computes no money (it SUMS premiums that were
already parsed), and engine.py is never imported (seam (a) untouched). The
workbook this feeds is a K-2 internal artifact - SENDING it is a separate
human act (seam (b) is not crossed by writing a file).
"""
from decimal import Decimal

from core import ingestion, inhouse_entities, models

ZERO = Decimal('0')

# s72 pre-send review. The workbook goes to the client's FINANCE lead, who
# adds columns for a living. Three things below exist only because of that
# reader: Indian digit grouping, plain-English defect text, and the
# both-columns count that makes the two name sheets reconcile to the
# headline. None of them changes what is blocked - only whether the
# document survives being checked.
_FIELD_LABELS = {
    'policy_no': 'Policy number is blank',
    'insurer': 'Company name is blank',
    'partner': 'Partner name is blank',
    'net_premium (missing or unparseable)':
        'Net premium is blank or could not be read',
    'product (no product line in the source column)': 'Product is blank',
}
_MISSING_PREFIX = 'Missing/invalid required field(s): '


def fmt_inr(value):
    """Indian digit grouping - 68,04,785.49, not 6804785.49.

    The Summary printed str(Decimal) while every cell under it used
    '#,##0.00', so the one number the client actually quotes was the one
    hardest to read. Paise are always shown: a money figure that drops
    them invites a rounding question nobody asked."""
    q = Decimal(value or 0).quantize(Decimal('0.01'))
    sign = '-' if q < 0 else ''
    whole, _, frac = str(abs(q)).partition('.')
    frac = (frac + '00')[:2]
    if len(whole) <= 3:
        return '%s%s.%s' % (sign, whole, frac)
    head, tail = whole[:-3], whole[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    return '%s%s,%s.%s' % (sign, ','.join(groups), tail, frac)


def _split_missing(reason):
    """The ', '-joined item list out of an ingestion ERROR reason, or None
    if this is not that shape. Items can themselves contain ', ' inside
    parentheses ("expected one of: Health, Motor, ..."), so the split is
    depth-aware rather than a plain str.split."""
    if not reason.startswith(_MISSING_PREFIX):
        return None
    body = reason[len(_MISSING_PREFIX):].rstrip('.')
    items, depth, current = [], 0, ''
    for ch in body:
        if ch == '(':
            depth += 1
        elif ch == ')':
            depth -= 1
        if ch == ',' and depth == 0:
            items.append(current.strip())
            current = ''
        else:
            current += ch
    if current.strip():
        items.append(current.strip())
    return items


def plain_defect_reason(reason):
    """An ingestion ERROR reason rewritten for the client.

    The real sheet printed "Missing/invalid required field(s): policy_no."
    on 7 of 9 rows - our own snake_case column name on a document asking
    someone else to do work. UNRECOGNISED TEXT IS RETURNED VERBATIM: a
    translation table that silently swallows a reason it does not know
    would hide the one defect nobody anticipated."""
    reason = (reason or '').strip()
    items = _split_missing(reason)
    if items is None:
        return reason
    out = []
    for item in items:
        if item in _FIELD_LABELS:
            out.append(_FIELD_LABELS[item])
        elif item.startswith('product (unrecognised product line '):
            value = item[len('product (unrecognised product line '):]
            value = value.split(' - expected one of:')[0].strip().rstrip(')')
            out.append('Product could not be read (the row says %s)' % value)
        else:
            # Unknown item - keep it whole rather than drop it.
            out.append(item)
    return '; '.join(out) + '.' if out else reason


# A label and the same label written as a column title differ only by a
# descriptor tail: the real book's first header block says 'policy_no' /
# 'Company Names' / 'partner' where its SECOND block (sheet row 311) says
# 'Policy No.' / 'Company Name' / 'Partner Name'. Byte-exact matching sees
# one of the three; this set sees all three without matching loosely
# enough to catch a real name.
_LABEL_TAILS = ('s', 'name', 'names', 'no', 'nos', 'number', 'numbers')


def _norm_label(text):
    return ''.join(ch for ch in str(text or '').lower() if ch.isalnum())


def _same_label(value, label):
    a, b = _norm_label(value), _norm_label(label)
    if not a or not b:
        return False
    if a == b:
        return True
    long, short = (a, b) if len(a) > len(b) else (b, a)
    return long.startswith(short) and long[len(short):] in _LABEL_TAILS


def _looks_like_a_repeated_header(defect, header_labels):
    """True when the staged row IS the file's own header block repeated.

    The real June book repeats its headers at sheet row 311. It stages as
    ERROR (fail-safe - it can never mint money), but printed as a data row
    it reads 'Policy number = Policy No.', which looks like OUR parser is
    confused rather than like something the client should fix.

    TWO deliberate limits. It needs 2+ matching fields, so one coincidental
    cell cannot trip it; and it only ever runs on rows ALREADY classified
    ERROR, so a mislabelled row can at worst re-word a defect that was
    going to be reported anyway - it can never suppress a real policy."""
    if not header_labels:
        return False
    hits = 0
    for key in ('policy_no', 'insurer', 'partner', 'product'):
        value = (defect.get(key) or '').strip()
        if value and any(_same_label(value, lab) for lab in header_labels):
            hits += 1
    return hits >= 2


def _bump(bucket, name, row, masked=False):
    entry = bucket.setdefault(name, {
        'name': name, 'rows': 0, 'net_premium': ZERO,
        'rows_without_premium': 0, 'masked_rows': 0, 'examples': []})
    entry['rows'] += 1
    if row.net_premium is None:
        entry['rows_without_premium'] += 1
    else:
        entry['net_premium'] += row.net_premium
    if masked:
        entry['masked_rows'] += 1
    if len(entry['examples']) < 5:
        entry['examples'].append(row.source_row_number)
    return entry


# W-7 (opened s71, closed s97): the client's OWN business, on the sheet we
# ask the client to fill in.
#
# `unresolved_export` never consulted `inhouse_entities`, so the workbook we
# hand the client lists Tirupati at the TOP of the partner sheet - 140 rows,
# the largest single name - beside a blank "Name as it should read (please
# fill in)" column. That invites them to map their OWN direct business onto a
# payable partner. The money hole itself is already CLOSED downstream (s71
# top-up 6 refuses the create AND the alias AND the vendor-sync commit), so
# what is left is wasted client effort and a confusing refusal later.
#
# The rows STAY in every total: the figures on this sheet are what is blocked,
# and an in-house name genuinely is blocked. Only the ASK changes.
IN_HOUSE_FILLIN = 'Your own business - nothing to fill in'


def _mark_in_house(entry):
    """Flag a name that is one of BeyondSure's own entities. Single source:
    inhouse_entities.is_in_house - the same predicate that refuses the create,
    the alias and the vendor-sync commit, so the sheet and the refusal can
    never disagree about what is in-house."""
    entry['in_house'] = inhouse_entities.is_in_house(entry['name'])
    entry['in_house_entity'] = (
        inhouse_entities.matched_entity(entry['name'])
        if entry['in_house'] else None)
    return entry


def _listed(bucket):
    """Biggest blocker first (the s69 lesson: one spelling was worth more
    than the other 23 combined, and the sheet must say so at a glance)."""
    out = []
    for entry in bucket.values():
        entry = dict(entry)
        # MASKED means the spelling appears in NO list today: every row
        # carrying it fails on the other column first. A partly-masked name
        # is already visible, so it is not flagged the same way - but it is
        # now flagged SEPARATELY (s72): the Summary used to quote the
        # all-names masked-row sum against the fully-masked NAME count, so
        # the real sheet claimed "4 names covering 35 rows" while only 4
        # rows carried the flag. Filtering it found 4 and read as broken.
        entry['masked'] = (entry['masked_rows'] == entry['rows'])
        entry['partly_masked'] = (0 < entry['masked_rows'] < entry['rows'])
        out.append(_mark_in_house(entry))      # W-7
    out.sort(key=lambda e: (-e['rows'], e['name'].lower()))
    return out


def analyse(batch):
    """Both layers of unresolved names in `batch`, plus the file defects.

    Every non-ERROR row has BOTH its columns re-resolved against the current
    master - that is the whole point (see the module docstring). A row
    blocked on both names is counted once in the headline and once in each
    list."""
    insurers = {}
    partners = {}
    defects = []
    blocked_rows = 0
    blocked_premium = ZERO
    blocked_without_premium = 0
    both_columns_rows = 0
    insurer_rows = partner_rows = 0
    insurer_premium = partner_premium = ZERO
    # The file's own header labels, for spotting a repeated header block.
    header_labels = set()
    if batch.source_template_id:
        header_labels = {str(v).strip()
                         for v in (batch.source_template.column_map or
                                   {}).values() if str(v).strip()}

    for row in batch.rows.all().order_by('source_row_number', 'id'):
        if row.status == models.IngestionRowStatus.ERROR:
            # Broken source data. The stored reason is authoritative here
            # and CANNOT go stale (unlike a name reason): resolving a name
            # never repairs a blank product or a missing policy number.
            defect = {
                'source_row_number': row.source_row_number,
                'policy_no': row.policy_no,
                'product': row.product,
                'insurer': row.insurer_raw,
                'partner': row.partner_raw,
                'net_premium': row.net_premium,
                'reason': row.reason,
            }
            defect['repeated_header'] = _looks_like_a_repeated_header(
                defect, header_labels)
            defect['plain_reason'] = (
                'This looks like a repeated header row from the file rather '
                'than a policy - nothing to fix unless you expected data on '
                'this row.' if defect['repeated_header']
                else plain_defect_reason(row.reason))
            defects.append(defect)
            continue

        insurer_raw = (row.insurer_raw or '').strip()
        partner_raw = (row.partner_raw or '').strip()
        insurer = ingestion.resolve_insurer(insurer_raw) if insurer_raw else None
        partner = ingestion.resolve_partner(partner_raw) if partner_raw else None

        insurer_blocked = bool(insurer_raw) and insurer is None
        partner_blocked = bool(partner_raw) and partner is None
        premium = row.net_premium or ZERO

        if insurer_blocked:
            _bump(insurers, insurer_raw, row)
            insurer_rows += 1
            insurer_premium += premium
        if partner_blocked:
            # MASKED when the insurer fails first: today's rollup reports
            # the insurer and stops, so this name is invisible.
            _bump(partners, partner_raw, row, masked=(insurer is None))
            partner_rows += 1
            partner_premium += premium

        if insurer_blocked and partner_blocked:
            # Counted ONCE in the headline and ONCE on EACH sheet - so the
            # two sheets sum higher than the headline by exactly this. On
            # the real June book that is 35 rows / Rs 15,66,616.23, and the
            # workbook said so nowhere (s72 pre-send review).
            both_columns_rows += 1

        if insurer_blocked or partner_blocked:
            blocked_rows += 1
            if row.net_premium is None:
                blocked_without_premium += 1
            else:
                blocked_premium += row.net_premium

    insurer_list = _listed(insurers)
    partner_list = _listed(partners)
    masked_partners = [p for p in partner_list if p['masked']]
    partly_masked = [p for p in partner_list if p['partly_masked']]
    # W-7: the client's own entities, counted separately - they are blocked
    # and they belong in every total, but they are not a question for them.
    in_house = [p for p in partner_list if p['in_house']]

    return {
        'batch': {
            'id': batch.pk,
            'cycle_month': batch.cycle_month.isoformat(),
            'original_filename': batch.original_filename,
            'status': batch.status,
            'template': (batch.source_template.name
                         if batch.source_template_id else None),
            'counts': batch.counts(),
        },
        'insurers': insurer_list,
        'partners': partner_list,
        'defects': defects,
        'headline': {
            'distinct_names': len(insurer_list) + len(partner_list),
            'distinct_insurers': len(insurer_list),
            'distinct_partners': len(partner_list),
            'masked_partners': len(masked_partners),
            # TWO POPULATIONS, never mixed in one sentence again (s72):
            # rows under names that are ENTIRELY hidden vs ALL hidden rows,
            # most of which sit under names that are already visible.
            'fully_masked_rows': sum(p['rows'] for p in masked_partners),
            'partly_masked_partners': len(partly_masked),
            'masked_rows': sum(p['masked_rows'] for p in partner_list),
            # W-7: how much of the partner sheet is the client's OWN business.
            'in_house_partners': len(in_house),
            'in_house_rows': sum(p['rows'] for p in in_house),
            'in_house_premium': sum((p['net_premium'] for p in in_house),
                                    ZERO),
            'blocked_rows': blocked_rows,
            'net_premium': blocked_premium,
            'rows_without_premium': blocked_without_premium,
            'defect_rows': len(defects),
            # Per-sheet totals, published so the workbook never re-derives
            # them and disagrees with the headline.
            'insurer_rows': insurer_rows,
            'insurer_premium': insurer_premium,
            'partner_rows': partner_rows,
            'partner_premium': partner_premium,
            'both_columns_rows': both_columns_rows,
        },
    }


def headline_line(analysis):
    """The one sentence the run plan quotes - stated once, here, so the
    command, the workbook and any mail draft cannot round it differently."""
    head = analysis['headline']
    line = ('%d distinct name(s) blocking %d row(s) carrying Rs %s of net '
            'premium (%d company name(s), %d partner name(s)).'
            % (head['distinct_names'], head['blocked_rows'],
               fmt_inr(head['net_premium']), head['distinct_insurers'],
               head['distinct_partners']))
    if head['masked_partners']:
        # The pair quoted here MUST match: fully-masked names against the
        # rows those names carry. The old sentence took the name count from
        # one population and the row count from another, so the real sheet
        # said "4 name(s) covering 35 row(s)" while 4 rows carried the flag.
        line += (' %d partner name(s) covering %d row(s) are HIDDEN - every '
                 'row carrying them fails on the company name first, so no '
                 'screen in the product lists them today and fixing the '
                 'company names will UNCOVER them.'
                 % (head['masked_partners'], head['fully_masked_rows']))
    if head['partly_masked_partners']:
        line += (' A further %d partner name(s) are visible but have some '
                 'rows hidden the same way (%d hidden row(s) in total).'
                 % (head['partly_masked_partners'], head['masked_rows']))
    if head['in_house_partners']:
        # W-7: said in the SAME sentence the run plan quotes, so nobody
        # forwards the headline without the caveat.
        line += (' %d of those partner name(s), covering %d row(s) and '
                 "Rs %s, are BeyondSure's own in-house entities - they are "
                 'marked on the sheet as nothing for the client to fill in, '
                 'and they stay in the totals because they are genuinely '
                 'blocked.'
                 % (head['in_house_partners'], head['in_house_rows'],
                    fmt_inr(head['in_house_premium'])))
    if head['both_columns_rows']:
        line += (' %d row(s) are blocked on BOTH a company and a partner '
                 'name, so they appear on both sheets - which is why the two '
                 'sheets add up to more than the total above.'
                 % head['both_columns_rows'])
    if head['defect_rows']:
        line += (' A further %d row(s) are file defects, not names.'
                 % head['defect_rows'])
    return line
