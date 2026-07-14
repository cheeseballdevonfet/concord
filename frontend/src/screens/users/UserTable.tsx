import type { Role, RoleOption, UserRow } from '../../api/types';
import { G } from '../../lib/glyphs';
import { guardsFor } from './usersGating';

// The platform user directory (U-7, spec screen 12). One row per user: identity,
// role (an inline reassignment control when the guards allow), and active status
// (an activate/deactivate control). Every control is natively focusable
// (select / button) so the table is keyboard-reachable without custom handlers.
// The write guards MIRROR backend/core/users.py - the server re-enforces.

export function UserTable({
  rows, roleOptions, busyId, onRequestActive, onRequestRole,
}: {
  rows: UserRow[];
  roleOptions: RoleOption[];
  busyId: number | null;
  onRequestActive: (row: UserRow, makeActive: boolean) => void;
  onRequestRole: (row: UserRow, nextRole: Role) => void;
}) {
  return (
    <div className="ur-table-wrap">
      <table className="ur-table">
        <thead>
          <tr>
            <th>User</th>
            <th>Email</th>
            <th>Role</th>
            <th className="ur-col-status">Status</th>
            <th className="ur-col-action" />
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => {
            const guards = guardsFor(row, rows);
            const busy = busyId === row.id;
            return (
              <tr key={row.id} className={row.is_active ? '' : 'ur-inactive'}>
                <td>
                  <div className="ur-name">
                    {row.name}
                    {row.is_self ? <span className="ur-you">you</span> : null}
                    {row.is_superuser
                      ? <span className="ur-super" title="Django superuser">super</span>
                      : null}
                  </div>
                  <div className="ur-username">@{row.username}</div>
                </td>
                <td className="ur-email">{row.email || <span className="ur-muted">{G.dash}</span>}</td>
                <td>
                  {guards.canChangeRole ? (
                    <select
                      className="ur-role-select"
                      value={row.role}
                      disabled={busy}
                      aria-label={`Role for ${row.name}`}
                      onChange={(e) => {
                        const next = e.target.value as Role;
                        if (next !== row.role) onRequestRole(row, next);
                      }}
                    >
                      {roleOptions.map((o) => (
                        <option key={o.value} value={o.value}>{o.label}</option>
                      ))}
                    </select>
                  ) : (
                    <span className={'ur-role ' + row.role.toLowerCase()} title={guards.reason}>
                      {row.role_label}
                      <span className="ur-lock" aria-hidden="true">{' '}{G.doubleBar}</span>
                    </span>
                  )}
                </td>
                <td className="ur-col-status">
                  <span className={'ur-status ' + (row.is_active ? 'on' : 'off')}>
                    <span className="dot" aria-hidden="true" />
                    {row.is_active ? 'Active' : 'Inactive'}
                  </span>
                </td>
                <td className="ur-col-action">
                  <button
                    type="button"
                    className={'btn btn-secondary ur-btn-sm'
                      + (row.is_active ? ' ur-btn-danger' : '')}
                    disabled={!guards.canToggleActive || busy}
                    title={guards.canToggleActive ? undefined : guards.reason}
                    onClick={() => onRequestActive(row, !row.is_active)}
                  >
                    {row.is_active ? 'Deactivate' : 'Activate'}
                  </button>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
