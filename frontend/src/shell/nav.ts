// The 16 shell destinations. LOOK (rail short caption, grouping, icon) comes
// from the design; CONTENT (which items exist, their real names, routes, and
// breadcrumb group) comes from docs/UI_STRUCTURE.md "Global shell". Only Rate
// Grids is built this sprint; the rest render an honest placeholder.
import type { Role } from '../api/types';
import type { NavIconName } from './icons';

export type NavGroupName = 'Workspace' | 'Outputs' | 'Configure';

export interface NavItem {
  key: NavIconName;
  railLabel: string;   // narrow-rail caption (design LOOK)
  title: string;       // page title / breadcrumb leaf (spec CONTENT)
  group: NavGroupName; // breadcrumb group (spec CONTENT)
  route: string;
  built: boolean;      // false -> honest "not yet built" placeholder
  roles?: Role[];      // undefined -> every authenticated role; else these only
                       // (a UI mirror of a server-side gate; the server is the
                       // enforcement point). Audit Log = Admin/Finance only.
}

export interface NavGroup {
  caption: string;     // rail group caption (design LOOK: WORKSPACE/OUT/CONFIG)
  items: NavItem[];
}

export const NAV_GROUPS: NavGroup[] = [
  {
    caption: 'WORKSPACE',
    items: [
      { key: 'dashboard', railLabel: 'Dashboard', title: 'Dashboard', group: 'Workspace', route: '/dashboard', built: true },
      { key: 'closure', railLabel: 'Closure', title: 'Business Closure', group: 'Workspace', route: '/closure', built: true },
      { key: 'payout', railLabel: 'Payout', title: 'Master Payout', group: 'Workspace', route: '/payout', built: true },
      { key: 'reconcile', railLabel: 'Reconcile', title: 'Reconciliation', group: 'Workspace', route: '/reconcile', built: true },
      { key: 'approvals', railLabel: 'Approvals', title: 'Approvals', group: 'Workspace', route: '/approvals', built: true },
    ],
  },
  {
    caption: 'OUT',
    items: [
      { key: 'reports', railLabel: 'Reports', title: 'Reports & MIS', group: 'Outputs', route: '/reports', built: true },
      { key: 'invoices', railLabel: 'Invoices', title: 'Invoices', group: 'Outputs', route: '/invoices', built: true },
      // REL-1: directly after Invoices - a release becomes a line on the
      // partner's next payout, which is generated and staged there. Open to
      // every role; the release itself is a per-ACTION gate (Finance/Admin)
      // the server enforces.
      { key: 'holds', railLabel: 'Holds', title: 'Renewal holds', group: 'Outputs', route: '/renewal-holds', built: true },
      // E5: the downstream companion to Invoices (a batch is generated there,
      // then settled + recorded here), so it sits directly after it. Open to
      // every role - the write gate is per-ACTION (Finance/Admin), not
      // per-screen, and the server is the enforcement point.
      { key: 'ledger', railLabel: 'Ledger', title: 'Payment Ledger', group: 'Outputs', route: '/ledger', built: true },
      // ADJ-1: the third companion - an adjustment is the one payable not
      // born from a policy, so it sits after Ledger, not among the grids.
      // Open to every role; raise / sign / archive are per-ACTION gates the
      // server enforces (the ledger precedent).
      { key: 'adjust', railLabel: 'Adjust', title: 'Partner Adjustments', group: 'Outputs', route: '/adjustments', built: true },
      { key: 'alerts', railLabel: 'Alerts', title: 'Notifications', group: 'Outputs', route: '/notifications', built: true },
    ],
  },
  {
    caption: 'CONFIG',
    items: [
      { key: 'grids', railLabel: 'Grids', title: 'Rate Grids', group: 'Configure', route: '/rate-grids', built: true },
      // OPERABILITY-1 slice C (OPS-C): the staged month load, directly after
      // the read-only catalog it feeds. Open to every role - the write gates
      // are per-ACTION (server-sent flags; the server enforces).
      { key: 'loads', railLabel: 'Loads', title: 'Grid Loads', group: 'Configure', route: '/grid-loads', built: true },
      { key: 'mismaps', railLabel: 'MIS Maps', title: 'MIS Mappings', group: 'Configure', route: '/mis-mappings', built: true },
      { key: 'vendors', railLabel: 'Vendor Sync', title: 'Vendor Sync', group: 'Configure', route: '/vendor-sync', built: true },
      // GRID-API-1: the commission estimate the Beyond platform reads. Open
      // to every internal role (read-only); the Keys tab is Admin only and
      // the server enforces it.
      { key: 'gridapi', railLabel: 'Grid API', title: 'Grid API', group: 'Configure', route: '/grid-api', built: true },
      { key: 'partners', railLabel: 'Partners', title: 'Partners', group: 'Configure', route: '/partners', built: true },
      // HIER-1: a partner's own team and the split of its commission down
      // it, directly after the partner master it hangs off. Open to every
      // internal role (read-only); every write is a per-ACTION gate the
      // server enforces (Operations / Admin; an Admin approves).
      { key: 'teamsplit', railLabel: 'Team Split', title: 'Team Split', group: 'Configure', route: '/team-split', built: true },
      // VOLUME-GRIDS-1: each volume partner's month and the slab its grid is
      // read at. Open to every internal role (read-only); setting a value is
      // Finance / Admin and the server enforces it.
      { key: 'volumeslabs', railLabel: 'Volume Slabs', title: 'Volume Slabs', group: 'Configure', route: '/volume-slabs', built: true },
      { key: 'config', railLabel: 'Config', title: 'Calculation Config', group: 'Configure', route: '/calc-config', built: true },
      { key: 'users', railLabel: 'Users', title: 'Users & Roles', group: 'Configure', route: '/users', built: true, roles: ['ADMIN'] },
      { key: 'audit', railLabel: 'Audit', title: 'Audit Log', group: 'Configure', route: '/audit', built: true, roles: ['ADMIN', 'FINANCE'] },
    ],
  },
];

export const NAV_ITEMS: NavItem[] = NAV_GROUPS.flatMap((g) => g.items);

/** Whether `role` may see `item` in the nav. An item with no `roles` is visible
 *  to every authenticated role; a role-gated item shows only for a listed role.
 *  This mirrors the server gate (e.g. audit.can_view = Admin/Finance) - the
 *  server re-enforces, so a stale UI can never actually reach a gated screen. */
export function visibleToRole(item: NavItem, role: Role | null): boolean {
  return !item.roles || (role !== null && item.roles.includes(role));
}
