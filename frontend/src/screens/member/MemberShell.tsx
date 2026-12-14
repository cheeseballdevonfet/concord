import { NavLink, Outlet } from 'react-router-dom';
import { useAuth } from '../../api/auth';
import { G } from '../../lib/glyphs';
import '../portal/portal.css';
import '../team-split/team-split.css';

// HIER-1: a team member's own chrome - the partner portal's, with two tabs.
// A member login has no rail and no internal nav; the server refuses it
// everywhere but its own three routes (core.permissions.MemberSurface).
export function MemberShell() {
  const { state, logout } = useAuth();
  const user = state.status === 'authed' ? state.user : null;
  return (
    <div className="pp-shell">
      <header className="pp-bar">
        <div className="pp-brand">
          <span className="pp-brand-name">Concord</span>
          <span className="pp-brand-sub">{user?.partner_name ?? 'Team'} team</span>
        </div>
        <nav className="pp-tabs" aria-label="Team member">
          <NavLink to="/me" end className={({ isActive }) =>
            'pp-tab' + (isActive ? ' active' : '')}>
            My statement
          </NavLink>
          <NavLink to="/me/team" className={({ isActive }) =>
            'pp-tab' + (isActive ? ' active' : '')}>
            My team
          </NavLink>
        </nav>
        <div className="pp-id">
          <span className="pp-id-name">{user?.name}</span>
          <button type="button" className="btn btn-secondary pp-btn-sm"
            onClick={() => void logout()}>
            Sign out
          </button>
        </div>
      </header>
      <main className="pp-main ts-wide">
        <Outlet />
      </main>
      <footer className="pp-foot">
        Your share is paid by {user?.partner_name ?? 'your partner'}, not by BeyondSure
        {' '}{G.middot} an estimated figure can change until the payout for its month is made.
      </footer>
    </div>
  );
}
