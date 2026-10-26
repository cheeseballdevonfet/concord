import { useEffect, useMemo, useRef, useState } from 'react';
import type {
  RowResult, StatementUpload, StatementUploadDetail, UploadWithdrawOutlook,
  UploadWithdrawResult,
} from '../../api/types';
import { ApiError, api } from '../../api/client';
import { DetailDrawer } from '../../components/DetailDrawer';
import { Field, ModalShell } from '../../components/ModalShell';
import { cycleLabelLong } from '../../lib/cycles';
import { dateTimeShort } from '../../lib/format';
import { G } from '../../lib/glyphs';
import { SegmentedFilter } from '../rate-grids/SegmentedFilter';
import { useModalFocus, useModalKeys } from '../closure/useModal';
import {
  FILTER_ORDER, ROLE_LINE, ROW_RESULT, UPLOAD_RESULT, defaultFilter, noStatementSentence,
  recordsLine, rowProblems, uploadNotice, uploadTitle, uploaderLine, whatHappens,
  whatItRead, withdrawReasonError, withdrawnFlash,
} from './uploadsLogic';

// STMT-ROWS-VIEW-1 (the month's statement uploads, each upload's rows) and
// STMT-WITHDRAW-1 (withdraw your own upload), both signed off 2026-10-26.
// Read-only except the withdraw act, which the server decides and re-checks.

const PAGE = 100;

function Chip({ label, loud }: { label: string; loud: boolean }) {
  return (
    <span className={'stu-chip' + (loud ? ' stu-chip-loud' : '')}>
      {loud ? <span aria-hidden="true">{G.triangle}</span> : null}
      {label}
    </span>
  );
}

function WithdrawDialog({ runId, onCancel, onDone }: {
  runId: number;
  onCancel: () => void;
  onDone: (r: UploadWithdrawResult, o: UploadWithdrawOutlook) => void;
}) {
  const [o, setO] = useState<UploadWithdrawOutlook | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [reason, setReason] = useState('');
  const [attempted, setAttempted] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const confirmRef = useRef<HTMLButtonElement>(null);
  useModalKeys(busy, onCancel, '.stw-modal');
  useModalFocus(confirmRef);

  useEffect(() => {
    let alive = true;
    api.getUploadWithdraw(runId)
      .then((d) => { if (alive) setO(d); })
      .catch((e) => {
        if (alive) setLoadError(e instanceof ApiError ? e.message : 'The server did not answer.');
      });
    return () => { alive = false; };
  }, [runId]);

  const blocked = !!o && o.blockers.length > 0;
  const noStmt = o?.kind === 'no_statement';
  const err = withdrawReasonError(reason, attempted, o?.kind ?? 'statement');

  async function submit() {
    if (!o || blocked || busy) return;
    setAttempted(true);
    if (reason.trim() === '') return;
    setBusy(true);
    setError(null);
    try {
      onDone(await api.withdrawUpload(runId, reason.trim()), o);
    } catch (e) {
      setError(e instanceof ApiError ? e.message
        : 'The upload could not be withdrawn. Reload and try again.');
      setBusy(false);
    }
  }

  const title = noStmt ? 'Withdraw this no-statement record' : 'Withdraw this statement upload';
  const sub = o ? (noStmt ? `${o.insurer} ${G.middot} ${cycleLabelLong(o.month)}`
    : `${o.filename.split('; ').join(', ')} ${G.middot} ${cycleLabelLong(o.month)}`) : '';
  return (
    <ModalShell
      title={title}
      sub={sub}
      busy={busy}
      busyLine={'Withdrawing the upload' + G.ellipsis}
      error={error}
      onCancel={onCancel}
      onConfirm={blocked || loadError ? onCancel : submit}
      confirmLabel={blocked || loadError ? 'Close'
        : (noStmt ? 'Withdraw record' : 'Withdraw upload')}
      confirmRef={confirmRef}
      disabled={!o && !loadError}
      className="stw-modal"
      wide
    >
      {loadError ? (
        <div className="cl-rm-blockers" role="alert">
          <div className="cl-rm-blockers-title">Could not check whether this upload can be withdrawn</div>
          <div>{loadError}</div>
        </div>
      ) : !o ? (
        <div className="stu-skel" aria-busy="true"><div /><div /><div /></div>
      ) : blocked ? (
        <div className="cl-rm-blockers" role="alert">
          <div className="cl-rm-blockers-title">
            It cannot be withdrawn - work has already been done on its results:
          </div>
          <ul>{o.blockers.map((b) => <li key={b}>{b}</li>)}</ul>
          <div className="stw-instead">
            To correct a wrong statement, upload the right file for the same month - its
            results replace these.
          </div>
        </div>
      ) : (
        <>
          <div className="stw-what">
            {whatHappens(o).map((line) => <p key={line}>{line}</p>)}
          </div>
          <Field id="stw-why" label="Why is it withdrawn? *" error={err}
            hint={noStmt ? undefined : 'For example: the wrong insurer\'s file, or uploaded under the wrong month.'}>
            <input id="stw-why" className="md-input" type="text" maxLength={500}
              value={reason} disabled={busy} onChange={(e) => setReason(e.target.value)} />
          </Field>
        </>
      )}
    </ModalShell>
  );
}

