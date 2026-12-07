// Closure resolve actions - the four modals that put master onboarding NEXT
// TO the problem (the unresolved-names rollup). This is the ledger
// RecordModals recipe re-instantiated under the closure prefix (the vs -> ur
// -> lg -> cl lineage): the same shell, capture-phase focus trap,
// lock-in-flight buttons and VERBATIM server-error surface - not a new
// component family. The pickers follow the MappingDrawer select recipe.
//
// Every modal RESOLVES a name the masters do not know - map a spelling to an
// existing master (an alias) or create the missing master. None of them
// touches the staged rows: the rollup entry disappears only after the
// EXPLICIT Re-check act (never automatic). The server re-enforces every
// gate; a 400/403 is rendered verbatim inline (the refusal is the product
// speaking - NO SILENT WRONG PAYOUT extends to presentation).
import { useEffect, useRef, useState } from 'react';
import type { ReactNode, RefObject } from 'react';
import { api } from '../../api/client';
import type { PartnerLookalike } from '../../api/types';
import type { PartnerCreateForm } from './closureResolveLogic';
import {
  PARTNER_TYPE_OPTIONS, TDS_BASIS_OPTIONS, emptyPartnerForm,
  partnerCreatePayload, partnerFormValid, validatePartnerForm,
} from './closureResolveLogic';
import { G } from '../../lib/glyphs';
import { useModalFocus, useModalKeys } from './useModal';
import type { RelistedRow } from '../../api/types';
import {
  distinctReasonError, distinctWarning, earlierListing, thisListing,
} from './distinctLogic';
import type { WithdrawState } from './withdrawLogic';
import { reasonError } from './withdrawLogic';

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
    <div className="cl-rm-backdrop" role="presentation" onClick={onCancel}>
      <div
        className="cl-rm mp-scroll"
        role="dialog"
        aria-modal="true"
        aria-label={title}
        aria-busy={busy}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="cl-rm-title">{title}</div>
        <div className="cl-rm-sub">{sub}</div>

        {busy ? (
          <div className="cl-rm-progress">
            <span className="cl-rm-spinner" aria-hidden="true" />
            <span>{busyLine}</span>
          </div>
        ) : null}

        {children}

        {/* The server's own words, verbatim - never a generic failure line. */}
        {error ? (
          <div className="cl-rm-error" role="alert">
            <span aria-hidden="true">{G.triangle}</span>
            <span>{error}</span>
          </div>
        ) : null}

        <div className="cl-rm-actions">
          <button
            type="button"
            className="btn btn-secondary cl-btn-sm"
            onClick={onCancel}
            disabled={busy}
          >
            Cancel
          </button>
          <button
            ref={confirmRef}
            type="button"
            className="btn btn-primary cl-btn-sm"
            onClick={onConfirm}
            disabled={busy || disabled}
          >
            {busy ? 'Working...' : confirmLabel}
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
    <div className="cl-rm-field">
      <label className="cl-rm-lab" htmlFor={id}>{label}</label>
      {hint ? <div className="cl-rm-hint">{hint}</div> : null}
      {children}
      {error ? (
        <div className="cl-rm-err" role="alert">
          <span aria-hidden="true">{G.triangle}</span>
          <span>{error}</span>
        </div>
      ) : null}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Map a spelling to an EXISTING master (insurer or partner picker). One
