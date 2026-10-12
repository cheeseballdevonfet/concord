import { useEffect, useMemo, useState } from 'react';
import type {
  ApprovalAction, ApprovalDecision, ApprovalDecisionResponse,
  ApprovalHistoryRow, ApprovalOverview, ApprovalRecord, ApprovalStep,
  PayoutDetail,
} from '../../api/types';
import { ApiError, api } from '../../api/client';
import { DetailDrawer } from '../../components/DetailDrawer';
import {
  AuditTimeline, ChainView, ProvenanceNotes, ReasonBanner,
} from '../../components/ChainView';
import { StatusBadge } from '../../components/StatusBadge';
import { dateTimeShort } from '../../lib/format';
import { G } from '../../lib/glyphs';
import { payoutStatusMeta } from '../master-payout/statusMeta';
import {
  awaitingLabel, canActAtStep, isFirstStep, isRateOnlyEdit, priorStepLabel,
} from './gating';

interface DecisionMeta { label: string; fg: string; bg: string; glyph: string; }
const DECISION_META: Record<ApprovalDecision, DecisionMeta> = {
  APPROVE: { label: 'Approved', fg: 'var(--ok)', bg: 'var(--ok-bg)', glyph: G.check },
  REJECT: { label: 'Rejected', fg: 'var(--bad)', bg: 'var(--bad-bg)', glyph: G.times },
  SEND_BACK: { label: 'Sent back', fg: 'var(--hold)', bg: 'var(--hold-bg)', glyph: G.arrow },
  EDIT: { label: 'Edited', fg: 'var(--sub)', bg: 'var(--chip)', glyph: G.bullet },
};

function DecisionHistory({ rows }: { rows: ApprovalHistoryRow[] }) {
  if (rows.length === 0) {
    return (
      <div className="ap-history-empty">
        No decisions recorded yet {G.middot} this record has just entered the chain.
      </div>
    );
  }
  return (
    <div className="ap-history">
      {rows.map((r) => {
        const m = DECISION_META[r.decision] ?? DECISION_META.EDIT;
        return (
          <div className="ap-history-row" key={r.id}>
            <div className="ap-history-head">
              <StatusBadge label={m.label} fg={m.fg} bg={m.bg} glyph={m.glyph} />
              <span className="ap-history-step">{r.step}</span>
              <span className="ap-history-who">
                {r.actor ?? 'system'} {G.middot} {dateTimeShort(r.timestamp)}
              </span>
            </div>
            {r.decision === 'EDIT' && r.after_values ? (
              // s102: the BEFORE -> AFTER of an EDIT, which the payload
              // always carried and nothing rendered. Server values verbatim.
              <div className="ap-history-diff">
                {Object.keys(r.after_values).map((f) => (
                  <span className="ap-history-diff-item" key={f}>
                    {f.replace(/_/g, ' ')}: {r.before_values?.[f] ?? G.dash}
                    {' '}{G.arrow}{' '}{r.after_values?.[f] ?? G.dash}
                  </span>
                ))}
              </div>
            ) : null}
            {r.comment ? (
              <div className="ap-history-note">{r.comment}</div>
            ) : null}
          </div>
        );
      })}
    </div>
  );
}

// U-4(i): the EDIT money-override whitelist the UI renders. MIRRORS the
// server's approvals.EDITABLE_FIELDS (the enforcement point - an off-list
// field is a LOUD 400 there); labels are display-only. Money fields cannot
// be blanked (the GAP-S1c money shape re-validates server-side); the
// hold_reason note can be.
const EDIT_FIELDS: {
  key: string; label: string; money: boolean;
}[] = [
  { key: 'rate_used', label: 'Rate used (%)', money: true },
  { key: 'gross_referral', label: 'Gross referral', money: true },
  { key: 'gst_amount', label: 'GST', money: true },
  { key: 'final_referral', label: 'Final referral', money: true },
  { key: 'tds_pct', label: 'TDS (%)', money: true },
  { key: 'tds_amount', label: 'TDS amount', money: true },
  { key: 'net_payable', label: 'Net payable', money: true },
  { key: 'hold_reason', label: 'Hold reason (note)', money: false },
];

