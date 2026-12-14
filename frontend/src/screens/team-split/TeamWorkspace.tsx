import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { ApiError } from '../../api/client';
import { ModalShell, Field } from '../../components/ModalShell';
import { G } from '../../lib/glyphs';
import { SegmentedFilter } from '../rate-grids/SegmentedFilter';
import { ChangesPanel } from './ChangesPanel';
import { LoginsPanel } from './LoginsPanel';
import { RulesPanel } from './RulesPanel';
import { SplitsPanel } from './SplitsPanel';
import { TeamPanel } from './TeamPanel';
import { staffTeam, teamClient } from './teamSplitClient';
import type { Overview, Scope } from './teamSplitClient';
import { pctLabel } from './teamSplitLogic';
import './team-split.css';

// One partner's team split: the team, the rules, the split of a cycle, the
// logins and the change history. Shared by the staff screen (which names the
// partner) and the partner's own portal page (which is its own partner).
// What a user may do comes from the server's flags; the server enforces.

type Tab = 'team' | 'rules' | 'splits' | 'logins' | 'changes';

export function TeamWorkspace({ scope, meId, onChanged }: {
  scope: Scope;
  meId: number | null;
  /** Staff: tell the index its counts moved. */
  onChanged?: () => void;
}) {
  const scopeKey = scope.kind === 'staff' ? 'staff:' + scope.partnerId : 'portal';
  const client = useMemo(() => teamClient(scope),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [scopeKey]);
  const [overview, setOverview] = useState<Overview | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab>('team');
  const [modelOpen, setModelOpen] = useState(false);

  const load = useCallback(() => {
    client.overview()
      .then((o) => { setOverview(o); setError(null); })
      .catch((e) => setError(e instanceof ApiError ? e.message : 'Could not load the team.'));
  }, [client]);
  useEffect(() => { setOverview(null); setTab('team'); load(); }, [load]);

  const changed = useCallback(() => { load(); onChanged?.(); }, [load, onChanged]);

  if (error) {
    return (
      <div className="state state-error" role="alert">
        <div className="state-title">Could not load the team</div>
        <div className="state-text">{error}</div>
      </div>
    );
  }
  if (!overview) {
    return <div className="state" aria-busy="true"><div className="state-title">Loading the team...</div></div>;
  }

  const { setup, flags } = overview;
  const staff = scope.kind === 'staff';

  if (!setup) {
    return (
      <>
        <div className="state">
          <div className="state-title">Team split is not switched on for {overview.partner.name}</div>
          <div className="state-text">
            {staff
              ? 'A BeyondSure Admin picks the model first. Nothing is split until a rule is approved.'
              : 'BeyondSure switches this on for you. Ask your BeyondSure contact.'}
          </div>
          {staff && flags.can_admin ? (
            <button type="button" className="btn btn-primary ts-state-btn"
              onClick={() => setModelOpen(true)}>
              Switch it on
            </button>
          ) : null}
        </div>
        {modelOpen && staff ? (
          <ModelDialog overview={overview} partnerId={scope.partnerId}
            onClose={() => setModelOpen(false)}
            onSaved={(o) => { setOverview(o); setModelOpen(false); onChanged?.(); }} />
        ) : null}
      </>
    );
  }

  const segments = [
    { key: 'team', label: 'Team', count: overview.team_count },
    { key: 'rules', label: 'Rules', count: overview.rules_waiting || undefined },
    { key: 'splits', label: 'Split' },
    ...(staff ? [{ key: 'logins', label: 'Logins' }] : []),
    { key: 'changes', label: 'Changes' },
  ];

  return (
    <div className="ts-work">
      <div className="ts-work-head">
        <div>
          <div className="ts-work-title">{overview.partner.name}</div>
          <div className="ts-work-sub">
            <span className={'ts-pill ' + (setup.is_active ? 'ts-pill-ok' : 'ts-pill-none')}>
              {setup.split_model_label}{setup.is_active ? '' : ' (switched off)'}
            </span>
            <span>{overview.team_count} on the team</span>
            <span aria-hidden="true">{G.middot}</span>
            <span>{overview.rules_approved} approved {overview.rules_approved === 1 ? 'rule' : 'rules'}</span>
            <span aria-hidden="true">{G.middot}</span>
            <span>partner&apos;s stated share {pctLabel(setup.default_partner_share_pct)}%</span>
            {staff && flags.can_admin ? (
              <button type="button" className="ts-link" onClick={() => setModelOpen(true)}>
                Change
              </button>
            ) : null}
          </div>
        </div>
        <SegmentedFilter segments={segments} active={tab}
          onChange={(k) => setTab(k as Tab)} label="Team split view" segWidth={104} />
      </div>

      {!setup.is_active ? (
        <div className="ts-banner" role="status">
          <span className="ts-banner-glyph" aria-hidden="true">{G.doubleBar}</span>
          <div>
            <div className="ts-banner-title">Switched off: no rule is in force</div>
            <div className="ts-banner-text">
              The team and the rules are kept. A split run holds every policy until an Admin
              switches this back on.
            </div>
          </div>
        </div>
      ) : null}

      <div className="ts-pane" key={tab}>
        {tab === 'team' ? (
          <TeamPanel client={client} overview={overview} onChanged={changed} />
        ) : null}
        {tab === 'rules' ? (
          <RulesPanel client={client} overview={overview} meId={meId}
            staff={staff} onChanged={changed} />
        ) : null}
        {tab === 'splits' ? (
          <SplitsPanel client={client} overview={overview}
            partnerId={staff ? scope.partnerId : null} />
        ) : null}
        {tab === 'logins' && staff ? (
          <LoginsPanel partnerId={scope.partnerId} canAdmin={flags.can_admin} />
        ) : null}
        {tab === 'changes' ? <ChangesPanel client={client} /> : null}
      </div>

      {modelOpen && staff ? (
        <ModelDialog overview={overview} partnerId={scope.partnerId}
          onClose={() => setModelOpen(false)}
          onSaved={(o) => { setOverview(o); setModelOpen(false); onChanged?.(); }} />
      ) : null}
    </div>
  );
}

