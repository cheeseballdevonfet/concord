import { useState } from 'react';
import type { CarryCheck, GridLoadDetail, LintBlock, LintFinding } from '../../api/types';
import { StatusBadge } from '../../components/StatusBadge';
import { G } from '../../lib/glyphs';
import { monthLabel } from '../../lib/format';
import { statusMeta } from '../rate-grids/rateGridsLogic';
import type { ActKind } from './LoadDialogs';
import type { FindingGroup, ServerRefusal } from './gridLoadsLogic';
import {
  FOLD_AT, attrsText, barHint, blocksSubtitle, bytesText, carryKind, countOf,
  groupFindings, loadFiles, loadStatusMeta, md5Short, monthTableKind, namesLine, nextStep,
  roleNote, severityMeta,
  showActionBar, splitBlocks, statTiles, stepsFor, terminalNote, versionsSubtitle,
  warnCount,
} from './gridLoadsLogic';

// The review surface for ONE batch: the head (file, digest, shape, slab,
// month, note, the timeline of acts), the three finding tiles, the book
// findings, one card per PARSED block (stats, the already-loaded key, the
// carry check, the month tables, its findings), the enumerated blocks in
// one card, the versions after a DRAFT, and the action bar the server's
// flags allow. Everything shown is READ off the stored report - nothing is
// recomputed, and no figure is rounded.

