import type { PartnerRow } from '../../api/types';
import { G } from '../../lib/glyphs';
import { payabilityChip } from './payabilityChip';

// The partner directory table (spec screen 10). Dense pattern (mirrors Master
// Payout). partner_code is the stable backend key - shown here as provenance,
// a dash when a partner is not yet coded (honest, never a fabricated code). An
// unresolved current slab shows a dash + is explained in the detail drawer
// (NO SILENT WRONG PAYOUT: the reason lives one click away, never a guess).
// Rows are keyboard-reachable (U-4 a11y pattern): Tab + Enter/Space to open.
export function PartnerTable({ rows, onOpen }: {
  rows: PartnerRow[];
  onOpen: (id: number) => void;
}) {
  return (
    <div className="pt-tablewrap mp-scroll">
      <table className="pt-table">
        <thead>
          <tr>
            <th>Partner</th>
            <th>Code</th>
            <th>Type</th>
            <th>GST</th>
            <th>TDS basis</th>
            <th>RM</th>
            <th className="num">Aliases</th>
            <th>Slab</th>
            <th className="pt-th-open" />
          </tr>
          <tr className="pt-head-rule"><td colSpan={9} /></tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr
              key={r.id}
              className="pt-row"
              tabIndex={0}
              aria-label={`Open ${r.name}`}
              onClick={() => onOpen(r.id)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.preventDefault();
                  onOpen(r.id);
                }
              }}
            >
              <td className="pt-name">
                {r.name}
                {/* PAY-7 (AUD-P6-001) / AUD-P6-005: the calc run SKIPS
                    this partner's policies and generate REFUSES it.
                    Enforced since s91 and shown on the invoice and payout
                    screens since s97 - but not here, the one place a
                    partner is created, which is exactly where D-04's
                    in-house rule needs to be visible. The decision lives in
                    payabilityChip so a test can pin it. */}
                {(() => {
                  const chip = payabilityChip(r);
                  return chip ? (
                    <span className="pt-nonpayable" title={chip.title}>
                      {chip.label}
                    </span>
                  ) : null;
                })()}
                {r.renewal_hold_flag ? (
                  <span className="pt-tag" title="Renewal-only partner (partial-release hold rule applies)">
                    renewal
                  </span>
                ) : null}
              </td>
              <td className="pt-code mono">
                {r.partner_code
                  ? r.partner_code
                  : <span className="pt-dash" title="No partner code yet (arrives in the partner-data Excels)">{G.dash}</span>}
              </td>
              <td className="muted">{r.partner_type_label}</td>
              <td>
                <span className={'pt-pill ' + (r.gst_registered ? 'yes' : 'no')}>
                  {r.gst_registered ? 'GST' : 'No GST'}
                </span>
              </td>
              <td className="muted">{r.tds_basis_label}</td>
              <td className="muted">{r.rm || <span className="pt-dash">{G.dash}</span>}</td>
              <td className="num mono">{r.alias_count}</td>
              <td>
                {r.current_slab
                  ? <span className="mono">{r.current_slab}</span>
                  : <span className="pt-dash" title="No slab resolves today - see the record for why">{G.dash}</span>}
              </td>
              <td className="num pt-open" aria-hidden="true">Open {G.arrow}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
