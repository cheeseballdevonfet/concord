import { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import type { KeyboardEvent } from 'react';
import type { StatementTracker as Tracker, TrackerCell, TrackerInsurer } from '../../api/types';
import { ApiError, api } from '../../api/client';
import { cycleLabelLong } from '../../lib/cycles';
import { G } from '../../lib/glyphs';
import { cellSub, columnCount, monthShort, othersLine, popoverText, summaryLine } from './trackerLogic';

// STMT-TRACKER-1 (signed off 2026-10-26: frontend/design-reference/
// prototypes/Statement Tracker (standalone).html). Which insurers'
// statements are in, month by month. Read-only: a cell turns Uploaded only
// when a statement was read; there is no status button. "Upload statement"
// only hands the insurer's layout to the import panel below.

function CheckIcon() {
  return (
    <svg width="11" height="11" viewBox="0 0 12 12" fill="none" stroke="currentColor"
      strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M2.5 6.3l2.3 2.3 4.7-5" />
    </svg>
  );
}
function ClockIcon() {
  return (
    <svg width="11" height="11" viewBox="0 0 12 12" fill="none" stroke="currentColor"
      strokeWidth={1.5} strokeLinecap="round" aria-hidden="true">
      <circle cx="6" cy="6" r="4.5" /><path d="M6 3.6V6l1.7 1.1" />
    </svg>
  );
}
function UploadIcon() {
  return (
    <svg width="12" height="12" viewBox="0 0 12 12" fill="none" stroke="currentColor"
      strokeWidth={1.6} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M6 8V2M3.5 4.5L6 2l2.5 2.5M2 10h8" />
    </svg>
  );
}

export function StateChip({ state }: { state: TrackerCell['state'] }) {
  if (state === 'UPLOADED') {
    return <span className="trk-chip trk-chip-up"><CheckIcon /> Uploaded</span>;
  }
  if (state === 'PENDING') {
    return <span className="trk-chip trk-chip-pend"><ClockIcon /> Pending</span>;
  }
  return null;
}

export function StatementTracker({ cycle, reloadTick, onUpload, onOpenUpload }: {
  cycle: string;
  reloadTick: number;
  /** Hand the insurer's layout to the import panel (scroll + pick + focus). */
  onUpload: (layout: string) => void;
  /** Open the statement-upload drawer of a run (STMT-ROWS-VIEW-1). */
  onOpenUpload?: (runId: number) => void;
}) {
  const [data, setData] = useState<Tracker | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [open, setOpen] = useState<string | null>(null);   // "<insurer>-<month>"
  // The popover is placed against the window: inside the grid's scroll box
  // it was clipped under the next rows (browser pass, 2026-10-26).
  const [at, setAt] = useState<{ top: number; left: number } | null>(null);
  const anchorRef = useRef<HTMLElement | null>(null);
  const tableRef = useRef<HTMLTableElement>(null);

  useEffect(() => {
    let alive = true;
    setError(null);
    setOpen(null);
    api.getStatementTracker(cycle)
      .then((d) => { if (alive) setData(d); })
      .catch((e) => {
        if (alive) {
          setData(null);
          setError(e instanceof ApiError ? e.message : 'The server did not answer.');
        }
      });
    return () => { alive = false; };
  }, [cycle, reloadTick]);

  useEffect(() => {
    if (!open) return undefined;
    const onDoc = (e: MouseEvent) => {
      const t = e.target as HTMLElement;
      if (!t.closest('.trk-cellwrap') && !t.closest('.trk-pop')) setOpen(null);
    };
    // Scrolling moves the popover with its cell (closing on scroll closed
    // it on the very click that opened it - browser pass, 2026-10-26).
    const onMove = () => {
      const el = anchorRef.current;
      if (!el) return;
      const r = el.getBoundingClientRect();
      setAt({ top: r.bottom + 6, left: Math.max(8, Math.min(r.left, window.innerWidth - 356)) });
    };
    document.addEventListener('mousedown', onDoc);
    window.addEventListener('resize', onMove);
    window.addEventListener('scroll', onMove, true);
    return () => {
      document.removeEventListener('mousedown', onDoc);
      window.removeEventListener('resize', onMove);
      window.removeEventListener('scroll', onMove, true);
    };
  }, [open]);

  function toggle(key: string, el: HTMLElement) {
    if (open === key) { setOpen(null); return; }
    anchorRef.current = el;
    const r = el.getBoundingClientRect();
    setAt({ top: r.bottom + 6, left: Math.max(8, Math.min(r.left, window.innerWidth - 356)) });
    setOpen(key);
  }

  function moveFocus(e: KeyboardEvent<HTMLButtonElement>, r: number, c: number) {
    const d = { ArrowRight: [0, 1], ArrowLeft: [0, -1], ArrowDown: [1, 0], ArrowUp: [-1, 0] }[e.key];
    if (e.key === 'Escape') { setOpen(null); return; }
    if (!d) return;
    e.preventDefault();
    const next = tableRef.current?.querySelector<HTMLButtonElement>(
      `[data-trk="${r + d[0]}-${c + d[1]}"]`);
    next?.focus();
  }

  const head = (
    <div className="trk-head">
      <div className="rc-section-title">Statements by insurer</div>
      <div className="trk-sub">
        Uploaded means at least one statement for the month was read. Pending means the
        insurer has policies that month and no statement is in yet.
      </div>
    </div>
  );

  if (error) {
    return (
      <section className="trk" aria-label="Statements by insurer">
        {head}
        <div className="state state-error" role="alert">
          <div className="state-title">Could not load the statement tracker</div>
          <div className="state-text">{error}</div>
        </div>
      </section>
    );
  }
  if (!data) {
    return (
      <section className="trk" aria-label="Statements by insurer" aria-busy="true">
        {head}
        <div className="trk-skel">
          {Array.from({ length: 6 }).map((_, i) => <div key={i} className="trk-skel-row" />)}
        </div>
      </section>
    );
  }

  const chosen = data.months[data.months.length - 1];
  if (data.insurers.length === 0) {
    return (
      <section className="trk" aria-label="Statements by insurer">
        {head}
        <div className="state">
          <div className="state-title">No policies or statements yet</div>
          <div className="state-text">
            The tracker fills in once a month&apos;s policy file is consolidated or a
            statement is uploaded.
          </div>
        </div>
      </section>
    );
  }

  function popover(ins: TrackerInsurer, c: TrackerCell, isChosen: boolean) {
    const canAct = c.state === 'PENDING' && isChosen && data!.can_upload;
    return (
      <div className="trk-pop" role="dialog"
        style={at ? { top: at.top, left: at.left } : undefined}
        aria-label={`${ins.name} - ${cycleLabelLong(c.month)}`}>
        <div className="trk-pop-head">
          <span className="trk-pop-title">{ins.name} - {cycleLabelLong(c.month)}</span>
          <button type="button" className="trk-pop-x" aria-label="Close"
            onClick={() => setOpen(null)}>{G.times}</button>
        </div>
        <div className="trk-pop-text">{popoverText(c)}</div>
        {c.state === 'UPLOADED' && c.last_run_id !== null && onOpenUpload ? (
          <div className="trk-pop-foot">
            <button type="button" className="trk-link"
              onClick={() => { setOpen(null); onOpenUpload(c.last_run_id as number); }}>
              Open the upload {G.arrow}
            </button>
          </div>
        ) : null}
        {canAct ? (ins.layout ? (
          <div className="trk-pop-foot">
            <button type="button" className="btn btn-primary trk-upload"
              onClick={() => { setOpen(null); onUpload(ins.layout as string); }}>
              <UploadIcon /> Upload statement
            </button>
            {c.no_statement ? (
              <span className="trk-pop-hint">
                Uploading the statement later replaces the no-statement result.
              </span>
            ) : null}
          </div>
        ) : (
          <div className="trk-pop-note">
            No statement layout for this insurer yet - set one up under MIS Mappings
            before uploading.
          </div>
        )) : null}
      </div>
    );
  }

  return (
    <section className="trk" aria-label="Statements by insurer">
      {head}
      <div className="trk-summary">
        <strong>{cycleLabelLong(chosen.month)}:</strong>
        {summaryLine(chosen, cycleLabelLong(chosen.month)).slice(
          cycleLabelLong(chosen.month).length + 1)}
      </div>
      <div className="trk-scroll">
        <table className="trk-grid" ref={tableRef}>
          <thead>
            <tr>
              <th scope="col" className="trk-ins">Insurer</th>
              {data.months.map((m, ci) => {
                const isChosen = ci === data.months.length - 1;
                return (
                  <th key={m.month} scope="col"
                    className={'trk-mcol' + (isChosen ? ' trk-chosen' : ' trk-old')}>
                    <div className="trk-mname">
                      {monthShort(m.month)}
                      {isChosen ? <span className="trk-chosen-tag">Chosen month</span> : null}
                    </div>
                    <div className="trk-mcount">
                      {!m.consolidated ? <span aria-hidden="true">{G.triangle} </span> : null}
                      {!m.consolidated ? 'Policy file not consolidated - ' : null}
                      {columnCount(m)}
                    </div>
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody>
            {data.insurers.map((ins, ri) => (
              <tr key={ins.id}>
                <th scope="row" className="trk-ins">{ins.name}</th>
                {ins.cells.map((c, ci) => {
                  const key = `${ins.id}-${c.month}`;
                  const isChosen = ci === ins.cells.length - 1;
                  return (
                    <td key={c.month}
                      className={'trk-cell' + (isChosen ? ' trk-chosen' : ' trk-old')}>
                      <div className="trk-cellwrap">
                        <button type="button" className="trk-cellbtn" data-trk={`${ri}-${ci}`}
                          aria-expanded={open === key} aria-haspopup="dialog"
                          onClick={(e) => toggle(key, e.currentTarget)}
                          onKeyDown={(e) => moveFocus(e, ri, ci)}>
                          {c.state === 'UPLOADED' || c.state === 'PENDING'
                            ? <StateChip state={c.state} />
                            : <span className="trk-dash">{G.dash}</span>}
                          <span className={'trk-cellsub'
                            + (c.state === 'NONE' || c.state === 'UNKNOWN' ? ' trk-muted' : '')
                            + (c.no_statement ? ' trk-strong' : '')}>
                            {cellSub(c)}
                          </span>
                        </button>
                        {open === key ? createPortal(popover(ins, c, isChosen), document.body) : null}
                      </div>
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="trk-foot">
        <span className="trk-legend">
          <StateChip state="UPLOADED" /> a statement was read
          <StateChip state="PENDING" /> policies, no statement yet
          <span className="trk-dash">{G.dash}</span> no policy, or policy file not consolidated
        </span>
        {othersLine(data.others) ? <span className="trk-others">{othersLine(data.others)}</span> : null}
      </div>
    </section>
  );
}
