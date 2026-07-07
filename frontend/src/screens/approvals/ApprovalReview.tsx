import { useEffect, useState } from 'react';
import type {
  ApprovalAction, ApprovalDecision, ApprovalDecisionResponse,
  ApprovalHistoryRow, ApprovalOverview, ApprovalStep, PayoutDetail,
} from '../../api/types';
import { ApiError, api } from '../../api/client';
import { DetailDrawer } from '../../components/DetailDrawer';
import { AuditTimeline, ChainView, ReasonBanner } from '../../components/ChainView';
import { StatusBadge } from '../../components/StatusBadge';
import { dateTimeShort } from '../../lib/format';
import { G } from '../../lib/glyphs';
import { payoutStatusMeta } from '../master-payout/statusMeta';
import { awaitingLabel, canActAtStep, isFirstStep } from './gating';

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
            {r.comment ? (
              <div className="ap-history-note">{r.comment}</div>
            ) : null}
          </div>
        );
      })}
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
  open, onClose, detail, history, loading, error, gstPct, overview, onDecided,
}: {
  open: boolean;
  onClose: () => void;
  detail: PayoutDetail | null;
  history: ApprovalHistoryRow[];
  loading: boolean;
  error: string | null;
  gstPct: string | null;
  overview: ApprovalOverview | null;
  onDecided: (resp: ApprovalDecisionResponse, action: ApprovalAction) => void;
}) {
  const [comment, setComment] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  // Reset the action state whenever the open record changes (the drawer stays
  // mounted across opens; a stale comment must never carry to another record).
  useEffect(() => {
    setComment('');
    setSubmitting(false);
    setActionError(null);
  }, [detail?.id]);

  // PayoutRow.current_step is a plain string; narrow it to the chain-step union.
  const step = (detail?.current_step ?? '') as ApprovalStep | '';
  const canAct = canActAtStep(overview, step);
  const firstStep = isFirstStep(overview, step);
  const meta = payoutStatusMeta(detail?.display_status ?? 'calculated');
  const ownerRoles = overview?.chain.find((c) => c.step === step)?.roles ?? [];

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

  const actionBar = detail ? (
    canAct ? (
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
        {actionError ? (
          <div className="ap-action-error" role="alert">{actionError}</div>
        ) : null}
        <div className="ap-action-btns">
          <button
            type="button"
            className="btn btn-primary"
            disabled={submitting}
            onClick={() => decide('APPROVE')}
          >
            Approve
          </button>
          <button
            type="button"
            className="btn btn-secondary"
            disabled={submitting || firstStep}
            title={firstStep
              ? 'This is the first step - nothing precedes it to send back to.'
              : undefined}
            onClick={() => decide('SEND_BACK')}
          >
            Send back
          </button>
          <button
            type="button"
            className="btn btn-danger"
            disabled={submitting}
            onClick={() => decide('REJECT')}
          >
            Reject
          </button>
        </div>
      </div>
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
