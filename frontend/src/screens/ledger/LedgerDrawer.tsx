// E5 Payment Ledger - the row drawer: one batch's settlement record, three
// independent tracks (Payment / TDS / GST), each either showing the evidence it
// was recorded with or offering the record action that captures it.
//
// This drawer RE-DERIVES NOTHING. Net payable and TDS are read from the
// already-computed batch; the full calc chain lives on Master Payout and is
// reached by the provenance link at the foot.
import { DetailDrawer } from '../../components/DetailDrawer';
import { AuditTimeline } from '../../components/ChainView';
import { StatusBadge } from '../../components/StatusBadge';
import type { LedgerRow } from '../../api/types';
import { dateLabel, formatMoney } from '../../lib/format';
import { G } from '../../lib/glyphs';
import {
  canResetPayment, compositeStatus, gstAction, gstStatusMeta, hasAdjustment,
  hasRecovery, orDash,
  paymentAction, paymentStatusMeta, settleFigure, tdsAction, tdsStatusMeta,
} from './ledgerLogic';
import type { TrackAction } from './ledgerLogic';

/** A date that may be absent: null / '' renders as a dash. dateLabel returns
 *  its input unchanged when it cannot parse, so it is never handed a blank. */
function dateOrDash(iso: string | null): string {
  return iso ? dateLabel(iso) : G.dash;
}

function KV({ k, v, mono = false, of = null }: {
  k: string; v: string; mono?: boolean; of?: string | null;
}) {
  return (
    <div className="lg-kv">
      <span className="lg-kv-k">{k}</span>
      <span className={'lg-kv-v' + (mono ? ' mono' : '')}>
        {v}
        {of ? <span className="lg-kv-of"> of {of}</span> : null}
      </span>
    </div>
  );
}

function Track({ name, label, meta, open, children, action }: {
  name: string;
  label: string;
  meta: { fg: string; bg: string; glyph: string };
  open: boolean;
  children?: React.ReactNode;
  action?: React.ReactNode;
}) {
  return (
    <section className={'lg-track' + (open ? ' is-open' : '')}>
      <div className="lg-track-head">
        <span className="lg-track-name">{name}</span>
        <span>
          <span className="sr-only">{name}: {label}.</span>
          <StatusBadge label={label} fg={meta.fg} bg={meta.bg} glyph={meta.glyph} />
        </span>
      </div>
      {children}
      {action ? <div className="lg-track-actions">{action}</div> : null}
    </section>
  );
}

/**
 * A record action. 'done' renders NOTHING - a recorded track is read-only
 * evidence, and a disabled "already recorded" button would be noise. 'blocked'
 * renders the control DISABLED with its reason inline, so an unavailable action
 * is always EXPLAINED rather than silently missing.
 */
function RecordAction({ label, action, onClick }: {
  label: string; action: TrackAction; onClick: () => void;
}) {
  if (action.kind === 'done') return null;
  const blocked = action.kind === 'blocked';
  return (
    <>
      <button
        type="button"
        className="btn btn-secondary lg-btn-sm"
        disabled={blocked}
        onClick={onClick}
      >
        {label}
      </button>
      {blocked ? <div className="lg-blocked">{action.reason}</div> : null}
    </>
  );
}

