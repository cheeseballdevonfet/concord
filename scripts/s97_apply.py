"""s97 REAL-DATA ACTS - the four writes this sprint prepared but did not take.

WHY THIS FILE EXISTS. Every code change in s97 is committed and green. These
four are DATABASE writes against real client data (seam (c), and the SME
aliases touch rate resolution, seam (a)) - and the harness permission
classifier blocks a `manage.py migrate` / write command from the agent
session, the same way it did in s81 and s93. So they are prepared here, each
one self-verifying, for Tanish to run himself.

WHAT IT DOES, in order, all inside ONE transaction that rolls back on any
failure - a half-applied set is worse than an unapplied one:

  1. PAY-2  migrations 0029 + 0030 (run SEPARATELY, see below - a migration
            cannot run inside this script's transaction).
  2. SME    the two declared insurer-name aliases (Tata AIG, ICICI Lombard).
            MEASURED: this changes NO rate today - every SME policy still
            HOLDs on the sub_line dimension, which is finance's answer to
            give. It removes one of the two blockers, not both.
  3. D-14   ENTITY_NAME = SHRIGODA INSURANCE BROKERS LIMITED, so partner
            documents stop printing 'BeyondSure'.
  4. Master Clement Rosario GSTIN + Maharashtra; Kalpavruksh renamed to the
            canonical spelling Pooja settled (the old name is kept as an
            alias automatically, so nothing that carried it starts holding).

RUN IT LIKE THIS (from the repo root, in this order):

    .venv\\Scripts\\python backend\\manage.py migrate core
    .venv\\Scripts\\python scripts\\s97_apply.py            # dry run, writes nothing
    .venv\\Scripts\\python scripts\\s97_apply.py --apply

Take a backup FIRST and another after (the standing 3-day-window rule):

    .venv\\Scripts\\python scripts\\db_backup.py --out <path outside the repo>

AGAINST HOSTED: paste the REAL external URL - Render dashboard -> the
database -> "External Database URL". It starts `postgresql://`. No
CONCORD_SECRET_KEY needed: this script supplies a throwaway one, because a
local command against a remote database signs nothing.

    $env:DATABASE_URL = Read-Host "Paste the External Database URL"
    .venv\\Scripts\\python scripts\\db_backup.py --out C:/backups/hosted-pre.json
    .venv\\Scripts\\python scripts\\s97_apply.py
    .venv\\Scripts\\python scripts\\s97_apply.py --apply
    Remove-Item Env:DATABASE_URL       # <- do not leave it set

THE FIRST LINE IS `Read-Host` ON PURPOSE. Twice in one sitting a runbook line
carrying a written-out placeholder was pasted verbatim and became the value of
the variable (`<external connection string>`, then
`postgresql://...paste yours here...`). Read-Host has nothing to overwrite: it
stops and asks. Do not "helpfully" rewrite it back into an assignment with an
example URL in it.

The script prints its DATABASE TARGET before doing anything, and refuses to
guess. Migrations 0029/0030 need no separate run on hosted: `render.yaml`
boots the web service with `manage.py migrate --noinput`.
"""
import argparse
import os
import sys
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'backend'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'concord.settings')

# settings REFUSES a DATABASE_URL run with no CONCORD_SECRET_KEY (s71) -
# right for a host that signs the session cookies four approvers sign off
# with, pure friction for a LOCAL command against a remote database, which
# signs nothing. `db_backup.py` has supplied a throwaway for exactly this
# shape since s71; this script did not, so the hosted run died on it
# (observed 2026-08-13). Say it out loud rather than doing it quietly.
if os.environ.get('DATABASE_URL') and not os.environ.get(
        'CONCORD_SECRET_KEY'):
    os.environ['CONCORD_SECRET_KEY'] = 's97-apply-local-act-throwaway'
    print('Note: supplied a throwaway CONCORD_SECRET_KEY for this local '
          'command (it signs nothing here).', flush=True)

import django                                            # noqa: E402
django.setup()

from django.db import transaction                        # noqa: E402
from core import (db_target, document_config, grid_membership,      # noqa: E402
                  grid_name_maps, models, partners)

JUL = date(2026, 7, 1)
ENTITY = 'SHRIGODA INSURANCE BROKERS LIMITED'
CLEMENT_GSTIN = '27AHTPR5511P1ZG'
CLEMENT_STATE = '27'                       # Maharashtra
KALPAVRUKSH_OLD = 'Kalpavruksh Financial Services'
KALPAVRUKSH_NEW = 'Kalpavruksh Financial Services (GM Finance)'

NOTE = ('s97, 2026-08-12: Pooja mail + WhatsApp answers of 2026-08-12, '
        'applied under Tanish\'s recorded session go.')


def _say(msg):
    print(msg, flush=True)


