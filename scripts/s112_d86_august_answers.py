r"""s112 D-86 - finance's answers to the 15-point August message, applied.
Tanish's GO: chat, 2026-10-08 ("go ahead n dont bother me with anything
unless u absolutely need me").

SEAM (a) + (c). Writes NOTHING without --apply; the dry run does every write
inside a transaction, shows the result, and rolls back.

WHO DECIDED IT. Pooja, WhatsApp 2026-10-08
(correspondence/2026-10-08-pooja-whatsapp-august-answers-RAW.md), point by
point; National's row is her 2026-08-11 / 2026-08-12 answer.

WHAT IT DOES - three kinds of write, all through the audited routes:
  1. Seven name pairs (grid_name_maps: the six with provenance 'D-86' and
     the Personal Accident pair every declared health insurer gets) are
     added to every live table of their name (grid_membership.add_alias):
     Bajaj Allianz on the travel list; National on the health PSU row; HDFC
     My-Health Medisure on 'Other than OS'; HDFC Life Click 2 Protect
     Supreme on the HDFC Life term row; Shriram "Fire and burglary
     Insurance" on the SME Fire row; Shriram motor as Cat A.
  2. Six partner spellings the August file carries become aliases of the
     partners she confirmed - five on 2026-10-08, and BIMAFIRST, which is
     her 2026-08-11 answer (partners.add_alias).
  3. The August file's upload layout is put in this database
     (ensure_source_template, 'Client closure export (August 2026 file)').

IT PRICES NOTHING. No record is recomputed by this act; the next calculation
run prices what now resolves. It prints, for information, every policy
already on the book whose rate reading these pairs change - none of them is
touched here.

USAGE:
    .venv\Scripts\python scripts\s112_d86_august_answers.py --actor admin   # dry
    .venv\Scripts\python scripts\s112_d86_august_answers.py --apply --actor admin
    .\scripts\hosted_apply.ps1 -Act s112_d86_august_answers.py -ActArgs '--actor','tanish.ahire'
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
    os.environ['CONCORD_SECRET_KEY'] = 's112-d86-throwaway'

import django                                              # noqa: E402
django.setup()

from django.core.management import call_command            # noqa: E402
from django.db import transaction                          # noqa: E402
from core import db_target, grid_membership, grid_name_maps  # noqa: E402
from core import ingestion, models, partners, rate_resolver  # noqa: E402
from core import source_templates                          # noqa: E402

NOTE = ('D-86: finance\'s answers of 2026-10-08 to the 15-point August '
        'message (correspondence/2026-10-08-pooja-whatsapp-august-answers-'
        'RAW.md)')
EXPECTED_PAIRS = 7
NATIONAL = 'National Insurance Company Limited'

# The August file's spelling -> the partner finance confirmed (points 3-7,
# "yes Same" / "correct"). The right-hand side is the master's own name.
PARTNER_ALIASES = (
    ('Beyondsure - An initiative by RI Zones 4, 5, 6 and 7 (ROTARY)',
     'Beyondsure - An initiative by RI Zones 4, 5, 6 and 7'),
    ('RDS Fintech LLP (RDSFIN)', 'RDS Fintech LLP'),
    ('ASP Financial Services', 'ASP FINSERV PRIVATE LIMITED'),
    ('Centrum', 'Centrum Insurance Brokers Limited'),
    ('EZY MONEY', 'Ezymoneydeals Capital Private Limited'),
    # Answered on 2026-08-11 (item 11: Hansol Fintech "appears as Bima
    # First" - her reply 'Bima First (BIMAFIRS) - HanSol Fintech'); the
    # August file writes the same name as one word.
    ('BIMAFIRST', 'Hansol Fintech Private Limited'),
)


def say(msg=''):
    print(msg, flush=True)


def d86_pairs():
    """The six pairs declared for D-86, plus the Personal Accident pair
    grid_name_maps generates for every declared health insurer (D-60) -
    National becomes one with this act, so its PA pair is added with it."""
    return [p for p in grid_name_maps.PAIRS
            if p.provenance.startswith('D-86')
            or (p.table == 'health_rate_row' and p.member_value == 'ROW_PA'
                and p.source_key == NATIONAL)]


def readings(policy_ids):
    """policy id -> (status, rate, short reason) as the resolver reads it
    NOW. Read-only."""
    out = {}
    for policy in models.Policy.objects.filter(pk__in=policy_ids):
        res = rate_resolver.resolve_rate(policy)
        out[policy.pk] = (str(res.status),
                          str(getattr(res, 'rate', '') or ''),
                          (res.hold_reason or '')[:90])
    return out


def touched_policy_ids(pairs):
    """Policies on the book these pairs could concern - by insurer, or by
    plan name for the life pair."""
    ids = set()
    for pair in pairs:
        if pair.table == 'life_plan_alias':
            for policy in models.Policy.objects.filter(product=pair.product):
                name = (policy.product_attributes or {}).get('plan_name')
                if name == pair.source_key:
                    ids.add(policy.pk)
        else:
            ids.update(models.Policy.objects.filter(
                product=pair.product, insurer=pair.source_key)
                .values_list('pk', flat=True))
    return ids


def main():
    ap = argparse.ArgumentParser(description='s112 D-86 August answers')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--actor', default='')
    ap.add_argument('--sandbox', default='')
    opts = ap.parse_args()

    db_target.print_banner(say)
    say('s112 D-86 AUGUST ANSWERS: %s' % ('APPLY - this WRITES' if opts.apply
                                          else 'DRY RUN - nothing is kept'))
    actor = models.User.objects.filter(username=opts.actor).first() \
        if opts.actor else None
    if actor is None:
        raise SystemExit('REFUSED: needs --actor <a finance or admin user>.')
    if actor.role not in (models.Role.ADMIN, models.Role.FINANCE):
        raise SystemExit('REFUSED: %s (%s) - a name map is a Finance / Admin '
                         'act.' % (actor.username, actor.role))

    pairs = d86_pairs()
    if len(pairs) != EXPECTED_PAIRS:
        raise SystemExit('REFUSED: expected the %d declared D-86 pairs, '
                         'found %d.' % (EXPECTED_PAIRS, len(pairs)))
    targets = []
    for spelling, name in PARTNER_ALIASES:
        partner = models.Partner.objects.filter(name=name).first()
        if partner is None:
            raise SystemExit('REFUSED: the partner master has no %r.' % name)
        targets.append((spelling, partner))

    ids = touched_policy_ids(pairs)
    before = readings(ids)
    added = 0
    with transaction.atomic():
        say('')
        say('[1] name pairs')
        for pair in pairs:
            tables = list(models.MembershipTable.objects
                          .filter(product=pair.product, name=pair.table,
                                  is_archived=False)
                          .order_by('effective_month'))
            if not tables:
                raise SystemExit('REFUSED: no live %s table.' % pair.table)
            for table in tables:
                result = grid_membership.add_alias(
                    pair.product, pair.table, pair.source_key,
                    pair.member_value, as_of=table.effective_month,
                    actor=actor, note=NOTE,
                    match_attrs=dict(pair.match_attrs),
                    alternatives=tuple(pair.alternatives))
                if result.table.pk != table.pk:
                    raise SystemExit(
                        'REFUSED: the in-force table for %s is %s, not %s.'
                        % (table.effective_month, result.table.pk, table.pk))
                added += int(result.created)
                say('    %s  %s table %d (%s): %s %s -> %s'
                    % ('ADDED          ' if result.created
                       else 'already present', pair.table, table.pk,
                       table.effective_month, pair.source_key[:34],
                       dict(pair.match_attrs) or '', pair.member_value))

        say('')
        say('[2] partner spellings')
        for spelling, partner in targets:
            resolved = ingestion.resolve_partner(spelling)
            if resolved is not None and resolved.pk == partner.pk:
                say('    already present  %s -> %s' % (spelling, partner.name))
                continue
            if resolved is not None:
                raise SystemExit('REFUSED: %r already resolves to %r.'
                                 % (spelling, resolved.name))
            partners.add_alias(partner, spelling, actor=actor)
            added += 1
            say('    ADDED            %s -> %s' % (spelling, partner.name))

        say('')
        say('[3] the August upload layout')
        name = source_templates.AUG26_TEMPLATE_NAME
        existed = models.SourceTemplate.objects.filter(name=name).exists()
        call_command('ensure_source_template', template=name, apply=True,
                     actor=actor.username, note=NOTE)
        added += int(not existed)
        say('    %s  %s' % ('already present' if existed
                            else 'CREATED        ', name))

        after = readings(ids)
        moved = [(pk, before[pk], after[pk]) for pk in sorted(ids)
                 if before[pk][:2] != after[pk][:2]]
        say('')
        say('[4] policies already on the book whose READING changes '
            '(none is recomputed here): %d' % len(moved))
        for pk, was, now in moved:
            policy = models.Policy.objects.get(pk=pk)
            say('    %s (%s): %s %s -> %s %s' % (
                policy.policy_no, policy.insurer[:30], was[0], was[1],
                now[0], now[1]))
        if not opts.apply:
            transaction.set_rollback(True)
    say('')
    if not opts.apply:
        say('DRY RUN - rolled back. Nothing was written.')
        return 0
    say('APPLIED: %d write(s). No record is recomputed by this act.' % added)
    return 0


if __name__ == '__main__':
    sys.exit(main())
