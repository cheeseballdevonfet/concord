import { useMemo, useState } from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import { Rail } from './Rail';
import { TopBar } from './TopBar';
import { NAV_ITEMS } from './nav';
import { useAuth } from '../api/auth';
import { useTheme } from '../lib/theme';
import { DEFAULT_CYCLE, recentCycles } from '../lib/cycles';
import './shell.css';

/** Value screens read via useOutletContext to scope their data to the cycle. */
export interface ShellContext {
  cycle: string; // YYYY-MM (the active payout cycle picked in the top bar)
}

export function AppShell() {
  const { state, logout } = useAuth();
  const location = useLocation();
  const [theme, toggleTheme] = useTheme();
  const [cycle, setCycle] = useState(DEFAULT_CYCLE);
  const cycles = useMemo(() => recentCycles(), []);

  // App routing guarantees we only mount when authed; guard anyway.
  if (state.status !== 'authed') return null;

  const item = NAV_ITEMS.find((n) => location.pathname.startsWith(n.route));

  return (
    <div className="concord-app shell">
      <a href="#main-content" className="skip-link">Skip to content</a>
      <Rail />
      <div className="main">
        <TopBar
          item={item}
          cycle={cycle}
          cycles={cycles}
          onCycle={setCycle}
          theme={theme}
          onToggleTheme={toggleTheme}
          user={state.user}
          onLogout={() => void logout()}
        />
        <main id="main-content" tabIndex={-1}>
          <Outlet context={{ cycle } satisfies ShellContext} />
        </main>
      </div>
    </div>
  );
}