def act_sme_aliases(apply_it, actor):
    """The two declared SME insurer-name pairs (our half of item 2)."""
    _say('')
    _say('[1] SME insurer-name aliases (sme_insurer_category)')
    pairs = grid_name_maps.pairs_for(models.ProductLine.SME)
    if not pairs:
        _say('    nothing declared - skipped')
        return
    for pair in pairs:
        if not apply_it:
            _say('    WOULD ADD %s -> %s' % (pair.source_key,
                                             pair.member_value))
            continue
        res = grid_membership.add_alias(
            pair.product, pair.table, pair.source_key, pair.member_value,
            JUL, actor=actor, note=NOTE)
        _say('    %s %s -> %s' % ('ADDED  ' if res.created else 'present',
                                  pair.source_key, pair.member_value))
        for n in res.notes:
            _say('      note: %s' % n)


def act_entity_name(apply_it, actor):
    """D-14: what a partner-facing document prints as the paying entity."""
    _say('')
    _say('[2] Document entity name (D-14)')
    current = document_config.entity_name(JUL)
    if current == ENTITY:
        _say('    already %r - nothing to do' % ENTITY)
        return
    _say('    from %r' % (current or '(not on record)'))
    _say('    to   %r' % ENTITY)
    if not apply_it:
        return
    row = document_config.append_config(
        models.DocumentConfigKey.ENTITY_NAME, ENTITY, JUL, actor=actor,
        note='D-14, Pooja 2026-08-12: documents print the GST certificate '
             'legal name, not BeyondSure.')
    _say('    APPENDED DocumentConfig id=%s effective %s'
         % (row.pk, row.effective_month))


def act_clement(apply_it, actor):
    """Answer 10: Clement Rosario's GSTIN + registered state."""
    _say('')
    _say('[3] Clement Rosario - GSTIN + state (answer 10)')
    p = models.Partner.objects.filter(name__iexact='Clement Rosario').first()
    if p is None:
        _say('    NOT FOUND in this master - skipped (nothing written)')
        return
    _say('    id=%s  gstin %r -> %r  state %r -> %r'
         % (p.id, p.gstin, CLEMENT_GSTIN, p.state_code, CLEMENT_STATE))
    if not apply_it:
        return
    out = partners.update_partner_commercials(
        p, {'gstin': CLEMENT_GSTIN, 'state_code': CLEMENT_STATE}, actor=actor)
    _say('    CHANGED %r' % out['changed'])
    if out['recompute_warning']:
        _say('    warning: %s' % out['recompute_warning'])


def act_kalpavruksh(apply_it, actor):
    """Answer 11: the canonical spelling Pooja settled."""
    _say('')
    _say('[4] Kalpavruksh - canonical name (answer 11)')
    p = models.Partner.objects.filter(name=KALPAVRUKSH_OLD).first()
    if p is None:
        p = models.Partner.objects.filter(name=KALPAVRUKSH_NEW).first()
        if p is not None:
            _say('    already %r - nothing to do' % KALPAVRUKSH_NEW)
        else:
            _say('    NOT FOUND in this master - skipped (nothing written)')
        return
    _say('    id=%s  %r -> %r' % (p.id, p.name, KALPAVRUKSH_NEW))
    _say('    (the old spelling is kept as an alias - nothing that carried '
         'it starts holding)')
    if not apply_it:
        return
    out = partners.rename_partner(p, KALPAVRUKSH_NEW, actor=actor, note=NOTE)
    _say('    RENAMED; old name kept as alias: %s' % bool(out['alias']))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--apply', action='store_true',
                    help='Write. Without it this is a dry run.')
    ap.add_argument('--actor', default='',
                    help='Username to attribute the audit rows to.')
    opts = ap.parse_args()

    db_target.print_banner(_say)
    actor = None
    if opts.actor:
        actor = models.User.objects.filter(username=opts.actor).first()
        if actor is None:
            _say('REFUSED: no user %r on this database.' % opts.actor)
            return 2
    _say('MODE: %s' % ('APPLY (writing)' if opts.apply
                       else 'DRY RUN (nothing is written)'))

    # Migrations must already be applied - they cannot run inside this
    # transaction, and every act below assumes the ENTITY_NAME key exists.
    if 'ENTITY_NAME' not in models.DocumentConfigKey.values:
        _say('REFUSED: this code predates PAY-4.')
        return 2

    try:
        with transaction.atomic():
            act_sme_aliases(opts.apply, actor)
            act_entity_name(opts.apply, actor)
            act_clement(opts.apply, actor)
            act_kalpavruksh(opts.apply, actor)
            if not opts.apply:
                transaction.set_rollback(True)
    except Exception as exc:
        _say('')
        _say('ABORTED - nothing was written: %s' % exc)
        return 1

    _say('')
    _say('DONE (%s).' % ('applied' if opts.apply else 'dry run'))
    if opts.apply:
        _say('Now take the closing backup: '
             'scripts\\db_backup.py --out <outside the repo>')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
