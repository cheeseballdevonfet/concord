// E5 Payment Ledger - the three record modals. These are the app's role-gated
// confirm recipe (VendorSync CommitConfirm / Users ConfirmDialog) EXTENDED with
// the typed fields each fact needs - not a new component family. They are the
// first modals in this codebase to carry real inputs, so the field markup is
// the mis-mappings MappingDrawer recipe under the `lg-` prefix.
//
// Every one of them RECORDS a fact that already happened outside the platform.
// Nothing here pays, sends or dispatches (seam (b)), and no reference is ever
// generated - a human types the one the bank or the challan gave them.
import { useEffect, useRef, useState } from 'react';
import type { ReactNode, RefObject } from 'react';
import type { LedgerRow } from '../../api/types';
import { SegmentedFilter } from '../rate-grids/SegmentedFilter';
import { dateLabel, formatMoney } from '../../lib/format';
import { G } from '../../lib/glyphs';
import {
  groupAmount, hasAdjustment, hasRecovery, normalizeAmount, orDash,
  settleFigure, validateAmount,
  validateChallan, validateDate, validatePaidOn, validatePeriod,
  validateReference, validateResetReason,
} from './ledgerLogic';

/**
 * Move focus INTO the modal on open (the confirm button) and RESTORE it to
 * whatever was focused before - the drawer's Record trigger - on close, the
 * DetailDrawer.tsx pattern. On the SUCCESS path the parent then moves focus to
 * the role="status" flash (that effect runs after this cleanup, so it wins);
 * on Cancel / Escape nothing else claims focus, so it lands back on the
 * trigger instead of falling to <body> (WCAG 2.4.3).
 */
function useModalFocus(confirmRef: RefObject<HTMLButtonElement>) {
  useEffect(() => {
    const restore = document.activeElement as HTMLElement | null;
    confirmRef.current?.focus();
    return () => { restore?.focus?.(); };
  }, [confirmRef]);
}

/**
 * Focus-trap + Escape for a record modal.
 *
 * CAPTURE phase on purpose: this modal opens OVER the DetailDrawer, whose own
 * Escape listener is a bubble-phase handler on `document`. Handling here first
 * (and stopping propagation) means Escape closes the MODAL only - never the
 * modal and the drawer underneath it in one keystroke.
 *
 * The focusable selector excludes tabindex="-1" so the SegmentedFilter's
 * roving-tabindex segments (only the active one is tabbable) cannot become the
 * trap's "first" node and break the shift-Tab wrap. During busy every control
 * is disabled, so the trap simply has nothing to cycle - and Escape is refused.
 */
function useModalKeys(busy: boolean, onCancel: () => void, sel: string) {
  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if (e.key === 'Escape') {
        e.stopPropagation();
        if (!busy) onCancel();     // a close is REFUSED mid-record
        return;
      }
      if (e.key !== 'Tab') return;
      const modal = document.querySelector(sel);
      if (!modal) return;
      const focusables = modal.querySelectorAll<HTMLElement>(
        'button:not([disabled]):not([tabindex="-1"]), [href], '
        + 'input:not([disabled]), select:not([disabled]), '
        + 'textarea:not([disabled]), [tabindex]:not([tabindex="-1"])');
      if (focusables.length === 0) return;
      const first = focusables[0];
      const last = focusables[focusables.length - 1];
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault(); last.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault(); first.focus();
      }
    }
    document.addEventListener('keydown', onKey, true);
    return () => document.removeEventListener('keydown', onKey, true);
  }, [busy, onCancel, sel]);
}

