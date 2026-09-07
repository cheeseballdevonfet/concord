"""bootstrap_users - create-or-update the REAL login accounts from the
CONCORD_BOOTSTRAP_USERS environment variable (HOSTED-REAL S-1).

The hosted instance has no shell and no user-creation route or screen (U-7
is list/activate/role only; no seeded user is staff so /admin/ is
unreachable there), so real accounts land through the BOOT PATH: set the
env var in the Render dashboard -> the start command runs this after
migrate -> REMOVE the var (both steps in docs/HOSTED_REAL_RUNBOOK.md).
Passwords are handed to their holders out-of-band, NEVER via this repo, a
log line, or an audit row.

Payload: a JSON LIST of objects, each {"username", "password", "role"} plus
optional {"first_name", "last_name", "email"}. role must be a models.Role
member value (ADMIN / OPERATIONS / FINANCE / VIEWER - the single source).

Contract:
  - The var ABSENT (or blank) is a NO-OP: every boot without it touches no
    user, so leaving the start command in place is safe.
  - CREATING accounts is free; RESETTING one that already exists and is not
    a demo login REFUSES unless the reset is explicitly meant (--force, or
    CONCORD_BOOTSTRAP_FORCE=1). s107 follow-on 48, AUD-F4-002: this command
    is on the BOOT PATH and re-applies the variable on every wake, so the
    only thing standing between a forgotten dashboard variable and every
    real password being reset was a runbook step - which had already failed
    once (s68, five accounts). The forced case is announced on stdout and
    carries forced: True in its audit row.
  - The WHOLE payload validates before ANY write (atomic): bad JSON, a
    non-list, an unknown key (typo defense), a missing/blank required key,
    an unknown role, or a duplicate username is a LOUD CommandError and
    nothing is applied. Error text never echoes a password.
  - Applies EXACTLY the listed users: create-or-update by username, sets
    role/names/email, resets the password, re-activates (is_active=True).
    Never touches is_staff/is_superuser, never deletes or deactivates -
    demo users retire through the audited U-7 path.
  - Audited per user (user_bootstrapped, actor NULL = system act): the
    before/after snapshot carries identity + role + is_active and the FACT
    a password was set - never the password.

Seams: administers people, computes NO money (engine.py never imported -
seam (a)); dispatches nothing (seam (b)); writes only the accounts the
operator explicitly listed (the seam-(c) act is setting the var - runbook
act 2, Tanish's explicit go).

Run: .venv\\Scripts\\python backend\\manage.py bootstrap_users
"""
import json
import os

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from core import db_target, models

ENV_VAR = 'CONCORD_BOOTSTRAP_USERS'
# s107 follow-on 48 (AUD-F4-002 / AUD-F4-003): the SECOND variable that
# says "yes, reset accounts that already exist". Deliberately not the same
# one - the failure mode being guarded is a var nobody deleted, and a
# guard that the forgotten var also disarms is not a guard.
FORCE_ENV_VAR = 'CONCORD_BOOTSTRAP_FORCE'
REQUIRED_KEYS = ('username', 'password', 'role')
OPTIONAL_KEYS = ('first_name', 'last_name', 'email')


def _demo_usernames():
    """The dev seeder's own logins, read from ITS list rather than copied -
    a second copy would drift and start protecting the wrong names."""
    from core.management.commands.seed_dev_data import DEMO_USERS
    return {entry[0] for entry in DEMO_USERS}


def existing_real_accounts(entries):
    """The listed usernames that ALREADY EXIST and are not demo logins -
    i.e. exactly the accounts this run would reset the password of."""
    demo = _demo_usernames()
    listed = [e['username'].strip() for e in entries]
    return sorted(
        models.User.objects.filter(
            username__in=[u for u in listed if u not in demo]
        ).values_list('username', flat=True))