// component: the two acts are the same shape - pick the master this raw
// spelling is an alias of. Options arrive from the parent (null = loading);
// the picker never auto-creates.
// ---------------------------------------------------------------------------
export function MapToExistingModal({ master, spelling, rowCount, options,
  busy, error, onCancel, onSubmit }: {
  master: 'insurer' | 'partner';
  spelling: string;
  rowCount: number;
  /** null while the master list loads; then id + display name pairs. */
  options: Array<{ id: number; name: string }> | null;
  busy: boolean;
  error: string | null;
  onCancel: () => void;
  onSubmit: (targetId: number) => void;
}) {
  const [targetId, setTargetId] = useState<number | ''>('');
  const confirmRef = useRef<HTMLButtonElement>(null);
  useModalKeys(busy, onCancel, '.cl-rm');
  useModalFocus(confirmRef);

  const target = options?.find((o) => o.id === targetId) ?? null;

  return (
    <ModalShell
      title={'Map to existing ' + master}
      sub={<>{G.quoteL}{spelling}{G.quoteR} {G.middot} {rowCount} staged row
        {rowCount === 1 ? '' : 's'} waiting on it</>}
      busy={busy}
      busyLine={'Mapping the spelling' + G.ellipsis}
      error={error}
      onCancel={onCancel}
      onConfirm={() => { if (targetId !== '') onSubmit(targetId); }}
      confirmLabel="Map spelling"
      confirmRef={confirmRef}
      disabled={targetId === ''}
    >
      <Field
        id="cl-rm-target"
        label={master === 'insurer' ? 'Insurer *' : 'Partner *'}
        error={null}
        hint={'The master this spelling belongs to. The mapping is an '
          + 'ALIAS: the master itself is not changed.'}
      >
        <select
          id="cl-rm-target"
          className="cl-rm-input"
          value={targetId === '' ? '' : String(targetId)}
          disabled={busy || options === null}
          onChange={(e) => setTargetId(
            e.target.value === '' ? '' : Number(e.target.value))}
        >
          <option value="">
            {options === null ? 'Loading masters...' : 'Choose...'}
          </option>
          {(options ?? []).map((o) => (
            <option key={o.id} value={String(o.id)}>{o.name}</option>
          ))}
        </select>
        {options !== null && options.length === 0 ? (
          <div className="cl-rm-hint" style={{ marginTop: 6 }}>
            No {master}s exist yet {G.dash} create one instead.
          </div>
        ) : null}
      </Field>

      {target ? (
        <div className="cl-rm-confirmline">
          {G.quoteL}{spelling}{G.quoteR} {G.arrow} {target.name}
        </div>
      ) : null}

      <div className="cl-rm-warn">
        The staged rows do not change yet {G.dash} run{' '}
        <strong>Re-check batch</strong> afterwards to re-resolve them.
        Recorded in the audit log.
      </div>
    </ModalShell>
  );
}

// ---------------------------------------------------------------------------
// Add the spelling as a NEW insurer (name prefilled, editable).
// ---------------------------------------------------------------------------
export function NewInsurerModal({ spelling, rowCount, busy, error, onCancel,
  onSubmit }: {
  spelling: string;
  rowCount: number;
  busy: boolean;
  error: string | null;
  onCancel: () => void;
  onSubmit: (canonicalName: string) => void;
}) {
  const [name, setName] = useState(spelling);
  // Errors surface on a SUBMIT attempt, never on blur: a blur-triggered
  // error grows the modal on the very mousedown that blurred the field,
  // stealing the click the user was making (the s60 browser-verify find).
  const [attempted, setAttempted] = useState(false);
  const confirmRef = useRef<HTMLButtonElement>(null);
  useModalKeys(busy, onCancel, '.cl-rm');
  useModalFocus(confirmRef);

  const nameErr = attempted && name.trim() === ''
    ? 'A canonical insurer name is required.' : null;

  function submit() {
    setAttempted(true);
    if (name.trim() === '') return;
    onSubmit(name.trim());
  }

  return (
    <ModalShell
      title="Add as new insurer"
      sub={<>{G.quoteL}{spelling}{G.quoteR} {G.middot} {rowCount} staged row
        {rowCount === 1 ? '' : 's'} waiting on it</>}
      busy={busy}
      busyLine={'Creating the insurer' + G.ellipsis}
      error={error}
      onCancel={onCancel}
      onConfirm={submit}
      confirmLabel="Create insurer"
      confirmRef={confirmRef}
    >
      <Field
        id="cl-rm-insname"
        label="Canonical name *"
        error={nameErr}
        hint={'Prefilled with the raw spelling. If you change it to the '
          + 'official name, the raw spelling will still be unrecognised '
          + G.dash + ' map it to the new insurer afterwards with '
          + '"Map to existing".'}
      >
        <input
          id="cl-rm-insname"
          className="cl-rm-input"
          type="text"
          value={name}
          disabled={busy}
          onChange={(e) => setName(e.target.value)}
          aria-invalid={nameErr ? true : undefined}
          style={nameErr ? { borderColor: 'var(--bad)' } : undefined}
        />
      </Field>

      <div className="cl-rm-warn">
        <strong>Fail-safe by construction:</strong> a new insurer has no rate
        grid rows, so its policies HOLD at rate resolution {G.dash} creating
        one can never mint a rate. Recorded in the audit log.
      </div>
    </ModalShell>
  );
}

