// The 13 shell destinations. LOOK (rail short caption, grouping, icon) comes
// from the design; CONTENT (which items exist, their real names, routes, and
// breadcrumb group) comes from docs/UI_STRUCTURE.md "Global shell". Only Rate
// Grids is built this sprint; the rest render an honest placeholder.
import type { NavIconName } from './icons';

export type NavGroupName = 'Workspace' | 'Outputs' | 'Configure';

export interface NavItem {
  key: NavIconName;
  railLabel: string;   // narrow-rail caption (design LOOK)
  title: string;       // page title / breadcrumb leaf (spec CONTENT)
  group: NavGroupName; // breadcrumb group (spec CONTENT)
  route: string;
  built: boolean;      // false -> honest "not yet built" placeholder
}

export interface NavGroup {
  caption: string;     // rail group caption (design LOOK: WORKSPACE/OUT/CONFIG)
  items: NavItem[];
}

export const NAV_GROUPS: NavGroup[] = [
  {
    caption: 'WORKSPACE',
    items: [
      { key: 'dashboard', railLabel: 'Dashboard', title: 'Dashboard', group: 'Workspace', route: '/dashboard', built: false },
      { key: 'closure', railLabel: 'Closure', title: 'Business Closure', group: 'Workspace', route: '/closure', built: false },
      { key: 'payout', railLabel: 'Payout', title: 'Master Payout', group: 'Workspace', route: '/payout', built: false },
      { key: 'reconcile', railLabel: 'Reconcile', title: 'Reconciliation', group: 'Workspace', route: '/reconcile', built: false },
      { key: 'approvals', railLabel: 'Approvals', title: 'Approvals', group: 'Workspace', route: '/approvals', built: false },
    ],
  },
  {
    caption: 'OUT',
    items: [
      { key: 'reports', railLabel: 'Reports', title: 'Reports & MIS', group: 'Outputs', route: '/reports', built: false },
      { key: 'invoices', railLabel: 'Invoices', title: 'Invoices', group: 'Outputs', route: '/invoices', built: false },
      { key: 'alerts', railLabel: 'Alerts', title: 'Notifications', group: 'Outputs', route: '/notifications', built: false },
    ],
  },
  {
    caption: 'CONFIG',
    items: [
      { key: 'grids', railLabel: 'Grids', title: 'Rate Grids', group: 'Configure', route: '/rate-grids', built: true },
      { key: 'partners', railLabel: 'Partners', title: 'Partners', group: 'Configure', route: '/partners', built: false },
      { key: 'config', railLabel: 'Config', title: 'Calculation Config', group: 'Configure', route: '/calc-config', built: false },
      { key: 'users', railLabel: 'Users', title: 'Users & Roles', group: 'Configure', route: '/users', built: false },
      { key: 'audit', railLabel: 'Audit', title: 'Audit Log', group: 'Configure', route: '/audit', built: false },
    ],
  },
];

export const NAV_ITEMS: NavItem[] = NAV_GROUPS.flatMap((g) => g.items);
