import { useCallback, useEffect, useRef, useState } from 'react';
import { useOutletContext } from 'react-router-dom';
import type { ShellContext } from '../../shell/AppShell';
import type {
  InvoiceDetail, InvoiceIndex, MisDocument, SendLog as SendLogData,
  PayoutAdviceDocument,
} from '../../api/types';
import { ApiError, api } from '../../api/client';
import { saveBlob } from '../../lib/download';
import { DASH, formatMoney } from '../../lib/format';
import { G } from '../../lib/glyphs';
import { matchesQuery } from '../../lib/rowSearch';
import { SegmentedFilter } from '../rate-grids/SegmentedFilter';
import { InvoiceTable } from './InvoiceTable';
import { InvoiceDrawer } from './InvoiceDrawer';
import { DocumentModal } from './DocumentModal';
import { SendLog } from './SendLog';
import './invoices.css';

type View = 'batches' | 'log';
type Filter = 'all' | 'ready' | 'hold';
type DocState =
  | { kind: 'mis'; data: MisDocument }
  | { kind: 'invoice'; data: PayoutAdviceDocument };

// Partner MIS & Invoices (spec UI_STRUCTURE screen 8 / M6). Per-partner payout
// BATCHES + the two outbound documents (partner MIS + the payout advice)
// + generate / stage-for-send. LOOK from the app system (KPI tiles, segmented
// filter, mp-style table, shared DetailDrawer, ur-style confirm); the two
// documents are branded pages (the one piece with no in-app equivalent). CONTENT
// + DATA from /api/invoices/* - the invoices service computes no money and never
// imports engine.py (seam a). An on-hold partner cannot generate; a held policy
// is excluded from the total with its reason (NO SILENT WRONG PAYOUT). Stage is
// STAGED only - nothing is dispatched (seam b). Generate + stage are
// Finance/Admin (the server re-enforces; the UI mirrors can_generate/can_stage).
export function Invoices() {
  const { cycle } = useOutletContext<ShellContext>();
  const [index, setIndex] = useState<InvoiceIndex | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [view, setView] = useState<View>('batches');
  const [filter, setFilter] = useState<Filter>('all');
  // SEARCH-1: partner search over the batch rows (a row view - the KPI
  // counts stay whole-cycle). Cleared on a cycle switch below.
  const [query, setQuery] = useState('');
  const [sendLog, setSendLog] = useState<SendLogData | null>(null);
  useEffect(() => { setQuery(''); }, [cycle]);

  // Drawer.
  const [openId, setOpenId] = useState<number | null>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [detail, setDetail] = useState<InvoiceDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);
  const [busy, setBusy] = useState<'generate' | 'stage' | 'withdraw' | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const reqToken = useRef(0);

  // Document preview modal.
  const [docOpen, setDocOpen] = useState(false);
  const [doc, setDoc] = useState<DocState | null>(null);
  const [docLoading, setDocLoading] = useState(false);
  const [docError, setDocError] = useState<string | null>(null);
  const [docExporting, setDocExporting] = useState(false);
  // LEDGER-UX-1: a download that did not start says why (a 409 for a missing
  // frozen copy included) - it used to fail with no word at all.
  const [docExportError, setDocExportError] = useState<string | null>(null);
  // A download's outcome belongs to the preview it was started from: a late
  // failure must not land on another partner's document.
  const exportToken = useRef(0);

  // Stage-for-send confirm.
  const [pendingStage, setPendingStage] = useState<number | null>(null);
  const [pendingWithdraw, setPendingWithdraw] = useState<number | null>(null);

  const loadIndex = useCallback(() => {
    api.getInvoices(cycle)
      .then((d) => setIndex(d))
      .catch((e) => setError(e instanceof ApiError ? e.message
        : 'Failed to load the invoices workspace.'));
  }, [cycle]);

  useEffect(() => {
    let alive = true;
    setIndex(null);
    setError(null);
    setSendLog(null);
    setDrawerOpen(false);
    setOpenId(null);
    setDetail(null);
    api.getInvoices(cycle)
      .then((d) => { if (alive) setIndex(d); })
      .catch((e) => {
        if (alive) setError(e instanceof ApiError ? e.message
          : 'Failed to load the invoices workspace.');
      });
    return () => { alive = false; };
  }, [cycle]);

  // Fetch the send log lazily the first time its tab is opened / after a stage.
  const loadSendLog = useCallback(() => {
    api.getInvoiceSendLog(cycle)
      .then((d) => setSendLog(d))
      .catch(() => setSendLog(null));
  }, [cycle]);

  useEffect(() => {
    if (view === 'log') loadSendLog();
  }, [view, loadSendLog]);

  const openRow = useCallback((partnerId: number) => {
    const token = ++reqToken.current;
    setOpenId(partnerId);
    setDrawerOpen(true);
    setDetailError(null);
    setActionError(null);
    setDetail(null);
    setDetailLoading(true);
    api.getInvoiceDetail(partnerId, cycle)
      .then((d) => {
        if (token !== reqToken.current) return;
        setDetail(d);
        setDetailLoading(false);
      })
      .catch((e) => {
        if (token !== reqToken.current) return;
        setDetailError(e instanceof ApiError ? e.message
          : 'Could not load this batch. Try again.');
        setDetailLoading(false);
      });
  }, [cycle]);

  const generate = useCallback(() => {
    if (openId === null || busy) return;
    setBusy('generate');
    setActionError(null);
    api.generateBatch(openId, cycle)
      .then((d) => { setDetail(d); loadIndex(); })
      .catch((e) => setActionError(e instanceof ApiError ? e.message
        : 'Could not generate the documents.'))
      .finally(() => setBusy(null));
  }, [openId, busy, cycle, loadIndex]);

  // SIGNED-INVOICE-1: attach / fetch the partner-signed PDF. The upload
  // refreshes the drawer detail from the server (never a local guess).
  const [signedBusy, setSignedBusy] = useState(false);
  const [signedError, setSignedError] = useState<string | null>(null);
  const uploadSigned = useCallback((file: File) => {
    if (openId === null || signedBusy) return;
    const partnerId = openId;
    setSignedBusy(true);
    setSignedError(null);
    api.uploadSignedInvoice(partnerId, cycle, file)
      .then(() => api.getInvoiceDetail(partnerId, cycle))
      .then((d) => setDetail(d))
      .catch((e) => setSignedError(e instanceof ApiError ? e.message
        : 'The signed copy could not be uploaded.'))
      .finally(() => setSignedBusy(false));
  }, [openId, cycle, signedBusy]);
  const downloadSigned = useCallback(() => {
    if (openId === null) return;
    setSignedError(null);
    api.downloadSignedInvoice(openId, cycle)
      .then(({ blob, filename }) => saveBlob(blob, filename ?? 'signed-invoice.pdf'))
      .catch((e) => setSignedError(e instanceof ApiError ? e.message
        : 'The signed copy could not be downloaded.'));
  }, [openId, cycle]);

  const confirmStage = useCallback(() => {
    if (pendingStage === null || busy) return;
    const partnerId = pendingStage;
    setBusy('stage');
    setActionError(null);
    api.stageBatch(partnerId, cycle)
      .then((d) => {
        setDetail(d);
        setPendingStage(null);
        loadIndex();
        loadSendLog();
      })
      .catch((e) => {
        setActionError(e instanceof ApiError ? e.message
          : 'Could not stage the batch.');
        setPendingStage(null);
      })
      .finally(() => setBusy(null));
  }, [pendingStage, busy, cycle, loadIndex, loadSendLog]);

  // Slice 5: take a staged batch back so it can be corrected. Confirm-gated
  // because the platform CANNOT know whether a human already emailed the
  // advice - only the person clicking does.
  const confirmWithdraw = useCallback(() => {
    if (pendingWithdraw === null || busy) return;
    const partnerId = pendingWithdraw;
    setBusy('withdraw');
    setActionError(null);
    api.withdrawBatch(partnerId, cycle)
      .then((d) => {
        setDetail(d);
        setPendingWithdraw(null);
        loadIndex();
        loadSendLog();
      })
      .catch((e) => {
        setActionError(e instanceof ApiError ? e.message
          : 'Could not withdraw the batch.');
        setPendingWithdraw(null);
      })
      .finally(() => setBusy(null));
  }, [pendingWithdraw, busy, cycle, loadIndex, loadSendLog]);

  const preview = useCallback((kind: 'mis' | 'invoice') => {
    if (openId === null) return;
    setDocOpen(true);
    setDoc(null);
    setDocError(null);
    setDocExportError(null);
    exportToken.current += 1;
    setDocLoading(true);
    const p = kind === 'mis'
      ? api.getMisDocument(openId, cycle).then((data) => ({ kind, data } as DocState))
      : api.getTaxInvoice(openId, cycle).then((data) => ({ kind, data } as DocState));
    p.then((d) => { setDoc(d); setDocLoading(false); })
      .catch((e) => {
        setDocError(e instanceof ApiError ? e.message
          : 'Could not build the document.');
        setDocLoading(false);
      });
  }, [openId, cycle]);

  const exportDoc = useCallback(() => {
    if (!doc || openId === null || docExporting) return;
    setDocExporting(true);
    setDocExportError(null);
    const token = ++exportToken.current;
    api.exportInvoiceDocument(openId, doc.kind, cycle)
      .then(({ blob, filename }) => {
        // LEDGER-UX-1: the name is the server's (D-07 - a payout advice, never
        // a 'tax invoice'); a neutral one only if the server named none.
        saveBlob(blob, filename ?? `concord-document-${openId}-${cycle}.xlsx`);
      })
      .catch((e) => {
        if (token !== exportToken.current) return;
        setDocExportError(e instanceof ApiError ? e.message
          : 'The file could not be read from the server.');
      })
      .finally(() => setDocExporting(false));
  }, [doc, openId, cycle, docExporting]);

  const kpis = index?.kpis;
  const rows = index?.rows ?? [];
  const byStatus = filter === 'all' ? rows
    : filter === 'ready' ? rows.filter((r) => r.status === 'generated' || r.status === 'staged')
      : rows.filter((r) => r.status === 'on_hold');
  const visible = byStatus.filter((r) => matchesQuery(query, [r.partner]));

  const segments = [
    { key: 'all', label: 'All', count: index?.counts.all ?? 0 },
    { key: 'ready', label: 'Ready', count: index?.counts.ready ?? 0 },
    { key: 'hold', label: 'On hold', count: index?.counts.hold ?? 0 },
  ];

  return (
    <div className="iv-screen">
      <div className="iv-head">
        <div>
          <div className="iv-head-title">Invoices</div>
          <div className="iv-head-sub">
            Per-partner payout MIS &amp; payout advices for {index?.cycle_label ?? cycle}
            {' '}{G.middot} generate, preview, and stage for send{' '}
            {G.middot} a held policy is excluded from the payout, never paid on
            an estimate
          </div>
        </div>
      </div>

      <div className="iv-banner" role="note">
        <span className="iv-banner-glyph" aria-hidden="true">{G.doubleBar}</span>
        <span>
          <strong>Nothing is dispatched.</strong> Documents are generated and
          staged in the platform only - email delivery + the final BeyondSure
          brand mark arrive with a future release. Staging records who a payout
          <em> would</em> reach; it never sends.
        </span>
      </div>

      {/* PAY-1 (AUD-P1-002): the two SEQUENCE signals, cycle-level and above
          everything else - both are true of the whole cycle, and a reader who
          scrolls straight to a row must already have passed them. */}
      {index && kpis && kpis.stale > 0 ? (
        <div className="iv-cycle-note bad" role="alert">
          <span className="iv-cycle-note-glyph" aria-hidden="true">!</span>
          <span>
            <strong>
              {kpis.stale} footed batch{kpis.stale === 1 ? '' : 'es'} no longer
              match{kpis.stale === 1 ? 'es' : ''} the sheet.
            </strong>{' '}
            The stored batch, its frozen documents and any ledger row carry the
            figure they were generated on, while every screen here re-derives
            the current one. Re-generate before staging, sending or paying -
            staging is refused until you do.
          </span>
        </div>
      ) : null}
      {index?.unreconciled_reason ? (
        <div className="iv-cycle-note">
          <span className="iv-cycle-note-glyph" aria-hidden="true">i</span>
          <span>{index.unreconciled_reason}</span>
        </div>
      ) : null}

      {/* KPI row */}
      {kpis ? (
        <div className="iv-kpis">
          <div className="iv-kpi">
            <div className="iv-kpi-label">Ready to send</div>
            <div className="iv-kpi-fig">{kpis.ready_to_send}</div>
            <div className="iv-kpi-sub">
              generated {kpis.staged > 0 ? `${G.middot} ${kpis.staged} staged` : ''}
            </div>
          </div>
          <div className="iv-kpi hold">
            <div className="iv-kpi-label">
              <span className="iv-kpi-holdhead">
                <svg width="11" height="11" viewBox="0 0 11 11" fill="none"
                  stroke="currentColor" strokeWidth="1.6" strokeLinecap="round"
                  aria-hidden="true">
                  <path d="M4 3v5M7 3v5" />
                </svg>
                On hold
              </span>
            </div>
            <div className="iv-kpi-fig">{kpis.on_hold}</div>
            <div className="iv-kpi-sub">cannot generate {G.middot} unresolved</div>
          </div>
          {kpis.stale > 0 ? (
            <div className="iv-kpi hold">
              <div className="iv-kpi-label">Stale</div>
              <div className="iv-kpi-fig">{kpis.stale}</div>
              <div className="iv-kpi-sub">
                footed figure {G.middot} sheet has moved
              </div>
            </div>
          ) : null}
          <div className="iv-kpi">
            <div className="iv-kpi-label">Not yet generated</div>
            <div className="iv-kpi-fig">{kpis.not_generated}</div>
            <div className="iv-kpi-sub">
              of {kpis.partners_total} partner{kpis.partners_total === 1 ? '' : 's'}
            </div>
          </div>
        </div>
      ) : null}

      {/* tabs + filter */}
      <div className="iv-toolbar">
        <div className="iv-tabs" role="tablist" aria-label="Invoices view">
          <button
            type="button"
            role="tab"
            aria-selected={view === 'batches'}
            className={'iv-tab' + (view === 'batches' ? ' active' : '')}
            onClick={() => setView('batches')}
          >
            Batches
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={view === 'log'}
            className={'iv-tab' + (view === 'log' ? ' active' : '')}
            onClick={() => setView('log')}
          >
            Send log{kpis && kpis.staged > 0 ? ` (${kpis.staged})` : ''}
          </button>
        </div>
        {view === 'batches' ? (
          <>
            <input
              type="search"
              className="tool-search"
              placeholder="Search partner..."
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              aria-label="Search partner batches"
            />
            <SegmentedFilter
              segments={segments}
              active={filter}
              onChange={(k) => setFilter(k as Filter)}
              label="Filter payout batches by status"
              segWidth={104}
            />
          </>
        ) : null}
      </div>

      {/* body */}
      {error ? (
        <div className="state state-error" role="alert">
          <div className="state-title">Could not load the invoices workspace</div>
          <div className="state-text">{error}</div>
        </div>
      ) : index === null ? (
        <div className="state" aria-busy="true">
          <div className="state-title">Loading the invoices workspace...</div>
          <div className="state-text">Fetching this cycle&apos;s partner batches.</div>
        </div>
      ) : view === 'log' ? (
        sendLog ? <SendLog data={sendLog} onOpen={openRow} /> : (
          <div className="state" aria-busy="true">
            <div className="state-text">Loading the send log...</div>
          </div>
        )
      ) : rows.length === 0 ? (
        <div className="state">
          <div className="state-title">No partner batches for this cycle</div>
          <div className="state-text">
            Nothing has been ingested and calculated for {cycle} yet. Bring in the
            month&apos;s policies from Business Closure, then calculate.
          </div>
        </div>
      ) : visible.length === 0 ? (
        <div className="state">
          <div className="state-title">No matching batches</div>
          <div className="state-text">
            Nothing matches {query.trim()
              ? <>{G.quoteL}{query.trim()}{G.quoteR}</>
              : 'this filter'} for {cycle}.{' '}
            <button type="button" className="btn btn-secondary"
              style={{ marginTop: 10 }}
              onClick={() => { setFilter('all'); setQuery(''); }}>
              Clear search &amp; filter
            </button>
          </div>
        </div>
      ) : (
        <>
          <InvoiceTable rows={visible} onOpen={openRow} />
          <div className="iv-footer">
            <span>
              {visible.length} of {rows.length} partner
              {rows.length === 1 ? '' : 's'} {G.middot} click a row for its
              documents
            </span>
          </div>
        </>
      )}

      <InvoiceDrawer
        open={drawerOpen}
        detail={openId !== null ? detail : null}
        loading={detailLoading}
        error={detailError}
        busy={busy}
        actionError={actionError}
        signedBusy={signedBusy}
        signedError={signedError}
        onClose={() => { if (busy === null) setDrawerOpen(false); }}
        onPreview={preview}
        onGenerate={generate}
        onStage={() => setPendingStage(openId)}
        onWithdraw={() => setPendingWithdraw(openId)}
        onUploadSigned={uploadSigned}
        onDownloadSigned={downloadSigned}
      />

      <DocumentModal
        open={docOpen}
        doc={doc}
        loading={docLoading}
        error={docError}
        exporting={docExporting}
        exportError={docExportError}
        onExport={exportDoc}
        onClose={() => setDocOpen(false)}
      />

      {pendingStage !== null ? (
        <StageConfirm
          partner={detail?.partner.name ?? 'this partner'}
          net={detail?.net.net_payable ?? null}
          busy={busy === 'stage'}
          onCancel={() => { if (busy === null) setPendingStage(null); }}
          onConfirm={confirmStage}
        />
      ) : null}

      {pendingWithdraw !== null ? (
        <WithdrawConfirm
          partner={detail?.partner.name ?? 'this partner'}
          busy={busy === 'withdraw'}
          onCancel={() => { if (busy === null) setPendingWithdraw(null); }}
          onConfirm={confirmWithdraw}
        />
      ) : null}
    </div>
  );
}