function editableValue(detail: PayoutDetail, key: string): string {
  const v = (detail as unknown as Record<string, unknown>)[key];
  return v === null || v === undefined ? '' : String(v);
}

// The maker-checker EDIT panel (slice 2 of the s16 build; backend complete
// + tested since s12). It edits audited money SNAPSHOTS through the
// sanctioned decide(EDIT) override - never the engine (seam (a) adjacent,
// engine untouched). Every change previews BEFORE -> AFTER and requires a
// note; the server captures before/after on the Approval row + AuditLog.
function EditFigures({ detail, submitting, onSubmit, onCancel }: {
  detail: PayoutDetail;
  submitting: boolean;
  onSubmit: (note: string, edits: Record<string, string>) => void;
  onCancel: () => void;
}) {
  const [values, setValues] = useState<Record<string, string>>(
    () => Object.fromEntries(
      EDIT_FIELDS.map((f) => [f.key, editableValue(detail, f.key)])));
  const [note, setNote] = useState('');
  const [localError, setLocalError] = useState<string | null>(null);

  const changes = useMemo(() => {
    const out: { key: string; label: string; before: string; after: string }[] = [];
    EDIT_FIELDS.forEach((f) => {
      const before = editableValue(detail, f.key);
      const after = (values[f.key] ?? '').trim();
      if (after !== before.trim()) {
        out.push({ key: f.key, label: f.label, before, after });
      }
    });
    return out;
  }, [values, detail]);

  function submit() {
    if (changes.length === 0) {
      setLocalError('Nothing changed - adjust a figure or cancel.');
      return;
    }
    const blankedMoney = changes.filter((c) => {
      const f = EDIT_FIELDS.find((x) => x.key === c.key);
      return f?.money && c.after === '';
    });
    if (blankedMoney.length > 0) {
      setLocalError('A money figure cannot be blanked ('
        + blankedMoney.map((c) => c.label).join(', ')
        + ') - enter a corrected value or restore the original.');
      return;
    }
    if (!note.trim()) {
      setLocalError('A note is required - state WHY the figures are being '
        + 'overridden (it lands in the audit trail).');
      return;
    }
    setLocalError(null);
    onSubmit(note.trim(),
      Object.fromEntries(changes.map((c) => [c.key, c.after])));
  }

  return (
    <div className="ap-editbox" role="region" aria-label="Edit figures">
      <div className="ap-edit-warn" role="note">
        Audited money override {G.middot} corrections move real money and are
        recorded with a BEFORE {G.arrow} AFTER snapshot + your name. The
        record stays at its current step (a correction is not a sign-off).
      </div>
      <div className="ap-edit-hint">
        To pay a different rate, change only the rate. Concord works out
        the other figures.
      </div>
      <div className="ap-edit-grid">
        {EDIT_FIELDS.map((f) => (
          <label className="ap-edit-field" key={f.key}>
            <span className="ap-edit-label">{f.label}</span>
            <input
              type="text"
              className="ap-edit-input mono"
              value={values[f.key] ?? ''}
              disabled={submitting}
              onChange={(e) => setValues(
                (v) => ({ ...v, [f.key]: e.target.value }))}
            />
            <span className="ap-edit-before">
              was {editableValue(detail, f.key) || G.dash}
            </span>
          </label>
        ))}
      </div>
      {changes.length > 0 ? (
        <div className="ap-edit-preview" aria-live="polite">
          {changes.map((c) => (
            <div key={c.key} className="ap-edit-change mono">
              {c.label}: {c.before || G.dash} {G.arrow} {c.after || G.dash}
            </div>
          ))}
          {isRateOnlyEdit(changes.map((c) => c.key)) ? (
            <div className="ap-edit-change">
              Gross, GST, final referral, TDS amount and net payable will
              follow from this rate.
            </div>
          ) : null}
        </div>
      ) : null}
      <label className="ap-comment-label" htmlFor="ap-edit-note">
        Why is this being corrected? <span className="ap-comment-hint">(required)</span>
      </label>
      <textarea
        id="ap-edit-note"
        className="ap-comment"
        rows={2}
        value={note}
        disabled={submitting}
        onChange={(e) => setNote(e.target.value)}
      />
      {localError ? (
        <div className="ap-action-error" role="alert">{localError}</div>
      ) : null}
      <div className="ap-action-btns">
        <button type="button" className="btn btn-primary"
          disabled={submitting || changes.length === 0}
          onClick={submit}>
          {submitting ? 'Applying...' : `Apply ${changes.length} audited change${changes.length === 1 ? '' : 's'}`}
        </button>
        <button type="button" className="btn btn-secondary"
          disabled={submitting} onClick={onCancel}>
          Cancel
        </button>
      </div>
    </div>
  );
}

