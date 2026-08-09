"""Master-onboarding insurer write services + the role gate their endpoints
enforce (docs/SPRINT_MASTER_ONBOARDING_PLAN.md tasks 1 + 1b).

Context: the s57 hosted-demo diagnosis proved a real book's rows are HELD
because the masters do not know the spellings, and the held-row reason
instructs "add it to the insurer master or an alias" - which had NO route.
These two audited, human-triggered writes are that route:

  add_alias()       map a raw inbound spelling to an EXISTING insurer -
                    the same class of act as a partner alias (data
                    cleaning), mirroring partners.add_alias exactly
                    (GAP-S2f collision discipline included).
  remove_alias()    UNmap one (W-4, s71). It existed on the partner side
                    from the start and never here, so a wrong insurer alias
                    was unfixable anywhere in the product - see the function.
  create_insurer()  create a canonical insurer. This deliberately does NOT
                    overturn the DR-1b "no write route ON PURPOSE" ban on
                    PICKER AUTO-creation (views.py InsurerListView): an
                    unknown spelling in a picker is still HELD, never
                    silently minted. What is added is an explicit, audited
                    decision by a permitted human. Fail-safe by
                    construction: a new insurer has no grid rows, so its
                    policies HOLD at rate resolution - creating an insurer
                    can never mint a rate (NO SILENT WRONG PAYOUT).

Seams: (a) untouched - nothing here computes money and engine.py is never
imported. (b) nothing sent. (c) writes are synthetic/dev until the real
onboarding step, which is separately signed off.
"""
from core import models, normalize

# ---------------------------------------------------------------------------
# Single-source role gate (server-enforced; users.permission_matrix and the
# UI MIRROR it - a wrong role is a LOUD 403 at the view, before any write).
# Insurer alias mapping / creation is data-cleaning of the same sensitivity
# tier as partner alias editing: Operations / Finance / Admin
# (partners.PARTNER_EDIT_ROLES peer - the operational-write tier).
# ---------------------------------------------------------------------------
INSURER_EDIT_ROLES = (models.Role.OPERATIONS, models.Role.FINANCE,
                      models.Role.ADMIN)


def can_edit_insurers(user):
    """True if `user` may add an insurer or map an insurer alias."""
    return bool(getattr(user, 'is_authenticated', False)
                and getattr(user, 'role', None) in INSURER_EDIT_ROLES)


def _collision(key):
    """The existing Insurer or InsurerAlias a normalised key would collide
    with, as a LOUD ValueError - or None. Checks INACTIVE insurers too: an
    alias/insurer whose key shadows a retired canonical spelling would
    silently re-route that spelling's history to a different insurer."""
    canon = models.Insurer.objects.filter(normalized_key=key).first()
    if canon is not None:
        return ValueError(
            'That spelling already matches the canonical insurer %r%s - a '
            'duplicate would be dead (the canonical name matches first) or '
            'ambiguous.' % (canon.canonical_name,
                            '' if canon.is_active else ' (inactive)'))
    existing = (models.InsurerAlias.objects.filter(normalized_key=key)
                .select_related('insurer').first())
    if existing is not None:
        return ValueError('That spelling is already an alias of %r.'
                          % existing.insurer.canonical_name)
    return None


def add_alias(insurer, raw_name, actor=None):
    """Add one raw-spelling alias for `insurer`, audited. Raises ValueError
    (surfaced as a LOUD 400) on an empty, colliding, or dead-on-arrival
    spelling - mirrors partners.add_alias (GAP-S2f)."""
    raw = (raw_name or '').strip()
    if not raw:
        raise ValueError('An alias spelling is required.')
    key = normalize.normalize_name(raw)
    if not key:
        raise ValueError('That spelling normalises to an empty key - it '
                         'cannot be an alias.')
    if not insurer.is_active:
        # resolve_insurer refuses an alias whose target is inactive, so this
        # alias would silently never match - LOUD at entry instead.
        raise ValueError(
            'Insurer %r is inactive - an alias to it would never resolve. '
            'Reactivate the insurer first.' % insurer.canonical_name)
    err = _collision(key)
    if err is not None:
        raise err
    alias = models.InsurerAlias.objects.create(insurer=insurer, raw_name=raw)
    models.AuditLog.objects.create(
        actor=actor, action='insurer_alias_added',
        entity_type='InsurerAlias', entity_id=str(alias.pk),
        before_values=None,
        after_values={'insurer_id': insurer.pk,
                      'insurer': insurer.canonical_name,
                      'raw_name': raw, 'normalized_key': key})
    return alias


def remove_alias(alias, actor=None):
    """Remove an insurer alias, audited. Returns the deleted pk.

    W-4 (s71): the partner side has had this since U-5; insurers had only
    add_alias, so A WRONG INSURER ALIAS COULD NOT BE UNDONE ANYWHERE IN THE
    PRODUCT - not by API, not by screen, and not by /admin/ (bootstrap_users
    never grants is_staff). With ~25 insurer spellings to map by hand under
    time pressure, a wrong one is a live possibility, and it silently routes
    every policy carrying that spelling to another insurer's rates.

    Mirrors partners.remove_alias exactly: the before-snapshot in the
    AuditLog IS the history, so removal is honest and reversible by
    re-adding, with no orphan soft-archived row blocking a future re-add."""
    before = {'insurer_id': alias.insurer_id,
              'insurer': alias.insurer.canonical_name,
              'raw_name': alias.raw_name,
              'normalized_key': alias.normalized_key}
    pk = alias.pk
    alias.delete()
    models.AuditLog.objects.create(
        actor=actor, action='insurer_alias_removed',
        entity_type='InsurerAlias', entity_id=str(pk),
        before_values=before, after_values=None)
    return pk


def create_insurer(canonical_name, actor=None):
    """Create a canonical insurer, audited. Raises ValueError (a LOUD 400)
    on an empty name or a collision with an existing canonical name (active
    OR inactive) or an existing alias. Never touches a grid: the new insurer
    has no RateGrid rows, so its policies HOLD at rate resolution until
    finance uploads rates - creating an insurer can never mint a rate."""
    name = (canonical_name or '').strip()
    if not name:
        raise ValueError('An insurer name is required.')
    key = normalize.normalize_name(name)
    if not key:
        raise ValueError('That name normalises to an empty key - it cannot '
                         'be an insurer name.')
    err = _collision(key)
    if err is not None:
        raise err
    insurer = models.Insurer.objects.create(canonical_name=name)
    models.AuditLog.objects.create(
        actor=actor, action='insurer_created',
        entity_type='Insurer', entity_id=str(insurer.pk),
        before_values=None,
        after_values={'canonical_name': name, 'normalized_key': key,
                      'is_active': True})
    return insurer