function WithdrawConfirm({ partner, busy, onCancel, onConfirm }: {
  partner: string;
  busy: boolean;
  onCancel: () => void;
  onConfirm: () => void;
}) {
  return (
    <div className="iv-modal-backdrop" role="presentation" onClick={onCancel}>
      <div className="iv-modal" role="dialog" aria-modal="true"
        aria-label={`Withdraw ${partner} from send`}
        onClick={(e) => e.stopPropagation()}>
        <div className="iv-modal-title">Withdraw {partner} from send?</div>
        <div className="iv-modal-warn loud">
          <span className="iv-modal-warn-glyph" aria-hidden="true">{G.doubleBar}</span>
          <div className="iv-modal-warn-text">
            <strong>If this advice has already been emailed, the partner is
            holding the old figures.</strong> Withdrawing takes the batch out of
            the send log here so it can be corrected and re-generated - it
            cannot recall anything sent by hand. Send the corrected document
            with an explanation.
          </div>
        </div>
        <div className="iv-modal-actions">
          <button type="button" className="btn btn-secondary iv-btn-sm"
            onClick={onCancel} disabled={busy}>
            Cancel
          </button>
          <button type="button" className="btn btn-primary iv-btn-sm"
            onClick={onConfirm} disabled={busy}>
            {busy ? 'Withdrawing...' : 'Withdraw from send'}
          </button>
        </div>
      </div>
    </div>
  );
}

