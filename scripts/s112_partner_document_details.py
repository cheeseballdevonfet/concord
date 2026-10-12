r"""s112 PARTNER-DOC-FMT-1 - put each partner's PAN and registered address on
record from finance's partner list. Tanish's GO: chat, 2026-10-12 ("proceed
with other work"), after Pooja sent the list in answer to ask 7 of the
2026-10-08 follow-up.

SEAM (c). Writes NOTHING without --apply; the dry run does every write
inside a transaction, shows the result, and rolls back.

WHY. The payout advice prints the partner's PAN and registered address
(PARTNER-DOC-FMT-1). Both are partner master fields that nothing had filled:
"Not on record" printed on every advice. Finance's answer (Pooja, WhatsApp,
2026-10-12): the partner export - "H column in the excel - address. K ---
Company PAN."

WHERE THE VALUES COME FROM. The export itself, OUTSIDE git (client_data/ is
gitignored): sheet "Sub-Broker List", columns read BY HEADING - "Short
Code", "Organization Name", "Address", "Company PAN". The file also carries
contact and bank columns; this script reads none of them. It never prints a
PAN or an address - only whether one was set, and an address's length.

WHAT IT DOES, per row of the list:
  * finds the partner by its code (the list's Short Code), else by its
    organisation name against the partner's name or an alias. No match ->
    listed as "not in the partner master", nothing written.
  * PAN: blank in the list -> left alone. Not a PAN in shape -> listed,
    left alone (a tax identifier is never stored half-right). The partner
    already holds a DIFFERENT PAN -> listed, left alone.
  * address: the same three rules; an address longer than the field takes
    is listed and left alone, never truncated.
  * each write goes through partners.update_partner_commercials (audited,
    before and after). They are presentation fields: no payout changes.
Running it twice writes nothing the second time. Finance corrects any of
them on Partners > On the documents.

USAGE:
    .venv\Scripts\python scripts\s112_partner_document_details.py --file "client_data\Sub_broker List.xlsx" --actor admin
    ... --apply
    .\scripts\hosted_apply.ps1 -Act s112_partner_document_details.py -ActArgs '--file','client_data\Sub_broker List.xlsx','--actor','tanish.ahire'
"""
import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'backend'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'concord.settings')

_pre = argparse.ArgumentParser(add_help=False)
_pre.add_argument('--sandbox', default='')
_pre_opts, _ = _pre.parse_known_args()
if _pre_opts.sandbox:
    if os.environ.get('DATABASE_URL'):
        raise SystemExit('REFUSING: --sandbox and DATABASE_URL both set.')
    _path = os.path.abspath(_pre_opts.sandbox).replace('\\', '/')
    if not os.path.exists(_path):
        raise SystemExit('REFUSING: sandbox file %s does not exist.' % _path)
    os.environ['DATABASE_URL'] = 'sqlite:///' + _path
if os.environ.get('DATABASE_URL') and not os.environ.get(
        'CONCORD_SECRET_KEY'):
    os.environ['CONCORD_SECRET_KEY'] = 's112-partner-details-throwaway'

import django                                              # noqa: E402
django.setup()

import openpyxl                                            # noqa: E402
from django.db import transaction                          # noqa: E402
from core import db_target, models, normalize, partners   # noqa: E402

SHEET = 'Sub-Broker List'
COL_CODE, COL_NAME = 'Short Code', 'Organization Name'
COL_ADDRESS, COL_PAN = 'Address', 'Company PAN'


def say(msg=''):
    print(msg, flush=True)


def read_list(path):
    """[(row number, code, organisation, address, pan)] - the four columns,
    found by heading. Refuses a file without the sheet or a heading."""
    book = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        if SHEET not in book.sheetnames:
            raise SystemExit('REFUSED: no sheet %r in the file (it has %s).'
                             % (SHEET, ', '.join(book.sheetnames)))
        rows = book[SHEET].iter_rows(values_only=True)
        head = [str(h).strip() if h is not None else '' for h in next(rows)]
        missing = [c for c in (COL_CODE, COL_NAME, COL_ADDRESS, COL_PAN)
                   if head.count(c) != 1]
        if missing:
            raise SystemExit('REFUSED: the sheet must have exactly one '
                             'column headed each of: %s.'
                             % ', '.join(missing))
        at = {c: head.index(c) for c in (COL_CODE, COL_NAME, COL_ADDRESS,
                                         COL_PAN)}

        def cell(row, col):
            value = row[at[col]] if at[col] < len(row) else None
            return '' if value is None else str(value).strip()

        out = []
        for number, row in enumerate(rows, 2):
            if not any(v not in (None, '') for v in row):
                continue
            out.append((number, cell(row, COL_CODE), cell(row, COL_NAME),
                        cell(row, COL_ADDRESS), cell(row, COL_PAN)))
        return out
    finally:
        book.close()


