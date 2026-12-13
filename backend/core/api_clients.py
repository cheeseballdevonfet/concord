"""GRID-API-1: the API keys of the outside systems that ask for estimates.

A key is made here, shown ONCE, and only its SHA-256 is kept - so a copy of
the database cannot be used to call the API. Creating and revoking are
Admin acts and both are audited. A revoked key never works again; a new one
is a new row.

Usage is counted per client per day (calls, and quotes by outcome). Nothing
else about a request is stored.
"""
import hashlib
import secrets

from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone

from core import models, quote_api

KEY_PREFIX = 'cq_'
PREFIX_SHOWN = 10
MAX_RATE_PER_MIN = 6000
ADMIN_ROLES = (models.Role.ADMIN,)


def can_admin(user):
    """Only Admin makes or revokes a key."""
    return bool(getattr(user, 'is_authenticated', False)
                and getattr(user, 'role', None) in ADMIN_ROLES)


def hash_key(key):
    return hashlib.sha256(key.encode('utf-8')).hexdigest()


def _clean_name(name):
    text = ' '.join(str(name or '').split())
    if not text:
        raise ValueError('Give the key a name, e.g. "Beyond platform".')
    if len(text) > 100:
        raise ValueError('The name is longer than 100 characters.')
    return text


def _clean_rate(value):
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError('The rate limit must be a whole number of calls '
                         'per minute.')
    if value < 1 or value > MAX_RATE_PER_MIN:
        raise ValueError('The rate limit must be between 1 and %d calls '
                         'per minute.' % MAX_RATE_PER_MIN)
    return value


def create(name, actor, rate_limit_per_min=120, include_detail=False):
    """(client, key). The key is returned HERE and nowhere else."""
    name = _clean_name(name)
    rate = _clean_rate(rate_limit_per_min)
    if not isinstance(include_detail, bool):
        raise ValueError('include_detail must be true or false.')
    if models.ApiClient.objects.filter(name__iexact=name).exists():
        raise ValueError('There is already a key named %r. Revoke it or '
                         'pick another name.' % name)
    key = KEY_PREFIX + secrets.token_urlsafe(32)
    with transaction.atomic():
        client = models.ApiClient.objects.create(
            name=name, key_prefix=key[:PREFIX_SHOWN],
            key_hash=hash_key(key), rate_limit_per_min=rate,
            include_detail=include_detail, created_by=actor)
        models.AuditLog.objects.create(
            actor=actor, action='api_client_created',
            entity_type='ApiClient', entity_id=str(client.pk),
            before_values=None,
            after_values={'name': name, 'key_prefix': client.key_prefix,
                          'rate_limit_per_min': rate,
                          'include_detail': include_detail})
    return client, key


def revoke(client, actor):
    """Turn a key off for good. Idempotent: a second revoke changes nothing
    and writes no second audit row."""
    if not client.is_active:
        return client
    with transaction.atomic():
        client.is_active = False
        client.revoked_by = actor
        client.revoked_at = timezone.now()
        client.save(update_fields=['is_active', 'revoked_by', 'revoked_at'])
        models.AuditLog.objects.create(
            actor=actor, action='api_client_revoked',
            entity_type='ApiClient', entity_id=str(client.pk),
            before_values={'is_active': True},
            after_values={'is_active': False, 'name': client.name})
    return client


def authenticate(key):
    """The ACTIVE client holding this key, or None."""
    if not isinstance(key, str):
        return None
    key = key.strip()
    if not key.startswith(KEY_PREFIX) or len(key) > 200:
        return None
    return models.ApiClient.objects.filter(
        key_hash=hash_key(key), is_active=True).first()


def record_usage(client, answers, day=None):
    """Add one call and its quotes to the client's counters for the day."""
    day = day or timezone.localdate()
    counts = {quote_api.OK: 0, quote_api.NOT_AVAILABLE: 0,
              quote_api.INVALID: 0}
    for answer in answers:
        status = answer.get('status')
        if status in counts:
            counts[status] += 1
    try:
        with transaction.atomic():
            models.ApiUsageDay.objects.get_or_create(client=client, day=day)
    except IntegrityError:
        pass                    # another call made the row first
    models.ApiUsageDay.objects.filter(client=client, day=day).update(
        calls=F('calls') + 1,
        quotes_ok=F('quotes_ok') + counts[quote_api.OK],
        quotes_not_available=(F('quotes_not_available')
                              + counts[quote_api.NOT_AVAILABLE]),
        quotes_invalid=F('quotes_invalid') + counts[quote_api.INVALID])


def _row(client, usage):
    today = timezone.localdate()
    days = usage.get(client.pk, [])
    total = {'calls': 0, 'quotes_ok': 0, 'quotes_not_available': 0,
             'quotes_invalid': 0}
    today_row = dict(total)
    for d in days:
        for field in total:
            total[field] += getattr(d, field)
            if d.day == today:
                today_row[field] = getattr(d, field)
    return {
        'id': client.pk,
        'name': client.name,
        'key_prefix': client.key_prefix,
        'is_active': client.is_active,
        'rate_limit_per_min': client.rate_limit_per_min,
        'include_detail': client.include_detail,
        'created_at': client.created_at.isoformat(),
        'created_by': (client.created_by.get_username()
                       if client.created_by_id else None),
        'revoked_at': (client.revoked_at.isoformat()
                       if client.revoked_at else None),
        'revoked_by': (client.revoked_by.get_username()
                       if client.revoked_by_id else None),
        'last_used': days[0].day.isoformat() if days else None,
        'today': today_row,
        'total': total,
    }


def list_rows():
    clients = list(models.ApiClient.objects
                   .select_related('created_by', 'revoked_by')
                   .order_by('-is_active', 'name'))
    usage = {}
    for day in (models.ApiUsageDay.objects
                .filter(client__in=clients).order_by('-day')):
        usage.setdefault(day.client_id, []).append(day)
    return [_row(c, usage) for c in clients]
