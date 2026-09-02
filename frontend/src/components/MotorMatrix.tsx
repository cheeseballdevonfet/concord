import type { MotorBasisCell } from '../api/types';
import { G } from '../lib/glyphs';
import './motor-matrix.css';

// The finance-1.3 motor OD / TP basis matrix, READ-ONLY, as one shared
// component: the Calculation Config screen shows it under its own section
// head, the Rate Grids catalog shows it inside the Motor panel. Pivots the
// server's flat cells into a vehicle x policy grid in first-seen order (no
// hardcoded axes - the choice sets stay single-sourced server-side). Each
// cell carries its `loaded` state as TEXT beside the basis (never colour
// alone): an unloaded cell is one the engine HOLDs on, never defaults.
export function MotorMatrix({ cells, sourceRef }: {
  cells: MotorBasisCell[];
  sourceRef: string;
}) {
  const vts: { code: string; label: string }[] = [];
  const pts: { code: string; label: string }[] = [];
  const seenV = new Set<string>();
  const seenP = new Set<string>();
  for (const c of cells) {
    if (!seenV.has(c.vehicle_type)) {
      seenV.add(c.vehicle_type);
      vts.push({ code: c.vehicle_type, label: c.vehicle_type_label });
    }
    if (!seenP.has(c.policy_type)) {
      seenP.add(c.policy_type);
      pts.push({ code: c.policy_type, label: c.policy_type_label });
    }
  }
  const cellFor = (vt: string, pt: string) =>
    cells.find((c) => c.vehicle_type === vt && c.policy_type === pt);

  return (
    <div className="mm-wrap">
      <table className="mm-matrix">
        <thead>
          <tr>
            <th>Vehicle {G.times} Policy</th>
            {pts.map((p) => <th key={p.code}>{p.label}</th>)}
          </tr>
        </thead>
        <tbody>
          {vts.map((v) => (
            <tr key={v.code}>
              <th scope="row">{v.label}</th>
              {pts.map((p) => {
                const c = cellFor(v.code, p.code);
                if (!c) return <td key={p.code}>{G.dash}</td>;
                return (
                  <td key={p.code}>
                    <span className={'mm-basis' + (c.basis === 'OD' ? ' od' : '')}>
                      {c.basis_label}
                    </span>
                    <span className={'mm-cell-load' + (c.loaded ? ' loaded' : '')}>
                      {c.loaded ? 'loaded' : 'not loaded'}
                    </span>
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
      <div className="mm-foot">Source: {sourceRef}</div>
    </div>
  );
}
