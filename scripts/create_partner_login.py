"""PARTNER-PORTAL-1: mint a partner PORTAL login (an act, not a screen).

The Users & Roles screen reassigns roles and links partners but does not
CREATE accounts - creation stays a deliberate act, like every other
account on the platform. This script creates ONE login: Role.PARTNER,
linked to its Partner, audited (user_bootstrapped + user_partner_linked).

    .venv\\Scripts\\python scripts\\create_partner_login.py \\
        --username portal.abchlor --partner "Abchlor" --actor tanish.ahire
    ... review the dry-run, then add --apply

The generated password prints ONCE on apply - hand it to the partner
yourself (seam (b): the platform sends nothing). Hosted: run through
scripts/hosted_apply.ps1 like every hosted act.
"""
import argparse
import os
import secrets
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), 'backend'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'concord.settings')
import django  # noqa: E402
django.setup()

from django.db import transaction  # noqa: E402

from core import models, users  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--username', required=True)
    ap.add_argument('--partner', required=True,
                    help='Partner id, exact name, or a unique name fragment.')
    ap.add_argument('--actor', required=True,
                    help='YOUR username - the audit rows name a person.')
    ap.add_argument('--apply', action='store_true',
                    help='Write. Without it: dry-run, nothing written.')
    opts = ap.parse_args()

    actor = models.User.objects.filter(username=opts.actor).first()
    if actor is None:
        print('REFUSED: no user %r to act as.' % opts.actor)
        return 2

    if opts.partner.isdigit():
        matches = list(models.Partner.objects.filter(pk=int(opts.partner)))
    else:
        matches = list(models.Partner.objects.filter(
            name__iexact=opts.partner)) or list(
            models.Partner.objects.filter(name__icontains=opts.partner))
    if len(matches) != 1:
        print('REFUSED: %d partner(s) match %r%s'
              % (len(matches), opts.partner,
                 ' - ' + '; '.join(p.name for p in matches[:6])
                 if matches else '.'))
        return 2
    partner = matches[0]

    username = opts.username.strip()
    if not username:
        print('REFUSED: a blank username.')
        return 2
    if models.User.objects.filter(username=username).exists():
        print('REFUSED: user %r already exists - link it on Users & Roles '
              'instead.' % username)
        return 2

    print('WOULD CREATE: portal login %r -> partner %r (id %d), role '
          'PARTNER, active' % (username, partner.name, partner.pk))
    if not opts.apply:
        print('DRY RUN - nothing written. Re-run with --apply.')
        return 0

    password = secrets.token_urlsafe(12)
    with transaction.atomic():
        user = models.User.objects.create_user(
            username, password=password, role=models.Role.PARTNER,
            first_name=partner.name[:30])
        models.AuditLog.objects.create(
            actor=actor, action='user_bootstrapped',
            entity_type='User', entity_id=str(user.pk),
            before_values=None,
            after_values={'username': username, 'role': models.Role.PARTNER,
                          'purpose': 'partner portal login (PORTAL-1)'})
        users.set_partner_link(user, partner.pk, actor=actor)
    print('CREATED. Hand these to the partner YOURSELF (nothing is sent):')
    print('  username: %s' % username)
    print('  password: %s' % password)
    print('They sign in at the same address and land on their portal.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