def _parse_entries(raw):
    """The whole-payload validation - returns the entry list or raises a
    LOUD CommandError naming the problem (by username/index, NEVER by
    echoing a value - the payload carries passwords)."""
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        # str(exc) carries position only ('line 1 column 2 (char 1)'),
        # never payload content - safe for a deploy log.
        raise CommandError(
            '%s is not valid JSON (%s) - nothing applied.'
            % (ENV_VAR, exc))
    if not isinstance(payload, list) or not payload:
        raise CommandError(
            '%s must be a non-empty JSON LIST of user objects - '
            'nothing applied.' % ENV_VAR)

    allowed = set(REQUIRED_KEYS) | set(OPTIONAL_KEYS)
    seen = set()
    for i, entry in enumerate(payload):
        label = 'entry %d' % (i + 1)
        if not isinstance(entry, dict):
            raise CommandError('%s is not a JSON object - nothing applied.'
                               % label)
        if isinstance(entry.get('username'), str) and entry['username'].strip():
            label = 'entry %r' % entry['username'].strip()
        unknown = sorted(set(entry) - allowed)
        if unknown:
            raise CommandError(
                '%s carries unknown key(s) %s (allowed: %s) - a typo here '
                'would silently drop a field, so nothing applied.'
                % (label, ', '.join(unknown), ', '.join(sorted(allowed))))
        for key in REQUIRED_KEYS:
            value = entry.get(key)
            if not isinstance(value, str) or not value.strip():
                raise CommandError(
                    '%s is missing a non-empty %r - nothing applied.'
                    % (label, key))
        for key in OPTIONAL_KEYS:
            if key in entry and not isinstance(entry[key], str):
                raise CommandError(
                    '%s: %r must be a string - nothing applied.'
                    % (label, key))
        role = entry['role'].strip()
        if role not in models.Role.values:
            # The bad value is NOT echoed - a swapped field could put a
            # password in the role slot, and this lands in a deploy log.
            raise CommandError(
                '%s names an unknown role (valid: %s) - nothing applied.'
                % (label, ', '.join(models.Role.values)))
        username = entry['username'].strip()
        if username in seen:
            raise CommandError(
                'username %r appears more than once - ambiguous, '
                'nothing applied.' % username)
        seen.add(username)
    return payload


class Command(BaseCommand):
    help = ('Create-or-update the real login accounts from the '
            'CONCORD_BOOTSTRAP_USERS env var (JSON list). NO-OP when the '
            'var is absent; the whole payload validates before any write.')

    def add_arguments(self, parser):
        parser.add_argument(
            '--force', action='store_true',
            help='Reset the password of a real account that already exists. '
                 'Without this (or %s=1) such a run REFUSES.' % FORCE_ENV_VAR)

    def handle(self, *args, **options):
        # AUD-P6-006 (s107 follow-on 51): say WHICH database before
        # anything else, dry-run included - a dry-run against the
        # wrong one is still wrong.
        db_target.print_banner(self.stdout.write)
        raw = os.environ.get(ENV_VAR, '').strip()
        if not raw:
            self.stdout.write(
                '%s not set - no-op, no user touched.' % ENV_VAR)
            return

        entries = _parse_entries(raw)

        # THE BELT (AUD-F4-002). This command is on the BOOT PATH: it runs
        # on every wake, and the s68 incident was a wake with the variable
        # still set, which reset all five real passwords at once. Creating
        # accounts stays free; RESETTING one that already exists is the act
        # that has to be meant.
        forced = bool(options.get('force')) or bool(
            os.environ.get(FORCE_ENV_VAR, '').strip())
        at_risk = existing_real_accounts(entries)
        if at_risk and not forced:
            raise CommandError(
                'REFUSED: %d account(s) in this payload already exist and '
                'are not demo logins - %s. Applying it would RESET their '
                'passwords, which is what happened on the 2026-08-05 wake '
                'when %s was left set in the dashboard. Nothing has been '
                'written. If the reset IS meant: re-run with --force, or '
                'set %s=1 alongside the payload. If it is NOT meant (the '
                'usual case): DELETE %s from the environment - that is the '
                'runbook step, and this refusal is what tells you it was '
                'missed.'
                % (len(at_risk), ', '.join(at_risk), ENV_VAR,
                   FORCE_ENV_VAR, ENV_VAR))
        if at_risk:
            self.stdout.write(self.style.WARNING(
                'FORCED: resetting the password of %d existing account(s): '
                '%s' % (len(at_risk), ', '.join(at_risk))))

        created = updated = 0
        with transaction.atomic():
            for entry in entries:
                username = entry['username'].strip()
                user = models.User.objects.filter(username=username).first()
                if user is None:
                    before = {'username': username, 'exists': False,
                              'role': None, 'is_active': None}
                    user = models.User(username=username)
                    created += 1
                else:
                    before = {'username': username, 'exists': True,
                              'role': user.role,
                              'is_active': user.is_active}
                    updated += 1
                user.role = entry['role'].strip()
                user.first_name = entry.get('first_name', user.first_name or '')
                user.last_name = entry.get('last_name', user.last_name or '')
                user.email = entry.get('email', user.email or '')
                user.is_active = True
                user.set_password(entry['password'])
                user.save()
                models.AuditLog.objects.create(
                    actor=None, action='user_bootstrapped',
                    entity_type='User', entity_id=str(user.pk),
                    before_values=before,
                    after_values={'username': username, 'exists': True,
                                  'role': user.role, 'is_active': True,
                                  'password_set': True,
                                  # Whether this reset had to be forced past
                                  # the belt is part of what happened.
                                  'forced': bool(forced and username
                                                 in at_risk)})
        self.stdout.write(self.style.SUCCESS(
            'bootstrap_users: %d created, %d updated (%d total). Remove '
            '%s from the environment now - it holds credentials.'
            % (created, updated, created + updated, ENV_VAR)))
