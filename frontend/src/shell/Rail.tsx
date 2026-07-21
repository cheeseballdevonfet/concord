import { Fragment, useEffect, useLayoutEffect, useRef, useState } from 'react';
import { NavLink, useLocation, useNavigate } from 'react-router-dom';
import { NAV_GROUPS, NAV_ITEMS, visibleToRole } from './nav';
import { NavIcon } from './icons';
import { useAuth } from '../api/auth';
import { BrandMark } from '../components/BrandMark';

// The 88px icon rail. Brand at top, then WORKSPACE / OUT / CONFIG groups. The
// active indicator (nav-active pill + 3px accent bar) is a SINGLE shared
// element that SLIDES to the active item on navigation - the same motion as
// the Rate Grids segmented-filter thumb. Because the shell is persistent, the
// indicator is a shared element and can animate between routes (the one
// interaction the split-file prototypes could not demonstrate).
export function Rail() {
  const navigate = useNavigate();
  const location = useLocation();
  const { state } = useAuth();
  const role = state.status === 'authed' ? state.user.role : null;
  const itemRefs = useRef<Record<string, HTMLAnchorElement | null>>({});
  const [ind, setInd] = useState<{ y: number; h: number } | null>(null);

  // Role-gated items (e.g. Audit Log = Admin/Finance) are hidden for other
  // roles; the server re-enforces, so this is a UI mirror, not the gate itself.
  const groups = NAV_GROUPS
    .map((g) => ({ ...g, items: g.items.filter((i) => visibleToRole(i, role)) }))
    .filter((g) => g.items.length > 0);

  const activeItem = NAV_ITEMS.find((n) => location.pathname.startsWith(n.route));

  const route = activeItem?.route;

  // Measure the active item's position within the rail and place the indicator
  // there. useLayoutEffect runs before paint, so the FIRST placement is exact
  // (no slide-in from the top); later route changes animate via CSS transition.
  useLayoutEffect(() => {
    const el = route ? itemRefs.current[route] : null;
    setInd(el ? { y: el.offsetTop, h: el.offsetHeight } : null);
  }, [route]);

  // Re-measure on font load (web fonts reflow the rail after first paint) and
  // on resize, so the indicator stays pinned to the active item.
  useEffect(() => {
    function remeasure() {
      const el = route ? itemRefs.current[route] : null;
      if (el) setInd({ y: el.offsetTop, h: el.offsetHeight });
    }
    window.addEventListener('resize', remeasure);
    document.fonts?.ready.then(remeasure);
    return () => window.removeEventListener('resize', remeasure);
  }, [route]);

  return (
    <nav className="rail" aria-label="Primary">
      <button
        className="rail-brand"
        title="Concord"
        aria-label="Concord home"
        onClick={() => navigate('/rate-grids')}
      >
        {/* Rests on frame 0; the loop plays while hovered (BrandMark hover
            mode) - a quiet flourish, not a permanently moving corner. */}
        <BrandMark mode="hover" width={58} />
      </button>

      {ind && (
        <>
          <span
            className="rail-indicator"
            style={{ transform: `translateY(${ind.y}px)`, height: ind.h }}
            aria-hidden="true"
          />
          <span
            className="rail-indicator-bar"
            style={{ transform: `translateY(${ind.y + ind.h / 2 - 9}px)` }}
            aria-hidden="true"
          />
        </>
      )}

      {groups.map((group, gi) => (
        <Fragment key={group.caption}>
          <span
            className={'rail-caption' + (gi ? ' divided' : '')
              + (group.caption === 'OUT' ? ' rc-out' : '')}
          >
            {group.caption}
          </span>
          {group.items.map((item) => (
            <NavLink
              key={item.key}
              to={item.route}
              ref={(el) => { itemRefs.current[item.route] = el; }}
              className={({ isActive }) =>
                'rail-item' + (isActive ? ' active' : '')}
              title={item.title}
            >
              <NavIcon name={item.key} />
              <span className="rail-label">{item.railLabel}</span>
            </NavLink>
          ))}
        </Fragment>
      ))}
    </nav>
  );
}