function ModelDialog({ overview, partnerId, onClose, onSaved }: {
  overview: Overview; partnerId: number;
  onClose: () => void; onSaved: (o: Overview) => void;
}) {
  const [model, setModel] = useState<string>(overview.setup?.split_model ?? 'GENERIC');
  const [share, setShare] = useState(pctLabel(overview.setup?.default_partner_share_pct ?? '30'));
  const [active, setActive] = useState(overview.setup?.is_active ?? true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const confirmRef = useRef<HTMLButtonElement>(null);

  async function save() {
    if (busy) return;
    setBusy(true); setError(null);
    try {
      onSaved(await staffTeam.setModel(partnerId, {
        split_model: model, default_partner_share_pct: share.trim(), is_active: active,
      }));
    } catch (e) {
      setError(e instanceof ApiError ? e.message : 'Could not save the model.');
      setBusy(false);
    }
  }

  return (
    <ModalShell title={'Split model for ' + overview.partner.name}
      intro="The model decides how rules are written. It moves no money: BeyondSure still pays the partner in full."
      busy={busy} busyLine="Saving..." error={error} onCancel={() => { if (!busy) onClose(); }}
      onConfirm={save} confirmLabel="Save" confirmRef={confirmRef}>
      <Field id="ts-model" label="Model">
        <select id="ts-model" className="md-input" value={model} disabled={busy}
          onChange={(e) => setModel(e.target.value)}>
          {overview.models.map((m) => <option key={m.value} value={m.value}>{m.label}</option>)}
        </select>
      </Field>
      <div className="ts-model-note">
        {model === 'XLNC'
          ? 'A rule for each insurer and product. A rule for all business covers the rest, if one is written.'
          : "One rule for all of the partner's business."}
      </div>
      <Field id="ts-share" label="Partner's stated share %"
        hint="Where a first rule starts. The rule itself decides the split.">
        <input id="ts-share" className="md-input md-num" value={share} inputMode="decimal"
          disabled={busy} onChange={(e) => setShare(e.target.value)} />
      </Field>
      <label className="ts-check">
        <input type="checkbox" checked={active} disabled={busy}
          onChange={(e) => setActive(e.target.checked)} />
        Switched on
      </label>
    </ModalShell>
  );
}
