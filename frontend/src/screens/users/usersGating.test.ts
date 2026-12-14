import { describe, expect, it } from 'vitest';
import type { UserRow } from '../../api/types';
import { activeAdminCount, guardsFor, isPrivilegedRole } from './usersGating';

function u(over: Partial<UserRow>): UserRow {
  return {
    id: 1, username: 'x', name: 'X', email: 'x@c.dev', role: 'VIEWER',
    role_label: 'Viewer', is_active: true, is_superuser: false, is_self: false,
    partner_id: null, partner_name: null, member_code: null,
    last_login: null, date_joined: null, ...over,
  };
}

describe('activeAdminCount', () => {
  it('counts only active admins and can exclude one', () => {
    const users = [
      u({ id: 1, role: 'ADMIN', is_active: true }),
      u({ id: 2, role: 'ADMIN', is_active: false }),  // inactive - not counted
      u({ id: 3, role: 'FINANCE', is_active: true }), // not admin
      u({ id: 4, role: 'ADMIN', is_active: true }),
    ];
    expect(activeAdminCount(users)).toBe(2);
    expect(activeAdminCount(users, 1)).toBe(1);   // exclude id 1
    expect(activeAdminCount(users, 3)).toBe(2);   // excluding a non-admin
  });
});

describe('guardsFor', () => {
  it('blocks every action on your own account', () => {
    const me = u({ id: 1, role: 'ADMIN', is_self: true });
    const g = guardsFor(me, [me, u({ id: 2, role: 'ADMIN' })]);
    expect(g.canToggleActive).toBe(false);
    expect(g.canChangeRole).toBe(false);
    expect(g.reason).toMatch(/your own account/i);
  });

  it('blocks deactivating / demoting the last active admin', () => {
    const lone = u({ id: 1, role: 'ADMIN', is_active: true, is_self: false });
    const g = guardsFor(lone, [lone, u({ id: 2, role: 'VIEWER' })]);
    expect(g.canToggleActive).toBe(false);
    expect(g.canChangeRole).toBe(false);
    expect(g.reason).toMatch(/last active admin/i);
  });

  it('allows acting on an admin when another active admin exists', () => {
    const a1 = u({ id: 1, role: 'ADMIN', is_active: true });
    const a2 = u({ id: 2, role: 'ADMIN', is_active: true });
    const g = guardsFor(a1, [a1, a2]);
    expect(g.canToggleActive).toBe(true);
    expect(g.canChangeRole).toBe(true);
    expect(g.reason).toBe('');
  });

  it('fixes the role of a team member login but lets it be switched off', () => {
    const m = u({ id: 7, role: 'MEMBER' });
    const g = guardsFor(m, [u({ id: 1, role: 'ADMIN' }), m]);
    expect(g.canChangeRole).toBe(false);
    expect(g.canToggleActive).toBe(true);
    expect(g.reason).toMatch(/Team Split/);
  });

  it('allows acting on non-admin users freely', () => {
    const viewer = u({ id: 9, role: 'VIEWER' });
    const g = guardsFor(viewer, [u({ id: 1, role: 'ADMIN' }), viewer]);
    expect(g.canToggleActive).toBe(true);
    expect(g.canChangeRole).toBe(true);
  });

  it('does not treat an inactive admin as the last active admin', () => {
    // An inactive admin is not "active" - reactivating it is unconstrained.
    const inactiveAdmin = u({ id: 5, role: 'ADMIN', is_active: false });
    const g = guardsFor(inactiveAdmin,
      [u({ id: 1, role: 'ADMIN', is_active: true }), inactiveAdmin]);
    expect(g.canToggleActive).toBe(true);
  });
});

describe('isPrivilegedRole', () => {
  it('flags admin and finance as privileged grants', () => {
    expect(isPrivilegedRole('ADMIN')).toBe(true);
    expect(isPrivilegedRole('FINANCE')).toBe(true);
    expect(isPrivilegedRole('OPERATIONS')).toBe(false);
    expect(isPrivilegedRole('VIEWER')).toBe(false);
  });
});
