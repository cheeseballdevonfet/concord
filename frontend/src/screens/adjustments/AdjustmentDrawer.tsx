// ADJ-1 Partner Adjustments - the entry drawer. The same body in every
// state: the figures WITH their provenance (read from the server, never
// re-derived), the why (kind, reason, linked policy, evidence), the chain
// timeline; only the actions row and the timeline's tail change with the
// entry's state and this user's `actions` (the server's, mirrored - both
// identity guards and the release gate are decided there, and the drawer
// hides a control and says why rather than refusing a click).
import { DetailDrawer } from '../../components/DetailDrawer';
import { useModalKeys } from '../closure/useModal';
import type { AdjustmentDecisionRow, AdjustmentDetail, AdjustmentRow } from '../../api/types';
import { dateLabel, dateTimeShort, formatMoney, monthLabel } from '../../lib/format';
import { G } from '../../lib/glyphs';
import { adjStatusMeta, entryRef, pctLabel } from './adjustmentsLogic';

function Fig({ lab, cap, val, negative = false, strong = false }: {
  lab: string; cap: string; val: string; negative?: boolean; strong?: boolean;
}) {
  return (
    <div className={'adj-fig' + (strong ? ' is-strong' : '')}>
      <div className="adj-fig-l">
        <div className="adj-fig-lab">{lab}</div>
        <div className="adj-fig-cap">{cap}</div>
      </div>
      <div className="adj-fig-val">
        {negative && val !== G.dash ? G.minus + ' ' : ''}{val}
      </div>
    </div>
  );
}

function who(u: AdjustmentDecisionRow['decided_by']): string {
  if (!u) return G.dash;
  return (u.role_label ? u.role_label + ' ' + G.middot + ' ' : '') + u.username;
}

