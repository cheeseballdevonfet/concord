import { useCallback, useState } from 'react';
import { Link } from 'react-router-dom';
import type {
  CancellationBody, PayoutDetail, PayoutDisplayStatus, RecoveryRow,
} from '../../api/types';
import { ApiError, api } from '../../api/client';
import { DetailDrawer } from '../../components/DetailDrawer';
import {
  AuditTimeline, ChainView, ProvenanceNotes, ReasonBanner,
} from '../../components/ChainView';
import { StatusBadge } from '../../components/StatusBadge';
import { dayMonthLabel } from '../../lib/format';
import { G } from '../../lib/glyphs';
import { CancellationDialog } from './CancellationDialog';
import { payoutStatusMeta } from './statusMeta';

// The Master Payout derivation drawer: the SHARED DetailDrawer shell + the
// SHARED ChainView / AuditTimeline body (identical to the Approvals review
// pane). This screen is READ-ONLY on the record's money - it never signs a
// record off; when a record is in the approval chain (current_step set) the
// action bar deep-links to the Approvals screen, which owns the decide flow
// (no duplicate decide path here).
//
// REC-1 (GAP-S5a screens, s107 follow-on 40): the ONE act this drawer offers
// is "Record cancellation" - a fact about the policy, not an edit to the
// record. Offered only when the server says this user may record and no
// cancellation exists; afterwards the action is gone and a read-only chip
// says what happened, linking to the Recovery report. The dialog lives here
// so every screen that mounts the drawer (Master Payout, Reports) gets it.

export function PayoutDrawer({ open, detail, loading, error, gstPct, cycle, onClose,
  onCancellationRecorded }: {
  open: boolean;
  detail: PayoutDetail | null;
  loading: boolean;
  error: string | null;
  gstPct: string | null;
  /** YYYY-MM - the active cycle (the dialog fetches the source list with it). */
  cycle?: string;
  onClose: () => void;
  /** Fired after a cancellation is recorded; the parent re-reads the record
   *  (its status is now HOLD, or a recovery is open) and its own lists. */
  onCancellationRecorded?: (recordId: number, row: RecoveryRow) => void;
}) {
  const d = detail;
  const status: PayoutDisplayStatus = d?.display_status ?? 'calculated';
  const meta = payoutStatusMeta(status);
  const inChain = !!d?.current_step;

  const [cancelOpen, setCancelOpen] = useState(false);
  const [cancelBusy, setCancelBusy] = useState(false);
  const [cancelError, setCancelError] = useState<string | null>(null);

  const closeDialog = useCallback(() => {
    setCancelOpen(false);
    setCancelError(null);
  }, []);

  const submitCancellation = useCallback((body: CancellationBody) => {
    if (!d) return;
    setCancelBusy(true);
    setCancelError(null);
    api.recordCancellation(body)
      .then((row) => {
        setCancelBusy(false);
        setCancelOpen(false);
        onCancellationRecorded?.(d.id, row);
      })
      .catch((e) => {
        // The server's own words, where the act was taken. Nothing was written.
        setCancelBusy(false);
        setCancelError(e instanceof ApiError ? e.message
          : 'The cancellation was not recorded. Try again.');
      });
  }, [d, onCancellationRecorded]);

  const canRecord = !!d && d.can_record_cancellation && !d.cancellation;
  const c = d?.cancellation ?? null;

  const actions = (inChain || canRecord) ? (
    <>
      {inChain ? (
        <Link to="/approvals" className="btn btn-primary" onClick={onClose}>
          Review in Approvals <span aria-hidden="true">{G.neArrow}</span>
        </Link>
      ) : null}
      {canRecord ? (
        <button type="button" className="btn btn-secondary"
          onClick={() => { setCancelError(null); setCancelOpen(true); }}
          title="Record that this policy was cancelled, with the source">
          Record cancellation
        </button>
      ) : null}
    </>
  ) : null;

  return (
    <>
      <DetailDrawer
        open={open}
        onClose={onClose}
        loading={loading || !d}
        error={error}
        id={d?.policy_no}
        badge={d ? { label: meta.label, fg: meta.fg, bg: meta.bg, glyph: meta.glyph } : null}
        heading={d?.partner}
        sub={d
          ? `${d.product_label}${d.segment ? ` ${G.middot} ${d.segment}` : ''} ${G.middot} ${d.insurer}`
          : undefined}
        ariaLabel={d ? `Commission detail ${d.policy_no}` : 'Commission detail'}
        actions={actions}
      >
        {d ? (
          <>
            {c ? (
              // REC-1 AFTER state: the action is gone - replaced by what
              // happened, linking to the report. Read-only: a cancellation is
              // never edited or deleted here; a correction is a Finance act
              // on the recovery.
              <div className="mp-cancel-row" role="note">
                <StatusBadge
                  label={`Cancelled ${dayMonthLabel(c.cancelled_on)} ${G.middot} ${c.source_label}`
                    + (c.reference ? ` (${c.reference})` : '')}
                  fg="var(--hold)" bg="var(--hold-bg)" glyph={G.doubleBar} />
                <Link to="/reports?report=recovery" className="mp-cancel-link"
                  onClick={onClose}>
                  Recoveries <span aria-hidden="true">{G.neArrow}</span>
                </Link>
              </div>
            ) : null}
            <ProvenanceNotes detail={d} />
            <ReasonBanner detail={d} />
            <ChainView detail={d} gstPct={gstPct} />
            <div className="cv-sec-label">AUDIT TRAIL</div>
            <AuditTimeline events={d.audit} />
          </>
        ) : null}
      </DetailDrawer>
      {cancelOpen && d ? (
        <CancellationDialog
          detail={d}
          cycle={cycle ?? defaultCycle()}
          busy={cancelBusy}
          error={cancelError}
          onCancel={closeDialog}
          onSubmit={submitCancellation}
        />
      ) : null}
    </>
  );
}

/** The current month as YYYY-MM - the vocabulary fetch is cycle-agnostic,
 *  so any real cycle serves when the parent passed none. */
function defaultCycle(): string {
  const now = new Date();
  const m = now.getMonth() + 1;
  return `${now.getFullYear()}-${m < 10 ? '0' + m : m}`;
}