// The Approvals review pane: the SHARED DetailDrawer shell + the SHARED
// ChainView / AuditTimeline body (identical to Master Payout), PLUS the approval
// decision history (surfaces a send-back reason) and the sign-off action bar.
// Actions are gated off overview.my_steps (the server's single-source policy)
// and the server re-enforces every decision - a refusal is a LOUD 403/400
// surfaced here, never a silent no-op (NO SILENT WRONG PAYOUT).
export function ApprovalReview({
  open, onClose, detail, history, loading, error, gstPct, overview, queueRow,
  onDecided, onEdited,
}: {
  open: boolean;
  onClose: () => void;
  detail: PayoutDetail | null;
  history: ApprovalHistoryRow[];
  loading: boolean;
  error: string | null;
  gstPct: string | null;
  overview: ApprovalOverview | null;
  // DR-5: the open record's queue row, for the SERVER-SENT same_actor_blocked
  // verdict (null when the row is no longer in the loaded queue - the server
  // guard still enforces on decide; the note is a courtesy, not the gate).
  queueRow: ApprovalRecord | null;
  onDecided: (resp: ApprovalDecisionResponse, action: ApprovalAction) => void;
  onEdited: (resp: ApprovalDecisionResponse) => void;
}) {
  const [comment, setComment] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [editing, setEditing] = useState(false);

  // Reset the action state whenever the open record changes (the drawer stays
  // mounted across opens; a stale comment must never carry to another record).
  useEffect(() => {
    setComment('');
    setSubmitting(false);
    setActionError(null);
    setEditing(false);
  }, [detail?.id]);

  // PayoutRow.current_step is a plain string; narrow it to the chain-step union.
  const step = (detail?.current_step ?? '') as ApprovalStep | '';
  const canAct = canActAtStep(overview, step);
  const firstStep = isFirstStep(overview, step);
  const meta = payoutStatusMeta(detail?.display_status ?? 'calculated');
  const ownerRoles = overview?.chain.find((c) => c.step === step)?.roles ?? [];
  // DR-5 [D-3]: the SERVER says this user signed the prior stage - only
  // Approve is barred (a sign-off needs a different person; Admin is not
  // exempt). Send back / Reject / Edit remain theirs. The server re-enforces
  // on decide, so a stale/absent flag still ends in a loud 403, never a
  // silent advance.
  const segBlocked = canAct && (queueRow?.same_actor_blocked ?? false);
  const segPrior = priorStepLabel(overview, step);
  // Slice 2 [BATCHED-RECORD GUARD]: the SERVER says this record already sits
  // in a payout batch that has been staged / sent / settled, so the two
  // decisions that change what it is WORTH (Edit, Reject) can no longer land.
  // Approve and Send back stay open - they move no money. Same discipline as
  // segBlocked: the server re-enforces on decide, so a stale or absent flag
  // still ends in a loud 400, never a silent change.
  const batchLockReason = queueRow?.batch_locked_reason ?? null;
  const batchLocked = canAct && (queueRow?.batch_locked ?? false);
  // AUD-B4-001: shown to EVERY viewer, not only to whoever may act - a
  // reviewer who cannot sign is often exactly the person who spots that a row
  // paying nothing is wrong.
  const zeroPayout = queueRow?.zero_payout ?? null;
  // s101: priced by a RateRule (the SAAS portability 5%, D-26 amended) - the
  // review Pooja asked for happens HERE, so the reviewer must see that the
  // figure came from a rule and read the rule's own reason. Informs only.
  const rulePriced = queueRow?.rule_priced ?? null;

  async function decide(action: ApprovalAction) {
    if (!detail) return;
    if (action !== 'APPROVE' && !comment.trim()) {
      setActionError('A reason is required to '
        + (action === 'REJECT' ? 'reject' : 'send back') + ' a record.');
      return;
    }
    setSubmitting(true);
    setActionError(null);
    try {
      const resp = await api.decideApproval(detail.id, action, comment.trim());
      onDecided(resp, action);          // parent refetches counts + closes pane
    } catch (e) {
      // A LOUD, specific failure (403 wrong-role / 400 bad-transition) - the
      // pane stays open so the reviewer sees exactly why nothing moved.
      setActionError(e instanceof ApiError ? e.message
        : 'The decision could not be applied. Try again.');
      setSubmitting(false);
    }
  }

  async function applyEdit(note: string, edits: Record<string, string>) {
    if (!detail) return;
    setSubmitting(true);
    setActionError(null);
    try {
      const resp = await api.editApproval(detail.id, note, edits);
      setEditing(false);
      setSubmitting(false);
      onEdited(resp);        // parent refreshes the detail + queue (audited)
    } catch (e) {
      setActionError(e instanceof ApiError ? e.message
        : 'The edit could not be applied. Try again.');
      setSubmitting(false);
    }
  }

  const actionBar = detail ? (
    canAct ? (
      editing ? (
        <div className="ap-actionbox">
          {actionError ? (
            <div className="ap-action-error" role="alert">{actionError}</div>
          ) : null}
          <EditFigures
            key={detail.id}
            detail={detail}
            submitting={submitting}
            onSubmit={applyEdit}
            onCancel={() => { setEditing(false); setActionError(null); }}
          />
        </div>
      ) : (
      <div className="ap-actionbox">
        <label className="ap-comment-label" htmlFor="ap-comment">
          Note <span className="ap-comment-hint">(required to reject or send back)</span>
        </label>
        <textarea
          id="ap-comment"
          className="ap-comment"
          rows={2}
          value={comment}
          placeholder="Why are you approving, sending back, or rejecting this record?"
          onChange={(e) => setComment(e.target.value)}
          disabled={submitting}
        />
        {segBlocked ? (
          <div className="ap-segregation" role="note">
            <strong>Segregation of duties</strong> {G.middot} you signed
            {segPrior ? ` the ${segPrior} stage for` : ' the previous stage of'}{' '}
            this record, so a <strong>different person</strong> must approve it
            here (Admin accounts are not exempt). Send back, Reject and Edit
            figures remain available to you.
          </div>
        ) : null}
        {batchLocked ? (
          // Slice 2: this record is inside a payout batch that has already
          // been staged / sent / settled. The SERVER's sentence renders
          // verbatim - the UI never rederives the rule, it mirrors it.
          <div className="ap-segregation" role="note">
            <strong>Payout already issued</strong> {G.middot} {batchLockReason}
          </div>
        ) : null}
        {actionError ? (
          <div className="ap-action-error" role="alert">{actionError}</div>
        ) : null}
        <div className="ap-action-btns">
          <button
            type="button"
            className="btn btn-primary"
            disabled={submitting || segBlocked}
            title={segBlocked
              ? 'You signed the previous stage - a different person must '
                + 'approve this record.'
              : undefined}
            onClick={() => decide('APPROVE')}
          >
            Approve
          </button>
          <button
            type="button"
            className="btn btn-secondary"
            disabled={submitting}
            title={firstStep
              ? 'First step: the record leaves the approval chain and the next calculation run recomputes it from the settled data. An EDIT is replaced by that recompute.'
              : undefined}
            onClick={() => decide('SEND_BACK')}
          >
            {firstStep ? 'Send back to calculation' : 'Send back'}
          </button>
          <button
            type="button"
            className="btn btn-danger"
            disabled={submitting || batchLocked}
            title={batchLockReason ?? undefined}
            onClick={() => decide('REJECT')}
          >
            Reject
          </button>
          <button
            type="button"
            className="btn btn-secondary ap-edit-toggle"
            disabled={submitting || batchLocked}
            title={batchLockReason
              ?? "Correct the record's figures (audited maker-checker override)"}
            onClick={() => { setEditing(true); setActionError(null); }}
          >
            Edit figures
          </button>
        </div>
      </div>
      )
    ) : (
      <div className="ap-readonly" role="note">
        Read-only {G.middot} this step is {awaitingLabel(ownerRoles)}. You can
        review the full derivation, but only that team may sign it off.
      </div>
    )
  ) : null;

  return (
    <DetailDrawer
      open={open}
      onClose={onClose}
      busy={submitting}
      loading={loading || !detail}
      error={error}
      id={detail?.policy_no}
      badge={detail ? { label: meta.label, fg: meta.fg, bg: meta.bg, glyph: meta.glyph } : null}
      heading={detail?.partner}
      sub={detail
        ? `${detail.product_label}${detail.segment ? ` ${G.middot} ${detail.segment}` : ''} ${G.middot} ${detail.insurer}`
        : undefined}
      ariaLabel={detail ? `Approval review ${detail.policy_no}` : 'Approval review'}
      actions={actionBar}
    >
      {detail ? (
        <>
          {zeroPayout ? (
            // AUD-B4-001 (s92): THE SILENT ZERO, said out loud at the moment
            // of signing. Every other failure routes to HOLD and shows a red
            // chip; a zero rate keeps a complete, self-consistent money set
            // and an empty hold reason, so without this the pane presents a
            // Rs 0.00 record as ready to approve and indistinguishable from
            // one that paid properly. Sentence authored server-side
            // (zero_sweep.flag_for) and rendered verbatim.
            //
            // FIRST in the body and OUTSIDE the action bar on purpose: it
            // must be read before the figures, and it must reach EVERY
            // viewer - a reviewer who cannot sign this step is often exactly
            // the person who spots that a row paying nothing is wrong.
            //
            // It INFORMS and does not disable: whether a zero should pay or
            // HOLD is the client's open question, and blocking here would
            // answer it for them.
            <div
              className={'ap-zero-payout' + (zeroPayout.explained ? ' explained' : '')}
              role="note"
            >
              <strong>
                {zeroPayout.explained
                  ? 'Pays nothing (rule recorded)'
                  : 'This record pays NOTHING'}
              </strong>{' '}
              {G.middot} {zeroPayout.note}
            </div>
          ) : null}
          {rulePriced && !detail.rule_priced ? (
            // s101: a rate no grid cell explains, said before the figures
            // and to EVERY viewer. Sentence authored server-side
            // (rate_rules.flag_for), rendered verbatim. Calm HOLD hue: a
            // recorded decision to confirm, not a discrepancy. (The detail
            // payload carries the same flag since s102 - ProvenanceNotes
            // renders it; this branch covers a queue row read before the
            // detail.)
            <div className="ap-rule-priced" role="note">
              <strong>Priced by rule {rulePriced.code}</strong>{' '}
              {G.middot} {rulePriced.note}
            </div>
          ) : null}
          <ProvenanceNotes detail={detail} />
          <ReasonBanner detail={detail} />
          <ChainView detail={detail} gstPct={gstPct} />
          <div className="cv-sec-label">DECISION HISTORY</div>
          <DecisionHistory rows={history} />
          <div className="cv-sec-label" style={{ marginTop: 18 }}>RECORD LIFECYCLE</div>
          <AuditTimeline events={detail.audit} />
        </>
      ) : null}
    </DetailDrawer>
  );
}