export function LoadDetail({ detail, canStage, canActivate, barNotice, live, onAct }: {
  detail: GridLoadDetail;
  canStage: boolean;
  canActivate: boolean;
  barNotice: ServerRefusal | null;
  live: string;
  onAct: (kind: ActKind, opener: HTMLElement | null) => void;
}) {
  const meta = loadStatusMeta(detail.status);
  const report = detail.lint_report ?? {};
  const counts = report.counts ?? detail.counts;
  const blocking = countOf(counts, 'BLOCKING');
  const warn = countOf(counts, 'WARN');
  const info = countOf(counts, 'INFO');
  const bookFindings = report.book_findings ?? [];
  const { cards, listed, parsedCount } = splitBlocks(report.blocks);
  const month = monthLabel(detail.effective_month);
  const steps = stepsFor(detail);
  // Block cards default OPEN (the report is the point of the screen); the
  // header toggles them all, each card toggles itself.
  const [closed, setClosed] = useState<Record<string, boolean>>({});
  const allOpen = cards.every((b) => !closed[b.block_id]);
  const bar = showActionBar(detail);
  const note = roleNote(detail, canStage, canActivate);
  const terminal = terminalNote(detail);
  const next = nextStep(detail);
  const files = loadFiles(detail);
  const names = namesLine(detail);
  const vc = detail.version_counts;

  return (
    <>
      {/* ---- head ---- */}
      <div className="gl-hero" id="detail-head" tabIndex={-1}>
        <div className="gl-hero-meta">
          <span className="gl-hero-id">BATCH #{detail.id}</span>
          <StatusBadge label={meta.label} fg={meta.fg} bg={meta.bg} size="lg" />
          <span className="gl-hero-hint">{meta.hint}</span>
        </div>
        <h2 className="gl-hero-title">
          {files.length > 1 ? `${files.length} files, one grid` : detail.original_filename}
        </h2>
        {files.length > 1 ? (
          <ul className="gl-hero-files" id="load-files" aria-label="Files of this load">
            {files.map((f, i) => (
              <li key={f.key}>
                <span className="gl-line-k">FILE {i + 1}</span>
                <span className="gl-hero-file">
                  <strong>{f.filename}</strong>
                  <span className="gl-hero-file-meta">
                    {f.label} {G.middot} md5{' '}
                    <abbr className="gl-mono gl-md5" tabIndex={0} title={f.md5}
                      aria-label={'md5 ' + f.md5}>{md5Short(f.md5)}</abbr>
                    {' '}{G.middot} <span className="gl-mono">{bytesText(f.size)}</span> bytes
                  </span>
                </span>
              </li>
            ))}
          </ul>
        ) : null}
        <div className="gl-hero-facts">
          {files.length > 1 ? null : (
            <>
              <span>
                md5{' '}
                {/* Truncated with the full digest on the title (the spec), and
                    focusable with the digest as its accessible name so it is
                    reachable without a mouse. */}
                <abbr className="gl-mono gl-md5" tabIndex={detail.book_md5 ? 0 : undefined}
                  title={detail.book_md5 || undefined}
                  aria-label={detail.book_md5 ? 'md5 ' + detail.book_md5 : undefined}>
                  {md5Short(detail.book_md5)}
                </abbr>
              </span>
              <span><span className="gl-mono">{bytesText(detail.book_size)}</span> bytes</span>
            </>
          )}
          <span>shape <span className="gl-mono">{detail.shape_code}</span> {G.middot} {detail.shape_label}</span>
          <span>slab <span className="gl-mono">{detail.slab_code}</span> {G.middot} {detail.slab_label}</span>
          <span>effective <span className="gl-mono">{month}</span></span>
        </div>
        {detail.note ? (
          <div className="gl-hero-note">{G.quoteL}{detail.note}{G.quoteR}</div>
        ) : null}
        <ol className="gl-steps" aria-label="Acts">
          {steps.map((s) => (
            <li key={s.key} className={'gl-step ' + s.tone + (s.done ? ' done' : ' pending')}>
              <div className="gl-step-head">
                <span className="gl-step-dot" aria-hidden="true">{s.done ? G.check : ''}</span>
                <span className="gl-step-label">{s.label}</span>
              </div>
              <div className="gl-step-by">{s.by || G.dash}</div>
              <div className="gl-step-at gl-mono" title={s.full || undefined}>{s.at}</div>
            </li>
          ))}
        </ol>
        {/* What to do next, in plain words, while the batch is open. */}
        {next ? (
          <div className="gl-line gl-next" id="next-step">
            <span className="gl-line-k">{next.step}</span>
            <span>{next.text}</span>
          </div>
        ) : null}
        {/* What the DRAFT step did with the declared insurer names. A
            refusal is the hold treatment: none went on. */}
        {names ? (
          <div className={'gl-line gl-names ' + names.tone} id="names-line"
            role={names.tone === 'hold' ? 'alert' : undefined}>
            <span className="gl-line-k">
              {names.tone === 'hold' ? G.triangle + ' NAMES' : 'NAMES'}
            </span>
            <div>
              {names.text}
              {names.refused.length > 0 ? (
                <ul className="gl-names-refused">
                  {names.refused.map((r) => (
                    <li key={r.table + '|' + r.source_key + '|' + r.member_value}>
                      <strong>{r.source_key}</strong>{' '}
                      <span className="gl-mono">{r.table} {G.arrow} {r.member_value}</span>
                      <span className="gl-names-why">{r.why}</span>
                    </li>
                  ))}
                </ul>
              ) : null}
            </div>
          </div>
        ) : null}
        {detail.close_reason ? (
          <div className="gl-line gl-reason">
            <span className="gl-line-k">REASON</span>
            <span className="gl-reason-text">{G.quoteL}{detail.close_reason}{G.quoteR}</span>
          </div>
        ) : null}
      </div>

      {/* ---- findings summary ---- */}
      <div className="gl-tiles" role="group" aria-label="Findings summary" id="findings-summary">
        <div className={'gl-tile' + (blocking > 0 ? ' hold' : '')}>
          <div className="gl-tile-label">
            {blocking > 0 ? <span aria-hidden="true">{G.doubleBar} </span> : null}BLOCKING
          </div>
          <div className={'gl-tile-val' + (blocking > 0 ? '' : ' muted')}>{blocking}</div>
          <div className="gl-tile-sub">
            {blocking > 0 ? 'refuses the book' : 'the book fits its shape'}
          </div>
        </div>
        <div className="gl-tile">
          <div className="gl-tile-label">WARN</div>
          <div className={'gl-tile-val' + (warn > 0 ? '' : ' muted')}>{warn}</div>
          <div className="gl-tile-sub">review before drafting</div>
        </div>
        <div className="gl-tile">
          <div className="gl-tile-label">INFO</div>
          <div className="gl-tile-val muted">{info}</div>
          <div className="gl-tile-sub">for the record</div>
        </div>
      </div>

      {/* ---- book findings ---- */}
      <div className="gl-card" id="book-findings">
        <div className="gl-card-head">
          <h3 className="gl-card-title">Book findings</h3>
          <span className="gl-card-sub">the whole workbook, before any block</span>
        </div>
        {bookFindings.length === 0 ? (
          <div className="gl-card-empty">
            Sheet inventory matches the shape. No book-level findings.
          </div>
        ) : <FindingList findings={bookFindings} />}
      </div>

      {detail.status === 'REFUSED' && cards.length === 0 ? (
        <div className="gl-refused-note">
          No block was parsed. The book was refused before any block anchor was
          read. A corrected file is a new batch; this one is closed.
        </div>
      ) : null}

      {/* ---- blocks ---- */}
      {cards.length > 0 || listed.length > 0 ? (
        <div className="gl-blocks">
          <div className="gl-blocks-head">
            <span className="gl-card-titles">
              <h3 className="gl-card-title">Blocks</h3>
              <span className="gl-card-sub">{blocksSubtitle(parsedCount, listed.length)}</span>
            </span>
            {cards.length > 1 ? (
              <button type="button" className="btn btn-secondary gl-btn-sm"
                onClick={() => setClosed(allOpen
                  ? Object.fromEntries(cards.map((b) => [b.block_id, true])) : {})}>
                {allOpen ? 'Collapse all' : 'Expand all'}
              </button>
            ) : null}
          </div>

          {cards.map((b) => (
            <BlockCard key={b.block_id} b={b} month={month} open={!closed[b.block_id]}
              onToggle={() => setClosed((c) => ({ ...c, [b.block_id]: !c[b.block_id] }))} />
          ))}

          {listed.length > 0 ? (
            <div className="gl-card gl-enum">
              <div className="gl-card-head">
                <span className="gl-card-titles">
                  <span className="gl-enum-title">
                    {listed.length} enumerated block{listed.length === 1 ? '' : 's'}
                  </span>
                  <span className="gl-card-sub">listed by the shape, not parsed; each carries its reason</span>
                </span>
                <span className="gl-tag faint">ENUMERATED</span>
              </div>
              {listed.map((b) => (
                <div key={b.block_id} className="gl-enum-row">
                  <span className="gl-enum-id">
                    <span className="gl-mono strong">{b.block_id}</span>
                    <span className="gl-mono faint">{b.sheet}</span>
                  </span>
                  <span className="gl-enum-reason">{b.skip_reason || 'not parsed'}</span>
                </div>
              ))}
            </div>
          ) : null}
        </div>
      ) : null}

      {/* ---- versions ---- */}
      {detail.versions.length > 0 ? (
        <div className="gl-card" id="versions">
          <div className="gl-card-head">
            <span className="gl-card-titles">
              <h3 className="gl-card-title">Versions</h3>
              <span className="gl-card-sub">{versionsSubtitle(detail)}</span>
            </span>
            <span className="gl-vcounts gl-mono">
              <span>draft <strong>{vc.draft}</strong></span>
              <span>active <strong>{vc.active}</strong></span>
              <span>archived <strong>{vc.archived}</strong></span>
            </span>
          </div>
          <div className="gl-table-scroll mp-scroll">
            <table className="gl-table">
              <thead>
                <tr>
                  <th>Version</th>
                  <th>Product</th>
                  <th>Slab</th>
                  <th>Status</th>
                  <th className="num">Cells</th>
                </tr>
              </thead>
              <tbody>
                {detail.versions.map((v) => {
                  const vm = statusMeta(v.status);
                  return (
                    <tr key={v.id}>
                      <td className="gl-mono strong">#{v.id}</td>
                      <td className="strong">{v.product_label}</td>
                      <td><span className="gl-mono">{v.slab_code}</span></td>
                      <td><StatusBadge label={vm.label} fg={vm.fg} bg={vm.bg} /></td>
                      <td className="num gl-mono">{v.cell_count}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          {detail.status === 'ABANDONED' ? (
            <div className="gl-card-foot">
              Archived versions never resolve. They stay in the catalog as history.
            </div>
          ) : null}
        </div>
      ) : null}

      {/* ---- acts ---- */}
      {barNotice ? (
        <div className="gl-server-error gl-bar-notice" role="alert">
          <span className="gl-err-code">{barNotice.code || 'refused'}</span>
          <div>
            {barNotice.message}
            {/* Neutral on purpose: a 403 is a role change OR an expired
                session OR a CSRF failure, and the screen cannot tell which.
                It states what it knows - the act did not happen - and the
                controls below are whatever the re-read came back with. */}
            <div className="gl-err-sub">
              The act was refused and nothing changed. The controls below are
              from a fresh read; if they are gone, your role no longer allows it.
            </div>
          </div>
        </div>
      ) : null}
      {/* The polite live region exists before any act so the outcome is
          announced; it is empty (and collapses) until then. */}
      <div className="gl-live" role="status" aria-live="polite">{live}</div>
      {bar ? (
        <div className="gl-bar" id="action-bar">
          <div className="gl-bar-row">
            <div className="gl-bar-btns">
              {detail.actions.draft ? (
                <button id="draft-btn" type="button" className="btn btn-primary"
                  onClick={(e) => onAct('draft', e.currentTarget)}>
                  Load as DRAFT
                </button>
              ) : null}
              {detail.actions.activate ? (
                <button id="activate-btn" type="button" className="btn btn-primary"
                  onClick={(e) => onAct('activate', e.currentTarget)}>
                  Activate
                </button>
              ) : null}
              {detail.actions.abandon ? (
                <button id="abandon-btn" type="button" className="btn btn-secondary"
                  onClick={(e) => onAct('abandon', e.currentTarget)}>
                  Abandon
                </button>
              ) : null}
            </div>
            <span className="gl-bar-hint">{barHint(detail.status)}</span>
          </div>
          {note ? <div className="gl-bar-role">{note}</div> : null}
        </div>
      ) : null}
      {terminal ? <div className="gl-terminal">{terminal}</div> : null}
    </>
  );
}

/** Findings in severity order, one row per (severity, code); a repeated code
 *  (a real book raises rate_exceeds_4dp once per cell) is folded behind its
 *  count with the first FOLD_AT shown - every finding stays reachable. */
function FindingList({ findings, compact }: { findings: LintFinding[]; compact?: boolean }) {
  return (
    <ul className={'gl-findings' + (compact ? ' compact' : '')}>
      {groupFindings(findings).map((g) => (
        <FindingGroupRow key={g.severity + ':' + g.code} g={g} />
      ))}
    </ul>
  );
}

function FindingGroupRow({ g }: { g: FindingGroup }) {
  const [all, setAll] = useState(false);
  const sm = severityMeta(g.severity);
  const single = g.items.length === 1;
  const shown = all ? g.items : g.items.slice(0, FOLD_AT);
  const hidden = g.items.length - shown.length;
  return (
    <li className="gl-finding">
      <StatusBadge label={sm.label} fg={sm.fg} bg={sm.bg}
        glyph={sm.hold ? G.doubleBar : undefined} />
      <div className="gl-finding-body">
        <div className="gl-finding-head">
          <span className="gl-mono strong">{g.code}</span>
          {single ? (
            g.items[0].where ? <span className="gl-mono faint">{g.items[0].where}</span> : null
          ) : (
            <span className="gl-finding-count">{g.items.length} findings</span>
          )}
        </div>
        {single ? (
          <div className="gl-finding-msg">{g.items[0].message}</div>
        ) : (
          <ul className="gl-finding-items">
            {shown.map((f, i) => (
              <li key={f.where + i} className="gl-finding-item">
                {f.where ? <span className="gl-mono faint">{f.where}</span> : null}
                <span className="gl-finding-msg">{f.message}</span>
              </li>
            ))}
          </ul>
        )}
        {hidden > 0 ? (
          <button type="button" className="gl-finding-more" onClick={() => setAll(true)}
            aria-label={`Show ${hidden} more ${g.code} findings`}>
            Show {hidden} more
          </button>
        ) : all && g.items.length > FOLD_AT ? (
          <button type="button" className="gl-finding-more" onClick={() => setAll(false)}
            aria-label={`Show fewer ${g.code} findings`}>
            Show fewer
          </button>
        ) : null}
      </div>
    </li>
  );
}

function BlockCard({ b, month, open, onToggle }: {
  b: LintBlock;
  month: string;
  open: boolean;
  onToggle: () => void;
}) {
  const findings = b.findings ?? [];
  const warns = warnCount(findings);
  const ev = b.existing_version;
  const bodyId = 'block-' + b.block_id + '-body';
  return (
    <div className={'gl-card gl-block' + (findings.length ? ' flagged' : '')} id={'block-' + b.block_id}>
      <button type="button" className="gl-block-head" aria-expanded={open}
        aria-controls={bodyId} onClick={onToggle}>
        <span className="gl-block-titles">
          <span className="gl-mono gl-block-id">{b.block_id}</span>
          <span className="gl-block-sheet">
            sheet <span className="gl-mono">{b.sheet}</span> {G.middot} {b.product_label}
          </span>
        </span>
        <span className="gl-block-flags">
          {warns > 0 ? <span className="gl-mono">{warns} WARN</span> : null}
          {/* A block the loader REFUSED (a moved title or anchor) is not
              parsed, and says so here - its findings are the card's point. */}
          <span className={'gl-tag' + (b.parsed ? '' : ' hold')}>
            {b.parsed ? 'PARSED' : 'NOT PARSED'}
          </span>
          <span className={'gl-caret' + (open ? ' open' : '')} aria-hidden="true">{G.caretDown}</span>
        </span>
      </button>
      {open ? (
        <div className="gl-block-body" id={bodyId}>
          {b.parsed ? (
            <div className="gl-stats">
              {statTiles(b.stats).map((t) => (
                <div key={t.key} className={'gl-stat' + (t.key === 'rate_span' ? ' wide' : '')}>
                  <span className="gl-stat-k">{t.label}</span>
                  <span className={'gl-stat-v gl-mono' + (t.dim ? ' dim' : '')}>{t.value}</span>
                </div>
              ))}
            </div>
          ) : (
            <div className="gl-line">
              <span className="gl-line-k">NOT PARSED</span>
              <span>
                {b.skip_reason || 'the loader refused this block'} {G.middot} no cell
                of it is read, and nothing of it loads.
                {b.title_found ? <> Title found: <span className="gl-mono">{b.title_found}</span>.</> : null}
              </span>
            </div>
          )}

          {ev ? (
            <div className="gl-line">
              <span className="gl-line-k">ALREADY LOADED</span>
              <span>
                version #{ev.id} is {ev.status} for this product, slab and month
                {ev.source_ref ? <> {G.middot} <span className="gl-mono">{ev.source_ref}</span></> : null}
              </span>
            </div>
          ) : null}

          {(b.carry_check ?? []).map((cc) => <CarryBox key={cc.table} cc={cc} />)}

          {(b.month_tables ?? []).length > 0 ? (
            <div className="gl-tables">
              <span className="gl-line-k">MONTH TABLES</span>
              {b.month_tables.map((t) => (
                <span key={t.kind + t.name} className="gl-sample">
                  <span className="gl-sample-to">{t.name}</span>
                  <span className="gl-sample-dim">{monthTableKind(t)}</span>
                  <span className={'gl-sample-state' + (t.exists ? ' exists' : ' new')}>
                    {t.exists ? 'exists' : 'new'}
                  </span>
                </span>
              ))}
              <span className="gl-hint">
                {G.middot} policies dated in {month} read from these once drafted
              </span>
            </div>
          ) : null}

          {findings.length > 0 ? <FindingList findings={findings} compact /> : null}
        </div>
      ) : null}
    </div>
  );
}

function CarryBox({ cc }: { cc: CarryCheck }) {
  const more = cc.not_carried - cc.samples.length;
  return (
    <div className="gl-carry">
      <div className="gl-carry-head">
        <span className="gl-line-k">CARRY CHECK</span>
        <span className="gl-mono strong">{cc.table}</span>
        <span className="gl-carry-facts">
          prior table <span className="gl-mono">{monthLabel(cc.prior_month)}</span> {G.middot}{' '}
          <span className="gl-mono">{cc.not_carried}</span> of{' '}
          <span className="gl-mono">{cc.prior_entries}</span> entries not carried {G.middot}{' '}
          {cc.new_entries} in this book
        </span>
      </div>
      {cc.samples.length > 0 ? (
        <div className="gl-samples">
          {cc.samples.map((s, i) => {
            const kind = carryKind(s);
            const attrs = attrsText(s.match_attrs);
            return (
              <span key={s.source_key + i} className="gl-sample" title={kind.why}>
                <span className="gl-sample-src">{s.source_key}</span>
                <span className="gl-sample-arrow" aria-hidden="true">{G.arrow}</span>
                <span className="gl-sample-to">{s.member_value}</span>
                {attrs ? <span className="gl-sample-dim">{'{'}{attrs}{'}'}</span> : null}
                {(s.alternatives ?? []).length > 0 ? (
                  <span className="gl-sample-dim">alt {s.alternatives.join(', ')}</span>
                ) : null}
                <span className="gl-sample-kind">{kind.word}</span>
              </span>
            );
          })}
          {more > 0 ? <span className="gl-sample-more gl-mono">+{more} more</span> : null}
        </div>
      ) : null}
      <div className="gl-hint">
        Names the aliases the next act must redo. Nothing here edits a name map.
      </div>
    </div>
  );
}
