import { NavLink, Outlet } from 'react-router-dom';
import { useAuth } from '../../api/auth';
import { G } from '../../lib/glyphs';
import './portal.css';

// PARTNER-PORTAL-1: the partner-facing chrome. Deliberately NOT the internal
// AppShell - a partner login has no rail, no cycle picker, no internal nav to
// mirror; the server refuses everything internal anyway (InternalSurface).
// Two tabs and a logout, built from the same design tokens as the app.
export function PortalShell() {
  const { state, logout } = useAuth();
  const user = state.status === 'authed' ? state.user : null;
  return (
    <div className="pp-shell">
      <header className="pp-bar">
        <div className="pp-brand">
          <span className="pp-brand-name">Concord</span>
          <span className="pp-brand-sub">Partner portal</span>
        </div>
        <nav className="pp-tabs" aria-label="Portal">
          <NavLink to="/portal" end className={({ isActive }) =>
            'pp-tab' + (isActive ? ' active' : '')}>
            Overview
          </NavLink>
          <NavLink to="/portal/adjustments" className={({ isActive }) =>
            'pp-tab' + (isActive ? ' active' : '')}>
            Adjustments &amp; requests
          </NavLink>
        </nav>
        <div className="pp-id">
          <span className="pp-id-name">{user?.partner_name ?? user?.name}</span>
          <button type="button" className="btn btn-secondary pp-btn-sm"
            onClick={() => void logout()}>
            Sign out
          </button>
        </div>
      </header>
      <main className="pp-main">
        <Outlet />
      </main>
      <footer className="pp-foot">
        Figures shown are the statements BeyondSure prepared for you
        {' '}{G.middot} questions? raise a request under Adjustments.
      </footer>
    </div>
  );
}