export function LedgerDrawer({
  open, row, cycleLabel, canEdit, busy, onClose, onRecordPayment, onRecordTds,
  onRecordGst, onResetPayment, onOpenDerivation,
}: {
  open: boolean;
  row: LedgerRow | null;
  cycleLabel: string;
  canEdit: boolean;
  busy: boolean;
  onClose: () => void;
  onRecordPayment: () => void;
  onResetPayment: () => void;
  onRecordTds: () => void;
  onRecordGst: () => void;
  onOpenDerivation: (row: LedgerRow) => void;
}) {
  if (row === null) {
    return <DetailDrawer open={open} onClose={onClose} ariaLabel="Settlement record" />;
  }

  const composite = compositeStatus(row);
  const pay = paymentStatusMeta(row.payment_status);
  const tds = tdsStatusMeta(row.tds_status);
  const gst = gstStatusMeta(row.gst_status);

  const payAction = paymentAction(row);
  const tdsAct = tdsAction(row);
  const gstAct = gstAction(row);

  const paidSomething = row.amount_paid !== null;

  return (
    <DetailDrawer
      open={open}
      onClose={onClose}
      busy={busy}
      ariaLabel={'Settlement record for ' + row.partner}
      heading={row.partner}
      sub={cycleLabel + ' ' + G.middot + ' Run ' + row.run_no}
      badge={{
        label: composite.label, fg: composite.fg, bg: composite.bg,
        glyph: composite.glyph,
      }}
    >
      {/* The figures the row carries - READ from the computed batch. */}
      <div className="lg-figs">
        <div className="lg-fig">
          <div className="lg-fig-lab">NET PAYABLE</div>
          <div className="lg-fig-val">{formatMoney(row.net_payable)}</div>
        </div>
        {hasAdjustment(row) ? (
          // ADJ-1 build note 4: of which released adjustment lines - inside
          // the net above (footed with the policy rows), never added again.
          <div className="lg-fig">
            <div className="lg-fig-lab">OF WHICH ADJUSTMENTS</div>
            <div className="lg-fig-val">{formatMoney(row.adjustments)}</div>
          </div>
        ) : null}
        {/* GAP-S5a R2: only when a recovery was netted - the deduction and
            the figure a payment actually settles. Absent otherwise (the
            net IS the amount payable then). */}
        {hasRecovery(row) ? (
          <>
            <div className="lg-fig">
              <div className="lg-fig-lab">LESS RECOVERIES</div>
              <div className="lg-fig-val">{formatMoney(row.recovered)}</div>
            </div>
            <div className="lg-fig">
              <div className="lg-fig-lab">AMOUNT PAYABLE</div>
              <div className="lg-fig-val">{formatMoney(row.amount_payable)}</div>
            </div>
          </>
        ) : null}
        <div className="lg-fig">
          <div className="lg-fig-lab">TDS</div>
          <div className="lg-fig-val">{formatMoney(row.tds)}</div>
        </div>
      </div>

      {/* The role gate mirror - shown ONCE, in place of the record actions. */}
      {!canEdit ? (
        <div className="lg-rolenote">
          <svg width="14" height="14" viewBox="0 0 12 12" fill="none"
            stroke="currentColor" strokeWidth={1.5} strokeLinecap="round"
            strokeLinejoin="round" aria-hidden="true">
            <rect x="2.5" y="5.2" width="7" height="5" rx="1" />
            <path d="M4 5.2V4a2 2 0 0 1 4 0v1.2" />
          </svg>
          <div className="lg-rolenote-text">
            <strong>View only</strong> {G.dash} recording payment, TDS and GST
            facts is Finance / Admin.
          </div>
        </div>
      ) : null}

      <Track
        name="PAYMENT"
        label={row.payment_status_label}
        meta={pay}
        open={row.payment_status !== 'PAID'}
        action={canEdit ? (
          <>
            <RecordAction
              label="Record payment"
              action={payAction}
              onClick={onRecordPayment}
            />
            {canResetPayment(row.payment_status) ? (
              <button
                type="button"
                className="btn btn-secondary lg-btn-sm"
                disabled={busy}
                onClick={onResetPayment}
                title="For a payment recorded wrongly - it goes back to pending"
              >
                Reset payment record
              </button>
            ) : null}
          </>
        ) : null}
      >
        <KV
          k="Amount paid"
          v={formatMoney(row.amount_paid)}
          mono
          of={paidSomething && row.payment_status === 'PARTIAL'
            ? formatMoney(settleFigure(row)) : null}
        />
        {/* LEDGER-UX-1: with more than one transfer the amount is the
            total and the date and reference are the LATEST transfer's -
            every transfer is in the compliance history below. */}
        <KV
          k={row.payment_transfers > 1 ? 'Latest transfer on' : 'Paid on'}
          v={dateOrDash(row.paid_on)}
        />
        <KV
          k={row.payment_transfers > 1
            ? 'Latest reference (UTR / NEFT)' : 'Reference (UTR / NEFT)'}
          v={orDash(row.payment_reference)}
          mono
        />
        {row.payment_transfers > 1 ? (
          <div className="lg-track-prose">
            {row.payment_transfers} transfers make up the amount paid
            {' '}{G.dash} each is in the compliance history below.
          </div>
        ) : null}
        {row.notes ? <KV k="Notes" v={row.notes} /> : null}
      </Track>

      <Track
        name="TDS DEPOSIT"
        label={row.tds_status_label}
        meta={tds}
        open={row.tds_status === 'PENDING'}
        action={canEdit ? (
          <RecordAction
            label="Record TDS deposit"
            action={tdsAct}
            onClick={onRecordTds}
          />
        ) : null}
      >
        <KV k="TDS amount" v={formatMoney(row.tds)} mono />
        {row.tds_status === 'DEPOSITED' ? (
          <>
            <KV k="Deposited on" v={dateOrDash(row.tds_deposited_on)} />
            <KV k="Challan reference" v={orDash(row.tds_challan_ref)} mono />
          </>
        ) : null}
      </Track>

      <Track
        name="GST DEPOSIT"
        label={row.gst_status_label}
        meta={gst}
        open={row.gst_status === 'AWAITING'}
        action={canEdit ? (
          <RecordAction
            label="Record GST deposit"
            action={gstAct}
            onClick={onRecordGst}
          />
        ) : null}
      >
        {row.gst_status === 'DEPOSITED' ? (
          <KV k="GST return period" v={orDash(row.gst_period)} mono />
        ) : row.gst_status === 'AWAITING' ? (
          <div className="lg-track-prose">
            This GST-registered partner has not yet deposited GST for the
            period.
          </div>
        ) : (
          <div className="lg-track-prose">
            {row.partner} is not GST-registered {G.dash} there is no GST
            deposit to record.
          </div>
        )}
      </Track>

      {/* Spec section 11: a v1 non-goal, shown only as a clearly secondary
        * "coming later" affordance so it never reads as working today. */}
      {/* LEDGER-RESET-1: a wrong payment record is reset to pending and
        * recorded again; the history keeps both. TDS and GST records are
        * not corrected here. */}
      <div className="lg-future">
        <span>A payment recorded wrongly is reset to pending (Reset payment
          record) and recorded again {G.dash} the history keeps both.</span>
      </div>

      <div className="lg-sect-cap">COMPLIANCE HISTORY</div>
      {row.history.length > 0 ? (
        <AuditTimeline events={row.history} />
      ) : (
        <div className="lg-history-empty">No facts recorded yet.</div>
      )}

      <div className="lg-prov">
        <button
          type="button"
          className="lg-prov-link"
          onClick={() => onOpenDerivation(row)}
        >
          <span aria-hidden="true">{G.neArrow}</span>
          View payout derivation
        </button>
        <div className="lg-prov-sub">
          The full calc chain lives on Master Payout {G.dash} this drawer
          records, it does not re-derive.
        </div>
      </div>

      <div className="lg-foot">
        <span className="lg-foot-note">
          {busy
            ? 'Recording ' + G.ellipsis + ' the drawer stays open until it lands.'
            : 'Escape closes ' + G.dash + ' unless a record is mid-save.'}
        </span>
        <button
          type="button"
          className="btn btn-secondary lg-btn-sm"
          onClick={onClose}
          disabled={busy}
        >
          Close
        </button>
      </div>
    </DetailDrawer>
  );
}
