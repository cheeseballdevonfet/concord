import { useCallback, useEffect, useRef, useState } from 'react';
import type {
  ApprovalAction, ApprovalDecisionResponse, ApprovalHistoryRow,
  ApprovalOverview, ApprovalRecord, ApprovalStep, PayoutDetail,
} from '../../api/types';
import { ApiError, api } from '../../api/client';
import { G } from '../../lib/glyphs';
import { ChainStepper } from './ChainStepper';
import { ApprovalQueue } from './ApprovalQueue';
import { ApprovalReview } from './ApprovalReview';
import { landingStep, priorStepLabel, queueCountLine } from './gating';
// s71: the SAME pure helpers the Master Payout bulk bar uses - the
// select-all label and the progress counter are worded in one place.
import { progressLabel, selectAllLabel } from '../master-payout/submitLogic';
import './approvals.css';

// Approvals screen (spec screen 7 / M5) - the FIRST write-from-UI screen. It
// makes the built approval chain (Operations -> Review -> Approve -> Finance
// release) act: a per-step work queue + a review pane that renders the full
// derivation and posts APPROVE / REJECT / SEND_BACK to the decide endpoint.
// The queue is work-to-do, so it is GLOBAL / cross-cycle (not tied to the top-
// bar cycle). Actions are gated off the server's my_steps and the server re-
// enforces every decision; a refusal is surfaced LOUD, never silent. No money
// is computed here (seam a untouched); nothing is sent externally (seam b).
export function Approvals() {
  const [overview, setOverview] = useState<ApprovalOverview | null>(null);
  const [overviewError, setOverviewError] = useState<string | null>(null);
  const [selectedStep, setSelectedStep] = useState<ApprovalStep | null>(null);
  const [gstPct, setGstPct] = useState<string | null>(null);
  const [flash, setFlash] = useState<string | null>(null);
  // Warn tone when a bulk outcome skipped ANY record (e.g. DR-5 same-actor
  // 403s): the text is always truthful, the dress must match it.
  const [flashWarn, setFlashWarn] = useState(false);

  const [queue, setQueue] = useState<ApprovalRecord[] | null>(null);
  const [queueError, setQueueError] = useState<string | null>(null);
  const [reloadTick, setReloadTick] = useState(0);

  // U-4(ii): bulk selection over the step queue. Each bulk action applies
  // the SAME decide endpoint per record - the server re-enforces every one;
  // outcomes are reported per record, never a silent partial success.
  const [selected, setSelected] = useState<Set<number>>(new Set());
  const [bulkNote, setBulkNote] = useState('');
  const [bulkBusy, setBulkBusy] = useState(false);
  const [bulkError, setBulkError] = useState<string | null>(null);
  // s71: "n of N" while the sequential decide loop runs.
  const [bulkProgress, setBulkProgress] = useState<string | null>(null);

  // review pane
  const [openId, setOpenId] = useState<number | null>(null);
  const [paneOpen, setPaneOpen] = useState(false);
  const [detail, setDetail] = useState<PayoutDetail | null>(null);
  const [history, setHistory] = useState<ApprovalHistoryRow[]>([]);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);
  // DR-5: the open record's queue row, SNAPSHOTTED at open time so the
  // pane's same_actor_blocked note cannot transiently drop while the queue
  // refetches (or the user switches steps). The LIVE row wins when present;
  // the server re-enforces on decide either way.
  const [openRowSnap, setOpenRowSnap] = useState<ApprovalRecord | null>(null);

  // Boot: the chain overview (lands on the user's first actionable step) + the
  // current calc config (the GST% the derivation chain annotates).
  useEffect(() => {
    let alive = true;
    api.getApprovalOverview()
      .then((o) => {
        if (!alive) return;
        setOverview(o);
        setSelectedStep((cur) => cur ?? landingStep(o));
      })
      .catch((e) => {
        if (alive) {
          setOverviewError(e instanceof ApiError ? e.message
            : 'Failed to load the approval chain.');
        }
      });
    api.getConfig()
      .then((c) => { if (alive) setGstPct(c.gst_pct); })
      .catch(() => { if (alive) setGstPct(null); });
    return () => { alive = false; };
  }, []);

  // The selected step's queue (re-fetched on a step change or after a decision).
  useEffect(() => {
    if (!selectedStep) return;
    let alive = true;
    setQueue(null);
    setQueueError(null);
    setSelected(new Set());
    setBulkError(null);
    setBulkProgress(null);
    api.getApprovalQueue(selectedStep)
      .then((rows) => { if (alive) setQueue(rows); })
      .catch((e) => {
        if (alive) {
          setQueueError(e instanceof ApiError ? e.message
            : 'Failed to load this step\'s queue.');
        }
      });
    return () => { alive = false; };
  }, [selectedStep, reloadTick]);

  const selectStep = useCallback((step: ApprovalStep) => {
    setFlash(null);
    setSelectedStep(step);
  }, []);

  // Monotonic open-request id: a newer openRow supersedes an older one's
  // in-flight fetch, so a slow response for a since-closed/changed row can never
  // overwrite the pane (guard read in the .then/.catch - keeps the state
  // updaters pure, unlike a functional-setState side effect).
  const openSeqRef = useRef(0);

  const openRow = useCallback((id: number) => {
    const seq = openSeqRef.current + 1;
    openSeqRef.current = seq;
    setOpenId(id);
    setOpenRowSnap(queue?.find((r) => r.id === id) ?? null);
    setPaneOpen(true);
    setDetail(null);
    setHistory([]);
    setDetailError(null);
    setDetailLoading(true);
    Promise.all([api.getPayout(id), api.approvalHistory(id)])
      .then(([d, h]) => {
        if (openSeqRef.current !== seq) return;   // superseded by a newer open
        setDetail(d);
        setHistory(h);
        setDetailLoading(false);
      })
      .catch((e) => {
        if (openSeqRef.current !== seq) return;
        setDetailError(e instanceof ApiError ? e.message
          : 'Could not load this record. Try again.');
        setDetailLoading(false);
      });
  }, [queue]);

  const stepLabel = useCallback((code: string) => {
    return overview?.chain.find((c) => c.step === code)?.step_label ?? code;
  }, [overview]);

  const toggleSelect = useCallback((id: number) => {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id); else next.add(id);
      return next;
    });
  }, []);

  // s71: select-all over the whole step queue (there is no filter here, so
  // visible IS the queue - the label says the plain count).
  const toggleAll = useCallback(() => {
    const rows = queue ?? [];
    setSelected((prev) => {
      const allPicked = rows.length > 0 && rows.every((r) => prev.has(r.id));
      const next = new Set(prev);
      for (const r of rows) {
        if (allPicked) next.delete(r.id); else next.add(r.id);
      }
      return next;
    });
  }, [queue]);

  // Bulk decide: sequential per-record decide calls (server re-enforces
  // each); a per-record refusal is collected and REPORTED, never swallowed.
  const bulkDecide = useCallback(async (action: ApprovalAction) => {
    if (bulkBusy || selected.size === 0 || !queue) return;
    if (action === 'SEND_BACK' && !bulkNote.trim()) {
      setBulkError('A note is required to send records back.');
      return;
    }
    setBulkBusy(true);
    setBulkError(null);
    const ids = queue.filter((r) => selected.has(r.id)).map((r) => r.id);
    const byId = new Map(queue.map((r) => [r.id, r.policy_no]));
    let ok = 0;
    const failures: string[] = [];
    for (const [i, id] of ids.entries()) {
      setBulkProgress(progressLabel(i, ids.length));
      try {
        await api.decideApproval(id, action, bulkNote.trim());
        ok += 1;
      } catch (e) {
        failures.push(`${byId.get(id) ?? id}: `
          + (e instanceof ApiError ? e.message : 'failed'));
      }
    }
    const verb = action === 'APPROVE' ? 'approved' : 'sent back';
    setFlash(`${ok} of ${ids.length} selected record${ids.length === 1 ? '' : 's'} ${verb}.`
      + (failures.length ? ` Skipped: ${failures.join(' | ')}` : ''));
    setFlashWarn(failures.length > 0);
    setSelected(new Set());
    setBulkNote('');
    setBulkProgress(null);
    setBulkBusy(false);
    api.getApprovalOverview().then(setOverview).catch(() => {});
    setReloadTick((t) => t + 1);
  }, [bulkBusy, selected, queue, bulkNote]);

  // U-4(i): an EDIT keeps the record at its step and the pane OPEN - the
  // reviewer sees the corrected figures immediately (refetched, never
  // patched client-side) and the flash states the override was audited.
  const onEdited = useCallback((resp: ApprovalDecisionResponse) => {
    setFlashWarn(false);
    setFlash(`${resp.policy_no} figures corrected - audited override `
      + `recorded (BEFORE ${G.arrow} AFTER in the decision history).`);
    api.getApprovalOverview().then(setOverview).catch(() => {});
    setReloadTick((t) => t + 1);
    openRow(resp.id);
  }, [openRow]);

  const onDecided = useCallback((resp: ApprovalDecisionResponse,
                                 action: ApprovalAction) => {
    setPaneOpen(false);
    // A concise, truthful outcome line (the counts below move to match).
    let msg: string;
    if (action === 'REJECT') {
      msg = `${resp.policy_no} rejected - removed from the chain.`;
    } else if (action === 'SEND_BACK') {
      msg = `${resp.policy_no} sent back to ${stepLabel(resp.current_step)}.`;
    } else if (resp.status === 'APPROVED') {
      msg = `${resp.policy_no} approved - final sign-off, released for payout.`;
    } else {
      msg = `${resp.policy_no} approved - now at ${stepLabel(resp.current_step)}.`;
    }
    setFlashWarn(false);
    setFlash(msg);
    // Refetch the overview counts + the current queue (server is the truth).
    api.getApprovalOverview().then(setOverview).catch(() => {});
    setReloadTick((t) => t + 1);
  }, [stepLabel]);

  // ---- render ----
  if (overviewError) {
    return (
      <div className="state state-error" role="alert">
        <div className="state-title">Could not load Approvals</div>
        <div className="state-text">{overviewError}</div>
      </div>
    );
  }
  if (overview === null || selectedStep === null) {
    return (
      <div className="state" aria-busy="true">
        <div className="state-title">Loading the approval chain...</div>
        <div className="state-text">Fetching the per-step work queues.</div>
      </div>
    );
  }

  const viewOnly = overview.my_steps.length === 0;
  const activeStep = overview.chain.find((c) => c.step === selectedStep);
  // GAP-DR5a: identity-aware header copy - the server's count/blocked_for_me
  // numbers worded by the pure helper; warn tone when ALL records at an
  // actionable step need a different approver (the count alone would mislead).
  const countLine = queueCountLine(
    activeStep, priorStepLabel(overview, selectedStep));

  return (
    <div className="ap-screen">
      {/* header */}
      <div className="ap-head">
        <div>
          <div className="ap-head-line">
            <span className="ap-head-total">{overview.total_in_flight}</span>
            <span className="ap-head-total-cap">
              record{overview.total_in_flight === 1 ? '' : 's'} in the chain
            </span>
          </div>
          <div className="ap-head-sub">
            You are <strong>{overview.me.role_label}</strong>{' '}
            {viewOnly
              ? `${G.middot} view-only access to approvals`
              : `${G.middot} you sign off ${overview.my_steps.length} of `
                + `${overview.chain.length} steps`}
          </div>
        </div>
      </div>

      {flash ? (
        <div className={'ap-flash' + (flashWarn ? ' warn' : '')}
          role={flashWarn ? 'alert' : 'status'}>
          <span className="ap-flash-glyph" aria-hidden="true">
            {flashWarn ? G.times : G.check}
          </span>
          {flash}
        </div>
      ) : null}

      {/* the chain stepper */}
      <ChainStepper
        chain={overview.chain}
        selected={selectedStep}
        onSelect={selectStep}
      />

      {/* the selected step's queue */}
      <div className="ap-queue-head">
        <span className="ap-queue-title">
          {activeStep?.step_label} queue
        </span>
        <span className={'ap-queue-count' + (countLine.warn ? ' warn' : '')}
          role={countLine.warn ? 'status' : undefined}>
          {countLine.text}
        </span>
      </div>

      {queueError ? (
        <div className="state state-error" role="alert">
          <div className="state-title">Could not load this queue</div>
          <div className="state-text">{queueError}</div>
        </div>
      ) : queue === null ? (
        <div className="state" aria-busy="true">
          <div className="state-title">Loading queue...</div>
        </div>
      ) : queue.length === 0 ? (
        <div className="state">
          <div className="state-title">
            Nothing awaiting {activeStep?.step_label}
          </div>
          <div className="state-text">
            No records are at this step right now. Pick another step above, or
            check back after the next business closure is calculated.
          </div>
        </div>
      ) : (
        <>
          {selected.size > 0 && activeStep?.actionable_by_me ? (
            <div className="ap-bulkbar" role="region" aria-label="Bulk actions">
              <span className="ap-bulk-count">
                {selected.size} selected
                {bulkProgress ? (
                  <span className="mp-bulk-progress" role="status">
                    {' '}{G.middot} {bulkProgress}
                  </span>
                ) : null}
              </span>
              <input
                type="text"
                className="ap-bulk-note"
                placeholder="Note (required to send back)"
                value={bulkNote}
                disabled={bulkBusy}
                onChange={(e) => setBulkNote(e.target.value)}
                aria-label="Bulk action note"
              />
              <button
                type="button"
                className="btn btn-primary"
                disabled={bulkBusy}
                onClick={() => void bulkDecide('APPROVE')}
              >
                {bulkBusy ? 'Working...' : `Approve ${selected.size}`}
              </button>
              <button
                type="button"
                className="btn btn-secondary"
                disabled={bulkBusy}
                onClick={() => void bulkDecide('SEND_BACK')}
              >
                Send back {selected.size}
              </button>
              {bulkError ? (
                <span className="ap-action-error" role="alert">{bulkError}</span>
              ) : null}
            </div>
          ) : null}
          <ApprovalQueue
            rows={queue}
            selected={selected}
            onOpen={openRow}
            onToggle={toggleSelect}
            selectAllLabel={selectAllLabel(queue.length, queue.length)}
            onToggleAll={toggleAll}
          />
        </>
      )}

      <ApprovalReview
        open={paneOpen}
        onClose={() => setPaneOpen(false)}
        detail={openId !== null ? detail : null}
        history={history}
        loading={detailLoading}
        error={detailError}
        gstPct={gstPct}
        overview={overview}
        queueRow={openId !== null
          ? queue?.find((r) => r.id === openId) ?? openRowSnap : null}
        onDecided={onDecided}
        onEdited={onEdited}
      />
    </div>
  );
}