function ModalShell({ title, sub, busy, busyLine, error, onCancel, onConfirm,
  confirmLabel, confirmRef, disabled = false, children }: {
  title: string;
  sub: ReactNode;
  busy: boolean;
  busyLine: string;
  error: string | null;
  onCancel: () => void;
  onConfirm: () => void;
  confirmLabel: string;
  confirmRef: RefObject<HTMLButtonElement>;
  disabled?: boolean;
  children: ReactNode;
}) {
  return (
    <div className="lg-modal-backdrop" role="presentation" onClick={onCancel}>
      <div
        className="lg-modal mp-scroll"
        role="dialog"
        aria-modal="true"
        aria-label={title}
        aria-busy={busy}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="lg-modal-title">{title}</div>
        <div className="lg-modal-sub">{sub}</div>

        {busy ? (
          <div className="lg-modal-progress">
            <span className="lg-spinner" aria-hidden="true" />
            <span>{busyLine}</span>
          </div>
        ) : null}

        {/* No aria-hidden wrapper: during busy EVERY control below is truly
          * disabled (inputs + the segmented toggle), so there is no focusable
          * node to hide - the dialog's aria-busy + the spinner announce the
          * in-flight state. An aria-hidden container with a focusable child is
          * a WCAG 4.1.2 violation, which the disable-everything approach avoids. */}
        {children}

        {/* The server's own words, verbatim - never a generic failure line. */}
        {error ? (
          <div className="lg-modal-error" role="alert">
            <span aria-hidden="true">{G.triangle}</span>
            <span>{error}</span>
          </div>
        ) : null}

        <div className="lg-modal-actions">
          <button
            type="button"
            className="btn btn-secondary lg-btn-sm"
            onClick={onCancel}
            disabled={busy}
          >
            Cancel
          </button>
          <button
            ref={confirmRef}
            type="button"
            className="btn btn-primary lg-btn-sm"
            onClick={onConfirm}
            disabled={busy || disabled}
          >
            {busy ? 'Recording...' : confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}

function Field({ id, label, hint, error, children }: {
  id: string; label: string; hint?: ReactNode; error: string | null;
  children: ReactNode;
}) {
  return (
    <div className="lg-field">
      <label className="lg-lab" htmlFor={id}>{label}</label>
      {hint ? <div className="lg-hint">{hint}</div> : null}
      {children}
      {error ? (
        <div className="lg-err" role="alert">
          <span aria-hidden="true">{G.triangle}</span>
          <span>{error}</span>
        </div>
      ) : null}
    </div>
  );
}

// ---------------------------------------------------------------------------
// modal-payment
// ---------------------------------------------------------------------------
export interface PaymentBody {
  status: 'PAID' | 'PARTIAL';
  amount_paid: string;
  payment_reference: string;
  // PAY-11 / LEDGER-UX-1: always sent - the server refuses a payment without it.
  paid_on: string;
  notes?: string;
}

export function RecordPaymentModal({ row, busy, error, onCancel, onSubmit }: {
  row: LedgerRow;
  busy: boolean;
  error: string | null;
  onCancel: () => void;
  onSubmit: (body: PaymentBody) => void;
}) {
  // PAID is the default and prefills the amount to the AMOUNT PAYABLE (the
  // net less any recoveries netted into the batch - GAP-S5a R2) - the
  // common case is a full settlement, and the figure is the server's, not
  // a typed guess.
  //
  // LEDGER-UX-1: on a PART-PAID payout this records ANOTHER transfer. The
  // server ADDS it to what is already recorded (it never replaces it), so the
  // form is about this transfer alone: its figure is the balance still to pay
  // - the server's, never subtracted here - and the part payment already
  // recorded is stated above the fields.
  const partPaid = row.payment_status === 'PARTIAL';
  const payable = partPaid ? row.balance_payable : settleFigure(row);
  const figure = partPaid ? 'balance still to pay' : 'amount payable';
  // LEDGER-UX-2 item 6: a batch recovered IN FULL settles at 0.00 - no
  // bank transfer exists, so the reference and the date are optional here;
  // left blank the server records 'NIL - nothing transferred' and today.
  const zeroSettle = !partPaid && parseFloat(payable ?? '') === 0;
  const [status, setStatus] = useState<'PAID' | 'PARTIAL'>('PAID');
  const [amount, setAmount] = useState(groupAmount(payable));
  const [reference, setReference] = useState('');
  const [paidOn, setPaidOn] = useState('');
  const [notes, setNotes] = useState('');
  const [touched, setTouched] = useState(false);
  const confirmRef = useRef<HTMLButtonElement>(null);

  useModalKeys(busy, onCancel, '.lg-modal');
  useModalFocus(confirmRef);

  function pickStatus(next: string) {
    const s = next === 'PARTIAL' ? 'PARTIAL' : 'PAID';
    setStatus(s);
    // Switching back to PAID restores the full net; PARTIAL clears it so the
    // operator states the real part-amount rather than editing a prefill.
    if (s === 'PAID') setAmount(groupAmount(payable));
    else if (amount === groupAmount(payable)) setAmount('');
  }

  const amountErr = touched ? validateAmount(amount, status, payable, figure) : null;
  const refErr = touched && !zeroSettle ? validateReference(reference) : null;
  const dateErr = touched && !zeroSettle ? validatePaidOn(paidOn) : null;

  function submit() {
    setTouched(true);
    if (validateAmount(amount, status, payable, figure)
      || (!zeroSettle
        && (validateReference(reference) || validatePaidOn(paidOn)))) return;
    onSubmit({
      status,
      amount_paid: normalizeAmount(amount),
      payment_reference: reference.trim(),
      paid_on: paidOn.trim(),
      notes: notes.trim() || undefined,
    });
  }

  return (
    <ModalShell
      title={'Record payment ' + G.dash + ' ' + row.partner}
      sub={hasRecovery(row) ? (
        <>Amount payable <span className="mono">{formatMoney(settleFigure(row))}</span>
          {' '}(net <span className="mono">{formatMoney(row.net_payable)}</span>
          {' '}less recoveries <span className="mono">{formatMoney(row.recovered)}</span>)
          {hasAdjustment(row) ? (
            // ADJ-1 build note 4: of which adjustment lines, inside the net
            <>{' '}(incl. adjustments <span className="mono">{formatMoney(row.adjustments)}</span>)</>
          ) : null}
          {' '}{G.middot} Run {row.run_no}</>
      ) : (
        <>Net payable <span className="mono">{formatMoney(row.net_payable)}</span>
          {hasAdjustment(row) ? (
            // ADJ-1 build note 4: of which adjustment lines, inside the net
            <>{' '}(incl. adjustments <span className="mono">{formatMoney(row.adjustments)}</span>)</>
          ) : null}
          {' '}{G.middot} Run {row.run_no}</>
      )}
      busy={busy}
      busyLine={'Recording the payment' + G.ellipsis}
      error={error}
      onCancel={onCancel}
      onConfirm={submit}
      confirmLabel="Record payment"
      confirmRef={confirmRef}
    >
      {partPaid ? (
        <div className="lg-modal-warn">
          <strong>{formatMoney(row.amount_paid)} is already recorded</strong>
          {' '}({row.payment_transfers > 1
            ? row.payment_transfers + ' transfers; the latest paid ' : 'paid '}
          {row.paid_on ? dateLabel(row.paid_on) : G.dash}, reference{' '}
          <span className="mono">{orDash(row.payment_reference)}</span>).
          {' '}Enter only this transfer {G.dash} it is added to that, never
          replaces it. Balance still to pay{' '}
          <span className="mono">{formatMoney(row.balance_payable)}</span>.
        </div>
      ) : null}

      <div className="lg-field">
        <span className="lg-lab" id="lg-paystatus-lab">Settlement</span>
        <SegmentedFilter
          segments={[
            { key: 'PAID', label: 'Paid in full' },
            { key: 'PARTIAL', label: 'Part payment' },
          ]}
          active={status}
          onChange={pickStatus}
          label="Was this a full settlement or a part payment?"
          segWidth={104}
          disabled={busy}
        />
      </div>

      <Field
        id="lg-amount"
        label="Amount paid *"
        error={amountErr}
        hint={partPaid
          ? (status === 'PAID'
            ? 'This transfer must settle the balance still to pay.'
            : 'A part payment must be less than the balance still to pay.')
          : (status === 'PAID'
            ? 'A full settlement must equal the net payable.'
            : 'A part payment must be less than the net payable.')}
      >
        <div className="lg-money">
          <span className="lg-money-pre" aria-hidden="true">{G.rupee}</span>
          <input
            id="lg-amount"
            className="lg-input lg-num"
            type="text"
            inputMode="decimal"
            value={amount}
            disabled={busy}
            onChange={(e) => setAmount(e.target.value)}
            onBlur={() => setTouched(true)}
            aria-invalid={amountErr ? true : undefined}
            style={amountErr ? { borderColor: 'var(--bad)' } : undefined}
          />
        </div>
      </Field>

      <Field
        id="lg-reference"
        label={zeroSettle
          ? 'Payment reference (UTR / NEFT)'
          : 'Payment reference (UTR / NEFT) *'}
        error={refErr}
        hint={zeroSettle
          ? 'Nothing was transferred (recovered in full). Left blank, the record reads NIL.'
          : 'The reference your bank returned. The platform stores it; it never generates one.'}
      >
        <input
          id="lg-reference"
          className="lg-input mono"
          type="text"
          value={reference}
          disabled={busy}
          onChange={(e) => setReference(e.target.value)}
          onBlur={() => setTouched(true)}
          aria-invalid={refErr ? true : undefined}
          style={refErr ? { borderColor: 'var(--bad)' } : undefined}
        />
      </Field>

      <Field id="lg-paidon"
        label={zeroSettle ? 'Paid on' : 'Paid on *'} error={dateErr}
        hint={zeroSettle
          ? 'No transfer to date. Left blank, today (the recording day) stands.'
          : 'The value date on the transfer. Required: the TDS and GST deadlines count from it.'}>
        <input
          id="lg-paidon"
          className="lg-input mono"
          type="date"
          value={paidOn}
          disabled={busy}
          onChange={(e) => setPaidOn(e.target.value)}
          aria-invalid={dateErr ? true : undefined}
        />
      </Field>

      <Field id="lg-notes" label="Notes" error={null} hint="Optional.">
        <input
          id="lg-notes"
          className="lg-input"
          type="text"
          value={notes}
          disabled={busy}
          onChange={(e) => setNotes(e.target.value)}
        />
      </Field>

      <div className="lg-modal-warn">
        <strong>This records a payment that was made outside the
        platform.</strong> The platform makes no payment {G.dash} it stores the
        reference you enter. Recorded in the audit log.
      </div>
    </ModalShell>
  );
}

// ---------------------------------------------------------------------------
// modal-tds
// ---------------------------------------------------------------------------
export function RecordTdsModal({ row, busy, error, onCancel, onSubmit }: {
  row: LedgerRow;
  busy: boolean;
  error: string | null;
  onCancel: () => void;
  onSubmit: (body: { challan_ref: string; deposited_on?: string }) => void;
}) {
  const [challan, setChallan] = useState('');
  const [depositedOn, setDepositedOn] = useState('');
  const [touched, setTouched] = useState(false);
  const confirmRef = useRef<HTMLButtonElement>(null);

  useModalKeys(busy, onCancel, '.lg-modal');
  useModalFocus(confirmRef);

  const challanErr = touched ? validateChallan(challan) : null;
  const dateErr = touched ? validateDate(depositedOn) : null;

  function submit() {
    setTouched(true);
    if (validateChallan(challan) || validateDate(depositedOn)) return;
    onSubmit({
      challan_ref: challan.trim(),
      deposited_on: depositedOn.trim() || undefined,
    });
  }

  return (
    <ModalShell
      title={'Record TDS deposit ' + G.dash + ' ' + row.partner}
      sub={<>TDS deducted on this batch{' '}
        <span className="mono">{formatMoney(row.tds)}</span></>}
      busy={busy}
      busyLine={'Recording the TDS deposit' + G.ellipsis}
      error={error}
      onCancel={onCancel}
      onConfirm={submit}
      confirmLabel="Record deposit"
      confirmRef={confirmRef}
    >
      <div className="lg-field">
        <span className="lg-lab">TDS amount</span>
        <div className="lg-readonly">{formatMoney(row.tds)}</div>
        <div className="lg-hint">
          Read-only {G.dash} the figure comes from the computed batch.
        </div>
      </div>

      <Field
        id="lg-challan"
        label="TDS challan reference *"
        error={challanErr}
        hint="The CIN / challan identifier from the deposit."
      >
        <input
          id="lg-challan"
          className="lg-input mono"
          type="text"
          value={challan}
          disabled={busy}
          onChange={(e) => setChallan(e.target.value)}
          onBlur={() => setTouched(true)}
          aria-invalid={challanErr ? true : undefined}
          style={challanErr ? { borderColor: 'var(--bad)' } : undefined}
        />
      </Field>

      <Field id="lg-tdsdate" label="Deposited on" error={dateErr}
        hint="Optional.">
        <input
          id="lg-tdsdate"
          className="lg-input mono"
          type="date"
          value={depositedOn}
          disabled={busy}
          onChange={(e) => setDepositedOn(e.target.value)}
          aria-invalid={dateErr ? true : undefined}
        />
      </Field>

      <div className="lg-modal-warn">
        Records that the TDS deducted on this batch was deposited to the
        government. <strong>Recorded with its challan, never a bare
        flag.</strong>
      </div>
    </ModalShell>
  );
}

// ---------------------------------------------------------------------------
// modal-gst (no date field - the endpoint accepts only the period)
// ---------------------------------------------------------------------------
export function RecordGstModal({ row, busy, error, onCancel, onSubmit }: {
  row: LedgerRow;
  busy: boolean;
  error: string | null;
  onCancel: () => void;
  onSubmit: (body: { gst_period: string }) => void;
}) {
  const [period, setPeriod] = useState('');
  const [touched, setTouched] = useState(false);
  const confirmRef = useRef<HTMLButtonElement>(null);

  useModalKeys(busy, onCancel, '.lg-modal');
  useModalFocus(confirmRef);

  const periodErr = touched ? validatePeriod(period) : null;

  function submit() {
    setTouched(true);
    if (validatePeriod(period)) return;
    onSubmit({ gst_period: period.trim() });
  }

  return (
    <ModalShell
      title={'Record GST deposit ' + G.dash + ' ' + row.partner}
      sub="A GST-registered partner's own deposit for the period."
      busy={busy}
      busyLine={'Recording the GST deposit' + G.ellipsis}
      error={error}
      onCancel={onCancel}
      onConfirm={submit}
      confirmLabel="Record deposit"
      confirmRef={confirmRef}
    >
      <Field
        id="lg-period"
        label="GST return period *"
        error={periodErr}
        hint="e.g. 2026-07"
      >
        <input
          id="lg-period"
          className="lg-input mono"
          type="text"
          value={period}
          disabled={busy}
          placeholder="2026-07"
          onChange={(e) => setPeriod(e.target.value)}
          onBlur={() => setTouched(true)}
          aria-invalid={periodErr ? true : undefined}
          style={periodErr ? { borderColor: 'var(--bad)' } : undefined}
        />
      </Field>

      <div className="lg-modal-warn">
        Records that this GST-registered partner deposited their GST for the
        period. <strong>The platform files nothing on their behalf.</strong>
      </div>
    </ModalShell>
  );
}

// ---------------------------------------------------------------------------
// modal-reset (LEDGER-RESET-1): a wrong payment record back to pending
// ---------------------------------------------------------------------------
export function ResetPaymentModal({ row, busy, error, onCancel, onSubmit }: {
  row: LedgerRow;
  busy: boolean;
  error: string | null;
  onCancel: () => void;
  onSubmit: (body: { reason: string }) => void;
}) {
  const [reason, setReason] = useState('');
  const [touched, setTouched] = useState(false);
  const confirmRef = useRef<HTMLButtonElement>(null);

  useModalKeys(busy, onCancel, '.lg-modal');
  useModalFocus(confirmRef);

  const reasonErr = touched ? validateResetReason(reason) : null;

  function submit() {
    setTouched(true);
    if (validateResetReason(reason)) return;
    onSubmit({ reason: reason.trim() });
  }

  return (
    <ModalShell
      title={'Reset payment record ' + G.dash + ' ' + row.partner}
      sub="For a payment recorded wrongly: a typo, a transfer recorded out of order, a bounced transfer."
      busy={busy}
      busyLine={'Resetting the payment record' + G.ellipsis}
      error={error}
      onCancel={onCancel}
      onConfirm={submit}
      confirmLabel="Reset to pending"
      confirmRef={confirmRef}
    >
      <Field
        id="lg-reset-reason"
        label="Reason *"
        error={reasonErr}
        hint="Kept in the compliance history with your name."
      >
        <textarea
          id="lg-reset-reason"
          className="lg-input"
          rows={2}
          value={reason}
          disabled={busy}
          maxLength={500}
          onChange={(e) => setReason(e.target.value)}
          onBlur={() => setTouched(true)}
          aria-invalid={reasonErr ? true : undefined}
          style={reasonErr ? { borderColor: 'var(--bad)' } : undefined}
        />
      </Field>

      <div className="lg-modal-warn">
        The payment goes back to pending with no amount, date or reference;
        the TDS and GST records stay as they are. Then record each transfer
        again. <strong>Nothing is paid or reversed at the bank.</strong>
      </div>
    </ModalShell>
  );
}
