import { useRef, useState } from 'react';
import type { TemplateProposalDetail } from '../../api/types';
import { StatusBadge } from '../../components/StatusBadge';
import { G } from '../../lib/glyphs';
import { severityMeta } from '../grid-loads/gridLoadsLogic';
import { useModalFocus, useModalKeys } from './useModal';
import {
  NOTE_MAX, applyAbsentReason, barHint, bytesText, countOfSeverity,
  dateFormatLabel, diffGroups,
  findingsSorted, md5Short, plural, proposalStatusMeta, proposalSteps,
  sampleValuesFor, terminalNote, totalChanges,
} from './layoutsLogic';
import type { ServerRefusal } from './layoutsLogic';

// The review surface (OPS-D states 7-13, 16): what a proposal WOULD do, and
// the two acts it offers. The diff reads in words - "was X, becomes Y" -
// so it carries without colour, and a repointed column shows what the file
// actually holds under it. Apply is ABSENT (never disabled-with-a-shrug)
// whenever the server did not offer it, and one line says which of the
// three reasons applies.

interface Props {
  detail: TemplateProposalDetail;
  requiredFields: string[];
  sources: { code: string; label: string }[];
  canApply: boolean;
  busy: boolean;
  actError: ServerRefusal | null;
  onApply: (opener: HTMLElement | null) => void;
  onDiscard: (opener: HTMLElement | null) => void;
  onBack: () => void;
}

