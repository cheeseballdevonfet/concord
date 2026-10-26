import { useEffect, useState } from 'react';
import type { ReactNode } from 'react';
import type {
  PartnerDetail, PartnerMergePlan, PartnerRow, PartnerSlabOption,
} from '../../api/types';
import { ApiError, api } from '../../api/client';
import { DetailDrawer } from '../../components/DetailDrawer';
import { monthLabel } from '../../lib/format';
import { G } from '../../lib/glyphs';
import {
  PARTNER_TYPE_OPTIONS, TDS_BASIS_OPTIONS, partnerCodeError,
} from '../closure/closureResolveLogic';
import {
  mergeDifferenceLines, mergeMovesLine, partnerOptionLabel,
} from './partnerMergeLogic';
import { changedPayout, formFrom } from './partnerPayoutLogic';
import type { PayoutForm } from './partnerPayoutLogic';
import { payabilityChip } from './payabilityChip';

// The partner detail pane (spec screen 10), rendered in the SHARED DetailDrawer
// shell (same slide-in + focus discipline as Master Payout / Approvals). Shows
// every master field, the alias mappings, and the effective-dated slab
// provenance. An UNRESOLVED slab is LOUD (its exact reason), never a borrowed
// one (NO SILENT WRONG PAYOUT). Write affordances (U-5 increment 3) are
// ROLE-GATED, mirroring the server: alias add/remove for Ops/Finance/Admin,
// slab assignment for Finance/Admin. The server re-enforces every write (a
// wrong role is a LOUD 403), and a GAP-S2f collision surfaces inline - a stale
// UI can never actually create a dead/ambiguous alias.
//
// PARTNER-DOC-FMT-1: "On the documents" shows what the payout advice prints
// for this partner beside its name - state, GSTIN, PAN, registered address -
// and the same roles that edit aliases may correct all four (the state as its
// two-digit GST code; it decides the IGST / CGST + SGST split). A blank
// is shown as not on record (the advice prints it that way too). The server
// validates each (a PAN that is not ten characters in the PAN shape is a
// LOUD refusal shown verbatim) and audits every real change.
//
// PARTNER-PAY-EDIT: the same roles correct the three fields that steer the
// payout - partner type, GST registration, TDS basis - through the same
// audited route. Records already computed keep their figures; the server's
// recompute warning says which months, and stays on the drawer.
//
// PARTNER-PAYABLE-SCREEN: the drawer says whether the partner is paid, and
// Finance / Admin stop or restart the payout with the reason (the audited
// partners.set_payable). The warning about money that already exists stays
// on the drawer.
//
// PARTNER-FIX-1: the same roles correct the partner's NAME and CODE (the old
// name stays an alias; a code is the code alone), and MERGE a duplicate into
// the partner kept - its rows, policies and aliases move and it is deleted.
// The merge shows the server's plan first (what moves, which money fields
// differ, every blocker) and is refused once money has been done on it.

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="pd-field">
      <div className="pd-field-label">{label}</div>
      <div className="pd-field-value">{children}</div>
    </div>
  );
}

