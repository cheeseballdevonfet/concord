import type { PayoutRow } from '../../api/types';
import { StatusBadge } from '../../components/StatusBadge';
import { DASH, formatMoney, formatPercent } from '../../lib/format';
import { G } from '../../lib/glyphs';
import { payoutStatusMeta } from './statusMeta';

// The dense payout table (spec screen 5 columns; look from the prototype).
// Sticky header; exception rows (hold/mismatch) get a row tint + left mark;
// every computed money cell is formatMoney (a HELD null renders as a dash - the
// UI never shows a fabricated figure). Click a row -> derivation drawer.
export function PayoutTable({ rows, selected, onOpen, onToggle,
                             selectAllLabel, onToggleAll }: {
  rows: PayoutRow[];
  selected: Set<number>;
  onOpen: (id: number) => void;
  onToggle: (id: number) => void;
  /** s71: what the header checkbox WILL take - it says "visible" whenever a
   *  filter is narrowing the sheet (submitLogic.selectAllLabel). */
  selectAllLabel: string;
  onToggleAll: () => void;
}) {
  // s71: all-of-the-VISIBLE-rows, never all-of-the-cycle. `rows` is already
  // the filtered set the operator can see.
  const allPicked = rows.length > 0 && rows.every((r) => selected.has(r.id));
  const somePicked = rows.some((r) => selected.has(r.id));
  return (
    <div className="mp-tablewrap mp-scroll">
      <table className="mp-table">
        <thead>
          <tr>
            <th className="mp-th-check">
              <button
                type="button"
                className={'mp-check' + (allPicked ? ' checked' : '')}
                aria-label={allPicked ? 'Clear the selection' : selectAllLabel}
                title={allPicked ? 'Clear the selection' : selectAllLabel}
                aria-pressed={allPicked}
                onClick={onToggleAll}
              >
                {allPicked ? <span aria-hidden="true">{G.check}</span>
                  : somePicked ? <span aria-hidden="true">{G.minus}</span>
                    : null}
              </button>
            </th>
            <th>Policy no.</th>
            <th>Partner</th>
            <th>Product</th>
            <th>Insurer</th>
            <th className="num">Net premium</th>
            <th className="num">Rate</th>
            <th className="num">Gross ref.</th>
            <th className="num">GST</th>
            <th className="num">TDS</th>
            <th className="num">Net payable</th>
            <th className="num mp-th-status">Status</th>
          </tr>
          <tr className="mp-head-rule"><td colSpan={12} /></tr>
        </thead>
        <tbody>
          {rows.map((r) => {
            const m = payoutStatusMeta(r.display_status);
            const picked = selected.has(r.id);
            // Exception rows (hold / mismatch) WITHHOLD the computed commission
            // in the table: their money cells show a dash, not a number
            // (UI_STRUCTURE screen 5 + the design's dash=reconciled rule). The
            // figure is not fabricated away - the drawer reveals it tagged
            // "withheld". Net premium (a source figure) always shows.
            const withheld = r.display_status === 'hold'
              || r.display_status === 'mismatch';
            const gross = withheld ? DASH : formatMoney(r.gross_referral);
            const gst = withheld ? DASH : formatMoney(r.gst_amount);
            const tds = withheld
              ? DASH
              : (r.tds_amount === null
                ? formatMoney(null)
                : G.minus + formatMoney(r.tds_amount));
            const pay = withheld ? DASH : formatMoney(r.net_payable);
            const payHeld = withheld || r.net_payable === null;
            return (
              // U-4(iv) a11y: keyboard row-open (was mouse-only).
              <tr
                key={r.id}
                className="mp-row"
                style={{ background: m.row }}
                tabIndex={0}
                aria-label={`Open ${r.policy_no} derivation (${r.partner})`}
                onClick={() => onOpen(r.id)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    onOpen(r.id);
                  }
                }}
              >
                <td className="mp-td-check" style={{ borderLeft: `3px solid ${m.mark}` }}>
                  <button
                    type="button"
                    className={'mp-check' + (picked ? ' checked' : '')}
                    aria-label={picked ? `Deselect ${r.policy_no}` : `Select ${r.policy_no}`}
                    aria-pressed={picked}
                    onClick={(e) => { e.stopPropagation(); onToggle(r.id); }}
                  >
                    {picked ? <span aria-hidden="true">{G.check}</span> : null}
                  </button>
                </td>
                <td className="mp-id">{r.policy_no}</td>
                <td className="mp-partner">{r.partner}</td>
                <td className="muted">
                  {r.product_label}
                  {r.segment ? ` ${G.middot} ${r.segment}` : ''}
                </td>
                <td className="muted">{r.insurer}</td>
                <td className="num muted mono">{formatMoney(r.net_premium)}</td>
                <td className="num tnum">{formatPercent(r.rate_used)}</td>
                <td className="num mono">{gross}</td>
                <td className="num mono muted">{gst}</td>
                <td className="num mono muted">{tds}</td>
                <td className={'num mono mp-pay' + (payHeld ? ' held' : '')}>
                  {pay}
                </td>
                <td className="num mp-status-cell">
                  <StatusBadge
                    label={m.label}
                    fg={m.fg}
                    bg={m.bg}
                    glyph={m.glyph}
                  />
                  {/* AUD-B4-001: a zero-payout row keeps a COMPLETE money set
                      and raises no hold, so its status badge reads exactly
                      like a row that paid properly. This is the only thing
                      that tells them apart on the sheet. Server-authored
                      verdict + wording (zero_payout.note), rendered verbatim -
                      the UI never decides what a zero means. */}
                  {r.zero_payout ? (
                    <div
                      className={'mp-zero' + (r.zero_payout.explained ? ' explained' : '')}
                      title={r.zero_payout.note}
                    >
                      {/* Never colour alone (WCAG + this table's own rule):
                          the glyph and the label each carry it. An UNEXPLAINED
                          zero borrows the mismatch vocabulary (bad + triangle)
                          because that is what it is - a discrepancy - while an
                          explained one is a calm fact to confirm. */}
                      <span aria-hidden="true">
                        {r.zero_payout.explained ? G.bullet : G.triangle}
                      </span>{' '}
                      {r.zero_payout.explained ? 'Zero (by rule)' : 'PAYS NOTHING'}
                    </div>
                  ) : null}
                  {/* s101 (D-26 amended): the figure came from a RateRule,
                      not a grid cell - the SAAS portability 5%. A rate no
                      cell explains must SAY so on the sheet, with the rule's
                      own reason on the title. Server-authored
                      (rate_rules.flag_for), rendered verbatim; the calm HOLD
                      hue because it is a recorded decision, not a
                      discrepancy. */}
                  {r.rule_priced ? (
                    <div className="mp-rule" title={r.rule_priced.note}>
                      <span aria-hidden="true">{G.bullet}</span>{' '}
                      BY RULE {G.middot} {r.rule_priced.code}
                    </div>
                  ) : null}
                  {/* s102: an audited money EDIT - the figure on this row is
                      NOT the grid's. The sheet showed an edited 4% exactly
                      like a grid 4%. Server-authored (approvals.
                      money_edit_for), the sentence on the title. */}
                  {r.money_edited ? (
                    <div className="mp-edited" title={r.money_edited.note}>
                      <span aria-hidden="true">{G.triangle}</span>{' '}
                      EDITED {G.middot} {r.money_edited.step}
                    </div>
                  ) : null}
                  {/* PAY-7 (AUD-P6-001): the partner is NON-PAYABLE, so the
                      run SKIPS this policy and generate REFUSES the batch.
                      Enforced since s91 and, until s97, said nowhere - a row
                      that simply never acquires a figure reads as a platform
                      failure rather than a recorded decision. The server's own
                      refusal sentence rides the title. */}
                  {r.non_payable ? (
                    <div className="mp-nonpayable" title={r.non_payable.note}>
                      <span aria-hidden="true">{G.triangle}</span>{' '}
                      NOT PAYABLE
                    </div>
                  ) : null}
                  {r.step_label ? <div className="mp-step">{r.step_label}</div> : null}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
