import { useCallback, useEffect, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { ApiError } from '../../api/client';
import { useAuth } from '../../api/auth';
import { ModalShell, Field } from '../../components/ModalShell';
import { dateLabel } from '../../lib/format';
import { G } from '../../lib/glyphs';
import { DecideDialog } from './RulesPanel';
import { TeamWorkspace } from './TeamWorkspace';
import { staffTeam } from './teamSplitClient';
import type { IndexPayload, Rule } from './teamSplitClient';
import { levelName, pctLabel } from './teamSplitLogic';
import './team-split.css';

// Team Split (HIER-1): a partner that runs its own team shares its
// commission down that team. BeyondSure pays the partner in full, as
// before; this screen is the working behind what the partner owes its
// people. The index lists the partners it is switched on for and the rules
// waiting for an Admin; picking a partner opens its workspace.

export function TeamSplit() {
  const { state } = useAuth();
  const meId = state.status === 'authed' ? state.user.id : null;
  const [params, setParams] = useSearchParams();
  const picked = /^\d+$/.test(params.get('partner') ?? '') ? Number(params.get('partner')) : null;
  const [index, setIndex] = useState<IndexPayload | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [adding, setAdding] = useState(false);
  const [deciding, setDeciding] = useState<{ rule: Rule; approve: boolean } | null>(null);
  const [flash, setFlash] = useState<string | null>(null);

  const load = useCallback(() => {
    staffTeam.index()
      .then((d) => { setIndex(d); setError(null); })
      .catch((e) => setError(e instanceof ApiError ? e.message : 'Could not load Team Split.'));
  }, []);
  useEffect(() => { load(); }, [load]);

  function open(partnerId: number | null) {
    setFlash(null);
    setParams(partnerId === null ? {} : { partner: String(partnerId) });
  }

  return (
    <div className="ts-screen">
      <div className="ts-head">
        <div>
          <div className="ts-head-title">Team Split</div>
          <div className="ts-head-sub">
            A partner&apos;s own team and how its commission is shared down it {G.middot} BeyondSure
            still pays the partner in full
          </div>
        </div>
        {picked !== null ? (
          <button type="button" className="btn btn-secondary" onClick={() => open(null)}>
            All partners
          </button>
        ) : null}
      </div>

      {picked !== null ? (
        <TeamWorkspace scope={{ kind: 'staff', partnerId: picked }} meId={meId} onChanged={load} />
      ) : error ? (
        <div className="state state-error" role="alert">
          <div className="state-title">Could not load Team Split</div>
          <div className="state-text">{error}</div>
        </div>
      ) : index === null ? (
        <div className="state" aria-busy="true"><div className="state-title">Loading Team Split...</div></div>
      ) : (
        <>
          {flash ? <div className="ts-flash" role="status"><span aria-hidden="true">{G.check}</span> {flash}</div> : null}

          {index.waiting.length > 0 ? (
            <div className="ts-card ts-queue">
              <div className="ts-card-title">
                <span aria-hidden="true">{G.doubleBar}</span> Waiting for an Admin
                {' '}{G.middot} {index.waiting.length} {index.waiting.length === 1 ? 'rule' : 'rules'}
              </div>
              {index.waiting.map((rule) => {
                const mine = meId !== null
                  && (rule.created_by_id === meId || rule.submitted_by_id === meId);
                return (
                  <div key={rule.id} className="ts-queue-row">
                    <div className="ts-queue-main">
                      <button type="button" className="ts-row-btn" onClick={() => open(rule.partner_id)}>
                        {rule.partner}
                      </button>
                      <span className="ts-faint">
                        {rule.scope_label} {G.middot} from {dateLabel(rule.effective_from)}
                        {' '}{G.middot} sent by {rule.submitted_by ?? G.dash}
                      </span>
                      <div className="ts-shares">
                        {[...rule.lines].sort((a, b) => a.level - b.level).map((l) => (
                          <span key={l.level} className="ts-share">
                            <span className={'ts-dot ts-seg-' + Math.min(l.level, 5)} aria-hidden="true" />
                            {levelName(l.level)} <strong>{pctLabel(l.share_pct)}%</strong>
                          </span>
                        ))}
                      </div>
                    </div>
                    {index.flags.can_approve && !mine ? (
                      <div className="ts-queue-actions">
                        <button type="button" className="btn btn-secondary ts-btn-bad"
                          onClick={() => setDeciding({ rule, approve: false })}>Reject</button>
                        <button type="button" className="btn btn-primary"
                          onClick={() => setDeciding({ rule, approve: true })}>Approve</button>
                      </div>
                    ) : (
                      <span className="ts-faint ts-queue-note">
                        {index.flags.can_approve
                          ? 'You wrote or sent it. A different Admin approves it.'
                          : 'An Admin approves it.'}
                      </span>
                    )}
                  </div>
                );
              })}
            </div>
          ) : null}

          <div className="ts-toolbar">
            <div className="ts-toolbar-note">
              {index.partners.length} {index.partners.length === 1 ? 'partner has' : 'partners have'} team
              split switched on.
            </div>
            <span className="ts-toolbar-gap" />
            {index.flags.can_admin ? (
              <button type="button" className="btn btn-primary" disabled={index.other_partners.length === 0}
                onClick={() => setAdding(true)}>
                Switch on for a partner
              </button>
            ) : null}
          </div>

          {index.partners.length === 0 ? (
            <div className="state">
              <div className="state-title">Team split is not switched on for anyone yet</div>
              <div className="state-text">
                {index.flags.can_admin
                  ? 'Switch it on for a partner, load its team, then write its split rule.'
                  : 'A BeyondSure Admin switches it on for a partner.'}
              </div>
            </div>
          ) : (
            <div className="ts-table-wrap">
              <table className="ts-table">
                <thead>
                  <tr><th>Partner</th><th>Code</th><th>Model</th><th className="ts-num">On the team</th>
                    <th className="ts-num">Approved rules</th><th className="ts-num">Waiting</th><th /></tr>
                </thead>
                <tbody>
                  {index.partners.map((p) => (
                    <tr key={p.partner_id} className="ts-row">
                      <td>
                        <button type="button" className="ts-row-btn" onClick={() => open(p.partner_id)}>
                          {p.partner}
                        </button>
                      </td>
                      <td>{p.partner_code ? <code>{p.partner_code}</code> : G.dash}</td>
                      <td>
                        <span className={'ts-pill ' + (p.is_active ? 'ts-pill-ok' : 'ts-pill-none')}>
                          {p.split_model_label}{p.is_active ? '' : ' (off)'}
                        </span>
                      </td>
                      <td className="ts-num">{p.members}</td>
                      <td className="ts-num">
                        {p.rules_approved === 0
                          ? <span className="ts-pill ts-pill-hold">None: every policy holds</span>
                          : p.rules_approved}
                      </td>
                      <td className="ts-num">{p.rules_waiting || G.dash}</td>
                      <td className="ts-actions">
                        <button type="button" className="ts-link" onClick={() => open(p.partner_id)}>
                          Open {G.arrow}
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}

      {adding && index ? (
        <SwitchOnDialog index={index} onClose={() => setAdding(false)}
          onDone={(partnerId) => { setAdding(false); load(); open(partnerId); }} />
      ) : null}
      {deciding ? (
        <DecideDialog rule={deciding.rule} approve={deciding.approve}
          onClose={() => setDeciding(null)}
          onDone={() => {
            setFlash(deciding.approve ? 'Rule approved for ' + deciding.rule.partner + '.'
              : 'Rule rejected for ' + deciding.rule.partner + '.');
            setDeciding(null); load();
          }} />
      ) : null}
    </div>
  );
}

function SwitchOnDialog({ index, onClose, onDone }: {
  index: IndexPayload; onClose: () => void; onDone: (partnerId: number) => void;
}) {
  const [partner, setPartner] = useState('');
  const [model, setModel] = useState(index.models[0]?.value ?? 'GENERIC');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const confirmRef = useRef<HTMLButtonElement>(null);

  async function save() {
    if (busy || partner === '') return;
    setBusy(true); setError(null);
    try {
      await staffTeam.setModel(Number(partner), {
        split_model: model, default_partner_share_pct: index.default_partner_share_pct,
        is_active: true,
      });
      onDone(Number(partner));
    } catch (e) {
      setError(e instanceof ApiError ? e.message : 'Could not switch it on.');
      setBusy(false);
    }
  }

  return (
    <ModalShell title="Switch team split on for a partner"
      intro="This only opens the setup. Nothing is split until the team is loaded and a rule is approved, and BeyondSure's payout to the partner never changes."
      busy={busy} busyLine="Saving..." error={error} disabled={partner === ''}
      onCancel={() => { if (!busy) onClose(); }} onConfirm={() => void save()}
      confirmLabel="Switch on" confirmRef={confirmRef}>
      <Field id="ts-on-partner" label="Partner" tag="REQUIRED">
        <select id="ts-on-partner" className="md-input" value={partner} disabled={busy}
          onChange={(e) => setPartner(e.target.value)}>
          <option value="">Pick a partner</option>
          {index.other_partners.map((p) => (
            <option key={p.id} value={p.id}>{p.name}{p.partner_code ? ' (' + p.partner_code + ')' : ''}</option>
          ))}
        </select>
      </Field>
      <Field id="ts-on-model" label="Model"
        hint="Generic: one rule for all business. XLNC: a rule for each insurer and product.">
        <select id="ts-on-model" className="md-input" value={model} disabled={busy}
          onChange={(e) => setModel(e.target.value)}>
          {index.models.map((m) => <option key={m.value} value={m.value}>{m.label}</option>)}
        </select>
      </Field>
    </ModalShell>
  );
}