export function PartnerDrawer({
  open, detail, loading, error, onClose,
  canEditAliases = false, canAssignSlab = false, canSetPayable = false,
  slabs = [], onChanged, onMerged,
}: {
  open: boolean;
  detail: PartnerDetail | null;
  loading: boolean;
  error: string | null;
  onClose: () => void;
  canEditAliases?: boolean;
  canAssignSlab?: boolean;
  canSetPayable?: boolean;
  slabs?: PartnerSlabOption[];
  onChanged?: (updated: PartnerDetail) => void;
  /** PARTNER-FIX-1: this partner was merged away; `kept` is the partner
   *  everything moved to (the screen opens it). */
  onMerged?: (mergedId: number, kept: PartnerDetail) => void;
}) {
  const [aliasInput, setAliasInput] = useState('');
  const [aliasBusy, setAliasBusy] = useState(false);
  const [aliasError, setAliasError] = useState<string | null>(null);
  const [removingId, setRemovingId] = useState<number | null>(null);

  const [slabCode, setSlabCode] = useState('');
  const [slabMonth, setSlabMonth] = useState('');   // YYYY-MM (first-of-month sent)
  const [slabNote, setSlabNote] = useState('');
  const [slabBusy, setSlabBusy] = useState(false);
  const [slabError, setSlabError] = useState<string | null>(null);

  const [docEdit, setDocEdit] = useState(false);
  const [docState, setDocState] = useState('');
  const [docGstin, setDocGstin] = useState('');
  const [docPan, setDocPan] = useState('');
  const [docAddress, setDocAddress] = useState('');
  const [docBusy, setDocBusy] = useState(false);
  const [docError, setDocError] = useState<string | null>(null);

  const [payEdit, setPayEdit] = useState(false);
  const [payForm, setPayForm] = useState<PayoutForm | null>(null);
  const [payBusy, setPayBusy] = useState(false);
  const [payError, setPayError] = useState<string | null>(null);
  const [payWarning, setPayWarning] = useState<string | null>(null);

  const [stopEdit, setStopEdit] = useState(false);
  const [stopReason, setStopReason] = useState('');
  const [stopBusy, setStopBusy] = useState(false);
  const [stopError, setStopError] = useState<string | null>(null);
  const [stopWarning, setStopWarning] = useState<string | null>(null);

  const [idEdit, setIdEdit] = useState(false);
  const [idName, setIdName] = useState('');
  const [idCode, setIdCode] = useState('');
  const [idBusy, setIdBusy] = useState(false);
  const [idError, setIdError] = useState<string | null>(null);

  const [mergeOpen, setMergeOpen] = useState(false);
  const [mergeList, setMergeList] = useState<PartnerRow[] | null>(null);
  const [mergeInto, setMergeInto] = useState<number | null>(null);
  const [mergePlan, setMergePlan] = useState<PartnerMergePlan | null>(null);
  const [mergeNote, setMergeNote] = useState('');
  const [mergeBusy, setMergeBusy] = useState(false);
  const [mergeError, setMergeError] = useState<string | null>(null);

  const id = detail?.id;
  // Reset every transient form when the open record changes (never leak one
  // partner's half-typed alias / slab form onto the next).
  useEffect(() => {
    setAliasInput(''); setAliasError(null); setAliasBusy(false);
    setRemovingId(null);
    setSlabCode(''); setSlabMonth(''); setSlabNote('');
    setSlabError(null); setSlabBusy(false);
    setDocEdit(false); setDocError(null); setDocBusy(false);
    setPayEdit(false); setPayForm(null); setPayError(null); setPayBusy(false);
    setPayWarning(null);
    setStopEdit(false); setStopReason(''); setStopBusy(false);
    setStopError(null); setStopWarning(null);
    setIdEdit(false); setIdBusy(false); setIdError(null);
    setMergeOpen(false); setMergeInto(null); setMergePlan(null);
    setMergeNote(''); setMergeBusy(false); setMergeError(null);
  }, [id]);

  // The merge plan is the SERVER's read for the chosen pair - fetched on
  // every choice, never derived here (blockers are the server's to state).
  useEffect(() => {
    if (!detail || mergeInto === null) { setMergePlan(null); return undefined; }
    let alive = true;
    setMergePlan(null);
    api.getPartnerMergePlan(detail.id, mergeInto)
      .then((p) => { if (alive) setMergePlan(p); })
      .catch((e) => {
        if (alive) setMergeError(e instanceof ApiError ? e.message
          : 'Could not read what the merge would do. Try again.');
      });
    return () => { alive = false; };
  }, [detail, mergeInto]);

  const writing = aliasBusy || slabBusy || docBusy || payBusy || stopBusy
    || idBusy || mergeBusy || removingId !== null;
  const chip = detail ? payabilityChip(detail) : null;
  const res = detail?.slab_resolution;
  const resolved = !!res?.slab_code;

  async function addAlias() {
    if (!detail || aliasBusy || !aliasInput.trim()) return;
    setAliasBusy(true); setAliasError(null);
    try {
      const updated = await api.addAlias(detail.id, aliasInput.trim());
      setAliasInput('');
      onChanged?.(updated);
    } catch (e) {
      setAliasError(e instanceof ApiError ? e.message
        : 'Could not add the alias. Try again.');
    } finally { setAliasBusy(false); }
  }

  async function removeAlias(aliasId: number) {
    if (!detail || removingId !== null) return;
    setRemovingId(aliasId); setAliasError(null);
    try {
      const updated = await api.removeAlias(detail.id, aliasId);
      onChanged?.(updated);
    } catch (e) {
      setAliasError(e instanceof ApiError ? e.message
        : 'Could not remove the alias. Try again.');
    } finally { setRemovingId(null); }
  }

  function startDocEdit() {
    if (!detail) return;
    setDocState(detail.state_code ?? '');
    setDocGstin(detail.gstin ?? '');
    setDocPan(detail.pan ?? '');
    setDocAddress(detail.registered_address ?? '');
    setDocError(null);
    setDocEdit(true);
  }

  async function saveDocDetails() {
    if (!detail || docBusy) return;
    setDocBusy(true); setDocError(null);
    try {
      const updated = await api.updatePartnerDocumentDetails(detail.id, {
        state_code: docState.trim(),
        gstin: docGstin.trim(),
        pan: docPan.trim().toUpperCase(),
        registered_address: docAddress.trim(),
      });
      setDocEdit(false);
      onChanged?.(updated);
    } catch (e) {
      setDocError(e instanceof ApiError ? e.message
        : 'Could not save the document details. Try again.');
    } finally { setDocBusy(false); }
  }

  function startPayEdit() {
    if (!detail) return;
    setPayForm(formFrom(detail));
    setPayError(null);
    setPayEdit(true);
  }

  async function savePayDetails() {
    if (!detail || !payForm || payBusy) return;
    const changes = changedPayout(detail, payForm);
    if (Object.keys(changes).length === 0) {
      setPayError('Nothing changed - pick the corrected value.');
      return;
    }
    setPayBusy(true); setPayError(null);
    try {
      const updated = await api.updatePartnerPayoutDetails(detail.id, changes);
      setPayEdit(false);
      setPayWarning(updated.correction?.recompute_warning ?? null);
      onChanged?.(updated);
    } catch (e) {
      setPayError(e instanceof ApiError ? e.message
        : 'Could not save the payout details. Try again.');
    } finally { setPayBusy(false); }
  }

  async function setPayable(isPayable: boolean) {
    if (!detail || stopBusy) return;
    const reason = stopReason.trim();
    if (!isPayable && !reason) {
      setStopError('Give the reason - who decided it and where it is written.');
      return;
    }
    setStopBusy(true); setStopError(null);
    try {
      const updated = await api.setPartnerPayable(detail.id,
        isPayable ? { is_payable: true } : { is_payable: false, reason });
      setStopEdit(false); setStopReason('');
      setStopWarning(updated.payability?.warning ?? null);
      onChanged?.(updated);
    } catch (e) {
      setStopError(e instanceof ApiError ? e.message
        : 'Could not change the payout. Try again.');
    } finally { setStopBusy(false); }
  }

  function startIdEdit() {
    if (!detail) return;
    setIdName(detail.name);
    setIdCode(detail.partner_code ?? '');
    setIdError(null);
    setIdEdit(true);
  }

  async function saveIdentity() {
    if (!detail || idBusy) return;
    const name = idName.trim();
    const code = idCode.trim();
    const codeErr = partnerCodeError(code);
    if (!name) { setIdError('The partner needs a name.'); return; }
    if (codeErr) { setIdError(codeErr); return; }
    const body: { name?: string; partner_code?: string } = {};
    if (name !== detail.name) body.name = name;
    if (code !== (detail.partner_code ?? '')) body.partner_code = code;
    if (!Object.keys(body).length) {
      setIdError('Nothing changed - correct the name or the code.');
      return;
    }
    setIdBusy(true); setIdError(null);
    try {
      const updated = await api.setPartnerIdentity(detail.id, body);
      setIdEdit(false);
      onChanged?.(updated);
    } catch (e) {
      setIdError(e instanceof ApiError ? e.message
        : 'Could not save the name and code. Try again.');
    } finally { setIdBusy(false); }
  }

  function startMerge() {
    setMergeOpen(true); setMergeError(null); setMergeInto(null);
    if (mergeList === null) {
      api.getPartners('')
        .then(setMergeList)
        .catch(() => setMergeError('Could not load the partner list. Try again.'));
    }
  }

  async function doMerge() {
    if (!detail || mergeBusy || mergeInto === null || !mergePlan
      || mergePlan.blockers.length) return;
    setMergeBusy(true); setMergeError(null);
    try {
      const kept = await api.mergePartner(detail.id,
        { into: mergeInto, note: mergeNote.trim() });
      onMerged?.(detail.id, kept);
    } catch (e) {
      setMergeError(e instanceof ApiError ? e.message
        : 'Could not merge. Try again.');
    } finally { setMergeBusy(false); }
  }

  async function assignSlab() {
    if (!detail || slabBusy || !slabCode || !slabMonth) return;
    setSlabBusy(true); setSlabError(null);
    try {
      const updated = await api.assignSlab(detail.id, {
        slab_code: slabCode,
        effective_month: slabMonth + '-01',   // month picker -> first-of-month
        note: slabNote.trim(),
      });
      setSlabCode(''); setSlabMonth(''); setSlabNote('');
      onChanged?.(updated);
    } catch (e) {
      setSlabError(e instanceof ApiError ? e.message
        : 'Could not assign the slab. Try again.');
    } finally { setSlabBusy(false); }
  }

  return (
    <DetailDrawer
      open={open}
      onClose={onClose}
      busy={writing}
      loading={loading}
      error={error}
      ariaLabel={detail ? `${detail.name} details` : 'Partner details'}
      id={detail?.partner_code ?? undefined}
      heading={detail?.name}
      sub={detail
        ? `${detail.partner_type_label}${detail.partner_code ? ''
          : ` ${G.middot} no partner code yet`}`
        : undefined}
    >
      {detail ? (
        <>
          {/* master fields */}
          <div className="pd-section">
            <div className="pd-section-title">Master record</div>
            <div className="pd-grid">
              <Field label="GST registration">
                <span className={'pt-pill ' + (detail.gst_registered ? 'yes' : 'no')}>
                  {detail.gst_registered ? 'Registered' : 'Not registered'}
                </span>
              </Field>
              <Field label="TDS basis">{detail.tds_basis_label}</Field>
              <Field label="Relationship manager">
                {detail.rm || <span className="pt-dash">{G.dash}</span>}
              </Field>
              <Field label="Payout">
                {chip
                  ? <span className="pt-nonpayable" title={chip.title}>{chip.label}</span>
                  : 'Paid'}
              </Field>
              <Field label="Renewal-only">
                {detail.renewal_hold_flag ? 'Yes (partial-release hold rule)' : 'No'}
              </Field>
              <Field label="Partner code">
                {detail.partner_code
                  ? <span className="mono">{detail.partner_code}</span>
                  : <span className="pt-dash" title="Arrives in the partner-data Excels">{G.dash}</span>}
              </Field>
              <Field label="Notification emails">
                {detail.emails.length
                  ? <span className="mono pd-emails">{detail.emails.join(', ')}</span>
                  : <span className="pt-dash">{G.dash}</span>}
              </Field>
            </div>
            {idEdit ? (
              <div className="pd-docform pd-payform">
                <label className="pd-field-label" htmlFor="pd-id-name">Name</label>
                <input id="pd-id-name" className="pd-input" value={idName}
                  maxLength={200} disabled={idBusy}
                  onChange={(e) => setIdName(e.target.value)} />
                <label className="pd-field-label" htmlFor="pd-id-code">
                  Partner code (the portal code alone, no brackets)
                </label>
                <input id="pd-id-code" className="pd-input mono" value={idCode}
                  maxLength={50} disabled={idBusy}
                  onChange={(e) => setIdCode(e.target.value)} />
                <div className="pd-writehint">
                  The old name stays as one of this partner&apos;s
                  spellings, so rows written the old way still find it. A
                  file&apos;s {G.quoteL}Name (CODE){G.quoteR} matches when
                  both the name and the code are this partner&apos;s.
                </div>
                {idError ? (
                  <div className="pd-form-error" role="alert">{idError}</div>
                ) : null}
                <div className="pd-docform-actions">
                  <button type="button" className="btn btn-primary" disabled={idBusy}
                    onClick={() => { void saveIdentity(); }}>
                    {idBusy ? 'Saving' + G.ellipsis : 'Save'}
                  </button>
                  <button type="button" className="btn btn-secondary" disabled={idBusy}
                    onClick={() => { setIdEdit(false); setIdError(null); }}>
                    Cancel
                  </button>
                </div>
              </div>
            ) : canEditAliases && !payEdit ? (
              <button type="button" className="btn btn-secondary pd-doc-edit"
                id="pd-id-edit" onClick={startIdEdit} disabled={writing}>
                Edit name and code
              </button>
            ) : null}
            {idEdit ? null : payEdit && payForm ? (
              <div className="pd-docform pd-payform">
                <label className="pd-field-label" htmlFor="pd-pay-type">Partner type</label>
                <select id="pd-pay-type" className="pd-input" value={payForm.partnerType}
                  disabled={payBusy}
                  onChange={(e) => setPayForm({ ...payForm,
                    partnerType: e.target.value as PayoutForm['partnerType'] })}>
                  {PARTNER_TYPE_OPTIONS.map((o) => (
                    <option key={o.value} value={o.value}>{o.label}</option>
                  ))}
                </select>
                <label className="pd-field-label" htmlFor="pd-pay-gst">GST registration</label>
                <select id="pd-pay-gst" className="pd-input"
                  value={payForm.gstRegistered ? 'yes' : 'no'} disabled={payBusy}
                  onChange={(e) => setPayForm({ ...payForm,
                    gstRegistered: e.target.value === 'yes' })}>
                  <option value="yes">Registered</option>
                  <option value="no">Not registered</option>
                </select>
                <label className="pd-field-label" htmlFor="pd-pay-tds">TDS basis</label>
                <select id="pd-pay-tds" className="pd-input" value={payForm.tdsBasis}
                  disabled={payBusy}
                  onChange={(e) => setPayForm({ ...payForm,
                    tdsBasis: e.target.value as PayoutForm['tdsBasis'] })}>
                  {TDS_BASIS_OPTIONS.map((o) => (
                    <option key={o.value} value={o.value}>{o.label}</option>
                  ))}
                </select>
                <div className="pd-writehint">
                  These change what the partner is paid. Records already
                  computed keep their figures until the calculation is run
                  again for their month.
                </div>
                {payError ? (
                  <div className="pd-form-error" role="alert">{payError}</div>
                ) : null}
                <div className="pd-docform-actions">
                  <button type="button" className="btn btn-primary" disabled={payBusy}
                    onClick={savePayDetails}>
                    {payBusy ? 'Saving' + G.ellipsis : 'Save'}
                  </button>
                  <button type="button" className="btn btn-secondary" disabled={payBusy}
                    onClick={() => { setPayEdit(false); setPayError(null); }}>
                    Cancel
                  </button>
                </div>
              </div>
            ) : canEditAliases ? (
              <button type="button" className="btn btn-secondary pd-doc-edit"
                id="pd-pay-edit" onClick={startPayEdit} disabled={writing}>
                Edit payout details
              </button>
            ) : null}
            {chip ? (
              <div className="pd-writehint pd-nonpayable-reason">
                Not paid: {chip.title}
              </div>
            ) : null}
            {stopEdit ? (
              <div className="pd-docform pd-payform">
                <label className="pd-field-label" htmlFor="pd-stop-reason">
                  Why this partner is not paid
                </label>
                <textarea id="pd-stop-reason" className="pd-input" rows={2}
                  maxLength={300} value={stopReason} disabled={stopBusy}
                  onChange={(e) => setStopReason(e.target.value)} />
                <div className="pd-writehint">
                  The calculation run and payout generation stop for this
                  partner. Records already computed or in a payout are not
                  taken back - review them before the month is paid.
                </div>
                {stopError ? (
                  <div className="pd-form-error" role="alert">{stopError}</div>
                ) : null}
                <div className="pd-docform-actions">
                  <button type="button" className="btn btn-primary" disabled={stopBusy}
                    onClick={() => { void setPayable(false); }}>
                    {stopBusy ? 'Saving' + G.ellipsis : 'Stop payouts'}
                  </button>
                  <button type="button" className="btn btn-secondary" disabled={stopBusy}
                    onClick={() => { setStopEdit(false); setStopError(null); }}>
                    Cancel
                  </button>
                </div>
              </div>
            ) : canSetPayable ? (
              <div className="pd-docform-actions">
                {detail.is_payable ? (
                  <button type="button" className="btn btn-secondary pd-doc-edit"
                    id="pd-stop-pay" disabled={writing}
                    onClick={() => { setStopError(null); setStopEdit(true); }}>
                    Stop payouts
                  </button>
                ) : (
                  <button type="button" className="btn btn-secondary pd-doc-edit"
                    id="pd-restart-pay" disabled={writing}
                    onClick={() => { void setPayable(true); }}>
                    {stopBusy ? 'Saving' + G.ellipsis : 'Restart payouts'}
                  </button>
                )}
              </div>
            ) : null}
            {!stopEdit && stopError ? (
              <div className="pd-form-error" role="alert">{stopError}</div>
            ) : null}
            {stopWarning ? (
              <div className="pd-slab-hold pd-pay-warning" role="status">
                <span className="pd-slab-hold-glyph" aria-hidden="true">{G.doubleBar}</span>
                <div>
                  <div className="pd-slab-hold-title">Money already on record</div>
                  <div className="pd-slab-hold-reason">{stopWarning}</div>
                </div>
              </div>
            ) : null}
            {payWarning ? (
              <div className="pd-slab-hold pd-pay-warning" role="status">
                <span className="pd-slab-hold-glyph" aria-hidden="true">{G.doubleBar}</span>
                <div>
                  <div className="pd-slab-hold-title">Run the calculation again</div>
                  <div className="pd-slab-hold-reason">{payWarning}</div>
                </div>
              </div>
            ) : null}
          </div>

          {/* PARTNER-DOC-FMT-1: what the payout advice prints for the partner */}
          <div className="pd-section">
            <div className="pd-section-title">On the documents</div>
            {docEdit ? (
              <div className="pd-docform">
                <label className="pd-field-label" htmlFor="pd-doc-state">
                  GST state code (two digits, for example 27 for Maharashtra)
                </label>
                <input id="pd-doc-state" className="pd-input mono" value={docState}
                  maxLength={2} inputMode="numeric" disabled={docBusy}
                  onChange={(e) => setDocState(e.target.value)} />
                <label className="pd-field-label" htmlFor="pd-doc-gstin">GSTIN</label>
                <input id="pd-doc-gstin" className="pd-input mono" value={docGstin}
                  maxLength={15} disabled={docBusy}
                  onChange={(e) => setDocGstin(e.target.value)} />
                <label className="pd-field-label" htmlFor="pd-doc-pan">PAN</label>
                <input id="pd-doc-pan" className="pd-input mono" value={docPan}
                  maxLength={10} disabled={docBusy}
                  onChange={(e) => setDocPan(e.target.value)} />
                <label className="pd-field-label" htmlFor="pd-doc-address">
                  Registered address
                </label>
                <textarea id="pd-doc-address" className="pd-input" value={docAddress}
                  rows={3} maxLength={500} disabled={docBusy}
                  onChange={(e) => setDocAddress(e.target.value)} />
                {docError ? (
                  <div className="pd-form-error" role="alert">{docError}</div>
                ) : null}
                <div className="pd-docform-actions">
                  <button type="button" className="btn btn-primary" disabled={docBusy}
                    onClick={saveDocDetails}>
                    {docBusy ? 'Saving' + G.ellipsis : 'Save'}
                  </button>
                  <button type="button" className="btn btn-secondary" disabled={docBusy}
                    onClick={() => { setDocEdit(false); setDocError(null); }}>
                    Cancel
                  </button>
                </div>
              </div>
            ) : (
              <>
                <div className="pd-grid">
                  <Field label="GST state">
                    {detail.state_label || <span className="pt-dash">not on record</span>}
                  </Field>
                  <Field label="GSTIN">
                    {detail.gstin
                      ? <span className="mono">{detail.gstin}</span>
                      : <span className="pt-dash">not on record</span>}
                  </Field>
                  <Field label="PAN">
                    {detail.pan
                      ? <span className="mono">{detail.pan}</span>
                      : <span className="pt-dash">not on record</span>}
                  </Field>
                  <Field label="Registered address">
                    {detail.registered_address
                      || <span className="pt-dash">not on record</span>}
                  </Field>
                </div>
                {canEditAliases ? (
                  <button type="button" className="btn btn-secondary pd-doc-edit"
                    id="pd-doc-edit" onClick={startDocEdit} disabled={writing}>
                    Edit document details
                  </button>
                ) : null}
              </>
            )}
          </div>

          {/* slab provenance */}
          <div className="pd-section">
            <div className="pd-section-title">Slab (which grid this partner reads)</div>
            {resolved ? (
              <div className="pd-slab-resolved">
                <span className="mono pd-slab-code">{res?.slab_code}</span>
                <span className="pd-slab-meta">
                  {res?.slab_label} {G.middot} source {res?.source === 'ASSIGNMENT'
                    ? 'effective-dated assignment' : 'legacy pointer'}
                  {' '}{G.middot} as of {res?.as_of}
                </span>
              </div>
            ) : (
              <div className="pd-slab-hold" role="note">
                <span className="pd-slab-hold-glyph" aria-hidden="true">{G.doubleBar}</span>
                <div>
                  <div className="pd-slab-hold-title">No slab resolves as of {res?.as_of}</div>
                  <div className="pd-slab-hold-reason">{res?.reason}</div>
                </div>
              </div>
            )}

            {detail.slab_assignments.length ? (
              <div className="pd-assign-list">
                {detail.slab_assignments.map((a) => (
                  <div key={a.id} className={'pd-assign' + (a.is_archived ? ' archived' : '')}>
                    <span className="mono pd-assign-slab">{a.slab_code}</span>
                    <span className="pd-assign-from">
                      from {monthLabel(a.effective_month)}
                      {a.is_archived ? ' (archived)' : ''}
                    </span>
                    {a.note ? <span className="pd-assign-note">{a.note}</span> : null}
                  </div>
                ))}
              </div>
            ) : (
              <div className="pd-empty">
                No effective-dated assignments {G.middot} resolves via the legacy
                pointer (or holds if none).
              </div>
            )}

            {/* assign a slab (Finance / Admin) */}
            {canAssignSlab ? (
              <div className="pd-writebox">
                <div className="pd-writebox-title">Assign a slab</div>
                <div className="pd-writerow">
                  <select
                    className="pd-input"
                    value={slabCode}
                    disabled={slabBusy}
                    onChange={(e) => setSlabCode(e.target.value)}
                    aria-label="Slab"
                  >
                    <option value="">Slab...</option>
                    {slabs.map((s) => (
                      <option key={s.code} value={s.code}>{s.code} {G.middot} {s.label}</option>
                    ))}
                  </select>
                  <input
                    type="month"
                    className="pd-input"
                    value={slabMonth}
                    disabled={slabBusy}
                    onChange={(e) => setSlabMonth(e.target.value)}
                    aria-label="Effective month"
                  />
                  <button
                    type="button"
                    className="btn btn-primary pd-btn"
                    disabled={slabBusy || !slabCode || !slabMonth}
                    onClick={() => void assignSlab()}
                  >
                    {slabBusy ? 'Assigning...' : 'Assign'}
                  </button>
                </div>
                <input
                  type="text"
                  className="pd-input pd-note"
                  placeholder="Note / sign-off reference (optional)"
                  value={slabNote}
                  disabled={slabBusy}
                  onChange={(e) => setSlabNote(e.target.value)}
                  aria-label="Assignment note"
                />
                <div className="pd-writehint">
                  Effective from the first of the chosen month. Moving a partner
                  = assign a new month (history is retained).
                </div>
                {slabError ? (
                  <div className="pd-writeerror" role="alert">
                    <span aria-hidden="true">{G.triangle}</span> {slabError}
                  </div>
                ) : null}
              </div>
            ) : null}
          </div>

          {/* aliases */}
          <div className="pd-section">
            <div className="pd-section-title">
              Alias mappings {detail.aliases.length ? `(${detail.aliases.length})` : ''}
            </div>
            {detail.aliases.length ? (
              <div className="pd-alias-list">
                {detail.aliases.map((al) => (
                  <div key={al.id} className="pd-alias">
                    <span className="pd-alias-raw">
                      {G.quoteL}{al.raw_name}{G.quoteR}
                    </span>
                    <span className="pd-alias-arrow" aria-hidden="true">{G.arrow}</span>
                    <span className="pd-alias-canon mono">{detail.name}</span>
                    {canEditAliases ? (
                      <button
                        type="button"
                        className="pd-alias-remove"
                        disabled={removingId !== null}
                        onClick={() => void removeAlias(al.id)}
                        aria-label={`Remove alias ${al.raw_name}`}
                      >
                        {removingId === al.id ? '...' : 'Remove'}
                      </button>
                    ) : null}
                  </div>
                ))}
              </div>
            ) : (
              <div className="pd-empty">
                No aliases. Inbound spellings must match the canonical name
                exactly, or they HOLD at ingestion (never auto-created).
              </div>
            )}

            {/* add an alias (Ops / Finance / Admin) */}
            {canEditAliases ? (
              <div className="pd-writebox">
                <div className="pd-writerow">
                  <input
                    type="text"
                    className="pd-input pd-alias-input"
                    placeholder="Add an inbound spelling..."
                    value={aliasInput}
                    disabled={aliasBusy}
                    onChange={(e) => setAliasInput(e.target.value)}
                    onKeyDown={(e) => { if (e.key === 'Enter') void addAlias(); }}
                    aria-label="New alias spelling"
                  />
                  <button
                    type="button"
                    className="btn btn-secondary pd-btn"
                    disabled={aliasBusy || !aliasInput.trim()}
                    onClick={() => void addAlias()}
                  >
                    {aliasBusy ? 'Adding...' : 'Add alias'}
                  </button>
                </div>
                {aliasError ? (
                  <div className="pd-writeerror" role="alert">
                    <span aria-hidden="true">{G.triangle}</span> {aliasError}
                  </div>
                ) : null}
              </div>
            ) : null}
          </div>

          {/* PARTNER-FIX-1: a duplicate partner merges into the one kept */}
          {canEditAliases ? (
            <div className="pd-section">
              <div className="pd-section-title">Duplicate partner</div>
              {mergeOpen ? (
                <div className="pd-docform pd-mergeform">
                  <label className="pd-field-label" htmlFor="pd-merge-into">
                    Merge this partner into
                  </label>
                  <select id="pd-merge-into" className="pd-input"
                    value={mergeInto ?? ''} disabled={mergeBusy || mergeList === null}
                    onChange={(e) => {
                      setMergeError(null);
                      setMergeInto(e.target.value ? Number(e.target.value) : null);
                    }}>
                    <option value="">
                      {mergeList === null ? 'Loading partners' + G.ellipsis
                        : 'Choose the partner to keep' + G.ellipsis}
                    </option>
                    {(mergeList ?? []).filter((p) => p.id !== detail.id).map((p) => (
                      <option key={p.id} value={p.id}>{partnerOptionLabel(p)}</option>
                    ))}
                  </select>
                  {mergeInto !== null && !mergePlan && !mergeError ? (
                    <div className="pd-writehint">Reading what would move{G.ellipsis}</div>
                  ) : null}
                  {mergePlan ? (
                    mergePlan.blockers.length ? (
                      <div className="pd-slab-hold" role="alert">
                        <span className="pd-slab-hold-glyph" aria-hidden="true">{G.doubleBar}</span>
                        <div>
                          <div className="pd-slab-hold-title">Cannot merge</div>
                          {mergePlan.blockers.map((b) => (
                            <div key={b} className="pd-slab-hold-reason">{b}</div>
                          ))}
                        </div>
                      </div>
                    ) : (
                      <div className="pd-merge-plan" role="status">
                        <div>{mergeMovesLine(mergePlan)}</div>
                        {mergeDifferenceLines(mergePlan).map((line) => (
                          <div key={line} className="pd-merge-diff">
                            <span aria-hidden="true">{G.triangle}</span> {line}
                          </div>
                        ))}
                      </div>
                    )
                  ) : null}
                  <input type="text" className="pd-input pd-note" value={mergeNote}
                    maxLength={200} disabled={mergeBusy}
                    placeholder="Why (optional) - for example: same firm, created twice"
                    aria-label="Merge note"
                    onChange={(e) => setMergeNote(e.target.value)} />
                  {mergeError ? (
                    <div className="pd-form-error" role="alert">{mergeError}</div>
                  ) : null}
                  <div className="pd-docform-actions">
                    <button type="button" className="btn btn-primary"
                      disabled={mergeBusy || !mergePlan || mergePlan.blockers.length > 0}
                      onClick={() => { void doMerge(); }}>
                      {mergeBusy ? 'Merging' + G.ellipsis : 'Merge'}
                    </button>
                    <button type="button" className="btn btn-secondary" disabled={mergeBusy}
                      onClick={() => { setMergeOpen(false); setMergeInto(null); setMergeError(null); }}>
                      Cancel
                    </button>
                  </div>
                </div>
              ) : (
                <>
                  <div className="pd-empty">
                    Two partner rows for one firm? Merge this one into the
                    partner to keep {G.dash} its rows, policies and spellings
                    move, and this one is deleted. Only before anything is
                    calculated on it.
                  </div>
                  <button type="button" className="btn btn-secondary pd-doc-edit"
                    id="pd-merge" onClick={startMerge} disabled={writing}>
                    Merge into another partner
                  </button>
                </>
              )}
            </div>
          ) : null}
        </>
      ) : null}
    </DetailDrawer>
  );
}
