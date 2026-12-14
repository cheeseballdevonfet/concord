import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { ApiError } from '../../api/client';
import { ModalShell, Field } from '../../components/ModalShell';
import { dateLabel, dateTimeShort } from '../../lib/format';
import { G } from '../../lib/glyphs';
import { staffTeam } from './teamSplitClient';
import type { Overview, Rule, RuleBody, RuleLine, TeamClient } from './teamSplitClient';
import {
  inForce, levelName, pctLabel, ruleActions, shareSegments, todayIso, totalState,
} from './teamSplitLogic';

// The split rules: what share of the partner's commission each LEVEL of the
// team takes. A rule is a dated version. It splits nothing until a
// BeyondSure Admin who did not write it approves it.

const STATUS_TONE: Record<string, string> = {
  DRAFT: 'ts-pill-none', SUBMITTED: 'ts-pill-hold', APPROVED: 'ts-pill-ok',
  REJECTED: 'ts-pill-bad', SUPERSEDED: 'ts-pill-none',
};

type Dialog =
  | { kind: 'edit'; rule: Rule | null }
  | { kind: 'copy'; rule: Rule }
  | { kind: 'discard'; rule: Rule }
  | { kind: 'decide'; rule: Rule; approve: boolean };

export function RulesPanel({ client, overview, meId, staff, onChanged }: {
  client: TeamClient; overview: Overview; meId: number | null; staff: boolean;
  onChanged: () => void;
}) {
  const [rules, setRules] = useState<Rule[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [dialog, setDialog] = useState<Dialog | null>(null);
  const [flash, setFlash] = useState<string | null>(null);
  const [rowError, setRowError] = useState<{ id: number; text: string } | null>(null);
  const [showOld, setShowOld] = useState(false);
  const flags = overview.flags;

  const load = useCallback(() => {
    client.rules()
      .then((d) => { setRules(d.rules); setError(null); })
      .catch((e) => setError(e instanceof ApiError ? e.message : 'Could not load the rules.'));
  }, [client]);
  useEffect(() => { load(); }, [load]);

  const live = useMemo(() => inForce(rules ?? [], todayIso()), [rules]);

  function done(words: string) {
    setDialog(null); setFlash(words); setRowError(null); load(); onChanged();
  }

  async function submit(rule: Rule) {
    setRowError(null); setFlash(null);
    try {
      await client.ruleAction(rule.id, { action: 'submit' });
      done('Sent for approval. A BeyondSure Admin who did not write it approves it.');
    } catch (e) {
      setRowError({ id: rule.id, text: e instanceof ApiError ? e.message : 'Could not send the rule.' });
    }
  }

  if (error) {
    return (
      <div className="state state-error" role="alert">
        <div className="state-title">Could not load the rules</div>
        <div className="state-text">{error}</div>
      </div>
    );
  }
  if (!rules) {
    return <div className="state" aria-busy="true"><div className="state-title">Loading the rules...</div></div>;
  }

  const old = rules.filter((r) => r.status === 'SUPERSEDED');
  const shown = showOld ? rules : rules.filter((r) => r.status !== 'SUPERSEDED');

  return (
    <div>
      <div className="ts-toolbar">
        <div className="ts-toolbar-note">
          {overview.setup?.split_model === 'XLNC'
            ? 'A rule for each insurer and product. A rule for all business covers the rest.'
            : 'One rule for all of this partner\'s business.'}
        </div>
        <span className="ts-toolbar-gap" />
        {old.length > 0 ? (
          <button type="button" className="btn btn-secondary" onClick={() => setShowOld((v) => !v)}>
            {showOld ? 'Hide replaced rules' : 'Show ' + old.length + ' replaced'}
          </button>
        ) : null}
        {flags.can_manage ? (
          <button type="button" className="btn btn-primary"
            onClick={() => { setFlash(null); setDialog({ kind: 'edit', rule: null }); }}>
            New rule
          </button>
        ) : null}
      </div>
      {flash ? <div className="ts-flash" role="status"><span aria-hidden="true">{G.check}</span> {flash}</div> : null}

      {shown.length === 0 ? (
        <div className="state">
          <div className="state-title">No split rule yet</div>
          <div className="state-text">
            Until a rule is approved, a split run holds every policy with the reason
            {' '}{G.quoteL}no approved rule{G.quoteR}. BeyondSure&apos;s payout to the partner is not affected.
          </div>
        </div>
      ) : (
        <div className="ts-rules">
          {shown.map((rule) => {
            const can = ruleActions(rule, flags, meId);
            const segments = shareSegments(rule.lines);
            const total = totalState(rule.lines);
            return (
              <div key={rule.id}
                className={'ts-card ts-rule' + (rule.status === 'SUBMITTED' ? ' ts-rule-waiting' : '')
                  + (rule.status === 'SUPERSEDED' ? ' ts-rule-old' : '')}>
                <div className="ts-rule-head">
                  <div>
                    <div className="ts-rule-scope">{rule.scope_label}</div>
                    <div className="ts-rule-meta">
                      Version {rule.version_no} {G.middot} from {dateLabel(rule.effective_from)}
                      {' '}{G.middot} empty level: {rule.unfilled_to_label.toLowerCase()}
                    </div>
                  </div>
                  <div className="ts-rule-pills">
                    {live.has(rule.id) ? <span className="ts-pill ts-pill-ok">In force today</span> : null}
                    <span className={'ts-pill ' + STATUS_TONE[rule.status]}>{rule.status_label}</span>
                  </div>
                </div>

                <div className="ts-bar" role="img"
                  aria-label={'Shares: ' + rule.lines.map((l) => levelName(l.level) + ' ' + pctLabel(l.share_pct) + '%').join(', ')}>
                  {segments.map((s) => (
                    <span key={s.level} className={'ts-bar-seg ts-seg-' + Math.min(s.level, 5)}
                      style={{ flexGrow: s.pct }} />
                  ))}
                  {!total.exact ? <span className="ts-bar-gap" style={{ flexGrow: Math.max(100 - total.units / 10000, 0) }} /> : null}
                </div>
                <div className="ts-shares">
                  {[...rule.lines].sort((a, b) => a.level - b.level).map((l) => (
                    <span key={l.level} className="ts-share">
                      <span className={'ts-dot ts-seg-' + Math.min(l.level, 5)} aria-hidden="true" />
                      {levelName(l.level)} <strong>{pctLabel(l.share_pct)}%</strong>
                    </span>
                  ))}
                  {!total.exact ? (
                    <span className="ts-share ts-share-bad">
                      <span aria-hidden="true">{G.triangle}</span> Total {total.label}%, {total.gap}
                    </span>
                  ) : null}
                </div>

                {rule.note ? <div className="ts-rule-note">{rule.note}</div> : null}
                {rule.status === 'REJECTED' && rule.decision_note ? (
                  <div className="ts-rule-reject" role="status">
                    <span aria-hidden="true">{G.triangle}</span>
                    Rejected by {rule.decided_by ?? 'an Admin'}: {rule.decision_note}
                  </div>
                ) : null}

                <div className="ts-rule-foot">
                  <span className="ts-faint">
                    Written by {rule.created_by ?? G.dash}
                    {rule.submitted_by ? ' ' + G.middot + ' sent by ' + rule.submitted_by : ''}
                    {rule.decided_by && rule.status !== 'REJECTED'
                      ? ' ' + G.middot + ' approved by ' + rule.decided_by
                        + (rule.decided_at ? ' ' + dateTimeShort(rule.decided_at) : '')
                      : ''}
                  </span>
                  <span className="ts-toolbar-gap" />
                  {can.edit ? (
                    <button type="button" className="btn btn-secondary"
                      onClick={() => setDialog({ kind: 'edit', rule })}>Edit</button>
                  ) : null}
                  {can.discard ? (
                    <button type="button" className="btn btn-secondary ts-btn-bad"
                      onClick={() => setDialog({ kind: 'discard', rule })}>Discard</button>
                  ) : null}
                  {can.submit ? (
                    <button type="button" className="btn btn-primary" disabled={!total.exact}
                      title={total.exact ? undefined : 'The shares must add up to exactly 100.'}
                      onClick={() => void submit(rule)}>Send for approval</button>
                  ) : null}
                  {can.copy ? (
                    <button type="button" className="btn btn-secondary"
                      onClick={() => setDialog({ kind: 'copy', rule })}>New version</button>
                  ) : null}
                  {staff && can.decide ? (
                    <>
                      <button type="button" className="btn btn-secondary ts-btn-bad"
                        onClick={() => setDialog({ kind: 'decide', rule, approve: false })}>Reject</button>
                      <button type="button" className="btn btn-primary"
                        onClick={() => setDialog({ kind: 'decide', rule, approve: true })}>Approve</button>
                    </>
                  ) : null}
                </div>
                {staff && can.decideBlocked ? <div className="ts-faint ts-rule-blocked">{can.decideBlocked}</div> : null}
                {rowError?.id === rule.id ? (
                  <div className="ts-inline-error" role="alert">{rowError.text}</div>
                ) : null}
              </div>
            );
          })}
        </div>
      )}

      {dialog?.kind === 'edit' ? (
        <RuleDialog client={client} overview={overview} rule={dialog.rule}
          onClose={() => setDialog(null)}
          onDone={(sent) => done(sent ? 'Saved and sent for approval.' : 'Draft saved.')} />
      ) : null}
      {dialog?.kind === 'copy' ? (
        <CopyDialog client={client} overview={overview} rule={dialog.rule}
          onClose={() => setDialog(null)}
          onDone={() => done('A new draft was made from version ' + dialog.rule.version_no + '. Edit it, then send it for approval.')} />
      ) : null}
      {dialog?.kind === 'discard' ? (
        <DiscardDialog client={client} rule={dialog.rule} onClose={() => setDialog(null)}
          onDone={() => done('Draft discarded.')} />
      ) : null}
      {dialog?.kind === 'decide' ? (
        <DecideDialog rule={dialog.rule} approve={dialog.approve} onClose={() => setDialog(null)}
          onDone={() => done(dialog.approve ? 'Rule approved. It is in force from its start date.' : 'Rule rejected.')} />
      ) : null}
    </div>
  );
}

interface LineDraft { level: number; share_pct: string; }

function startLines(overview: Overview, rule: Rule | null): LineDraft[] {
  if (rule) {
    return [...rule.lines].sort((a, b) => a.level - b.level)
      .map((l) => ({ level: l.level, share_pct: pctLabel(l.share_pct) }));
  }
  const have = new Map(overview.starting_lines.map((l) => [l.level, pctLabel(l.share_pct)]));
  const levels = [0, ...overview.team_levels];
  return levels.map((level) => ({ level, share_pct: have.get(level) ?? '' }));
}

function RuleDialog({ client, overview, rule, onClose, onDone }: {
  client: TeamClient; overview: Overview; rule: Rule | null;
  onClose: () => void; onDone: (sent: boolean) => void;
}) {
  const xlnc = overview.setup?.split_model === 'XLNC';
  const [insurer, setInsurer] = useState(rule?.insurer_id ? String(rule.insurer_id) : '');
  const [product, setProduct] = useState(rule?.product ?? '');
  const [from, setFrom] = useState(rule?.effective_from ?? todayIso());
  const [lines, setLines] = useState<LineDraft[]>(() => startLines(overview, rule));
  const [unfilled, setUnfilled] = useState<string>(rule?.unfilled_to ?? '');
  const [note, setNote] = useState(rule?.note ?? '');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const confirmRef = useRef<HTMLButtonElement>(null);

  // An empty box is a level that takes nothing: it counts as 0, not as a typo.
  const filled = lines.map((l) => ({ level: l.level, share_pct: l.share_pct.trim() || '0' }));
  const total = totalState(filled);
  const nextLevel = lines.reduce((m, l) => Math.max(m, l.level), 0) + 1;
  const scopeOk = !xlnc || (insurer === '') === (product === '');
  const ready = from !== '' && unfilled !== '' && total.unreadable === 0 && scopeOk;

  function setPct(level: number, value: string) {
    setLines((prev) => prev.map((l) => (l.level === level ? { ...l, share_pct: value } : l)));
  }

  async function save(send: boolean) {
    if (busy || !ready) return;
    setBusy(true); setError(null);
    const clean: RuleLine[] = filled;
    try {
      let saved: Rule;
      if (rule) {
        saved = await client.ruleAction(rule.id, {
          action: 'save', effective_from: from, lines: clean, unfilled_to: unfilled, note,
        });
      } else {
        const body: RuleBody = {
          effective_from: from, lines: clean, unfilled_to: unfilled,
          insurer_id: xlnc && insurer ? Number(insurer) : null,
          product: xlnc ? product : '', note,
        };
        saved = await client.createRule(body);
      }
      if (send) await client.ruleAction(saved.id, { action: 'submit' });
      onDone(send);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : 'Could not save the rule.');
      setBusy(false);
    }
  }

  return (
    <ModalShell wide className="ts-rule-dialog"
      title={rule ? 'Edit the rule' : 'New split rule'}
      sub={rule ? rule.scope_label + ' ' + G.middot + ' version ' + rule.version_no : undefined}
      intro="Each level's share of the partner's commission on a policy, before GST and TDS. The shares must add up to exactly 100."
      busy={busy} busyLine="Saving..." error={error} disabled={!ready}
      onCancel={() => { if (!busy) onClose(); }} onConfirm={() => void save(false)}
      confirmLabel="Save draft" confirmRef={confirmRef}>
      {xlnc && !rule ? (
        <div className="md-grid">
          <Field id="ts-r-ins" label="Insurer" hint="Both empty: a rule for all business.">
            <select id="ts-r-ins" className="md-input" value={insurer} disabled={busy}
              onChange={(e) => setInsurer(e.target.value)}>
              <option value="">All insurers</option>
              {overview.insurers.map((i) => <option key={i.id} value={i.id}>{i.name}</option>)}
            </select>
          </Field>
          <Field id="ts-r-prod" label="Product" hint="Pick both, or neither."
            error={scopeOk ? null : 'Pick both an insurer and a product, or neither.'}>
            <select id="ts-r-prod" className="md-input" value={product} disabled={busy}
              onChange={(e) => setProduct(e.target.value)}>
              <option value="">All products</option>
              {overview.products.map((p) => <option key={p.value} value={p.value}>{p.label}</option>)}
            </select>
          </Field>
        </div>
      ) : null}
      <Field id="ts-r-from" label="From" hint="Policies issued on or after this date use this rule.">
        <input id="ts-r-from" type="date" className="md-input" value={from} disabled={busy}
          onChange={(e) => setFrom(e.target.value)} />
      </Field>

      <div className="ts-lines" role="group" aria-label="Share of each level">
        {lines.map((l) => {
          const bad = l.share_pct.trim() !== '' && totalState([l]).unreadable > 0;
          return (
            <div key={l.level} className="ts-line">
              <label htmlFor={'ts-line-' + l.level} className="ts-line-name">
                <span className={'ts-dot ts-seg-' + Math.min(l.level, 5)} aria-hidden="true" />
                {levelName(l.level)}
                {l.level === 0 ? <span className="ts-faint"> keeps</span> : null}
              </label>
              <div className={'ts-line-input' + (bad ? ' has-error' : '')}>
                <input id={'ts-line-' + l.level} className="md-input md-num" value={l.share_pct}
                  inputMode="decimal" placeholder="0" disabled={busy}
                  aria-invalid={bad} onChange={(e) => setPct(l.level, e.target.value)} />
                <span aria-hidden="true">%</span>
              </div>
              {l.level !== 0 && l.level === nextLevel - 1 && lines.length > 1 ? (
                <button type="button" className="ts-link" disabled={busy}
                  onClick={() => setLines((prev) => prev.filter((x) => x.level !== l.level))}>
                  Remove
                </button>
              ) : <span />}
            </div>
          );
        })}
        <div className="ts-line-total">
          <span className="ts-line-name">Total</span>
          <span className={'ts-total ' + (total.exact ? 'is-ok' : 'is-bad')} role="status">
            <span aria-hidden="true">{total.exact ? G.check : G.triangle}</span>
            {total.unreadable > 0 ? 'A share is not a number'
              : total.label + '%' + (total.exact ? '' : ', ' + total.gap)}
          </span>
          <span className="ts-toolbar-gap" />
          {nextLevel <= overview.max_level ? (
            <button type="button" className="ts-link" disabled={busy}
              onClick={() => setLines((prev) => [...prev, { level: nextLevel, share_pct: '' }])}>
              Add level {nextLevel}
            </button>
          ) : null}
        </div>
      </div>

      <fieldset className="ts-choice" disabled={busy}>
        <legend>When a level has nobody on a policy&apos;s chain, its share goes to</legend>
        {overview.unfilled_choices.map((c) => (
          <label key={c.value} className="ts-check">
            <input type="radio" name="ts-unfilled" value={c.value} checked={unfilled === c.value}
              onChange={() => setUnfilled(c.value)} />
            {c.label}
          </label>
        ))}
        {unfilled === '' ? <div className="ts-faint">Pick one. There is no default.</div> : null}
      </fieldset>

      <Field id="ts-r-note" label="Note" tag="OPTIONAL">
        <input id="ts-r-note" className="md-input" value={note} maxLength={500} disabled={busy}
          onChange={(e) => setNote(e.target.value)} />
      </Field>

      <div className="ts-dialog-extra">
        <button type="button" className="btn btn-secondary" disabled={busy || !ready || !total.exact}
          title={total.exact ? undefined : 'The shares must add up to exactly 100.'}
          onClick={() => void save(true)}>
          Save and send for approval
        </button>
      </div>
    </ModalShell>
  );
}