export function ProposalReview({
  detail, requiredFields, sources, canApply, busy, actError, onApply, onDiscard,
  onBack,
}: Props) {
  const report = detail.report ?? {};
  const meta = proposalStatusMeta(detail.status);
  const groups = diffGroups(report.diff, requiredFields, sources);
  const findings = findingsSorted(report.findings);
  const steps = proposalSteps(detail);
  const absent = applyAbsentReason(detail, canApply);
  const terminal = terminalNote(detail);
  const counts = report.counts ?? detail.counts;
  const tiles = [
    { key: 'BLOCKING' as const, hint: 'refuses the change' },
    { key: 'WARN' as const, hint: 'read before applying' },
    { key: 'INFO' as const, hint: 'for the record' },
  ];

  return (
    <div className="ul-review" id="proposal-review" tabIndex={-1}>
      <div className="ul-review-head">
        <div className="ul-review-top">
          <div style={{ minWidth: 0 }}>
            <div className="ul-review-id">
              <span className="ul-mono strong">Proposal #{detail.id}</span>
              <span className="ul-review-headline">
                {detail.creates_template ? 'creates this layout'
                  : plural(totalChanges(detail.change_counts), 'change')}
              </span>
            </div>
            <div className="ul-review-on">
              on <strong>{detail.name}</strong> {G.middot}{' '}
              <span className="ul-mono">{detail.sheet_name || 'first sheet'}</span>{' '}
              {G.middot} header row{' '}
              <span className="ul-mono">{detail.header_row_index}</span>{' '}
              {G.middot} dates: {dateFormatLabel(detail.date_format)}
            </div>
          </div>
          <div className="ul-review-chips">
            {detail.stale ? (
              <StatusBadge label="Stale" fg="var(--hold)" bg="var(--hold-bg)"
                glyph={G.doubleBar} />
            ) : null}
            <StatusBadge label={meta.label} fg={meta.fg} bg={meta.bg} size="lg" />
          </div>
        </div>

        <ol className="ul-steps" aria-label="Acts">
          {steps.map((s) => (
            <li key={s.key} className={'ul-step' + (s.done ? ' done' : '')}>
              <span className="ul-step-dot" aria-hidden="true">{s.done ? G.check : ''}</span>
              <span className="ul-step-body">
                <span className="ul-step-label">{s.label}</span>
                <span className="ul-step-by">{s.by || G.dash}</span>
                <span className="ul-step-at ul-mono" title={s.full || undefined}>{s.at}</span>
              </span>
            </li>
          ))}
        </ol>

        <div className="ul-review-sample">
          {detail.sample_filename ? (
            <>
              <span className="ul-mono">{detail.sample_filename}</span>
              <span className="ul-sep">{G.middot}</span>
              <abbr className="ul-mono ul-md5" tabIndex={0}
                title={detail.sample_md5 || undefined}
                aria-label={detail.sample_md5 ? 'md5 ' + detail.sample_md5 : undefined}>
                md5 {md5Short(detail.sample_md5)}
              </abbr>
              <span className="ul-sep">{G.middot}</span>
              <span className="ul-mono">{bytesText(detail.sample_size)} bytes</span>
            </>
          ) : (
            <span className="ul-hold-text">
              <span aria-hidden="true">{G.doubleBar}</span> No sample attached
              {G.dash} nothing in this proposal was checked against a file.
            </span>
          )}
        </div>

        {detail.note ? <div className="ul-quote">{G.quoteL}{detail.note}{G.quoteR}</div> : null}
        {detail.close_reason ? (
          <div className="ul-line">
            <span className="ul-line-k">DISCARD REASON</span>
            <span>{G.quoteL}{detail.close_reason}{G.quoteR}</span>
          </div>
        ) : null}
      </div>

      <div className="ul-review-body">
        <div className="ul-tiles" role="group" aria-label="Findings summary">
          {tiles.map((t) => {
            const n = countOfSeverity(counts, t.key);
            const hold = t.key === 'BLOCKING' && n > 0;
            return (
              <div key={t.key} className={'ul-tile' + (hold ? ' hold' : '')}>
                <div className="ul-tile-label">
                  {hold ? <span aria-hidden="true">{G.doubleBar} </span> : null}{t.key}
                </div>
                <div className={'ul-tile-val' + (n > 0 ? '' : ' muted')}>{n}</div>
                <div className="ul-tile-hint">{t.hint}</div>
              </div>
            );
          })}
        </div>

        <div className="ul-card">
          <div className="ul-card-head">
            <h4 className="ul-card-title">The diff</h4>
            <span className="ul-hint">
              what this proposal would change about the layout
            </span>
          </div>
          {groups.map((g) => (
            <div key={g.key} className="ul-group">
              {/* Only UNMAPPED takes the hold treatment, and it carries the
                  glyph with it: a repoint is a WARN on the server, and a
                  tint with no shape cue would be colour alone. */}
              <div className={'ul-group-head'
                + (g.items.length && g.key === 'unmapped' ? ' hold' : '')}>
                <span className="ul-group-label">
                  {g.items.length && g.key === 'unmapped'
                    ? <span aria-hidden="true">{G.doubleBar} </span> : null}
                  {g.label}
                </span>
                <span className="ul-hint">
                  {g.items.length ? g.hint : 'nothing in this group'}
                </span>
              </div>
              {g.items.map((it) => (
                <div key={it.field} className="ul-diff-item">
                  <div className="ul-diff-field">
                    <span className="ul-mono strong">{it.field}</span>
                    {it.required ? <span className="ul-tag">REQUIRED</span> : null}
                  </div>
                  <div className="ul-diff-move">
                    <span className="ul-muted">was</span>
                    <span className={'ul-mono' + (it.dropped ? ' struck' : '')}>{it.was}</span>
                    <span aria-hidden="true" className="ul-muted">{G.arrow}</span>
                    <span className="ul-muted">becomes</span>
                    <span className={'ul-mono strong' + (it.dropped ? ' hold-text' : '')}>
                      {it.becomes}
                    </span>
                  </div>
                  {sampleValuesFor(report.findings, it.field).length > 0 ? (
                    <div className="ul-holds">
                      <span className="ul-holds-label">THAT COLUMN HOLDS</span>
                      {sampleValuesFor(report.findings, it.field).map((v) => (
                        <span key={v} className="ul-chip">{v}</span>
                      ))}
                    </div>
                  ) : null}
                </div>
              ))}
            </div>
          ))}
        </div>

        <div className="ul-card">
          <div className="ul-card-head">
            <h4 className="ul-card-title">Findings</h4>
            <span className="ul-hint">
              {findings.length === 0 ? 'none raised'
                : plural(findings.length, 'finding') + ', most serious first'}
            </span>
          </div>
          {findings.length === 0 ? (
            <div className="ul-card-empty">No finding was raised.</div>
          ) : (
            <ul className="ul-findings">
              {findings.map((f, i) => {
                const sm = severityMeta(f.severity);
                return (
                  <li key={f.code + i} className="ul-finding">
                    <StatusBadge label={sm.label} fg={sm.fg} bg={sm.bg}
                      glyph={sm.hold ? G.doubleBar : undefined} />
                    <div className="ul-finding-body">
                      <div className="ul-finding-head">
                        <span className="ul-mono strong">{f.code}</span>
                        {f.where ? <span className="ul-mono muted">{f.where}</span> : null}
                      </div>
                      <div className="ul-finding-msg">{f.message}</div>
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </div>

        {actError ? (
          <div className="ul-server-error" role="alert">
            <span className="ul-err-code">{actError.code || 'refused'}</span>
            <div>
              {actError.message}
              <div className="ul-err-sub">
                Nothing was applied. The layout still reads the columns it read before.
              </div>
            </div>
          </div>
        ) : null}

        <div className="ul-bar">
          <div className="ul-bar-btns">
            {detail.actions.apply ? (
              <button id="apply-btn" type="button" className="btn btn-primary"
                disabled={busy} onClick={(e) => onApply(e.currentTarget)}>
                {busy ? 'Applying...' : 'Apply to the layout'}
              </button>
            ) : null}
            {detail.actions.discard ? (
              <button id="discard-btn" type="button" className="btn btn-secondary ul-btn-danger"
                disabled={busy} onClick={(e) => onDiscard(e.currentTarget)}>
                Discard
              </button>
            ) : null}
            {/* Disabled in flight: this control unmounts the review, and
                doing that under an outstanding act loses the answer. */}
            <button type="button" className="btn btn-secondary" disabled={busy}
              onClick={onBack}>
              Back to the layout
            </button>
          </div>
          {detail.actions.apply ? (
            <span className="ul-hint">{barHint(detail)}</span>
          ) : null}
        </div>

        {absent ? (
          <div className="ul-note hold" role="status">
            <span aria-hidden="true">{G.doubleBar}</span>
            <span>{absent}</span>
          </div>
        ) : null}
        {terminal ? <div className="ul-terminal">{terminal}</div> : null}
      </div>
    </div>
  );
}

/** The two confirm dialogs, on the screen's own modal shell (focus in, a
 *  capture-phase trap, Escape, focus restored to the opener, locked while
 *  in flight, the server's refusal VERBATIM inside). */
export function ActDialog({ kind, detail, busy, error, onCancel, onConfirm }: {
  kind: 'apply' | 'discard';
  detail: TemplateProposalDetail;
  busy: boolean;
  error: ServerRefusal | null;
  onCancel: () => void;
  onConfirm: (reason: string) => void;
}) {
  const [reason, setReason] = useState('');
  const [touched, setTouched] = useState(false);
  const confirmRef = useRef<HTMLButtonElement>(null);
  const reasonRef = useRef<HTMLInputElement>(null);
  const reasonError = touched && !reason.trim() ? 'Say why - it is recorded.' : null;
  const groups = diffGroups(detail.report?.diff, [], []);

  useModalFocus(confirmRef);
  useModalKeys(busy, onCancel, '.cl-rm');

  function confirm() {
    if (busy) return;
    if (kind === 'discard') {
      setTouched(true);
      if (!reason.trim()) { reasonRef.current?.focus(); return; }
    }
    onConfirm(reason.replace(/\s+/g, ' ').trim());
  }

  return (
    <div className="cl-rm-backdrop" role="presentation"
      onClick={() => { if (!busy) onCancel(); }}>
      <div className="cl-rm mp-scroll" role="dialog" aria-modal="true"
        aria-label={kind === 'apply' ? 'Apply this layout change'
          : 'Discard this proposal'}
        aria-busy={busy || undefined}
        onClick={(e) => e.stopPropagation()}>
        <div className="cl-rm-title">
          {kind === 'apply'
            ? (detail.creates_template
              ? `Create ${detail.name}?`
              : `Apply this change to ${detail.name}?`)
            : `Discard proposal #${detail.id}?`}
        </div>
        <div className="cl-rm-sub">
          {kind === 'apply'
            ? (detail.creates_template
              ? 'The layout is created and becomes pickable at upload. Nothing '
                + 'reads it until someone chooses it.'
              : 'From now on every upload of this layout reads these columns. '
                + 'Policies already loaded keep the values they were loaded with.')
            : 'The proposal closes unapplied. The layout is not touched, and a '
              + 'discarded proposal cannot be reopened.'}
        </div>

        {kind === 'apply' ? (
          <div className="ul-modal-list">
            <div className="ul-modal-list-head">WHAT CHANGES</div>
            {groups.filter((g) => g.items.length > 0).map((g) => (
              <div key={g.key} className="ul-modal-list-row">
                <span className="ul-group-label">{g.label}</span>
                <span className="ul-modal-list-text">
                  {g.items.map((i) => i.field).join(', ')}
                </span>
              </div>
            ))}
            {groups.every((g) => g.items.length === 0) ? (
              <div className="ul-modal-list-row">
                <span className="ul-modal-list-text">
                  Nothing changes - this proposal matches the layout as it stands.
                </span>
              </div>
            ) : null}
          </div>
        ) : (
          <div className="cl-rm-field">
            <label className="cl-rm-lab" htmlFor="discard-reason">
              Reason <span className="ul-muted">{G.middot} required {G.middot} recorded with the proposal</span>
            </label>
            <input ref={reasonRef} id="discard-reason" type="text"
              className="cl-rm-input" maxLength={NOTE_MAX} value={reason}
              disabled={busy} placeholder="wrong file - hers was v2"
              aria-invalid={reasonError ? true : undefined}
              aria-describedby={reasonError ? 'discard-reason-err' : undefined}
              onChange={(e) => setReason(e.target.value)} />
            {reasonError ? (
              <div id="discard-reason-err" className="cl-rm-err" role="alert">
                <span aria-hidden="true">{G.triangle}</span> {reasonError}
              </div>
            ) : null}
          </div>
        )}

        {error ? (
          <div className="cl-rm-error" role="alert">
            <span aria-hidden="true">{G.triangle}</span>
            <span>
              {error.message}
              <span className="ul-err-sub">
                Nothing was applied. The layout still reads the columns it read before.
              </span>
            </span>
          </div>
        ) : null}

        <div className="cl-rm-actions">
          <button type="button" className="btn btn-secondary cl-btn-sm"
            disabled={busy} onClick={onCancel}>
            Cancel
          </button>
          <button ref={confirmRef} type="button"
            className={'btn cl-btn-sm ' + (kind === 'apply' ? 'btn-primary'
              : 'btn-secondary ul-btn-danger')}
            disabled={busy} onClick={confirm}>
            {busy ? (kind === 'apply' ? 'Applying...' : 'Discarding...')
              : kind === 'apply' ? 'Apply to the layout' : 'Discard'}
          </button>
        </div>
      </div>
    </div>
  );
}
