"""U-5 (omnibus): Partner master read services + the role gates its write
endpoints enforce. The Partners screen (spec screen 10) reads the partner
directory + alias mappings + effective-dated slab provenance; the write side
(alias add/remove, slab assignment) is role-gated here so the server is the
single enforcement point and the UI merely mirrors it.

Read-only helpers here compute NO money and change NO rating. The slab
resolution is surfaced verbatim from partner_slabs.slab_for - an UNRESOLVED
slab shows its exact reason (NO SILENT WRONG PAYOUT: never a borrowed slab).
Real partners are NOT assigned this sprint (synthetic/dev fixtures only - the
Partner Data sheet + the SAAS-at-0% disposition are still owed).
"""
from datetime import date

from core import models, normalize, partner_slabs

# ---------------------------------------------------------------------------
# Single-source role gates (server-enforced; the frontend nav/actions MIRROR
# these, the server re-enforces every write - a wrong role is a LOUD 403).
#   - alias management is data-cleaning        -> Operations / Finance / Admin
#   - slab assignment steers WHICH grid rates  -> Finance / Admin (tighter)
# ---------------------------------------------------------------------------
PARTNER_EDIT_ROLES = (models.Role.OPERATIONS, models.Role.FINANCE,
                      models.Role.ADMIN)
SLAB_ASSIGN_ROLES = (models.Role.FINANCE, models.Role.ADMIN)


def can_edit_partners(user):
    """True if `user` may add/remove partner aliases."""
    return bool(getattr(user, 'is_authenticated', False)
                and getattr(user, 'role', None) in PARTNER_EDIT_ROLES)


def can_assign_slab(user):
    """True if `user` may assign a partner slab (rating-config sensitive)."""
    return bool(getattr(user, 'is_authenticated', False)
                and getattr(user, 'role', None) in SLAB_ASSIGN_ROLES)


def slab_provenance(partner, as_of=None):
    """The partner's slab resolution as of `as_of` (default today) as a plain
    dict: the resolved slab + its SOURCE (assignment vs legacy FK) + the exact
    reason when it does NOT resolve. Surfaced verbatim to the UI so a partner
    with no usable slab reads a clear reason, never a silently borrowed one."""
    on = as_of or date.today()
    res = partner_slabs.slab_for(partner, on)
    return {
        'slab_code': res.slab.code if res.slab else None,
        'slab_label': res.slab.label if res.slab else None,
        'source': res.source,
        'reason': res.reason,
        'as_of': str(on),
    }


# ---------------------------------------------------------------------------
# Write services (U-5 increment 3). Alias add/remove is audited here (the
# AuditLog row IS the version history - U-2 pattern); slab assignment goes
# through partner_slabs.assign_slab (already audited). GAP-S2f (mirrors
# GAP-S1f): reject at ENTRY an alias whose normalised key collides with a
# canonical partner name or an existing alias - resolve_partner matches the
# canonical key FIRST, so such an alias would be dead/ambiguous. A typo must
# fail LOUDLY here, never silently never-match (or worse, mis-route) at import.
# ---------------------------------------------------------------------------

def add_alias(partner, raw_name, actor=None):
    """Add one raw-spelling alias for `partner`, audited. Raises ValueError
    (surfaced as a LOUD 400) on an empty or COLLIDING spelling."""
    raw = (raw_name or '').strip()
    if not raw:
        raise ValueError('An alias spelling is required.')
    key = normalize.normalize_name(raw)
    if not key:
        raise ValueError('That spelling normalises to an empty key - it cannot '
                         'be an alias.')
    # GAP-S2f (a): collides with a canonical partner name (which wins at resolve).
    canon = models.Partner.objects.filter(normalized_key=key).first()
    if canon is not None:
        raise ValueError(
            'That spelling already resolves to the canonical partner %r - a '
            'duplicate alias would be dead (the canonical name matches first) '
            'or ambiguous. Aliases are only for DIFFERENT spellings.'
            % canon.name)
    # GAP-S2f (b): collides with an existing alias (DB-unique; surfaced cleanly).
    existing = (models.PartnerAlias.objects.filter(normalized_key=key)
                .select_related('partner').first())
    if existing is not None:
        raise ValueError('That spelling is already an alias of %r.'
                         % existing.partner.name)
    alias = models.PartnerAlias.objects.create(partner=partner, raw_name=raw)
    models.AuditLog.objects.create(
        actor=actor, action='partner_alias_added',
        entity_type='PartnerAlias', entity_id=str(alias.pk),
        before_values=None,
        after_values={'partner_id': partner.pk, 'partner': partner.name,
                      'raw_name': raw, 'normalized_key': key})
    return alias


def remove_alias(alias, actor=None):
    """Remove an alias, audited (the before-snapshot in the AuditLog IS the
    history, so removal is honest + reversible by re-adding - no orphan
    soft-archived row blocks a future re-add). Returns the deleted pk."""
    before = {'partner_id': alias.partner_id, 'partner': alias.partner.name,
              'raw_name': alias.raw_name, 'normalized_key': alias.normalized_key}
    pk = alias.pk
    alias.delete()
    models.AuditLog.objects.create(
        actor=actor, action='partner_alias_removed',
        entity_type='PartnerAlias', entity_id=str(pk),
        before_values=before, after_values=None)
    return pk