function CopyDialog({ client, overview, rule, onClose, onDone }: {
  client: TeamClient; overview: Overview; rule: Rule; onClose: () => void; onDone: () => void;
}) {
  const xlnc = overview.setup?.split_model === 'XLNC';
  const [from, setFrom] = useState(todayIso());
  const [insurer, setInsurer] = useState(rule.insurer_id ? String(rule.insurer_id) : '');
  const [product, setProduct] = useState(rule.product ?? '');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const confirmRef = useRef<HTMLButtonElement>(null);
  const scoped = rule.insurer_id !== null;

  async function copy() {
    if (busy) return;
    setBusy(true); setError(null);
    try {
      await client.ruleAction(rule.id, {
        action: 'copy', effective_from: from,
        insurer_id: scoped && insurer ? Number(insurer) : null,
        product: scoped ? product : '',
      });
      onDone();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : 'Could not copy the rule.');
      setBusy(false);
    }
  }

  return (
    <ModalShell title={'New version from version ' + rule.version_no}
      sub={rule.scope_label}
      intro="Makes a draft with the same shares. The approved rule stays in force until the new one is approved."
      busy={busy} busyLine="Copying..." error={error} disabled={from === ''}
      onCancel={() => { if (!busy) onClose(); }} onConfirm={() => void copy()}
      confirmLabel="Make the draft" confirmRef={confirmRef}>
      <Field id="ts-c-from" label="From">
        <input id="ts-c-from" type="date" className="md-input" value={from} disabled={busy}
          onChange={(e) => setFrom(e.target.value)} />
      </Field>
      {xlnc && scoped ? (
        <div className="md-grid">
          <Field id="ts-c-ins" label="Insurer" hint="Change it to copy these shares to another insurer.">
            <select id="ts-c-ins" className="md-input" value={insurer} disabled={busy}
              onChange={(e) => setInsurer(e.target.value)}>
              {overview.insurers.map((i) => <option key={i.id} value={i.id}>{i.name}</option>)}
            </select>
          </Field>
          <Field id="ts-c-prod" label="Product">
            <select id="ts-c-prod" className="md-input" value={product} disabled={busy}
              onChange={(e) => setProduct(e.target.value)}>
              {overview.products.map((p) => <option key={p.value} value={p.value}>{p.label}</option>)}
            </select>
          </Field>
        </div>
      ) : null}
    </ModalShell>
  );
}

