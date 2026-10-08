r"""s112 PARTNER-DOC-FMT-1 - put the paying entity's registered address, GSTIN
and PAN on record as document settings. Tanish's GO: chat, 2026-10-08 ("go
ahead n dont bother me with anything unless u absolutely need me").

SEAM (c). Writes NOTHING without --apply; the dry run does every write
inside a transaction, shows the result, and rolls back.

WHY. Finance asked (2026-10-08) for the partner document to carry "Our
registered/address details", GST details and PAN. Those are three document
settings (DocumentConfigKey.ENTITY_ADDRESS / ENTITY_GSTIN / ENTITY_PAN); a
setting that is not on record prints "Not on record" on every advice.

WHERE THE VALUES COME FROM. A small JSON file OUTSIDE git (client_data/ is
gitignored): {"address": ..., "gstin": ..., "pan": ..., "source": ...}, read
off the entity's own GST registration certificate. This script never prints
a value in full - only its length and its two ends - and the repository
never carries one.

WHAT IT DOES. For each of the three keys, as of --month (default 2026-07,
the first month Concord pays): nothing on record -> the value is appended
through document_config.append_config (dated, audited, with the source in
the note); the same value already on record -> nothing; a DIFFERENT value on
record -> REFUSED, nothing written (Finance changes a setting on the Config
screen, where the history shows). Finance can correct any of them there.

USAGE:
    .venv\Scripts\python scripts\s112_entity_document_details.py --file client_data\entity_document_details.json --actor admin
    ... --apply
    .\scripts\hosted_apply.ps1 -Act s112_entity_document_details.py -ActArgs '--file','client_data\entity_document_details.json','--actor','tanish.ahire'
"""
import argparse
import json
import os
import re
import sys
from datetime import datetime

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
    os.environ['CONCORD_SECRET_KEY'] = 's112-entity-details-throwaway'

import django                                              # noqa: E402
django.setup()

from django.db import transaction                          # noqa: E402
from core import db_target, document_config, models, partners  # noqa: E402

K = models.DocumentConfigKey
GSTIN_SHAPE = re.compile(r'^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][0-9A-Z]{3}$')


def say(msg=''):
    print(msg, flush=True)


def masked(value):
    value = str(value)
    if len(value) <= 15:
        return '%s...%s (%d characters)' % (value[:2], value[-2:], len(value))
    return '%s...%s (%d characters)' % (value[:6], value[-6:], len(value))


def main():
    ap = argparse.ArgumentParser(description='entity document details')
    ap.add_argument('--file', required=True)
    ap.add_argument('--month', default='2026-07')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--actor', default='')
    ap.add_argument('--sandbox', default='')
    opts = ap.parse_args()

    db_target.print_banner(say)
    say('ENTITY DOCUMENT DETAILS: %s' % ('APPLY - this WRITES' if opts.apply
                                         else 'DRY RUN - nothing is kept'))
    actor = models.User.objects.filter(username=opts.actor).first() \
        if opts.actor else None
    if actor is None:
        raise SystemExit('REFUSED: needs --actor <a finance or admin user>.')
    if not document_config.can_edit_document_config(actor):
        raise SystemExit('REFUSED: %s (%s) may not edit document settings.'
                         % (actor.username, actor.role))
    month = datetime.strptime(opts.month, '%Y-%m').date().replace(day=1)
    path = opts.file if os.path.isabs(opts.file) else os.path.join(
        ROOT, opts.file)
    try:
        with open(path, 'r', encoding='utf-8') as fh:
            data = json.load(fh)
    except (OSError, ValueError) as exc:
        raise SystemExit('REFUSED: cannot read %s: %s' % (path, exc))
    address = ' '.join(str(data.get('address') or '').split())
    gstin = str(data.get('gstin') or '').strip().upper()
    pan = str(data.get('pan') or '').strip().upper()
    source = str(data.get('source') or '').strip()
    if not (address and gstin and pan and source):
        raise SystemExit('REFUSED: the file needs address, gstin, pan and '
                         'source.')
    if not GSTIN_SHAPE.match(gstin):
        raise SystemExit('REFUSED: the gstin in the file is not a GSTIN.')
    if not partners.PAN_SHAPE.match(pan):
        raise SystemExit('REFUSED: the pan in the file is not a PAN.')
    if gstin[2:12] != pan:
        raise SystemExit('REFUSED: the PAN is not the one inside the GSTIN - '
                         'the two do not belong to one entity.')
    note = ('PARTNER-DOC-FMT-1: read off %s. Finance to confirm; change it '
            'here if it is not what the documents should print.' % source)

    wanted = ((K.ENTITY_ADDRESS, address, document_config.entity_address),
              (K.ENTITY_GSTIN, gstin, document_config.entity_gstin),
              (K.ENTITY_PAN, pan, document_config.entity_pan))
    written = 0
    with transaction.atomic():
        for key, value, read in wanted:
            current = read(month)
            if current is None:
                document_config.append_config(key, value, month, actor=actor,
                                              note=note[:500])
                written += 1
                say('    SET              %-16s %s' % (key, masked(value)))
            elif current == value:
                say('    already on record %-15s %s' % (key, masked(value)))
            else:
                raise SystemExit(
                    'REFUSED: %s already holds a DIFFERENT value (%s) as of '
                    '%s. Nothing written - Finance changes a setting on the '
                    'Config screen.' % (key, masked(current), opts.month))
        say('    entity name on record: %s'
            % (document_config.entity_name(month) or 'NOT ON RECORD'))
        if not opts.apply:
            transaction.set_rollback(True)
    say('')
    if not opts.apply:
        say('DRY RUN - rolled back. Nothing was written.')
        return 0
    say('APPLIED: %d setting(s) written, each audited.' % written)
    return 0


if __name__ == '__main__':
    sys.exit(main())
