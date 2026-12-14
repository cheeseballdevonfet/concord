// Icons are inline stroked SVG (1.5 width, currentColor) transcribed VERBATIM
// from the design prototypes' rail - same 17-on-a-17 grid. No icon font.
import type { ReactNode } from 'react';

export type NavIconName =
  | 'dashboard' | 'closure' | 'payout' | 'reconcile' | 'approvals'
  | 'reports' | 'invoices' | 'holds' | 'ledger' | 'adjust' | 'alerts'
  | 'grids' | 'loads' | 'mismaps' | 'vendors' | 'gridapi' | 'partners' | 'teamsplit' | 'volumeslabs'
  | 'config' | 'users'
  | 'audit';

const NAV_PATHS: Record<NavIconName, ReactNode> = {
  dashboard: (
    <>
      <rect x="2.5" y="2.5" width="5" height="5" rx="1" />
      <rect x="9.5" y="2.5" width="5" height="5" rx="1" />
      <rect x="2.5" y="9.5" width="5" height="5" rx="1" />
      <rect x="9.5" y="9.5" width="5" height="5" rx="1" />
    </>
  ),
  closure: (
    <>
      <path d="M8.5 2v6.5m0 0 2.5-2.5m-2.5 2.5L6 6" />
      <path d="M3 10.5V13a1 1 0 0 0 1 1h9a1 1 0 0 0 1-1v-2.5" />
    </>
  ),
  payout: (
    <>
      <rect x="2.5" y="3" width="12" height="11" rx="1.5" />
      <path d="M2.5 6.8h12M6.5 6.8V14" />
    </>
  ),
  reconcile: (
    <>
      <path d="M4 6.2h7l-2-2" />
      <path d="M13 10.8H6l2 2" />
    </>
  ),
  approvals: (
    <>
      <circle cx="8.5" cy="8.5" r="6" />
      <path d="m6 8.5 1.8 1.8L11 7" />
    </>
  ),
  reports: <path d="M3 14V8m3.5 6V4M10 14V9m3.5 5V6" />,
  invoices: (
    <>
      <path d="M4.5 2.5h5l3 3V14a.5.5 0 0 1-.5.5h-7A.5.5 0 0 1 4 14V3a.5.5 0 0 1 .5-.5z" />
      <path d="M9.5 2.5V5.5h3" />
    </>
  ),
  // REL-1 renewal holds: a figure split down the middle, one half ruled -
  // the half that is held. Same 17-on-a-17 grid and stroke as the set.
  holds: (
    <>
      <circle cx="8.5" cy="8.5" r="6" />
      <path d="M8.5 2.5v12" />
      <path d="M10.6 6h2.2M10.6 8.5h3M10.6 11h2.2" />
    </>
  ),
  // E5 ledger: a bound book of settled entries - ruled lines behind a spine,
  // on the same 17-on-a-17 grid as the rest of the rail set.
  ledger: (
    <>
      <path d="M3.5 2.5h9a.5.5 0 0 1 .5.5v11a.5.5 0 0 1-.5.5h-9A1.5 1.5 0 0 1 2.5 13V4a1.5 1.5 0 0 1 1-1.5z" />
      <path d="M2.5 12.5h10.5" />
      <path d="M5.5 5.5h5M5.5 8h5" />
    </>
  ),
  adjust: (
    <>
      <rect x="2.5" y="2.5" width="12" height="12" rx="1.5" />
      <path d="M5.5 6.4h6M8.5 3.4v6" />
      <path d="M5.5 12h6" />
    </>
  ),
  alerts: (
    <>
      <path d="M8.5 3a3.5 3.5 0 0 0-3.5 3.5c0 3.5-1.3 4.5-1.3 4.5h9.6S11 10 11 6.5A3.5 3.5 0 0 0 8.5 3z" />
      <path d="M7.3 13a1.3 1.3 0 0 0 2.4 0" />
    </>
  ),
  grids: (
    <>
      <rect x="2.5" y="2.5" width="12" height="12" rx="1.5" />
      <path d="M2.5 6.5h12M2.5 10.5h12M6.5 2.5v12" />
    </>
  ),
  // OPS-C: a book going UP into the tray (the month load) - the mirror of
  // the vendors' inbound tray, same 17-grid stroke language.
  loads: (
    <>
      <rect x="2.5" y="9.5" width="12" height="5" rx="1.4" />
      <path d="M8.5 9.5v-7m0 0 2.2 2.2M8.5 2.5 6.3 4.7" />
    </>
  ),
  mismaps: (
    <>
      <path d="M2.5 4.5h4.5M2.5 8.5h4.5M2.5 12.5h4.5" />
      <path d="M10 8.5h4.5M12.5 6.5l2 2-2 2" />
    </>
  ),
  // DR-3b: an inbound tray (a payload arriving for staged review) - the
  // signed-off mockup's rail glyph, same 17-grid stroke language.
  vendors: (
    <>
      <rect x="2.5" y="6.5" width="12" height="8" rx="1.4" />
      <path d="M8.5 2v5m0 0 2-2m-2 2-2-2" />
    </>
  ),
  partners: (
    <>
      <circle cx="6" cy="6" r="2.2" />
      <path d="M2.5 13c0-2 1.5-3.2 3.5-3.2S9.5 11 9.5 13" />
      <path d="M11 4.5a2 2 0 0 1 0 4M12 12.6c0-1.4-.5-2.3-1.4-2.9" />
    </>
  ),
  config: (
    <>
      <path d="M3 5.5h5M12 5.5h2M3 11h2M9 11h5" />
      <circle cx="10" cy="5.5" r="1.5" />
      <circle cx="6.5" cy="11" r="1.5" />
    </>
  ),
  users: (
    <path d="M8.5 2.5 13 4.3v3.7c0 3.2-2 5.4-4.5 6.3C6 13.4 4 11.2 4 8V4.3z" />
  ),
  volumeslabs: (
    <>
      <path d="M2.5 14h12" />
      <path d="M3.5 14v-3h2.4v3M7.3 14V8h2.4v6M11.1 14V4.5h2.4V14" />
    </>
  ),
  teamsplit: (
    <>
      <circle cx="8.5" cy="3.8" r="1.6" />
      <circle cx="4" cy="12.4" r="1.6" />
      <circle cx="13" cy="12.4" r="1.6" />
      <path d="M8.5 5.4v2.4M4 10.8V7.8h9v3" />
    </>
  ),
  gridapi: (
    <>
      <path d="M6 4.5 2.8 8.5 6 12.5" />
      <path d="M11 4.5l3.2 4-3.2 4" />
      <path d="M9.6 3.5 7.4 13.5" />
    </>
  ),
  audit: (
    <>
      <circle cx="8.5" cy="8.5" r="6" />
      <path d="M8.5 5.2v3.3l2.2 1.3" />
    </>
  ),
};