// ---------------------------------------------------------------------------
// Create the missing PARTNER. THE REFUSAL IS THE POINT: the three money
// fields start unchosen (no default, nothing inferred from the name); the
// server 400 for anything else is rendered verbatim.
// ---------------------------------------------------------------------------
export function CreatePartnerModal({ spelling, rowCount, busy, error,
  onCancel, onSubmit }: {
  spelling: string;
  rowCount: number;
  busy: boolean;
  error: string | null;
  onCancel: () => void;
  onSubmit: (body: ReturnType<typeof partnerCreatePayload>) => void;
}) {
  const [form, setForm] = useState<PartnerCreateForm>(
    () => emptyPartnerForm(spelling));
  // Errors surface on a SUBMIT attempt, never on blur: a blur-triggered
  // error grows the modal on the very mousedown that blurred the field -
  // the GST buttons then jump and the click lands elsewhere (the s60
  // browser-verify find; a real click-theft, not a test artifact).
  const [attempted, setAttempted] = useState(false);
  const confirmRef = useRef<HTMLButtonElement>(null);
  useModalKeys(busy, onCancel, '.cl-rm');
  useModalFocus(confirmRef);

  const errors = validatePartnerForm(form);
  const shown = attempted ? errors : {
    name: null, partnerType: null, gstRegistered: null, tdsBasis: null,
    // The GSTIN length and code checks fire as they are TYPED (a
    // keystroke, never a click, so the growth cannot steal a press).
    gstin: errors.gstin,
    partnerCode: errors.partnerCode,
  };

  // PARTNER-FIX-1: before the press, ask the server whether this name looks
  // like a partner already in Concord ("Pvt Ltd" vs "Private Limited", a
  // trailing code). If it does, Create stays off until the person says it
  // is a different partner - the usual answer is Map to existing.
  const [like, setLike] = useState<PartnerLookalike | null>(null);
  useEffect(() => {
    const name = form.name.trim();
    if (!name) { setLike(null); return undefined; }
    let alive = true;
    const t = setTimeout(() => {
      api.findPartnerLookalike(name)
        .then((r) => { if (alive) setLike(r.match ? r : null); })
        .catch(() => { if (alive) setLike(null); });
    }, 250);
    return () => { alive = false; clearTimeout(t); };
  }, [form.name]);
  const likeBlocks = !!like && !form.confirmNew;

  function patch(p: Partial<PartnerCreateForm>) {
    setForm((f) => ({ ...f, ...p }));
  }

  function submit() {
    setAttempted(true);
    if (!partnerFormValid(errors) || likeBlocks) return;
    onSubmit(partnerCreatePayload(form));
  }

  return (
    <ModalShell
      title="Create partner"
      sub={<>{G.quoteL}{spelling}{G.quoteR} {G.middot} {rowCount} staged row
        {rowCount === 1 ? '' : 's'} waiting on it</>}
      busy={busy}
      busyLine={'Creating the partner' + G.ellipsis}
      error={error}
      onCancel={onCancel}
      onConfirm={submit}
      confirmLabel="Create partner"
      confirmRef={confirmRef}
      disabled={likeBlocks}
    >
      {like ? (
        <div className="cl-rm-warn cl-rm-like" role="alert">
          <strong>Already in Concord?</strong> {like.sentence}
          <label className="cl-rm-like-check">
            <input
              type="checkbox"
              checked={form.confirmNew}
              disabled={busy}
              onChange={(e) => patch({ confirmNew: e.target.checked })}
            />
            <span>It is a different partner {G.dash} create it anyway</span>
          </label>
        </div>
      ) : null}

      <Field
        id="cl-rm-pname"
        label="Canonical name *"
        error={shown.name}
        hint={'Prefilled from the file. A spelling like "Name (CODE)" is '
          + 'split: the name here, the code in Partner code below. The rows '
          + 'then match the new partner on both.'}
      >
        <input
          id="cl-rm-pname"
          className="cl-rm-input"
          type="text"
          value={form.name}
          disabled={busy}
          onChange={(e) => patch({ name: e.target.value })}
          aria-invalid={shown.name ? true : undefined}
          style={shown.name ? { borderColor: 'var(--bad)' } : undefined}
        />
      </Field>

      <Field
        id="cl-rm-ptype"
        label="Partner type *"
        error={shown.partnerType}
        hint={'Selects WHICH rate grid prices this partner. No default is '
          + 'applied and nothing is inferred from the name.'}
      >
        <select
          id="cl-rm-ptype"
          className="cl-rm-input"
          value={form.partnerType}
          disabled={busy}
          onChange={(e) => patch({
            partnerType: e.target.value as PartnerCreateForm['partnerType'],
          })}
          aria-invalid={shown.partnerType ? true : undefined}
        >
          <option value="">Choose...</option>
          {PARTNER_TYPE_OPTIONS.map((o) => (
            <option key={o.value} value={o.value}>{o.label}</option>
          ))}
        </select>
      </Field>

      <div className="cl-rm-field">
        <span className="cl-rm-lab" id="cl-rm-gst-lab">GST registered? *</span>
        <div className="cl-rm-hint">
          Steers whether GST is re-added on the payout. Neither answer is
          preselected {G.dash} you must choose.
        </div>
        <div
          className="cl-rm-choice"
          role="radiogroup"
          aria-labelledby="cl-rm-gst-lab"
        >
          {[{ v: true, label: 'Yes, GST-registered' },
            { v: false, label: 'No, not registered' }].map(({ v, label }) => (
              <button
                key={String(v)}
                type="button"
                role="radio"
                aria-checked={form.gstRegistered === v}
                className={'cl-rm-choice-btn'
                  + (form.gstRegistered === v ? ' is-on' : '')}
                disabled={busy}
                onClick={() => patch({ gstRegistered: v })}
              >
                {label}
              </button>
          ))}
        </div>
        {shown.gstRegistered ? (
          <div className="cl-rm-err" role="alert">
            <span aria-hidden="true">{G.triangle}</span>
            <span>{shown.gstRegistered}</span>
          </div>
        ) : null}
      </div>

      <Field
        id="cl-rm-tds"
        label="TDS basis *"
        error={shown.tdsBasis}
        hint={'A pure entity test: organisation or individual. It sets the '
          + 'TDS deduction rate.'}
      >
        <select
          id="cl-rm-tds"
          className="cl-rm-input"
          value={form.tdsBasis}
          disabled={busy}
          onChange={(e) => patch({
            tdsBasis: e.target.value as PartnerCreateForm['tdsBasis'],
          })}
          aria-invalid={shown.tdsBasis ? true : undefined}
        >
          <option value="">Choose...</option>
          {TDS_BASIS_OPTIONS.map((o) => (
            <option key={o.value} value={o.value}>{o.label}</option>
          ))}
        </select>
      </Field>

      <div className="cl-rm-row">
        <Field id="cl-rm-pcode" label="Partner code" error={shown.partnerCode}
          hint="The portal code alone, no brackets. Optional.">
          <input
            id="cl-rm-pcode"
            className="cl-rm-input mono"
            type="text"
            value={form.partnerCode}
            disabled={busy}
            onChange={(e) => patch({ partnerCode: e.target.value })}
            aria-invalid={shown.partnerCode ? true : undefined}
            style={shown.partnerCode ? { borderColor: 'var(--bad)' } : undefined}
          />
        </Field>
        <Field id="cl-rm-state" label="State code" error={null}
          hint="Optional. GST state code, e.g. MH.">
          <input
            id="cl-rm-state"
            className="cl-rm-input mono"
            type="text"
            value={form.stateCode}
            disabled={busy}
            onChange={(e) => patch({ stateCode: e.target.value })}
          />
        </Field>
      </div>

      <Field id="cl-rm-gstin" label="GSTIN" error={shown.gstin}
        hint="Optional. Exactly 15 characters when present.">
        <input
          id="cl-rm-gstin"
          className="cl-rm-input mono"
          type="text"
          value={form.gstin}
          disabled={busy}
          onChange={(e) => patch({ gstin: e.target.value })}
          aria-invalid={shown.gstin ? true : undefined}
          style={shown.gstin ? { borderColor: 'var(--bad)' } : undefined}
        />
      </Field>

      <div className="cl-rm-warn">
        <strong>The three starred money fields have no default</strong>{' '}
        {G.dash} partner type selects the rate grid, GST and TDS steer the
        payout tax lines. A wrong value here is a wrong payout for every
        policy this partner writes. Recorded in the audit log.
      </div>

      {/* W-3: creating the partner is only HALF the job, and nothing said
          so. A new partner has no slab assignment, so its policies still
          HOLD at rate resolution - a well-meant creation otherwise produces
          silently-holding rows and a confused hour later in the week. */}
      <div className="cl-rm-warn">
        <strong>These rows will still hold afterwards</strong> {G.dash} a new
        partner has no rate slab, so nothing prices until finance assigns one
        on the Partners screen.
      </div>

      {/* W-3: in-house business is NOT a missing partner. The server
          refuses it (core/inhouse_entities.py); this says so before the
          operator fills in three money fields for nothing. */}
      <div className="cl-rm-warn">
        <strong>Not for BeyondSure&apos;s own business</strong> {G.dash} it is
        booked in the closure file but never paid commission, so the server
        refuses it. Those rows are meant to hold.
      </div>
    </ModalShell>
  );
}