export function StatementUploads({ cycle, reloadTick, openRunId, onOpenHandled, onWithdrawn, onOpenRecord }: {
  cycle: string;
  reloadTick: number;
  /** Open this upload's drawer (from the tracker's "Open the upload"). */
  openRunId: number | null;
  onOpenHandled: () => void;
  onWithdrawn: (flash: string) => void;
  onOpenRecord: (recordId: number) => void;
}) {
  const [list, setList] = useState<StatementUpload[] | null>(null);
  const [rowsTotal, setRowsTotal] = useState(0);
  const [listError, setListError] = useState<string | null>(null);
  const [openId, setOpenId] = useState<number | null>(null);
  const [detail, setDetail] = useState<StatementUploadDetail | null>(null);
  const [detailError, setDetailError] = useState<string | null>(null);
  const [filter, setFilter] = useState<RowResult | 'ALL'>('ALL');
  const [query, setQuery] = useState('');
  const [shown, setShown] = useState(PAGE);
  const [withdrawing, setWithdrawing] = useState(false);
  const [outlook, setOutlook] = useState<UploadWithdrawOutlook | null>(null);

  useEffect(() => {
    let alive = true;
    setListError(null);
    api.getStatementUploads(cycle)
      .then((d) => { if (alive) { setList(d.uploads); setRowsTotal(d.rows); } })
      .catch((e) => {
        if (alive) { setList(null); setListError(e instanceof ApiError ? e.message : 'The server did not answer.'); }
      });
    return () => { alive = false; };
  }, [cycle, reloadTick]);

  useEffect(() => { setOpenId(null); }, [cycle]);
  useEffect(() => {
    if (openRunId !== null) { setOpenId(openRunId); onOpenHandled(); }
  }, [openRunId, onOpenHandled]);

  useEffect(() => {
    if (openId === null) return undefined;
    let alive = true;
    setDetail(null);
    setDetailError(null);
    setOutlook(null);
    setQuery('');
    setShown(PAGE);
    api.getStatementUpload(openId)
      .then((d) => { if (alive) { setDetail(d); setFilter(defaultFilter(d.upload)); } })
      .catch((e) => {
        if (alive) setDetailError(e instanceof ApiError ? e.message : 'The server did not answer.');
      });
    api.getUploadWithdraw(openId)
      .then((o) => { if (alive) setOutlook(o); })
      .catch(() => { if (alive) setOutlook(null); });
    return () => { alive = false; };
  }, [openId]);

  const rows = useMemo(() => {
    if (!detail) return [];
    const q = query.trim().toLowerCase();
    return detail.rows.filter((r) => (filter === 'ALL' || r.result === filter)
      && (!q || r.policy_no.toLowerCase().includes(q)));
  }, [detail, filter, query]);

  const u = detail?.upload;
  const multi = !!u && u.files.length > 1;

  return (
    <section className="rc-section" aria-label="Statement uploads">
      <div className="rc-section-head">
        <span className="rc-section-title">Statement uploads {G.dash} {cycleLabelLong(cycle)}</span>
        {list ? (
          <span className="rc-section-meta">
            {list.length} upload{list.length === 1 ? '' : 's'} {G.middot} {rowsTotal.toLocaleString('en-IN')} statement rows read
          </span>
        ) : null}
      </div>
      {listError ? (
        <div className="state state-error" role="alert">
          <div className="state-title">Could not load the month&apos;s statement uploads</div>
          <div className="state-text">{listError}</div>
        </div>
      ) : list === null ? (
        <div className="stu-skel" aria-busy="true"><div /><div /><div /><div /></div>
      ) : list.length === 0 ? (
        <div className="state">
          <div className="state-title">No statement uploaded for {cycleLabelLong(cycle)} yet</div>
          <div className="state-text">
            Upload an insurer&apos;s statement above; each upload is listed here with what it read.
          </div>
        </div>
      ) : (
        <div className="stu-scroll">
          <table className="stu-table">
            <thead>
              <tr><th>Upload</th><th>Insurer</th><th>Uploaded</th><th>Result</th><th>Rows</th><th>Records</th><th aria-label="Open" /></tr>
            </thead>
            <tbody>
              {list.map((x) => {
                const meta = UPLOAD_RESULT[x.result];
                return (
                  <tr key={x.id} className="stu-row" tabIndex={0}
                    onClick={() => setOpenId(x.id)}
                    onKeyDown={(e) => { if (e.key === 'Enter') setOpenId(x.id); }}>
                    <td>
                      <div className="stu-name">{uploadTitle(x)}</div>
                      {x.files.length > 1 ? (
                        <div className="stu-files" title={x.files.join(', ')}>{x.files.join(', ')}</div>
                      ) : null}
                    </td>
                    <td>{x.insurers.length ? x.insurers.join(', ')
                      : <span className="stu-muted">{G.dash} none read</span>}</td>
                    <td className="stu-when">
                      {dateTimeShort(x.uploaded_at)}
                      {x.uploaded_by ? <div className="stu-muted">{x.uploaded_by}</div> : null}
                    </td>
                    <td><Chip label={meta.label} loud={meta.loud} /></td>
                    <td>
                      {x.kind === 'no_statement' ? <span className="stu-muted">{G.dash} none</span> : `${x.rows} read`}
                      {rowProblems(x) ? <div className="stu-muted">{rowProblems(x)}</div> : null}
                    </td>
                    <td className="stu-muted">{recordsLine(x)}</td>
                    <td className="stu-chev" aria-hidden="true">{G.arrow}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      <DetailDrawer
        open={openId !== null}
        onClose={() => { if (!withdrawing) setOpenId(null); }}
        busy={withdrawing}
        loading={openId !== null && !detail && !detailError}
        error={detailError ? `Could not load this upload: ${detailError}` : null}
        ariaLabel="Statement upload"
        wide
        heading={u ? uploadTitle(u) : 'Statement upload'}
        sub={u ? `${u.insurers.join(', ') || 'no insurer read'} ${G.middot} ${cycleLabelLong(u.month)} ${G.middot} `
          + `Uploaded ${dateTimeShort(u.uploaded_at)}${u.uploaded_by ? ' by ' + u.uploaded_by : ''}` : undefined}
        actions={u ? (
          <div className="stw-foot">
            <span className="stw-who">{outlook ? uploaderLine(outlook) : ''}</span>
            {outlook?.can ? (
              <button type="button" className="btn btn-secondary" onClick={() => setWithdrawing(true)}>
                Withdraw this upload
              </button>
            ) : outlook ? <span className="stw-role">{ROLE_LINE}</span> : null}
          </div>
        ) : undefined}
      >
        {u ? (
          <div className="stu-drawer">
            <div className="stu-status">
              <Chip label={UPLOAD_RESULT[u.result].label} loud={UPLOAD_RESULT[u.result].loud} />
            </div>
            {u.kind === 'no_statement' && detail?.no_statement ? (
              <p className="stu-what">{noStatementSentence(detail.no_statement, cycleLabelLong(u.month))}</p>
            ) : (
              <>
                {u.result !== 'FAILED' ? (
                  <div className="stu-what">
                    <p>{whatItRead(u)[0]}</p>
                    <p className="stu-muted">{whatItRead(u)[1]}</p>
                  </div>
                ) : null}
                {uploadNotice(u) ? (
                  <div className={'stu-notice' + (uploadNotice(u)!.loud ? ' stu-notice-loud' : '')}
                    role={uploadNotice(u)!.loud ? 'alert' : 'status'}>
                    {uploadNotice(u)!.loud ? <span aria-hidden="true">{G.triangle} </span> : null}
                    {uploadNotice(u)!.text}
                  </div>
                ) : null}
                {u.rows > 0 ? (
                  <>
                    <div className="stu-tools">
                      <SegmentedFilter
                        segments={FILTER_ORDER.map((k) => ({
                          key: k, label: k === 'ALL' ? 'All' : ROW_RESULT[k].label,
                          count: k === 'ALL' ? u.rows : u.row_counts[k] }))}
                        active={filter}
                        onChange={(k) => { setFilter(k as RowResult | 'ALL'); setShown(PAGE); }}
                        label="Filter statement rows by result"
                        segWidth={120}
                      />
                      <input type="search" className="tool-search" placeholder="Search policy number"
                        aria-label="Search policy number" value={query}
                        onChange={(e) => { setQuery(e.target.value); setShown(PAGE); }} />
                    </div>
                    {rows.length === 0 ? (
                      <div className="state">
                        <div className="state-text">
                          {query.trim()
                            ? <>No row has a policy number containing {G.quoteL}{query.trim()}{G.quoteR}.{' '}
                              <button type="button" className="btn btn-secondary" onClick={() => setQuery('')}>Clear search</button></>
                            : `No ${filter === 'ALL' ? '' : ROW_RESULT[filter].label.toLowerCase() + ' '}rows in this upload.`}
                        </div>
                      </div>
                    ) : (
                      <div className="stu-scroll">
                        <table className="stu-table stu-rows">
                          <thead>
                            <tr>
                              <th>Row</th>{multi ? <th>File</th> : null}<th>Policy number</th><th>Insurer</th>
                              <th className="num">Premium</th><th className="num">Commission</th><th>Result</th><th>Reason</th>
                            </tr>
                          </thead>
                          <tbody>
                            {rows.slice(0, shown).map((r) => (
                              <tr key={r.id}>
                                <td className="mono">{r.row}</td>
                                {multi ? <td className="stu-muted">{r.file}</td> : null}
                                <td className="mono">{r.policy_no || <span className="stu-muted">{G.dash} blank</span>}</td>
                                <td>{r.insurer}{r.insurer && !r.insurer_in_master
                                  ? <span className="stu-loud-text"> not in the master</span> : null}</td>
                                <td className="num mono">{r.premium ?? <span className="stu-muted">{G.dash} not in file</span>}</td>
                                <td className="num mono">{r.commission ?? <span className="stu-muted">{G.dash} not in file</span>}</td>
                                <td><Chip label={ROW_RESULT[r.result].label} loud={ROW_RESULT[r.result].loud} /></td>
                                <td className="stu-reason">
                                  {r.reason}
                                  {r.record_id !== null ? (
                                    <> <button type="button" className="trk-link"
                                      onClick={() => onOpenRecord(r.record_id as number)}>Open record</button></>
                                  ) : null}
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                        {rows.length > shown ? (
                          <button type="button" className="btn btn-secondary stu-more"
                            onClick={() => setShown((s) => s + PAGE)}>
                            Show {Math.min(PAGE, rows.length - shown)} more ({rows.length - shown} left)
                          </button>
                        ) : null}
                      </div>
                    )}
                  </>
                ) : null}
              </>
            )}
          </div>
        ) : null}
      </DetailDrawer>

      {withdrawing && openId !== null ? (
        <WithdrawDialog
          runId={openId}
          onCancel={() => setWithdrawing(false)}
          onDone={(r, o) => {
            setWithdrawing(false);
            setOpenId(null);
            onWithdrawn(withdrawnFlash(r, o.insurer));
          }}
        />
      ) : null}
    </section>
  );
}
