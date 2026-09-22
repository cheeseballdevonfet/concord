"""PARTNER-PORTAL-1 (s110, Tanish's demo feedback; his GO 2026-09-22): the
two-surface permission split.

THE RULE. Every endpoint is INTERNAL unless it explicitly declares itself a
portal surface. A partner's login must never see another partner's data or
any internal workspace, so the split is enforced at ONE choke point - the
DRF project default - not by remembering to gate each view:

  * InternalSurface (the DEFAULT_PERMISSION_CLASSES entry): authenticated
    AND not a portal account. A PARTNER-linked account is refused here
    WHATEVER its role says - the belt against a mis-set role handing an
    outside account the internal workspace.
  * PortalSurface (declared per portal view): a Role.PARTNER account LINKED
    to its Partner. An unlinked partner login can reach nothing.

The only views outside the split are the ones that must serve both sides of
the login boundary: /health/ (AllowAny), /auth/me/ + /auth/login/ (AllowAny
- the SPA boots on them) and /auth/logout/ (IsAuthenticated). The route
sweep in tests_portal walks EVERY registered API route as a partner account
and proves the refusal, so a new internal view is covered the day it is
added and cannot silently opt out.
"""
from rest_framework.permissions import BasePermission

from core import models

# Single source: which role(s) are portal logins. users.permission_matrix
# derives its portal row from this; the frontend routes by the same role
# value the server sends (the server stays the enforcement point).
PORTAL_ROLES = (models.Role.PARTNER,)


def is_portal_account(user):
    """True for any account that belongs to the partner side of the fence:
    the PARTNER role, or ANY account linked to a Partner (the belt)."""
    return bool(getattr(user, 'is_authenticated', False)
                and (getattr(user, 'role', None) in PORTAL_ROLES
                     or getattr(user, 'partner_id', None) is not None))


class InternalSurface(BasePermission):
    """The project default: signed in AND not a portal account."""
    message = ('This is an internal BeyondSure surface. A partner portal '
               'account can only use the partner portal.')

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated
                    and not is_portal_account(user))


class PortalSurface(BasePermission):
    """A partner-portal endpoint: Role.PARTNER, linked to its Partner."""
    message = ('The partner portal is for linked partner accounts. Ask '
               'BeyondSure to link your login to your partner record.')

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated
                    and getattr(user, 'role', None) == models.Role.PARTNER
                    and getattr(user, 'partner_id', None) is not None)