export function AdjustmentDrawer({
  open, row, detail, loading, error, busy, stacked, myUserId, onClose,
  onEdit, onSubmit, onApprove, onReject, onArchive, onRaiseAgain,
}: {
  open: boolean;
  row: AdjustmentRow | null;
  detail: AdjustmentDetail | null;
  loading: boolean;
  error: string | null;
  busy: boolean;
  /** A dialog or confirm is open above the drawer: the drawer drops its
   *  focus trap and its Escape so the stacked surface owns the keyboard. */
  stacked: boolean;
  myUserId: number | null;
  onClose: () => void;
  onEdit: () => void;
  onSubmit: () => void;
  onApprove: () => void;
  onReject: () => void;
  onArchive: () => void;
  onRaiseAgain: () => void;
}) {
  // Tab stays inside the open drawer (DetailDrawer handles Escape only);
  // the trap sleeps while a dialog is stacked over it (WCAG 2.4.3).
  useModalKeys(busy, onClose, '.dd-drawer.open', open && !stacked);
  if (row === null) {
    return <DetailDrawer open={open} onClose={onClose} ariaLabel="Adjustment" />;
  }
  const d = detail && detail.id === row.id ? detail : null;
  const meta = adjStatusMeta(row.status);
  const stepTag = row.status === 'IN_CHAIN' && row.current_step_label
    ? ' ' + G.middot + ' ' + row.current_step_label.toUpperCase() : '';
  const acts = d?.actions ?? null;
  const rejection = d?.timeline.find((t) => t.decision === 'REJECT') ?? null;

  return (
    <DetailDrawer
      open={open}
      onClose={onClose}
      busy={busy}
      loading={loading && !d}
      error={error}
      ariaLabel={'Adjustment for ' + row.partner.name}
      heading={row.partner.name}
      sub={entryRef(row) + ' ' + G.middot + ' ' + monthLabel(row.cycle_month)}
      badge={{
        label: row.status_label.toUpperCase() + stepTag,
        fg: meta.fg, bg: meta.bg, glyph: meta.glyph,
      }}
    >
      {row.status === 'REJECTED' && rejection ? (
        <div className="adj-rejected" role="note">
          <span className="adj-rejected-glyph" aria-hidden="true">{G.times}</span>
          <div>
            <strong>Rejected at {rejection.step_label} by {who(rejection.decided_by)}</strong>
            {rejection.note ? (
              <div className="adj-rejected-note">
                {G.quoteL}{rejection.note}{G.quoteR}
              </div>
            ) : null}
            <div className="adj-rejected-sub">
              A rejected entry is never re-submitted in place. Raise again
              copies it into a new draft.
            </div>
          </div>
        </div>
      ) : null}

      <div className="adj-sect-cap">FIGURES</div>
      <div className="adj-figs">
        <Fig lab="Gross amount" cap={'As raised ' + G.dash + ' typed once, never re-priced.'}
          val={formatMoney(row.gross_amount)} />
        {row.gst_registered ? (
          <Fig lab={'GST ' + pctLabel(row.gst_pct)} cap={row.provenance.gst}
            val={formatMoney(row.gst_amount)} />
        ) : (
          <Fig lab="No GST" cap={row.provenance.gst} val={G.dash} />
        )}
        <Fig lab={'TDS ' + pctLabel(row.tds_pct)} cap={row.provenance.tds}
          val={formatMoney(row.tds_amount)} negative />
        <Fig lab="Net payable" cap="Prints as one line on the payout advice."
          val={formatMoney(row.net_payable)} strong />
      </div>

      <div className="adj-sect-cap">WHY</div>
      <div className="adj-why">
        <span className="adj-kind">{row.kind_label.toUpperCase()}</span>
        <p className="adj-reason-text">{row.reason}</p>
        <div className="adj-why-grid">
          <div>
            <div className="adj-kv-k">Linked policy</div>
            {row.linked_policy_no ? (
              <>
                <div className="adj-kv-v adj-mono">{row.linked_policy_no}</div>
                <div className="adj-kv-sub">
                  {row.linked_policy ? (
                    <>
                      {row.linked_policy.insurer}
                      {row.linked_policy.issue_date
                        ? ' ' + G.middot + ' issued '
                          + dateLabel(row.linked_policy.issue_date) : ''}
                      {row.linked_policy.commission_net !== null
                        ? ' ' + G.middot + ' commission net '
                          + formatMoney(row.linked_policy.commission_net) : ''}
                    </>
                  ) : 'Not found in Concord; kept as typed.'}
                </div>
              </>
            ) : (
              <>
                <div className="adj-kv-v" aria-hidden="true">{G.dash}</div>
                <div className="adj-kv-sub">
                  No policy {G.dash} the amount stands on its own.
                </div>
              </>
            )}
          </div>
          <div>
            <div className="adj-kv-k">Evidence reference</div>
            <div className="adj-kv-v">{row.evidence_ref || G.dash}</div>
            <div className="adj-kv-sub">Read here, edited in the dialog.</div>
          </div>
        </div>
      </div>

      <div className="adj-sect-cap">CHAIN</div>
      <div className="adj-chain">
        <div className="adj-chain-row">
          <span className="adj-chain-dot is-done" aria-hidden="true" />
          <div>
            <div className="adj-chain-what">
              <strong>Raised</strong>
              <span className="adj-chain-when">{dateTimeShort(row.raised_at)}</span>
            </div>
            <div className="adj-chain-who">{who(row.raised_by)}</div>
          </div>
        </div>
        {d ? d.timeline.map((t, i) => (
          <div className="adj-chain-row" key={i}>
            <span
              className={'adj-chain-dot ' + (t.decision === 'REJECT' ? 'is-bad' : 'is-ok')}
              aria-hidden="true"
            />
            <div>
              <div className="adj-chain-what">
                <strong>{t.step_label}{t.decision === 'REJECT' ? ' ' + G.dash + ' rejected' : ''}</strong>
                <span className="adj-chain-when">{dateTimeShort(t.decided_at)}</span>
              </div>
              <div className="adj-chain-who">
                {t.decided_by?.id === myUserId ? 'You ' + G.middot + ' ' : ''}{who(t.decided_by)}
              </div>
              {t.note ? (
                <div className="adj-chain-note">{G.quoteL}{t.note}{G.quoteR}</div>
              ) : null}
            </div>
          </div>
        )) : (
          <div className="adj-chain-row">
            <span className="adj-chain-dot" aria-hidden="true" />
            <div className="adj-chain-who">Loading the chain{G.ellipsis}</div>
          </div>
        )}
        {row.status === 'DRAFT' ? (
          <div className="adj-chain-row">
            <span className="adj-chain-dot is-await" aria-hidden="true" />
            <div>
              <div className="adj-chain-what">
                <strong>{row.first_step.step_label}</strong>
                <span className="adj-chain-when">awaiting</span>
              </div>
              <div className="adj-chain-who">
                Not signed {G.dash} submitting is the raiser{G.quoteSR}s signature
              </div>
            </div>
          </div>
        ) : null}
        {row.status === 'IN_CHAIN' && row.next ? (
          <div className="adj-chain-row">
            <span className="adj-chain-dot is-await" aria-hidden="true" />
            <div>
              <div className="adj-chain-what">
                <strong>{row.next.step_label}</strong>
                <span className="adj-chain-when">awaiting</span>
              </div>
              <div className="adj-chain-who">
                Awaiting {row.next.step_label} {G.dash}{' '}
                {acts?.approve || acts?.reject ? 'you' : row.next.role_labels.join(' / ')}
              </div>
            </div>
          </div>
        ) : null}
      </div>

      {row.status === 'RELEASED' ? (
        <div className="adj-statement">
          <span aria-hidden="true">{G.check}</span>
          <span>
            {row.payout_batch
              // build note 4: printed - the server names the batch and the
              // line exactly as the advice carries it (a carried entry reads
              // '(for June 2026)' here too)
              ? 'Printed on the ' + monthLabel(row.payout_batch.month)
                + ' payout advice for ' + row.partner.name + ' as '
                + G.quoteL + row.advice_line_label + G.quoteR
                + ' (batch run ' + row.payout_batch.run_no + ', '
                + row.payout_batch.status_label + '), footed into its totals.'
              // released, awaiting the partner's next generated payout on
              // or after its own cycle (it carries, never strands)
              : 'Released. Prints as ' + G.quoteL + row.advice_line_label + G.quoteR
                + ' on the next payout advice generated for ' + row.partner.name
                + ' on or after ' + monthLabel(row.cycle_month)
                + ', footed into its totals.'}
          </span>
        </div>
      ) : null}

      {acts && acts.blocked_reason ? (
        <div className="adj-blocked" role="note">
          <span aria-hidden="true">{G.doubleBar}</span>
          <span>{acts.blocked_reason}</span>
        </div>
      ) : null}
      {row.status === 'IN_CHAIN' && acts && !acts.approve && !acts.reject
        && !acts.blocked_reason && row.next ? (
        <div className="adj-blocked" role="note">
          <span aria-hidden="true">{G.doubleBar}</span>
          <span>
            Awaiting {row.next.step_label} {G.dash} {row.next.role_labels.join(' / ')}.
            Nothing here is yours to sign.
          </span>
        </div>
      ) : null}
      {row.status === 'RELEASED' ? (
        <div className="adj-blocked" role="note">
          <span aria-hidden="true">{G.doubleBar}</span>
          <span>Nothing is left to do here. Settlement is recorded in the Payment Ledger.</span>
        </div>
      ) : null}

      {acts ? (
        <div className="adj-actions">
          {acts.edit ? (
            <button type="button" className="btn btn-secondary adj-btn"
              onClick={onEdit} disabled={busy}>Edit</button>
          ) : null}
          {acts.submit ? (
            <button type="button" className="btn btn-primary adj-btn"
              onClick={onSubmit} disabled={busy}>Submit to chain</button>
          ) : null}
          {acts.approve ? (
            <button type="button" className="btn btn-primary adj-btn"
              onClick={onApprove} disabled={busy}>Approve</button>
          ) : null}
          {acts.reject ? (
            <button type="button" className="btn btn-secondary adj-btn adj-btn-bad"
              onClick={onReject} disabled={busy}>Reject</button>
          ) : null}
          {row.status === 'REJECTED' && acts.raise_again ? (
            <button type="button" className="btn btn-secondary adj-btn"
              onClick={onRaiseAgain} disabled={busy}>Raise again</button>
          ) : null}
          {acts.archive ? (
            <button type="button" className="btn btn-secondary adj-btn"
              onClick={onArchive} disabled={busy}>Archive</button>
          ) : null}
        </div>
      ) : null}
      {acts && row.status === 'DRAFT' ? (
        <div className="adj-actions-note">
          Edit is open to the raiser and to Finance or Admin; Submit only to
          the raiser. Archive is Admin only. Every one of them is confirmed.
        </div>
      ) : null}
      {acts && row.status === 'IN_CHAIN' && acts.approve ? (
        <div className="adj-actions-note">
          Approve moves the entry to the next step, or releases it at the
          last. Both are staged behind a confirm.
        </div>
      ) : acts && row.status === 'IN_CHAIN' && acts.reject ? (
        <div className="adj-actions-note">
          Reject stays available {G.dash} any signing role may stop an entry,
          behind a confirm with a note.
        </div>
      ) : null}

      <div className="adj-foot">
        <span className="adj-foot-note">
          {busy
            ? 'Writing ' + G.ellipsis + ' the drawer stays open until it lands.'
            : 'Escape closes ' + G.dash + ' unless a write is mid-flight.'}
        </span>
        <button type="button" className="btn btn-secondary adj-btn-sm"
          onClick={onClose} disabled={busy}>Close</button>
      </div>
    </DetailDrawer>
  );
}
