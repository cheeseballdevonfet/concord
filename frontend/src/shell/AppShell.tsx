import { useEffect, useState } from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import { Rail } from './Rail';
import { TopBar } from './TopBar';
import { NAV_ITEMS } from './nav';
import { api } from '../api/client';
import { useAuth } from '../api/auth';
import { useTheme } from '../lib/theme';
import { openingCycle, selectorCycles } from '../lib/cycles';
import './shell.css';

/** Value screens read via useOutletContext to scope their data to the cycle. */
export interface ShellContext {
  cycle: string; // YYYY-MM (the active payout cycle picked in the top bar)
}

export function AppShell() {
  const { state, logout } = useAuth();
  const location = useLocation();
  const [theme, toggleTheme] = useTheme();
  // OPEN-ON-MONTH-1: null until the server says which month holds the
  // newest book; screens mount only then, so none loads a wrong month first.
  const [cycle, setCycle] = useState<string | null>(null);
  const [cycles, setCycles] = useState<string[]>([]);

  useEffect(() => {
    let alive = true;
    const settle = (latest: unknown, months: unknown[]) => {
      if (!alive) return;
      const opening = openingCycle(latest);
      setCycles(selectorCycles(opening, months));
      setCycle(opening);
    };
    api.getCycles()
      .then((r) => settle(r.latest, Array.isArray(r.months) ? r.months : []))
      .catch(() => settle(null, []));
    return () => { alive = false; };
  }, []);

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
          {cycle === null ? (
            <div className="state" aria-busy="true">
              <div className="state-title">Opening the latest month...</div>
              <div className="state-text">
                Finding the newest month with a business closure book.
              </div>
            </div>
          ) : (
            <Outlet context={{ cycle } satisfies ShellContext} />
          )}
        </main>
      </div>
    </div>
  );
}
