import { useEffect, useRef, useState } from 'react';
import type { Me } from '../api/types';
import type { NavItem } from './nav';
import { SearchIcon, ThemeIcon } from './icons';
import { cycleLabelLong } from '../lib/cycles';
import { G } from '../lib/glyphs';

function initials(name: string): string {
  const parts = name.trim().split(/\s+/);
  const first = parts[0]?.[0] ?? '';
  const second = parts.length > 1 ? parts[parts.length - 1][0] : '';
  return (first + second).toUpperCase() || '?';
}

interface TopBarProps {
  item: NavItem | undefined;
  cycle: string;
  cycles: string[];
  onCycle: (cycle: string) => void;
  theme: 'dark' | 'light';
  onToggleTheme: () => void;
  user: Me;
  onLogout: () => void;
}

export function TopBar(props: TopBarProps) {
  const { item, cycle, cycles, onCycle, theme, onToggleTheme, user, onLogout }
    = props;
  const group = item?.group ?? 'Workspace';
  const title = item?.title ?? 'Concord';

  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const firstItemRef = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (!menuOpen) return;
    firstItemRef.current?.focus(); // move focus into the open menu
    function onDoc(e: MouseEvent) {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setMenuOpen(false);
      }
    }
    function onKey(e: KeyboardEvent) {
      if (e.key === 'Escape') {
        setMenuOpen(false);
        triggerRef.current?.focus(); // return focus to the trigger
      }
    }
    document.addEventListener('mousedown', onDoc);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('mousedown', onDoc);
      document.removeEventListener('keydown', onKey);
    };
  }, [menuOpen]);

  return (
    <header className="topbar">
      <div>
        <div className="topbar-breadcrumb">
          <span className="crumb-group">{group}</span>
          {' '}{G.middot}{' '}{title}
        </div>
        <div className="topbar-titlerow">
          <h1 className="topbar-title">{title}</h1>
          <span className="topbar-period">{cycleLabelLong(cycle)}</span>
        </div>
        <span className="topbar-underline" aria-hidden="true" />
      </div>

      <div className="topbar-right">
        <div
          className="topbar-search"
          aria-disabled="true"
          title="Global search - coming in a later sprint"
        >
          <SearchIcon />
          <input
            type="search"
            placeholder="Search policy no. / partner / insurer..."
            aria-label="Search"
            disabled
          />
        </div>

        <label className="cycle-select">
          <span className="sr-only">Payout cycle</span>
          <select
            value={cycle}
            onChange={(e) => onCycle(e.target.value)}
            aria-label="Payout cycle"
          >
            {cycles.map((c) => (
              <option key={c} value={c}>{cycleLabelLong(c)}</option>
            ))}
          </select>
          <span className="cycle-caret" aria-hidden="true">{G.caretDown}</span>
        </label>

        <button
          className="icon-btn"
          onClick={onToggleTheme}
          title="Toggle light / dark theme"
          aria-label="Toggle light or dark theme"
          aria-pressed={theme === 'light'}
        >
          <ThemeIcon />
        </button>

        <div className="user-menu" ref={menuRef}>
          <button
            ref={triggerRef}
            className="user-chip"
            onClick={() => setMenuOpen((o) => !o)}
            aria-haspopup="menu"
            aria-expanded={menuOpen}
          >
            <span className="user-avatar" aria-hidden="true">
              {initials(user.name)}
            </span>
            <span className="user-id">
              {user.name}
              <br />
              <span className="user-role">{user.role_label}</span>
            </span>
          </button>
          {menuOpen && (
            <div className="user-dropdown">
              <div className="dd-head">
                <div className="dd-name">{user.name}</div>
                <div className="dd-email">{user.email}</div>
              </div>
              <div role="menu" aria-label="Account">
                <button
                  ref={firstItemRef}
                  className="dd-action"
                  role="menuitem"
                  onClick={() => { setMenuOpen(false); onLogout(); }}
                >
                  Sign out
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