function StageConfirm({ partner, net, busy, onCancel, onConfirm }: {
  partner: string;
  net: string | null;
  busy: boolean;
  onCancel: () => void;
  onConfirm: () => void;
}) {
  return (
    <div className="iv-modal-backdrop" role="presentation" onClick={onCancel}>
      <div className="iv-modal" role="dialog" aria-modal="true"
        aria-label={`Stage ${partner} for send`}
        onClick={(e) => e.stopPropagation()}>
        <div className="iv-modal-title">Stage {partner} for send?</div>
        <div className="iv-modal-warn loud">
          <span className="iv-modal-warn-glyph" aria-hidden="true">{G.doubleBar}</span>
          <div className="iv-modal-warn-text">
            <strong>Nothing is dispatched.</strong> Staging queues the payout
            documents ({net === null ? DASH : formatMoney(net)} net) in the send
            log - no email is sent and nothing leaves the platform. Actual
            delivery arrives with a future release.
          </div>
        </div>
        <div className="iv-modal-actions">
          <button type="button" className="btn btn-secondary iv-btn-sm"
            onClick={onCancel} disabled={busy}>
            Cancel
          </button>
          <button type="button" className="btn btn-primary iv-btn-sm"
            onClick={onConfirm} disabled={busy}>
            {busy ? 'Staging...' : 'Stage for send'}
          </button>
        </div>
      </div>
    </div>
  );
}
