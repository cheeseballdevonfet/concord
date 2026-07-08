import { useLocation } from 'react-router-dom';
import { NAV_ITEMS } from '../shell/nav';

// Honest state for the 12 spec'd screens not built this sprint. NOT inert: it
// names the screen, states plainly that it is coming, and holds the design
// system. The rail routes here so nothing dead-links (UI_INVENTORY: "do not
// ship inert").
export function Placeholder() {
  const location = useLocation();
  const item = NAV_ITEMS.find((n) => location.pathname.startsWith(n.route));
  const title = item?.title ?? 'Screen';

  return (
    <div className="placeholder">
      <div className="placeholder-badge">NOT YET BUILT</div>
      <h2 className="placeholder-title">{title}</h2>
      <p className="placeholder-text">
        This screen is specified in the product plan and scheduled for a later
        sprint. The shell, theming, and navigation are live now; the wired
        screens are <strong>Dashboard</strong>, <strong>Master Payout</strong>,
        <strong>Rate Grids</strong>, <strong>Approvals</strong>,{' '}
        <strong>Reconciliation</strong>, and <strong>Audit Log</strong>{' '}
        (Admin / Finance).
      </p>
      <p className="placeholder-aside">
        Nothing here is assumed - the screen ships when its data is real.
      </p>
    </div>
  );
}
