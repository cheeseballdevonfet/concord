import { Fragment } from 'react';
import { NavLink, useNavigate } from 'react-router-dom';
import { NAV_GROUPS } from './nav';
import { NavIcon } from './icons';
import markUrl from '../assets/concord-mark.png';

// The 88px icon rail. Brand at top, then WORKSPACE / OUT / CONFIG groups. The
// active pill + 3px accent bar is a shared element (persistent shell), so it
// animates between routes - the one interaction the split-file prototypes
// could not show.
export function Rail() {
  const navigate = useNavigate();
  return (
    <nav className="rail" aria-label="Primary">
      <button
        className="rail-brand"
        title="Concord"
        aria-label="Concord home"
        onClick={() => navigate('/rate-grids')}
      >
        <img src={markUrl} alt="Concord" />
      </button>
      {NAV_GROUPS.map((group, gi) => (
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
              className={({ isActive }) =>
                'rail-item' + (isActive ? ' active' : '')}
              title={item.title}
            >
              {({ isActive }) => (
                <>
                  {isActive && <span className="rail-bar" />}
                  <NavIcon name={item.key} />
                  <span className="rail-label">{item.railLabel}</span>
                </>
              )}
            </NavLink>
          ))}
        </Fragment>
      ))}
    </nav>
  );
}
