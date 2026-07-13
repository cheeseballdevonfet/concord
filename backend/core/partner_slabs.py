"""S-6 (pre-bless groundwork): effective-dated partner slab assignment.

Pinned in writing (finance 1.1, 2026-07-11, approved 2026-07-13): partner
types are DYNAMIC - more slabs may come and a partner can move between the
70 and 85 slabs - so WHICH slab a partner reads is effective-dated DATA
(PartnerSlabAssignment), not a static enum.

Precedence (the band-authoritative-over-raw-attribute precedent from the
D2 resolver): when a partner has ANY active assignment rows, those rows
are AUTHORITATIVE for EVERY as_of date - a partner in the dated world with
no row effective on-or-before as_of resolves to None (the caller HOLDs),
NEVER falls back to the legacy FK (that would silently rate a February
policy against a March slab decision). The Partner.partner_slab FK remains
the legacy pointer only for partners with no assignment rows at all.

REAL partners are NOT assigned this sprint (the Partner Data sheet + the
SAAS-at-0% 0/70/85 disposition are still owed - WORKLOG section 5);
synthetic fixtures only. Assignments are audited via AuditLog.
"""
from collections import namedtuple

from django.db import transaction

from core import models

SlabResolution = namedtuple('SlabResolution', 'slab source reason')

SOURCE_ASSIGNMENT = 'ASSIGNMENT'
SOURCE_LEGACY_FK = 'LEGACY_FK'


def slab_for(partner, as_of):
    """Resolve WHICH slab `partner` reads at `as_of`.

    Returns SlabResolution(slab, source, reason): slab is a PartnerSlab or
    None; when None the reason says exactly why (the caller HOLDs, VERSION
    category - never borrows a slab)."""
    assignments = partner.slab_assignments.filter(is_archived=False)
    if assignments.exists():
        if as_of is None:
            return SlabResolution(None, SOURCE_ASSIGNMENT, (
                'partner %s has effective-dated slab assignments but no '
                'as_of date to pick one' % partner.pk))
        row = (assignments.filter(effective_month__lte=as_of)
               .order_by('-effective_month').first())
        if row is None:
            return SlabResolution(None, SOURCE_ASSIGNMENT, (
                'partner %s has effective-dated slab assignments but NONE '
                'effective on-or-before %s - the legacy FK is deliberately '
                'NOT used once the partner is in the dated world (never '
                'rate against a slab decision from a later month)'
                % (partner.pk, as_of)))
        return SlabResolution(row.slab, SOURCE_ASSIGNMENT, '')
    if partner.partner_slab is not None:
        return SlabResolution(partner.partner_slab, SOURCE_LEGACY_FK, '')
    return SlabResolution(None, SOURCE_LEGACY_FK, (
        'Partner %s has no partner slab assigned (no assignment rows, no '
        'legacy FK) - cannot pick WHICH grid to read (never borrow '
        'another slab\'s grid).' % partner.pk))


@transaction.atomic
def assign_slab(partner, slab, effective_month, actor=None, note=''):
    """Create one audited, effective-dated assignment. Refuses a retired
    slab LOUDLY (assigning one would park every resolve on a dead slab);
    first-of-month + the one-active-row-per-month key are enforced by the
    model. Moving a partner = calling this with a new month; corrections =
    archive the wrong row + reinsert (never edit in place)."""
    if not slab.is_active:
        raise ValueError(
            'slab %s is deactivated - refusing to assign it (reactivate '
            'the slab or pick an active one)' % slab.code)
    row = models.PartnerSlabAssignment.objects.create(
        partner=partner, slab=slab, effective_month=effective_month,
        note=note)
    models.AuditLog.objects.create(
        actor=actor, action='PARTNER_SLAB_ASSIGNED',
        entity_type='PartnerSlabAssignment', entity_id=str(row.pk),
        before_values=None,
        after_values={'partner_id': partner.pk, 'partner': partner.name,
                      'slab': slab.code,
                      'effective_month': str(effective_month),
                      'note': note})
    return row
