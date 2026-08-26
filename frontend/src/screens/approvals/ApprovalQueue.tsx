import type { ApprovalRecord } from '../../api/types';
import { formatMoney } from '../../lib/format';
import { G } from '../../lib/glyphs';

// The per-step work queue: the CALCULATED records awaiting action at the
// selected step. Dense-table pattern (mirrors the Master Payout sheet). Every
// money cell is formatMoney - a null/held figure renders as a dash, never a
// fabricated number. Click a row -> the review pane (full derivation + the
// sign-off actions). U-4(ii): rows are selectable for bulk Approve /
// Send-back (each applied through the same decide endpoint, per record);
// U-4(iv): row-open is keyboard-reachable.
export function ApprovalQueue({ rows, selected, onOpen, onToggle,
                               selectAllLabel, onToggleAll }: {
  rows: ApprovalRecord[];
  selected: Set<number>;
  onOpen: (id: number) => void;
  onToggle: (id: number) => void;
  /** s71: the same select-all the Master Payout sheet grew - the four signers
   *  hit this queue on the 12th-13th and ticking rows one at a time is how a
   *  cycle ends up half-approved. */
  selectAllLabel: string;
  onToggleAll: () => void;
}) {
  const allPicked = rows.length > 0 && rows.every((r) => selected.has(r.id));
  const somePicked = rows.some((r) => selected.has(r.id));
  return (
    <div className="ap-tablewrap mp-scroll">
      <table className="ap-table">
        <thead>
          <tr>
            <th className="ap-th-check">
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
            <th className="num">Net payable</th>
            <th className="ap-th-open" />
          </tr>
          <tr className="ap-head-rule"><td colSpan={7} /></tr>
        </thead>
        <tbody>
          {rows.map((r) => {
            const picked = selected.has(r.id);
            return (
              <tr
                key={r.id}
                className="ap-row"
                tabIndex={0}
                aria-label={`Review ${r.policy_no} (${r.partner})`
                  + (r.same_actor_blocked
                    ? ' - needs a different approver: you signed the previous stage'
                    : '')}
                onClick={() => onOpen(r.id)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    onOpen(r.id);
                  }
                }}
              >
                <td className="ap-td-check">
                  <button
                    type="button"
                    className={'mp-check' + (picked ? ' checked' : '')}
                    aria-label={picked
                      ? `Deselect ${r.policy_no}` : `Select ${r.policy_no}`}
                    aria-pressed={picked}
                    onClick={(e) => { e.stopPropagation(); onToggle(r.id); }}
                  >
                    {picked ? <span aria-hidden="true">{G.check}</span> : null}
                  </button>
                </td>
                <td className="ap-id">
                  {r.policy_no}
                  {r.same_actor_blocked ? (
                    // DR-5: server-sent flag - you signed the prior stage, a
                    // different person must approve this one. The ROW's
                    // aria-label carries the accessible state (a generic
                    // span's aria-label is name-prohibited); this dot is the
                    // visual affordance + hover text only.
                    <span
                      className="ap-seg-dot"
                      title="Needs a different approver: you signed the previous stage"
                      aria-hidden="true"
                    />
                  ) : null}
                  {r.money_edited ? (
                    // s102: the figure in this row is an audited EDIT, not
                    // the grid's - said where the decision (and the bulk
                    // approve) is taken from. Server-authored sentence on
                    // the title.
                    <span className="ap-edited-tag" title={r.money_edited.note}>
                      edited
                    </span>
                  ) : null}
                </td>
                <td className="ap-partner">{r.partner}</td>
                <td className="muted">{r.product_label}</td>
                <td className="muted">{r.insurer}</td>
                <td className="num mono ap-pay">{formatMoney(r.net_payable)}</td>
                <td className="num ap-open" aria-hidden="true">
                  Review {G.arrow}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
