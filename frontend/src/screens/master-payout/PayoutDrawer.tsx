import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import type {
  CancellationBody, HoldConfirmOption, PayoutDetail, PayoutDisplayStatus,
  RecoveryRow,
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
import { HoldConfirmDialog } from './HoldConfirmDialog';
import { PremiumCorrectionDialog } from './PremiumCorrectionDialog';
import { PayoutUnlinkDialog } from './PayoutUnlinkDialog';
import { ReleaseHoldDialog } from './ReleaseHoldDialog';
import { openOptions, recordedLines } from './holdConfirmLogic';
import { payoutStatusMeta } from './statusMeta';
import { blockedActionNotes } from './blockedActions';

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
//
// HOLD-CONFIRM-1: a record held for a zero premium or for an OD amount
// above its net premium also offers "Confirm nil" / "Pay on this OD" to the
// money tier - the fact behind the hold, with a reason. The server lists
// the options (absent for everyone else); the act prices nothing, the next
// calculation run does, and the drawer says so once it is recorded.

export function PayoutDrawer({ open, detail, loading, error, gstPct, cycle, onClose,
  onCancellationRecorded, onHoldConfirmed }: {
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
  /** Fired after a hold confirmation is recorded; the parent re-reads the
   *  record and says the message where it says its other outcomes. */
  onHoldConfirmed?: (recordId: number, message: string) => void;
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

  // HOLD-CONFIRM-1. `doneKinds` / `doneMessage` cover the moment between the
  // act and the parent's re-read (and the screens that do not re-read).
  const [confirmOption, setConfirmOption] = useState<HoldConfirmOption | null>(null);
  const [confirmBusy, setConfirmBusy] = useState(false);
  const [confirmError, setConfirmError] = useState<string | null>(null);
  const [doneKinds, setDoneKinds] = useState<string[]>([]);
  const [doneMessage, setDoneMessage] = useState<string | null>(null);
  const recordId = d?.id ?? null;
  useEffect(() => {
    setConfirmOption(null);
    setConfirmError(null);
    setDoneKinds([]);
    setDoneMessage(null);
  }, [recordId]);

  const submitHoldConfirm = useCallback((reason: string, term?: number) => {
    if (!d || !confirmOption) return;
    const kind = confirmOption.kind;
    setConfirmBusy(true);
    setConfirmError(null);
    api.confirmHold(d.id, term === undefined ? { kind, reason }
      : { kind, reason, term })
      .then((result) => {
        setConfirmBusy(false);
        setConfirmOption(null);
        setDoneKinds((cur) => cur.concat([kind]));
        setDoneMessage(result.message);
        onHoldConfirmed?.(d.id, result.message);
      })
      .catch((e) => {
        // The server's own words. Nothing was written.
        setConfirmBusy(false);
        setConfirmError(e instanceof ApiError ? e.message
          : 'The confirmation was not recorded. Try again.');
      });
  }, [d, confirmOption, onHoldConfirmed]);

  // PREM-FIX-SCREEN: the money tier corrects a base loaded wrongly.
  const [premiumOpen, setPremiumOpen] = useState(false);
  const [premiumBusy, setPremiumBusy] = useState(false);
  const [premiumError, setPremiumError] = useState<string | null>(null);
  useEffect(() => {
    setPremiumOpen(false);
    setPremiumError(null);
  }, [recordId]);
  const premium = d?.premium_correction;
  const canCorrectPremium = !!premium && premium.can_correct && !premium.blocked;

  const submitPremium = useCallback((body: { net_premium?: string;
    od_amount?: string; reason: string }) => {
    if (!d) return;
    setPremiumBusy(true);
    setPremiumError(null);
    api.correctPremium(d.id, body)
      .then((result) => {
        setPremiumBusy(false);
        setPremiumOpen(false);
        setDoneMessage(result.message);
        onHoldConfirmed?.(d.id, result.message);
      })
      .catch((e) => {
        setPremiumBusy(false);
        setPremiumError(e instanceof ApiError ? e.message
          : 'The correction was not recorded. Try again.');
      });
  }, [d, onHoldConfirmed]);

  // PAYOUT-UNLINK-SCREEN: the generate tier takes a wrong record out of a
  // generated payout so it can be corrected.
  const [unlinkOpen, setUnlinkOpen] = useState(false);
  const [unlinkBusy, setUnlinkBusy] = useState(false);
  const [unlinkError, setUnlinkError] = useState<string | null>(null);
  useEffect(() => {
    setUnlinkOpen(false);
    setUnlinkError(null);
  }, [recordId]);
  const unlink = d?.payout_unlink;
  const canUnlink = !!unlink && unlink.in_payout && unlink.can_unlink
    && !unlink.blocked;

  const submitUnlink = useCallback((reason: string) => {
    if (!d) return;
    setUnlinkBusy(true);
    setUnlinkError(null);
    api.unlinkFromPayout(d.id, reason)
      .then((result) => {
        setUnlinkBusy(false);
        setUnlinkOpen(false);
        setDoneMessage(result.message);
        onHoldConfirmed?.(d.id, result.message);
      })
      .catch((e) => {
        setUnlinkBusy(false);
        setUnlinkError(e instanceof ApiError ? e.message
          : 'The record was not taken out. Try again.');
      });
  }, [d, onHoldConfirmed]);

  // REL-DRAWER-1: an open reconciliation hold (e.g. out>=in) is released
  // HERE, where it is read - the same audited act as the Reconcile hold
  // queue - and a ready record is sent for approval from here too.
  const [releaseOpen, setReleaseOpen] = useState(false);
  const [releaseBusy, setReleaseBusy] = useState(false);
  const [releaseError, setReleaseError] = useState<string | null>(null);
  const [sendBusy, setSendBusy] = useState(false);
  const [sendError, setSendError] = useState<string | null>(null);
  useEffect(() => {
    setReleaseOpen(false);
    setReleaseError(null);
    setSendError(null);
  }, [recordId]);
  const release = d?.recon_release ?? null;
  const canSend = !!d?.can_send_for_approval;

  const submitRelease = useCallback((note: string) => {
    if (!d || !release) return;
    setReleaseBusy(true);
    setReleaseError(null);
    api.releaseHold(release.item_id, note)
      .then(() => {
        setReleaseBusy(false);
        setReleaseOpen(false);
        const msg = `Hold released on ${d.policy_no}. It can now be sent `
          + 'for approval.';
        setDoneMessage(msg);
        onHoldConfirmed?.(d.id, msg);
      })
      .catch((e) => {
        setReleaseBusy(false);
        setReleaseError(e instanceof ApiError ? e.message
          : 'The hold was not released. Try again.');
      });
  }, [d, release, onHoldConfirmed]);

  const sendForApproval = useCallback(() => {
    if (!d) return;
    setSendBusy(true);
    setSendError(null);
    api.submitApproval(d.id)
      .then(() => {
        setSendBusy(false);
        const msg = `${d.policy_no} sent for approval.`;
        setDoneMessage(msg);
        onHoldConfirmed?.(d.id, msg);
      })
      .catch((e) => {
        setSendBusy(false);
        setSendError(e instanceof ApiError ? e.message
          : 'The record was not sent. Try again.');
      });
  }, [d, onHoldConfirmed]);

  const holdOptions = openOptions(d?.hold_confirm, doneKinds);
  const holdRecorded = recordedLines(d?.hold_confirm, doneMessage);

  const actions = (inChain || canRecord || holdOptions.length > 0
    || canCorrectPremium || canUnlink || release || canSend) ? (
    <>
      {release ? (
        <button type="button" className="btn btn-primary"
          onClick={() => { setReleaseError(null); setReleaseOpen(true); }}
          title="Clear the reconciliation hold so this record can be paid">
          Release hold
        </button>
      ) : null}
      {canSend && !release ? (
        <button type="button" className="btn btn-primary" disabled={sendBusy}
          onClick={sendForApproval}
          title="Send this record into the approval chain">
          {sendBusy ? 'Sending' + G.ellipsis : 'Send for approval'}
        </button>
      ) : null}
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
      {holdOptions.map((o) => (
        <button key={o.kind} type="button" className="btn btn-secondary"
          onClick={() => { setConfirmError(null); setConfirmOption(o); }}
          title={o.title}>
          {o.button}
        </button>
      ))}
      {canCorrectPremium ? (
        <button type="button" className="btn btn-secondary"
          onClick={() => { setPremiumError(null); setPremiumOpen(true); }}
          title="Correct a net premium or OD amount loaded wrongly">
          Correct premium
        </button>
      ) : null}
      {canUnlink ? (
        <button type="button" className="btn btn-secondary"
          onClick={() => { setUnlinkError(null); setUnlinkOpen(true); }}
          title="Take this record out of its generated payout so it can be corrected">
          Take out of payout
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
            {holdRecorded.map((line) => (
              <div className="mp-cancel-row" role="note" key={line}>
                <StatusBadge label={line} fg="var(--ok)" bg="var(--ok-bg)"
                  glyph={G.check} />
              </div>
            ))}
            <ProvenanceNotes detail={d} />
            {sendError ? (
              <div className="mp-blocked-note" role="alert">{sendError}</div>
            ) : null}
            <ReasonBanner detail={d} />
            <ChainView detail={d} gstPct={gstPct} />
            {blockedActionNotes(d).map((line) => (
              <div className="mp-blocked-note" role="note" key={line}>{line}</div>
            ))}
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
      {premiumOpen && d && premium ? (
        <PremiumCorrectionDialog
          detail={d}
          outlook={premium}
          busy={premiumBusy}
          error={premiumError}
          onCancel={() => { setPremiumOpen(false); setPremiumError(null); }}
          onSubmit={submitPremium}
        />
      ) : null}
      {unlinkOpen && d && unlink ? (
        <PayoutUnlinkDialog
          detail={d}
          outlook={unlink}
          busy={unlinkBusy}
          error={unlinkError}
          onCancel={() => { setUnlinkOpen(false); setUnlinkError(null); }}
          onSubmit={submitUnlink}
        />
      ) : null}
      {releaseOpen && d && release ? (
        <ReleaseHoldDialog
          detail={d}
          busy={releaseBusy}
          error={releaseError}
          onCancel={() => { setReleaseOpen(false); setReleaseError(null); }}
          onSubmit={submitRelease}
        />
      ) : null}
      {confirmOption && d ? (
        <HoldConfirmDialog
          detail={d}
          option={confirmOption}
          minReason={d.hold_confirm?.min_reason ?? 10}
          maxReason={d.hold_confirm?.max_reason ?? 300}
          busy={confirmBusy}
          error={confirmError}
          onCancel={() => { setConfirmOption(null); setConfirmError(null); }}
          onSubmit={submitHoldConfirm}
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
