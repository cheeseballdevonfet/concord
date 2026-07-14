import type { Role, UserRow } from '../../api/types';

// Pure UI mirror of the backend/core/users.py write guards. The SERVER is the
// enforcement point (every write re-checks these and returns a LOUD 400 on a
// violation); this only decides whether to DISABLE an affordance + what reason
// to show, so a foot-gun never reaches the wire. Keep in step with users.py:
//   - an admin may not deactivate or change the role of THEIR OWN account;
//   - the LAST active admin may not be deactivated or demoted.

/** How many ACTIVE admins the directory holds (optionally excluding one id). */
export function activeAdminCount(users: UserRow[], excludeId?: number): number {
  return users.filter(
    (u) => u.role === 'ADMIN' && u.is_active && u.id !== excludeId,
  ).length;
}

export interface RowGuards {
  /** May the row's Active status be toggled (activate / deactivate)? */
  canToggleActive: boolean;
  /** May the row's role be reassigned? */
  canChangeRole: boolean;
  /** Why an action is blocked (for a tooltip); '' when nothing is blocked. */
  reason: string;
}

/** The guard verdict for one row given the full directory. `isLastActiveAdmin`
 *  = this row is the only remaining ACTIVE admin (so removing its admin-ness
 *  would leave the platform with no administrator). */
export function guardsFor(row: UserRow, users: UserRow[]): RowGuards {
  const isLastActiveAdmin =
    row.role === 'ADMIN' && row.is_active
    && activeAdminCount(users, row.id) === 0;

  if (row.is_self) {
    return {
      canToggleActive: false,
      canChangeRole: false,
      reason: 'You cannot change your own account - ask another admin.',
    };
  }
  if (isLastActiveAdmin) {
    return {
      canToggleActive: false,
      canChangeRole: false,
      reason:
        'The last active admin cannot be deactivated or demoted - promote '
        + 'another admin first.',
    };
  }
  return { canToggleActive: true, canChangeRole: true, reason: '' };
}

/** Roles whose GRANT hands a user money-moving / compliance authority - the
 *  confirm dialog calls this out so an escalation is never a quiet click. */
export function isPrivilegedRole(role: Role): boolean {
  return role === 'ADMIN' || role === 'FINANCE';
}