def find_partner(code, name):
    """(partner or None, how). The code first - it is the business key -
    then the organisation name against a partner's name or an alias."""
    if code:
        hits = list(models.Partner.objects.filter(partner_code__iexact=code))
        if len(hits) == 1:
            return hits[0], 'code'
    key = normalize.normalize_name(name)
    if key:
        for partner in models.Partner.objects.all():
            if normalize.normalize_name(partner.name) == key:
                return partner, 'name'
        alias = models.PartnerAlias.objects.filter(
            normalized_key=key).select_related('partner').first()
        if alias is not None:
            return alias.partner, 'alias'
    return None, ''


def wanted_value(field, raw, current):
    """(value to write or None, why not). Never raises on a bad cell - a
    bad cell is listed and left alone."""
    if not raw:
        return None, ''
    try:
        value = partners.COMMERCIAL_FIELDS[field](raw)
    except ValueError:
        return None, ('not a PAN in shape' if field == 'pan'
                      else 'address the field cannot take as it is')
    if not value or value == current:
        return None, ''
    if current:
        return None, 'a different value is already on record'
    return value, ''


def main():
    ap = argparse.ArgumentParser(description='partner document details')
    ap.add_argument('--file', required=True)
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--actor', default='')
    ap.add_argument('--sandbox', default='')
    opts = ap.parse_args()

    db_target.print_banner(say)
    say('PARTNER DOCUMENT DETAILS: %s' % ('APPLY - this WRITES' if opts.apply
                                          else 'DRY RUN - nothing is kept'))
    actor = models.User.objects.filter(username=opts.actor).first() \
        if opts.actor else None
    if actor is None:
        raise SystemExit('REFUSED: needs --actor <a finance or admin user>.')
    if not partners.can_edit_partners(actor):
        raise SystemExit('REFUSED: %s (%s) may not edit partners.'
                         % (actor.username, actor.role))
    path = opts.file if os.path.isabs(opts.file) else os.path.join(
        ROOT, opts.file)
    if not os.path.isfile(path):
        raise SystemExit('REFUSED: no file at %s.' % path)
    rows = read_list(path)
    say('list rows read: %d' % len(rows))

    seen, unmatched, left = set(), [], []
    pans = addresses = touched = 0
    with transaction.atomic():
        for number, code, name, address, pan in rows:
            partner, how = find_partner(code, name)
            label = '%s (%s)' % (name or '?', code or 'no code')
            if partner is None:
                unmatched.append(label)
                continue
            if partner.pk in seen:
                left.append('%s: a second list row for %s - left alone'
                            % (label, partner.name))
                continue
            seen.add(partner.pk)
            changes = {}
            for field, raw in (('pan', pan), ('registered_address', address)):
                value, why = wanted_value(field, raw, getattr(partner, field))
                if value is not None:
                    changes[field] = value
                elif why:
                    left.append('%s: %s - %s' % (
                        partner.name,
                        'PAN' if field == 'pan' else 'address', why))
            if not changes:
                continue
            result = partners.update_partner_commercials(
                partner, changes, actor=actor)
            done = result['changed']
            pans += 'pan' in done
            addresses += 'registered_address' in done
            touched += bool(done)
            say('    SET  %-48s %s%s  [by %s]' % (
                partner.name[:48],
                'PAN ' if 'pan' in done else '    ',
                'address (%d characters)' % len(
                    done['registered_address']['to'])
                if 'registered_address' in done else '', how))
        total = models.Partner.objects.count()
        with_pan = models.Partner.objects.exclude(pan='').count()
        with_address = models.Partner.objects.exclude(
            registered_address='').count()
        if not opts.apply:
            transaction.set_rollback(True)

    say('')
    say('NOT IN THE PARTNER MASTER (%d) - nothing written:' % len(unmatched))
    for label in unmatched:
        say('    %s' % label)
    say('LEFT ALONE (%d):' % len(left))
    for line in left:
        say('    %s' % line)
    say('')
    say('%s: %d partner(s) touched - %d PAN, %d address. After it: %d of %d '
        'partners hold a PAN, %d an address.' % (
            'APPLIED' if opts.apply else 'WOULD APPLY', touched, pans,
            addresses, with_pan, total, with_address))
    if not opts.apply:
        say('DRY RUN - rolled back. Nothing was written.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
