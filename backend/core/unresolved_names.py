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

from core import ingestion, models

ZERO = Decimal('0')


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


def _listed(bucket):
    """Biggest blocker first (the s69 lesson: one spelling was worth more
    than the other 23 combined, and the sheet must say so at a glance)."""
    out = []
    for entry in bucket.values():
        entry = dict(entry)
        # MASKED means the spelling appears in NO list today: every row
        # carrying it fails on the other column first. A partly-masked name
        # is already visible, so it is not flagged (but the count is kept).
        entry['masked'] = (entry['masked_rows'] == entry['rows'])
        out.append(entry)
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

    for row in batch.rows.all().order_by('source_row_number', 'id'):
        if row.status == models.IngestionRowStatus.ERROR:
            # Broken source data. The stored reason is authoritative here
            # and CANNOT go stale (unlike a name reason): resolving a name
            # never repairs a blank product or a missing policy number.
            defects.append({
                'source_row_number': row.source_row_number,
                'policy_no': row.policy_no,
                'product': row.product,
                'insurer': row.insurer_raw,
                'partner': row.partner_raw,
                'net_premium': row.net_premium,
                'reason': row.reason,
            })
            continue

        insurer_raw = (row.insurer_raw or '').strip()
        partner_raw = (row.partner_raw or '').strip()
        insurer = ingestion.resolve_insurer(insurer_raw) if insurer_raw else None
        partner = ingestion.resolve_partner(partner_raw) if partner_raw else None

        blocked = False
        if insurer_raw and insurer is None:
            _bump(insurers, insurer_raw, row)
            blocked = True
        if partner_raw and partner is None:
            # MASKED when the insurer fails first: today's rollup reports
            # the insurer and stops, so this name is invisible.
            _bump(partners, partner_raw, row, masked=(insurer is None))
            blocked = True

        if blocked:
            blocked_rows += 1
            if row.net_premium is None:
                blocked_without_premium += 1
            else:
                blocked_premium += row.net_premium

    insurer_list = _listed(insurers)
    partner_list = _listed(partners)
    masked_partners = [p for p in partner_list if p['masked']]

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
            'masked_rows': sum(p['masked_rows'] for p in partner_list),
            'blocked_rows': blocked_rows,
            'net_premium': blocked_premium,
            'rows_without_premium': blocked_without_premium,
            'defect_rows': len(defects),
        },
    }


def headline_line(analysis):
    """The one sentence the run plan quotes - stated once, here, so the
    command, the workbook and any mail draft cannot round it differently."""
    head = analysis['headline']
    line = ('%d distinct name(s) blocking %d row(s) carrying Rs %s of net '
            'premium (%d company name(s), %d partner name(s)).'
            % (head['distinct_names'], head['blocked_rows'],
               head['net_premium'], head['distinct_insurers'],
               head['distinct_partners']))
    if head['masked_partners']:
        line += (' %d partner name(s) covering %d row(s) are MASKED - they '
                 'fail behind a company-name hold, so no screen in the '
                 'product lists them today and fixing the company names '
                 'will UNCOVER them.'
                 % (head['masked_partners'], head['masked_rows']))
    if head['defect_rows']:
        line += (' A further %d row(s) are file defects, not names.'
                 % head['defect_rows'])
    return line