// ---------------------------------------------------------------------------
// Withdraw an upload (UPLOAD-WITHDRAW-1): the batch, its staged rows and the
// policies it created, with the calculated payouts nobody has acted on
// (UPLOAD-WITHDRAW-2). The server decided whether it may go and what stops
// it; this dialog says what goes, asks WHY (the audit record is all that
// remains afterwards), and shows the server's blockers verbatim instead of
// a live button - each blocker says what stops it or what to do first.
// ---------------------------------------------------------------------------
export function WithdrawUploadModal({ filename, month, state, busy, error,
  onCancel, onSubmit, who }: {
  filename: string;
  /** STMT-WITHDRAW-1: "You uploaded this file." / "Uploaded by <name>." */
  who?: string;
  month: string;
  state: Exclude<WithdrawState, { kind: 'hidden' }>;
  busy: boolean;
  error: string | null;
  onCancel: () => void;
  onSubmit: (reason: string) => void;
}) {
  const [reason, setReason] = useState('');
  const [attempted, setAttempted] = useState(false);
  const confirmRef = useRef<HTMLButtonElement>(null);
  useModalKeys(busy, onCancel, '.cl-rm');
  useModalFocus(confirmRef);
  const blocked = state.kind === 'blocked';
  const err = reasonError(reason, attempted);

  function submit() {
    if (blocked) return;
    setAttempted(true);
    if (reason.trim() === '') return;
    onSubmit(reason.trim());
  }

  return (
    <ModalShell
      title="Withdraw this upload"
      sub={<>{G.quoteL}{filename}{G.quoteR} {G.middot} {month}</>}
      busy={busy}
      busyLine={'Withdrawing the upload' + G.ellipsis}
      error={error}
      onCancel={onCancel}
      onConfirm={submit}
      confirmLabel="Withdraw upload"
      confirmRef={confirmRef}
      disabled={blocked}
    >
      {who ? <div className="cl-rm-note">{who}</div> : null}
      <div className="cl-rm-note">
        {state.summary}
        {blocked ? null : (
          <> This cannot be undone on the screen {G.middot} the audit record
            keeps every policy number and your reason.</>
        )}
      </div>
      {blocked ? (
        <div className="cl-rm-blockers" role="alert">
          <div className="cl-rm-blockers-title">
            It cannot be withdrawn yet:
          </div>
          <ul>
            {state.blockers.map((b) => <li key={b}>{b}</li>)}
          </ul>
        </div>
      ) : (
        <Field
          id="cl-rm-withdraw-why"
          label="Why is it withdrawn? *"
          error={err}
          hint="For example: loaded under the wrong month, or the wrong file."
        >
          <input
            id="cl-rm-withdraw-why"
            className="cl-rm-input"
            type="text"
            maxLength={500}
            value={reason}
            disabled={busy}
            onChange={(e) => setReason(e.target.value)}
          />
        </Field>
      )}
    </ModalShell>
  );
}

