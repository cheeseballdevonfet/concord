import type { PermissionMatrix as Matrix } from '../../api/types';
import { G } from '../../lib/glyphs';

// The READ-ONLY permissions matrix (U-7, spec screen 12). Every cell is DERIVED
// server-side (backend/core/users.py) by calling the real role gate for that
// role - so this grid is a faithful, always-current picture of what each role
// can do, never a hand-maintained copy that drifts from enforcement. The UI only
// renders it; it decides nothing.

export function PermissionMatrix({ matrix }: { matrix: Matrix }) {
  const roles = matrix.roles;
  return (
    <div className="ur-section">
      <div className="ur-section-head">
        <div className="ur-section-title">Permissions by role {G.middot} read-only</div>
        <div className="ur-section-note">
          What each role may do, derived directly from the server-side gates
          (a role change above takes effect against these rules immediately).
          {' '}Every signed-in role can additionally VIEW the read-only
          operational screens.
        </div>
      </div>

      <div className="ur-matrix-wrap">
        <table className="ur-matrix">
          <thead>
            <tr>
              <th className="ur-cap-col">Capability</th>
              {roles.map((r) => (
                <th key={r.value} className={'ur-role-col ' + r.value.toLowerCase()}>
                  {r.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {matrix.groups.map((group) => (
              <GroupRows key={group.group} group={group} matrix={matrix} />
            ))}
          </tbody>
        </table>
      </div>
      <div className="ur-matrix-foot">{matrix.default_note}</div>
    </div>
  );
}

function GroupRows({ group, matrix }: { group: Matrix['groups'][number]; matrix: Matrix }) {
  const roles = matrix.roles;
  return (
    <>
      <tr className="ur-group-row">
        <th scope="rowgroup" colSpan={roles.length + 1}>{group.group}</th>
      </tr>
      {group.capabilities.map((cap) => (
        <tr key={cap.key}>
          <th scope="row" className="ur-cap-col">
            <div className="ur-cap-label">{cap.label}</div>
            <div className="ur-cap-note">{cap.note}</div>
          </th>
          {roles.map((r) => {
            const allowed = cap.allow[r.value];
            return (
              <td key={r.value} className="ur-cell">
                {allowed ? (
                  <span className="ur-yes" title={`${r.label}: allowed`}>
                    {G.check}
                    <span className="ur-sr">allowed</span>
                  </span>
                ) : (
                  <span className="ur-no" title={`${r.label}: not allowed`}>
                    {G.dash}
                    <span className="ur-sr">not allowed</span>
                  </span>
                )}
              </td>
            );
          })}
        </tr>
      ))}
    </>
  );
}
