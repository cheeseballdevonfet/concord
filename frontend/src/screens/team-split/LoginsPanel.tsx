import { useCallback, useEffect, useRef, useState } from 'react';
import { ApiError } from '../../api/client';
import { ModalShell } from '../../components/ModalShell';
import { dateTimeShort } from '../../lib/format';
import { G } from '../../lib/glyphs';
import { staffTeam } from './teamSplitClient';
import type { FreshLogin, LoginRow, LoginsPayload } from './teamSplitClient';

// Member logins (staff only; an Admin makes them). A login shows a member
// their own lines and the lines of the people under them - figures leaving
// BeyondSure - so making one is a deliberate, audited act. A password is
// shown ONCE, when it is made; Concord keeps only its hash.

type Confirm =
  | { kind: 'make'; count: number }
  | { kind: 'password'; row: LoginRow }
  | { kind: 'switch'; row: LoginRow };

export function LoginsPanel({ partnerId, canAdmin }: { partnerId: number; canAdmin: boolean }) {
  const [rows, setRows] = useState<LoginRow[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [confirm, setConfirm] = useState<Confirm | null>(null);
  const [busy, setBusy] = useState(false);
  const [actError, setActError] = useState<string | null>(null);
  const [fresh, setFresh] = useState<FreshLogin[]>([]);
  const [skipped, setSkipped] = useState<string[]>([]);
  const [copied, setCopied] = useState(false);
  const confirmRef = useRef<HTMLButtonElement>(null);

  const load = useCallback(() => {
    staffTeam.logins(partnerId)
      .then((d) => { setRows(d.rows); setError(null); })
      .catch((e) => setError(e instanceof ApiError ? e.message : 'Could not load the logins.'));
  }, [partnerId]);
  useEffect(() => { load(); }, [load]);

  async function run() {
    if (!confirm || busy) return;
    setBusy(true); setActError(null);
    try {
      let d: LoginsPayload;
      if (confirm.kind === 'make') {
        d = await staffTeam.loginAction(partnerId, { action: 'make' });
      } else if (confirm.kind === 'password') {
        d = await staffTeam.loginAction(partnerId,
          { action: 'new_password', member_id: confirm.row.member_id });
      } else {
        d = await staffTeam.loginAction(partnerId, {
          action: 'switch', member_id: confirm.row.member_id,
          is_active: !confirm.row.login_active,
        });
      }
      setRows(d.rows);
      if (d.made && d.made.length > 0) { setFresh(d.made); setCopied(false); }
      setSkipped((d.skipped ?? []).map((s) => (s.code ? s.code + ': ' : '') + s.reason));
      setConfirm(null);
    } catch (e) {
      setActError(e instanceof ApiError ? e.message : 'Could not do that.');
    } finally { setBusy(false); }
  }

  async function copyAll() {
    const text = ['Code\tName\tUsername\tPassword',
      ...fresh.map((f) => [f.code, f.name, f.username, f.password].join('\t'))].join('\n');
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
    } catch {
      setCopied(false);
    }
  }

  if (error) {
    return (
      <div className="state state-error" role="alert">
        <div className="state-title">Could not load the logins</div>
        <div className="state-text">{error}</div>
      </div>
    );
  }
  if (!rows) {
    return <div className="state" aria-busy="true"><div className="state-title">Loading the logins...</div></div>;
  }

  const without = rows.filter((r) => r.active_member && r.username === null).length;

  return (
    <div>
      {fresh.length > 0 ? (
        <div className="ts-card ts-fresh" role="status">
          <div className="ts-fresh-title">
            <span aria-hidden="true">{G.check}</span>
            {fresh.length === 1 ? ' Password made for ' + fresh[0].name : ' ' + fresh.length + ' logins made'}.
            Copy {fresh.length === 1 ? 'it' : 'them'} now.
          </div>
          <div className="ts-fresh-text">
            This is the only time {fresh.length === 1 ? 'it is' : 'they are'} shown. Concord keeps a hash, not
            the password. Hand each one to its person directly.
          </div>
          <div className="ts-table-wrap ts-fresh-rows mp-scroll">
            <table className="ts-table ts-table-plain">
              <thead><tr><th>Code</th><th>Name</th><th>Username</th><th>Password</th></tr></thead>
              <tbody>
                {fresh.map((f) => (
                  <tr key={f.username}>
                    <td><code>{f.code}</code></td><td>{f.name}</td>
                    <td><code>{f.username}</code></td><td><code className="ts-secret">{f.password}</code></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="ts-fresh-actions">
            <button type="button" className="btn btn-primary" onClick={() => void copyAll()}>
              {copied ? 'Copied' : fresh.length === 1 ? 'Copy' : 'Copy all (pastes into Excel)'}
            </button>
            <button type="button" className="btn btn-secondary" onClick={() => setFresh([])}>
              I have saved {fresh.length === 1 ? 'it' : 'them'}
            </button>
          </div>
        </div>
      ) : null}
      {skipped.length > 0 ? (
        <div className="ts-inline-error" role="alert">Not made: {skipped.join(' ; ')}</div>
      ) : null}

      <div className="ts-toolbar">
        <div className="ts-toolbar-note">
          A member signs in on the same page as everyone else and sees only their own lines and
          the lines of the people under them.
        </div>
        <span className="ts-toolbar-gap" />
        {canAdmin ? (
          <button type="button" className="btn btn-primary" disabled={without === 0}
            onClick={() => { setActError(null); setConfirm({ kind: 'make', count: without }); }}>
            {without === 0 ? 'Everyone has a login' : 'Make ' + without + (without === 1 ? ' login' : ' logins')}
          </button>
        ) : null}
      </div>

      {rows.length === 0 ? (
        <div className="state">
          <div className="state-title">Nobody on the team yet</div>
          <div className="state-text">Add the team first. Logins are made from the team list.</div>
        </div>
      ) : (
        <div className="ts-table-wrap">
          <table className="ts-table">
            <thead>
              <tr><th>Member</th><th>Code</th><th className="ts-num">Level</th><th>Username</th>
                <th>Login</th><th>Last signed in</th><th /></tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.member_id} className={'ts-row' + (r.active_member ? '' : ' ts-row-off')}>
                  <td>{r.name}</td>
                  <td><code>{r.code}</code></td>
                  <td className="ts-num">{r.level ?? G.dash}</td>
                  <td>{r.username ? <code>{r.username}</code> : G.dash}</td>
                  <td>
                    {r.username === null ? (
                      <span className="ts-pill ts-pill-none">No login</span>
                    ) : (
                      <span className={'ts-pill ' + (r.login_active ? 'ts-pill-ok' : 'ts-pill-bad')}>
                        {r.login_active ? 'On' : 'Switched off'}
                      </span>
                    )}
                    {r.username !== null && !r.active_member ? (
                      <span className="ts-pill ts-pill-hold ts-pill-gap">Not on the team now</span>
                    ) : null}
                  </td>
                  <td>{r.last_login ? dateTimeShort(r.last_login) : (r.username ? 'Never' : G.dash)}</td>
                  <td className="ts-actions">
                    {canAdmin && r.username !== null ? (
                      <>
                        <button type="button" className="ts-link"
                          onClick={() => { setActError(null); setConfirm({ kind: 'password', row: r }); }}>
                          New password
                        </button>
                        <button type="button" className={'ts-link' + (r.login_active ? ' ts-link-bad' : '')}
                          onClick={() => { setActError(null); setConfirm({ kind: 'switch', row: r }); }}>
                          {r.login_active ? 'Switch off' : 'Switch on'}
                        </button>
                      </>
                    ) : null}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {confirm ? (
        <ModalShell
          title={confirm.kind === 'make'
            ? 'Make ' + confirm.count + (confirm.count === 1 ? ' login?' : ' logins?')
            : confirm.kind === 'password'
              ? 'New password for ' + confirm.row.name + '?'
              : (confirm.row.login_active ? 'Switch off' : 'Switch on') + ' the login of ' + confirm.row.name + '?'}
          intro={confirm.kind === 'make'
            ? 'One for each active member without one. Each can then see their own share figures and those of the people under them. The passwords are shown once.'
            : confirm.kind === 'password'
              ? 'The old password stops working at once. The new one is shown once.'
              : confirm.row.login_active
                ? 'They can no longer sign in. Their place on the team and their share are not affected.'
                : 'They can sign in again with the password they had.'}
          busy={busy} busyLine="Working..." error={actError}
          onCancel={() => { if (!busy) setConfirm(null); }} onConfirm={() => void run()}
          confirmLabel={confirm.kind === 'make' ? 'Make logins'
            : confirm.kind === 'password' ? 'Make new password'
              : confirm.row.login_active ? 'Switch off' : 'Switch on'}
          confirmRef={confirmRef}>
          <p className="ts-faint">Recorded in the audit log, without the password.</p>
        </ModalShell>
      ) : null}
    </div>
  );
}