// ---------------------------------------------------------------------------
// Confirm a row held as "listed again" is a DIFFERENT policy
// (RELIST-CONFIRM-1). The server found the earlier policy; this dialog
// shows the two side by side, says in plain words that confirming makes
// both payable, and asks WHY - the reason is kept on the earlier policy
// and on the audit record. Finance / Admin; the server re-checks the act.
// ---------------------------------------------------------------------------
export function ConfirmDistinctModal({ pair, busy, error, onCancel,
  onSubmit }: {
  pair: RelistedRow;
  busy: boolean;
  error: string | null;
  onCancel: () => void;
  onSubmit: (reason: string) => void;
}) {
  const [reason, setReason] = useState('');
  const [attempted, setAttempted] = useState(false);
  const confirmRef = useRef<HTMLButtonElement>(null);
  useModalKeys(busy, onCancel, '.cl-rm');
  useModalFocus(confirmRef);
  const err = distinctReasonError(reason, attempted);

  function submit() {
    setAttempted(true);
    if (reason.trim() === '') return;
    onSubmit(reason.trim());
  }

  return (
    <ModalShell
      title="Two different policies?"
      sub={<>row {pair.source_row_number} {G.middot} held because its number
        is already in Concord</>}
      busy={busy}
      busyLine={'Recording and re-checking the batch' + G.ellipsis}
      error={error}
      onCancel={onCancel}
      onConfirm={submit}
      confirmLabel="Yes, two different policies"
      confirmRef={confirmRef}
    >
      <dl className="cl-rm-pair">
        <dt>This row</dt>
        <dd>{thisListing(pair)}</dd>
        <dt>Already in Concord</dt>
        <dd>{earlierListing(pair)}</dd>
      </dl>
      <div className="cl-rm-note">{distinctWarning(pair)}</div>
      <Field
        id="cl-rm-distinct-why"
        label="Why are they two policies? *"
        error={err}
        hint="For example: a monthly instalment, an endorsement, or the policy moved to this partner."
      >
        <input
          id="cl-rm-distinct-why"
          className="cl-rm-input"
          type="text"
          maxLength={300}
          value={reason}
          disabled={busy}
          onChange={(e) => setReason(e.target.value)}
        />
      </Field>
    </ModalShell>
  );
}