export function NavIcon({ name }: { name: NavIconName }) {
  return (
    <svg
      width="17" height="17" viewBox="0 0 17 17" fill="none"
      stroke="currentColor" strokeWidth={1.5} strokeLinecap="round"
      strokeLinejoin="round" aria-hidden="true"
    >
      {NAV_PATHS[name]}
    </svg>
  );
}

export function SearchIcon() {
  return (
    <svg width="13" height="13" viewBox="0 0 13 13" fill="none"
      stroke="currentColor" strokeWidth={1.5} aria-hidden="true">
      <circle cx="5.5" cy="5.5" r="3.5" />
      <path d="M8.5 8.5 11.5 11.5" strokeLinecap="round" />
    </svg>
  );
}

/** Half-filled circle - the light/dark toggle glyph. */
export function ThemeIcon() {
  return (
    <svg width="15" height="15" viewBox="0 0 15 15" fill="none"
      stroke="currentColor" strokeWidth={1.3} aria-hidden="true">
      <circle cx="7.5" cy="7.5" r="5.3" />
      <path d="M7.5 2.2a5.3 5.3 0 0 1 0 10.6z" fill="currentColor" stroke="none" />
    </svg>
  );
}

export function ImportIcon() {
  return (
    <svg width="12" height="12" viewBox="0 0 15 15" fill="none"
      stroke="currentColor" strokeWidth={1.5} strokeLinecap="round"
      strokeLinejoin="round" aria-hidden="true">
      <path d="M7.5 10V3M4.8 5.7 7.5 3l2.7 2.7" />
      <path d="M2.5 10.5V12a.5.5 0 0 0 .5.5h9a.5.5 0 0 0 .5-.5v-1.5" />
    </svg>
  );
}

export function PlusIcon() {
  return (
    <svg width="12" height="12" viewBox="0 0 12 12" fill="none"
      stroke="currentColor" strokeWidth={1.8} strokeLinecap="round"
      aria-hidden="true">
      <path d="M6 2.4v7.2M2.4 6h7.2" />
    </svg>
  );
}
