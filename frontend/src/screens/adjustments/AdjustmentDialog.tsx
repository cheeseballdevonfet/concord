// ADJ-1 Partner Adjustments - the one form (create and edit). Gross is
// typed; GST, TDS and net are DERIVED BY THE SERVER at save from the
// partner master and the cycle's config - this dialog shows the partner's
// GST status and TDS basis and says the figures come from the server, it
// never computes a rupee (the mockup's live computed block is the one
// deliberate divergence, recorded in frontend/README.md). Save draft only -
// never save and submit. Client-side validation mirrors the server's field
// rules for instant feedback; the server's 400 is shown verbatim above the
// buttons and the fields open again.
import { useEffect, useRef, useState } from 'react';
import type { AdjustmentRow, PartnerRow } from '../../api/types';
import { Field, ModalShell } from '../../components/ModalShell';
import { useModalFocus, useModalKeys } from '../closure/useModal';
import { monthLabel } from '../../lib/format';
import { G } from '../../lib/glyphs';
import {
  DraftForm, EVIDENCE_MAX, REASON_MAX, entryRef, hasErrors, unansweredLine,
  validateDraft,
} from './adjustmentsLogic';
import type { KindOption } from './adjustmentsLogic';

export function AdjustmentDialog({
  mode, initial, editing, partners, partnersError, kinds, busy, error,
  onCancel, onSubmit, onDirty,
}: {
  mode: 'create' | 'edit';
  initial: DraftForm;
  editing: AdjustmentRow | null;
  partners: PartnerRow[] | null;
  partnersError: string | null;
  kinds: KindOption[];
  busy: boolean;
  error: string | null;
  onCancel: () => void;
  onSubmit: (form: DraftForm) => void;
  onDirty: (dirty: boolean) => void;
}) {
  const [form, setForm] = useState<DraftForm>(initial);
  const [touched, setTouched] = useState(false);
  const confirmRef = useRef<HTMLButtonElement>(null);
  useModalKeys(busy, onCancel, '.md-modal');
  useModalFocus(confirmRef);

  useEffect(() => {
    onDirty(JSON.stringify(form) !== JSON.stringify(initial));
  }, [form, initial, onDirty]);

  const partner = partners?.find((p) => String(p.id) === form.partner_id) ?? null;
  const errors = touched
    ? validateDraft(form, partner ? partner.is_payable : null,
      partner ? partner.non_payable_reason : null)
    : {};
  const complete = !hasErrors(validateDraft(form,
    partner ? partner.is_payable : null,
    partner ? partner.non_payable_reason : null));

  function set<K extends keyof DraftForm>(k: K, v: DraftForm[K]) {
    setForm((f) => ({ ...f, [k]: v }));
  }

  function submit() {
    setTouched(true);
    if (!complete) return;
    onSubmit(form);
  }

  const title = mode === 'create' ? 'New adjustment' : 'Edit adjustment';
  const sub = mode === 'edit' && editing
    ? <>{entryRef(editing)} {G.middot} {monthLabel(editing.cycle_month)} {G.middot} draft</>
    : undefined;
  const nonPayable = partner !== null && !partner.is_payable;

  return (
    <ModalShell
      title={title}
      sub={sub}
      intro={<>One amount, one reason, one partner. Gross is yours to type;
        GST and TDS are read from the partner master when the draft is
        saved.</>}
      busy={busy}
      busyLine={'Saving the draft' + G.ellipsis + ' one write in flight; the dialog stays open until the server answers.'}
      error={error}
      onCancel={onCancel}
      onConfirm={submit}
      confirmLabel={busy ? 'Saving' + G.ellipsis : 'Save draft'}
      confirmRef={confirmRef}
      disabled={touched && !complete}
      wide
    >
      <Field id="adj-f-partner" label="Partner" tag="required"
        error={errors.partner_id ?? null}>
        <select id="adj-f-partner" className="md-input" value={form.partner_id}
          disabled={busy || partners === null}
          onChange={(e) => set('partner_id', e.target.value)}>
          <option value="">
            {partners === null
              ? (partnersError ? 'Partner master unavailable' : 'Loading the partner master' + G.ellipsis)
              : 'Search the partner master'}
          </option>
          {(partners ?? []).map((p) => (
            <option key={p.id} value={String(p.id)}>
              {p.name}{p.is_payable ? '' : ' ' + G.dash + ' NON-PAYABLE'}
            </option>
          ))}
        </select>
        {partner ? (
          <div className={'adj-partner-sub' + (nonPayable ? ' is-bad' : '')}>
            {nonPayable ? (
              <span className="adj-nonpayable">NON-PAYABLE</span>
            ) : null}
            {partner.gst_registered ? 'GST-registered' : 'Not GST-registered'}
            {' '}{G.middot} TDS basis: {partner.tds_basis_label.toLowerCase()}
            {' '}{G.middot} {partner.is_payable ? 'payable' : 'not payable'}
          </div>
        ) : null}
        {partnersError ? (
          <div className="adj-partner-sub is-bad">{partnersError}</div>
        ) : null}
      </Field>

      <div className="md-grid">
        <Field id="adj-f-kind" label="Kind" tag="required" error={errors.kind ?? null}>
          <select id="adj-f-kind" className="md-input" value={form.kind}
            disabled={busy} onChange={(e) => set('kind', e.target.value)}>
            <option value="">Reward / Correction / Other</option>
            {kinds.map((k) => (
              <option key={k.value} value={k.value}>{k.label}</option>
            ))}
          </select>
        </Field>
        <Field id="adj-f-gross" label="Gross amount" tag="required"
          error={errors.gross_amount ?? null}>
          <div className="md-money">
            <span className="md-money-pre" aria-hidden="true">{G.rupee}</span>
            <input id="adj-f-gross" className="md-input md-num" type="text"
              inputMode="decimal" value={form.gross_amount} disabled={busy}
              placeholder="0.00"
              onChange={(e) => set('gross_amount', e.target.value)} />
          </div>
        </Field>
      </div>

      <div className="adj-computed" aria-live="polite">
        <div className="adj-computed-head">
          COMPUTED FROM THE PARTNER MASTER {G.middot} NOT TYPED
        </div>
        {partner ? (
          <div className="adj-computed-body">
            {partner.gst_registered
              ? 'GST is added at the configured rate for the cycle; '
              : 'No GST ' + G.dash + ' partner is not GST-registered; '}
            TDS at the {partner.tds_basis_label.toLowerCase()} basis.
            The exact figures are derived by the server when the draft is
            saved and shown in the drawer {G.dash} never typed, never
            computed here.
          </div>
        ) : (
          <div className="adj-computed-body">
            Choose a partner and type an amount. The rates come from the
            partner master and the organisation{G.quoteSR}s TDS basis. They
            are shown after the save, never typed.
          </div>
        )}
      </div>

      <Field id="adj-f-policy" label="Linked policy"
        hint={<>Optional. A number that is not in Concord is kept as typed
          {' '}{G.dash} it never blocks the save.</>}
        error={errors.linked_policy_no ?? null}>
        <input id="adj-f-policy" className="md-input mono" type="text"
          value={form.linked_policy_no} disabled={busy}
          placeholder="Policy number, if the amount points at one"
          onChange={(e) => set('linked_policy_no', e.target.value)} />
      </Field>

      <Field id="adj-f-reason" label="Reason" tag="required"
        hint={<>{form.reason.trim().length}/{REASON_MAX} {G.middot} 10{G.dash}500 characters.</>}
        error={errors.reason ?? null}>
        <textarea id="adj-f-reason" className="md-input" value={form.reason}
          maxLength={REASON_MAX} disabled={busy} rows={3}
          placeholder="Say why this amount is owed."
          onChange={(e) => set('reason', e.target.value)} />
      </Field>

      <Field id="adj-f-evidence" label="Evidence reference"
        hint={<>{form.evidence_ref.trim().length}/{EVIDENCE_MAX}</>}
        error={errors.evidence_ref ?? null}>
        <input id="adj-f-evidence" className="md-input" type="text"
          value={form.evidence_ref} maxLength={EVIDENCE_MAX} disabled={busy}
          placeholder="A mail date, a sheet name"
          onChange={(e) => set('evidence_ref', e.target.value)} />
      </Field>

      <div className="adj-dialog-foot" aria-live="polite">
        {touched && !complete
          ? unansweredLine(validateDraft(form,
            partner ? partner.is_payable : null,
            partner ? partner.non_payable_reason : null))
          : nonPayable
            ? 'No rupee is raised against a partner the master will not pay.'
            : 'Saving creates a draft. Submitting to the chain is its own confirmed step.'}
      </div>
    </ModalShell>
  );
}
