import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { ApiError } from '../../api/client';
import { ModalShell, Field } from '../../components/ModalShell';
import { dateLabel } from '../../lib/format';
import { G } from '../../lib/glyphs';
import type {
  Overview, Placement, TeamClient, TeamRow, UploadResult,
} from './teamSplitClient';
import { matchesMember, todayIso, treeOrder } from './teamSplitLogic';

// The team: who is on it, who each one reports to, at what level, since
// when. Every change is dated - a move never rewrites the past, so an old
// policy still reads the chain it was sold under.

type Dialog =
  | { kind: 'add' }
  | { kind: 'move'; row: TeamRow }
  | { kind: 'off'; row: TeamRow }
  | { kind: 'edit'; row: TeamRow }
  | { kind: 'history'; row: TeamRow }
  | { kind: 'upload' };

// Two no-break spaces a level: a select option cannot be padded with CSS.
const INDENT = String.fromCharCode(160, 160);

const ACTION_WORDS: Record<string, string> = {
  NEW: 'New', MOVED: 'Moved', BACK: 'Back on', DETAILS: 'Details', SAME: 'No change',
};

export function TeamPanel({ client, overview, onChanged }: {
  client: TeamClient; overview: Overview; onChanged: () => void;
}) {
  const [rows, setRows] = useState<TeamRow[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState('');
  const [dialog, setDialog] = useState<Dialog | null>(null);
  const [flash, setFlash] = useState<string | null>(null);
  const [downloadError, setDownloadError] = useState<string | null>(null);
  const canManage = overview.flags.can_manage;

  const load = useCallback(() => {
    client.team()
      .then((d) => { setRows(d.rows); setError(null); })
      .catch((e) => setError(e instanceof ApiError ? e.message : 'Could not load the team.'));
  }, [client]);
  useEffect(() => { load(); }, [load]);

  const tree = useMemo(() => (rows ? treeOrder(rows) : []), [rows]);
  const shown = useMemo(() => tree.filter((r) => matchesMember(r, query)), [tree, query]);
  const searching = query.trim() !== '';

  function done(next: TeamRow[] | null, words: string) {
    if (next) setRows(next); else load();
    setDialog(null); setFlash(words); onChanged();
  }

  async function download(what: 'team' | 'template') {
    setDownloadError(null);
    try {
      if (what === 'team') await client.download('team'); else await client.template();
    } catch (e) {
      setDownloadError(e instanceof ApiError ? e.message : 'Could not download the file.');
    }
  }

  if (error) {
    return (
      <div className="state state-error" role="alert">
        <div className="state-title">Could not load the team</div>
        <div className="state-text">{error}</div>
      </div>
    );
  }
  if (!rows) {
    return <div className="state" aria-busy="true"><div className="state-title">Loading the team...</div></div>;
  }

  return (
    <div>
      <div className="ts-toolbar">
        <input className="ts-input ts-search" value={query} placeholder="Find a code or a name"
          aria-label="Find a member" onChange={(e) => setQuery(e.target.value)} />
        <span className="ts-toolbar-gap" />
        <button type="button" className="btn btn-secondary" onClick={() => void download('template')}>
          Empty template
        </button>
        <button type="button" className="btn btn-secondary" disabled={rows.length === 0}
          onClick={() => void download('team')}>
          Download team
        </button>
        {canManage ? (
          <>
            <button type="button" className="btn btn-secondary"
              onClick={() => { setFlash(null); setDialog({ kind: 'upload' }); }}>
              Upload team list
            </button>
            <button type="button" className="btn btn-primary"
              onClick={() => { setFlash(null); setDialog({ kind: 'add' }); }}>
              Add member
            </button>
          </>
        ) : null}
      </div>
      {flash ? <div className="ts-flash" role="status"><span aria-hidden="true">{G.check}</span> {flash}</div> : null}
      {downloadError ? <div className="ts-inline-error" role="alert">{downloadError}</div> : null}

      {rows.length === 0 ? (
        <div className="state">
          <div className="state-title">Nobody on the team yet</div>
          <div className="state-text">
            Upload the team list as an Excel, or add the top person first and build down.
            Each row needs a code, a name and the code of who they report to.
          </div>
        </div>
      ) : shown.length === 0 ? (
        <div className="state">
          <div className="state-title">Nobody matches {G.quoteL}{query.trim()}{G.quoteR}</div>
        </div>
      ) : (
        <div className="ts-table-wrap">
          <table className="ts-table">
            <thead>
              <tr>
                <th>Member</th><th>Code</th><th className="ts-num">Level</th>
                <th>Reports to</th><th>Designation</th><th>Since</th><th>Status</th><th />
              </tr>
            </thead>
            <tbody>
              {shown.map((r) => (
                <tr key={r.id} className={r.active ? 'ts-row' : 'ts-row ts-row-off'}>
                  <td>
                    <span className="ts-tree" style={{ paddingLeft: searching ? 0 : r.depth * 18 }}>
                      {!searching && r.depth > 0 ? <span className="ts-tree-elbow" aria-hidden="true" /> : null}
                      <span className="ts-member-name">{r.name}</span>
                      {r.reports > 0 ? <span className="ts-count-chip">{r.reports} under</span> : null}
                    </span>
                  </td>
                  <td><code>{r.code}</code></td>
                  <td className="ts-num">{r.level ?? G.dash}</td>
                  <td>{r.active ? (r.parent_name ? r.parent_name + ' (' + r.parent_code + ')' : 'The partner') : G.dash}</td>
                  <td>{r.designation || G.dash}</td>
                  <td>{r.since ? dateLabel(r.since) : G.dash}</td>
                  <td>
                    <span className={'ts-pill ' + (r.active ? 'ts-pill-ok' : 'ts-pill-none')}>
                      {r.active ? 'Active' : 'Switched off' + (r.ended ? ' ' + dateLabel(r.ended) : '')}
                    </span>
                  </td>
                  <td className="ts-actions">
                    <button type="button" className="ts-link" onClick={() => setDialog({ kind: 'history', row: r })}>
                      History
                    </button>
                    {canManage ? (
                      <>
                        <button type="button" className="ts-link" onClick={() => setDialog({ kind: 'edit', row: r })}>
                          Details
                        </button>
                        <button type="button" className="ts-link" onClick={() => setDialog({ kind: 'move', row: r })}>
                          {r.active ? 'Move' : 'Switch on'}
                        </button>
                        {r.active ? (
                          <button type="button" className="ts-link ts-link-bad"
                            onClick={() => setDialog({ kind: 'off', row: r })}>
                            Switch off
                          </button>
                        ) : null}
                      </>
                    ) : null}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {dialog?.kind === 'add' || dialog?.kind === 'move' ? (
        <PlaceDialog client={client} rows={rows} maxLevel={overview.max_level}
          row={dialog.kind === 'move' ? dialog.row : null}
          onClose={() => setDialog(null)}
          onDone={(next, words) => done(next, words)} />
      ) : null}
      {dialog?.kind === 'off' ? (
        <OffDialog client={client} row={dialog.row} onClose={() => setDialog(null)}
          onDone={(next) => done(next, dialog.row.name + ' is switched off.')} />
      ) : null}
      {dialog?.kind === 'edit' ? (
        <EditDialog client={client} row={dialog.row} onClose={() => setDialog(null)}
          onDone={(next) => done(next, 'Details saved for ' + dialog.row.code + '.')} />
      ) : null}
      {dialog?.kind === 'history' ? (
        <HistoryDialog client={client} row={dialog.row} onClose={() => setDialog(null)} />
      ) : null}
      {dialog?.kind === 'upload' ? (
        <UploadDialog client={client} onClose={() => setDialog(null)}
          onDone={(n) => done(null, n + (n === 1 ? ' change' : ' changes') + ' saved from the upload.')} />
      ) : null}
    </div>
  );
}

function useAct() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const confirmRef = useRef<HTMLButtonElement>(null);
  /** `stay`: the dialog stays open after a success (a check, not a save). */
  async function act<T>(call: () => Promise<T>, then: (value: T) => void, fallback: string,
    stay = false) {
    if (busy) return;
    setBusy(true); setError(null);
    try {
      then(await call());
      if (stay) setBusy(false);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : fallback);
      setBusy(false);
    }
  }
  return { busy, error, confirmRef, act };
}

/** Add a member, or move / switch back on an existing one. */
function PlaceDialog({ client, rows, row, maxLevel, onClose, onDone }: {
  client: TeamClient; rows: TeamRow[]; row: TeamRow | null; maxLevel: number;
  onClose: () => void; onDone: (rows: TeamRow[], words: string) => void;
}) {
  const { busy, error, confirmRef, act } = useAct();
  const [code, setCode] = useState('');
  const [name, setName] = useState('');
  const [parent, setParent] = useState(row?.parent_code ?? '');
  const [level, setLevel] = useState(row?.level ? String(row.level) : '');
  const [from, setFrom] = useState(todayIso());
  const [designation, setDesignation] = useState('');
  const [email, setEmail] = useState('');
  const [mobile, setMobile] = useState('');
  const parents = useMemo(
    () => treeOrder(rows).filter((r) => r.active && r.code !== row?.code), [rows, row]);

  function pickParent(next: string) {
    setParent(next);
    const p = rows.find((r) => r.code === next);
    // Suggest the level right below the parent; the user may set it deeper.
    setLevel(next === '' ? '1' : p?.level ? String(p.level + 1) : level);
  }

  const levelNo = /^\d+$/.test(level.trim()) ? Number(level) : null;
  const ready = levelNo !== null && from !== '' && (row !== null || (code.trim() !== '' && name.trim() !== ''));

  function save() {
    if (row) {
      void act(() => client.memberAction(row.id, {
        action: 'move', parent_code: parent, level: levelNo, effective_from: from,
      }), (d) => onDone(d.rows, row.name + (row.active ? ' moved' : ' is back on the team') + ' from ' + dateLabel(from) + '.'),
      'Could not move the member.');
    } else {
      void act(() => client.addMember({
        code, name, parent_code: parent, level: levelNo, effective_from: from,
        designation, email, mobile,
      }), (d) => onDone(d.rows, name.trim() + ' added.'), 'Could not add the member.');
    }
  }

  return (
    <ModalShell wide
      title={row ? (row.active ? 'Move ' : 'Switch on ') + row.name : 'Add a member'}
      sub={row ? <span className="mono">{row.code}</span> : undefined}
      intro={row
        ? 'The move starts on the date you give. Policies issued before it keep the old chain.'
        : 'The code is what the policy file carries for a sale by this person.'}
      busy={busy} busyLine="Saving..." error={error} disabled={!ready}
      onCancel={() => { if (!busy) onClose(); }} onConfirm={save}
      confirmLabel={row ? 'Save the move' : 'Add member'} confirmRef={confirmRef}>
      {row ? null : (
        <div className="md-grid">
          <Field id="ts-code" label="Code" tag="REQUIRED">
            <input id="ts-code" className="md-input mono" value={code} maxLength={60}
              disabled={busy} onChange={(e) => setCode(e.target.value)} />
          </Field>
          <Field id="ts-name" label="Name" tag="REQUIRED">
            <input id="ts-name" className="md-input" value={name} maxLength={200}
              disabled={busy} onChange={(e) => setName(e.target.value)} />
          </Field>
        </div>
      )}
      <div className="md-grid">
        <Field id="ts-parent" label="Reports to">
          <select id="ts-parent" className="md-input" value={parent} disabled={busy}
            onChange={(e) => pickParent(e.target.value)}>
            <option value="">The partner (top of the team)</option>
            {parents.map((p) => (
              <option key={p.id} value={p.code}>
                {INDENT.repeat(p.depth)}{p.name} ({p.code}) {G.middot} level {p.level}
              </option>
            ))}
          </select>
        </Field>
        <Field id="ts-level" label="Level" tag={'1 TO ' + maxLevel}
          hint="Must be below the level of who they report to.">
          <input id="ts-level" className="md-input md-num" value={level} inputMode="numeric"
            disabled={busy} onChange={(e) => setLevel(e.target.value)} />
        </Field>
      </div>
      <Field id="ts-from" label="From" hint="The first day this holds.">
        <input id="ts-from" type="date" className="md-input" value={from} disabled={busy}
          onChange={(e) => setFrom(e.target.value)} />
      </Field>
      {row ? null : (
        <>
          <Field id="ts-desig" label="Designation">
            <input id="ts-desig" className="md-input" value={designation} maxLength={100}
              disabled={busy} onChange={(e) => setDesignation(e.target.value)} />
          </Field>
          <div className="md-grid">
            <Field id="ts-email" label="Email">
              <input id="ts-email" className="md-input" value={email} maxLength={254}
                disabled={busy} onChange={(e) => setEmail(e.target.value)} />
            </Field>
            <Field id="ts-mobile" label="Mobile">
              <input id="ts-mobile" className="md-input" value={mobile} maxLength={20}
                disabled={busy} onChange={(e) => setMobile(e.target.value)} />
            </Field>
          </div>
        </>
      )}
    </ModalShell>
  );
}

function OffDialog({ client, row, onClose, onDone }: {
  client: TeamClient; row: TeamRow; onClose: () => void; onDone: (rows: TeamRow[]) => void;
}) {
  const { busy, error, confirmRef, act } = useAct();
  const [from, setFrom] = useState(todayIso());
  return (
    <ModalShell title={'Switch off ' + row.name + '?'}
      sub={<span className="mono">{row.code}</span>}
      intro="From this date their code no longer takes a share. Policies issued before it are untouched. They can be switched back on later."
      busy={busy} busyLine="Saving..." error={error} disabled={from === ''}
      onCancel={() => { if (!busy) onClose(); }}
      onConfirm={() => void act(
        () => client.memberAction(row.id, { action: 'deactivate', effective_from: from }),
        (d) => onDone(d.rows), 'Could not switch the member off.')}
      confirmLabel="Switch off" confirmRef={confirmRef}>
      {row.reports > 0 ? (
        <div className="md-consequence">
          <span aria-hidden="true">{G.doubleBar}</span>
          <div>
            <strong>{row.reports} {row.reports === 1 ? 'person reports' : 'people report'} to {row.name}</strong>
            Move them first. Nobody is left without someone above them.
          </div>
        </div>
      ) : null}
      <Field id="ts-off-from" label="From">
        <input id="ts-off-from" type="date" className="md-input" value={from} disabled={busy}
          onChange={(e) => setFrom(e.target.value)} />
      </Field>
    </ModalShell>
  );
}

function EditDialog({ client, row, onClose, onDone }: {
  client: TeamClient; row: TeamRow; onClose: () => void; onDone: (rows: TeamRow[]) => void;
}) {
  const { busy, error, confirmRef, act } = useAct();
  const [name, setName] = useState(row.name);
  const [designation, setDesignation] = useState(row.designation);
  const [email, setEmail] = useState(row.email);
  const [mobile, setMobile] = useState(row.mobile);
  return (
    <ModalShell title={'Details of ' + row.code}
      intro="The code never changes: policies are matched on it."
      busy={busy} busyLine="Saving..." error={error} disabled={name.trim() === ''}
      onCancel={() => { if (!busy) onClose(); }}
      onConfirm={() => void act(
        () => client.memberAction(row.id, { action: 'edit', name, designation, email, mobile }),
        (d) => onDone(d.rows), 'Could not save the details.')}
      confirmLabel="Save" confirmRef={confirmRef}>
      <Field id="ts-e-name" label="Name" tag="REQUIRED">
        <input id="ts-e-name" className="md-input" value={name} maxLength={200} disabled={busy}
          onChange={(e) => setName(e.target.value)} />
      </Field>
      <Field id="ts-e-desig" label="Designation">
        <input id="ts-e-desig" className="md-input" value={designation} maxLength={100} disabled={busy}
          onChange={(e) => setDesignation(e.target.value)} />
      </Field>
      <div className="md-grid">
        <Field id="ts-e-email" label="Email">
          <input id="ts-e-email" className="md-input" value={email} maxLength={254} disabled={busy}
            onChange={(e) => setEmail(e.target.value)} />
        </Field>
        <Field id="ts-e-mobile" label="Mobile">
          <input id="ts-e-mobile" className="md-input" value={mobile} maxLength={20} disabled={busy}
            onChange={(e) => setMobile(e.target.value)} />
        </Field>
      </div>
    </ModalShell>
  );
}

function HistoryDialog({ client, row, onClose }: {
  client: TeamClient; row: TeamRow; onClose: () => void;
}) {
  const [items, setItems] = useState<Placement[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const confirmRef = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    client.memberHistory(row.id)
      .then((d) => setItems(d.history))
      .catch((e) => setError(e instanceof ApiError ? e.message : 'Could not load the history.'));
  }, [client, row.id]);
  let body: ReactNode = <p className="ts-faint">Loading...</p>;
  if (items) {
    body = (
      <table className="ts-table ts-table-plain">
        <thead><tr><th>From</th><th>Until</th><th>Reports to</th><th className="ts-num">Level</th></tr></thead>
        <tbody>
          {items.map((p) => (
            <tr key={p.effective_from}>
              <td>{dateLabel(p.effective_from)}</td>
              <td>{p.effective_to ? dateLabel(p.effective_to) : 'Now'}</td>
              <td>{p.parent ?? 'The partner'}</td>
              <td className="ts-num">{p.level}</td>
            </tr>
          ))}
        </tbody>
      </table>
    );
  }
  return (
    <ModalShell wide title={'Where ' + row.name + ' has sat'}
      sub={<span className="mono">{row.code}</span>}
      intro="A policy reads the row that covers its issue date. A gap between rows means switched off."
      busy={false} busyLine="" error={error} onCancel={onClose} onConfirm={onClose}
      confirmLabel="Done" cancelLabel="Close" confirmRef={confirmRef}>
      {body}
    </ModalShell>
  );
}

function UploadDialog({ client, onClose, onDone }: {
  client: TeamClient; onClose: () => void; onDone: (changes: number) => void;
}) {
  const { busy, error, confirmRef, act } = useAct();
  const [file, setFile] = useState<File | null>(null);
  const [from, setFrom] = useState(todayIso());
  const [result, setResult] = useState<UploadResult | null>(null);

  const changes = result
    ? (result.counts.NEW ?? 0) + (result.counts.MOVED ?? 0) + (result.counts.BACK ?? 0)
      + (result.counts.DETAILS ?? 0)
    : 0;
  const bad = result ? result.rows.filter((r) => r.errors.length > 0) : [];
  const canSave = result !== null && result.ok && changes > 0;

  function run() {
    if (!file) return;
    if (canSave) {
      void act(() => client.upload(file, from, true), () => onDone(changes),
        'Could not save the upload.');
    } else {
      void act(() => client.upload(file, from, false),
        (r) => setResult(r), 'Could not read the file.', true);
    }
  }

  return (
    <ModalShell wide className="ts-upload"
      title="Upload the team list"
      intro="An Excel with a header row: Code, Name, Parent Code, and Level if you have it. Checked first; nothing is saved until every row is clean. Members missing from the file are left as they are."
      busy={busy} busyLine={canSave ? 'Saving...' : 'Checking the file...'} error={error}
      disabled={!file || from === '' || (result !== null && !canSave)}
      onCancel={() => { if (!busy) onClose(); }} onConfirm={run}
      confirmLabel={canSave ? 'Save ' + changes + (changes === 1 ? ' change' : ' changes') : 'Check the file'}
      confirmRef={confirmRef}>
      <div className="md-grid">
        <Field id="ts-up-file" label="Team Excel" tag=".XLSX">
          <input id="ts-up-file" type="file" className="md-input" accept=".xlsx,.xlsm"
            onChange={(e) => { setFile(e.target.files?.[0] ?? null); setResult(null); }} />
        </Field>
        <Field id="ts-up-from" label="From" hint="The first day the new places hold.">
          <input id="ts-up-from" type="date" className="md-input" value={from}
            onChange={(e) => { setFrom(e.target.value); setResult(null); }} />
        </Field>
      </div>
      {result ? (
        <div className="ts-upload-result" role="status">
          <div className={'ts-upload-verdict ' + (result.ok ? 'is-ok' : 'is-bad')}>
            <span aria-hidden="true">{result.ok ? G.check : G.doubleBar}</span>
            {result.ok
              ? (changes === 0
                ? 'Every row already matches the team. Nothing to save.'
                : 'Every row is clean.')
              : bad.length + (bad.length === 1 ? ' row needs' : ' rows need') + ' fixing. Nothing was saved.'}
          </div>
          <div className="ts-upload-counts">
            {(['NEW', 'MOVED', 'BACK', 'DETAILS', 'SAME'] as const).map((k) => (
              <span key={k} className="ts-count-chip">{ACTION_WORDS[k]} {result.counts[k] ?? 0}</span>
            ))}
            <span className="ts-count-chip">Not in the file {result.not_in_file}</span>
          </div>
          {bad.length > 0 ? (
            <div className="ts-table-wrap ts-upload-rows mp-scroll">
              <table className="ts-table ts-table-plain">
                <thead><tr><th className="ts-num">Row</th><th>Code</th><th>Name</th><th>What is wrong</th></tr></thead>
                <tbody>
                  {bad.slice(0, 200).map((r) => (
                    <tr key={r.row_no} className="ts-row-hold">
                      <td className="ts-num">{r.row_no}</td>
                      <td><code>{r.code || G.dash}</code></td>
                      <td>{r.name || G.dash}</td>
                      <td>{r.errors.join(' ')}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {bad.length > 200 ? <p className="ts-faint">Showing the first 200 of {bad.length}.</p> : null}
            </div>
          ) : null}
        </div>
      ) : null}
    </ModalShell>
  );
}
