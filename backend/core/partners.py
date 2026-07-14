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

from core import models, partner_slabs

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