function DiscardDialog({ client, rule, onClose, onDone }: {
  client: TeamClient; rule: Rule; onClose: () => void; onDone: () => void;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const confirmRef = useRef<HTMLButtonElement>(null);
  async function discard() {
    if (busy) return;
    setBusy(true); setError(null);
    try {
      await client.ruleAction(rule.id, { action: 'discard' });
      onDone();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : 'Could not discard the draft.');
      setBusy(false);
    }
  }
  return (
    <ModalShell title="Discard this draft?" sub={rule.scope_label + ' ' + G.middot + ' version ' + rule.version_no}
      intro="It was never in force, so nothing changes for any policy. The audit log keeps that it existed."
      busy={busy} busyLine="Discarding..." error={error} cancelLabel="Keep it"
      onCancel={() => { if (!busy) onClose(); }} onConfirm={() => void discard()}
      confirmLabel="Discard" confirmRef={confirmRef}>
      <span />
    </ModalShell>
  );
}

export function DecideDialog({ rule, approve, onClose, onDone }: {
  rule: Rule; approve: boolean; onClose: () => void; onDone: () => void;
}) {
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const confirmRef = useRef<HTMLButtonElement>(null);
  async function decide() {
    if (busy) return;
    setBusy(true); setError(null);
    try {
      await staffTeam.decide(rule.id, approve, note);
      onDone();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : 'Could not record the decision.');
      setBusy(false);
    }
  }
  return (
    <ModalShell wide
      title={(approve ? 'Approve' : 'Reject') + ' this rule?'}
      sub={(rule.partner ? rule.partner + ' ' + G.middot + ' ' : '') + rule.scope_label
        + ' ' + G.middot + ' from ' + dateLabel(rule.effective_from)}
      intro={approve
        ? 'Once approved it splits every policy issued from its start date that is not yet final. It replaces an approved rule with the same scope and start date.'
        : 'It goes back to its writer with your reason. Nothing changes for any policy.'}
      busy={busy} busyLine="Saving..." error={error}
      disabled={!approve && note.trim() === ''}
      onCancel={() => { if (!busy) onClose(); }} onConfirm={() => void decide()}
      confirmLabel={approve ? 'Approve rule' : 'Reject rule'} confirmRef={confirmRef}>
      <div className="md-summary">
        <div className="md-summary-title">The shares</div>
        <div className="ts-shares">
          {[...rule.lines].sort((a, b) => a.level - b.level).map((l) => (
            <span key={l.level} className="ts-share">
              <span className={'ts-dot ts-seg-' + Math.min(l.level, 5)} aria-hidden="true" />
              {levelName(l.level)} <strong>{pctLabel(l.share_pct)}%</strong>
            </span>
          ))}
        </div>
        <div className="ts-faint">
          Empty level: {rule.unfilled_to_label.toLowerCase()} {G.middot} written by
          {' '}{rule.created_by ?? G.dash}{rule.submitted_by ? ', sent by ' + rule.submitted_by : ''}
        </div>
      </div>
      <Field id="ts-d-note" label={approve ? 'Note' : 'Why'} tag={approve ? 'OPTIONAL' : 'REQUIRED'}>
        <input id="ts-d-note" className="md-input" value={note} maxLength={500} disabled={busy}
          onChange={(e) => setNote(e.target.value)} />
      </Field>
    </ModalShell>
  );
}
