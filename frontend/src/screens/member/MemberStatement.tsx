import { useEffect, useState } from 'react';
import { ApiError } from '../../api/client';
import { cycleLabelLong } from '../../lib/cycles';
import { dateLabel, formatMoney } from '../../lib/format';
import { G } from '../../lib/glyphs';
import { memberApi } from '../team-split/teamSplitClient';
import type { MemberOverview, MemberStatementPayload } from '../team-split/teamSplitClient';
import { pctLabel } from '../team-split/teamSplitLogic';

// HIER-1: what a team member sees. `own` = their own share, policy by
// policy. `team` = the people under them and those people's shares. Never a
// sibling's line, never a line above them, never the partner's own share -
// the server decides that (hier_split.member_statement), not this page.

const STATE_TONE: Record<string, string> = {
  ESTIMATED: 'ts-pill-none', FINAL: 'ts-pill-ok', REVERSAL: 'ts-pill-bad',
};

export function MemberStatement({ scope }: { scope: 'own' | 'team' }) {
  const [me, setMe] = useState<MemberOverview | null>(null);
  const [cycle, setCycle] = useState('');
  const [data, setData] = useState<MemberStatementPayload | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [downloadError, setDownloadError] = useState<string | null>(null);

  useEffect(() => {
    let live = true;
    memberApi.overview()
      .then((d) => { if (live) setMe(d); })
      .catch((e) => { if (live) setError(e instanceof ApiError ? e.message : 'Could not load your page.'); });
    return () => { live = false; };
  }, []);

  useEffect(() => {
    let live = true;
    setData(null);
    memberApi.statement(scope, cycle)
      .then((d) => { if (live) setData(d); })
      .catch((e) => { if (live) setError(e instanceof ApiError ? e.message : 'Could not load the statement.'); });
    return () => { live = false; };
  }, [scope, cycle]);

  async function download() {
    setDownloadError(null);
    try {
      await memberApi.download(scope, cycle);
    } catch (e) {
      setDownloadError(e instanceof ApiError ? e.message : 'Could not download the file.');
    }
  }

  if (error) {
    return (
      <div className="state state-error" role="alert">
        <div className="state-title">Could not load this page</div>
        <div className="state-text">{error}</div>
      </div>
    );
  }
  if (!me) {
    return <div className="state" aria-busy="true"><div className="state-title">Loading...</div></div>;
  }

  const totals = data?.totals;
  const own = scope === 'own';

  return (
    <div>
      <div className="pp-head">
        <div className="pp-head-title">{own ? 'My statement' : 'My team'}</div>
        <div className="ts-me">
          <span><strong>{me.member.name}</strong> {G.middot} code {me.member.code}</span>
          <span>Level {me.member.level ?? G.dash}</span>
          <span>Reports to {me.member.reports_to ?? G.dash}</span>
          {!me.member.active ? <span className="ts-pill ts-pill-hold">Not on the team now</span> : null}
        </div>
      </div>

      {!own ? (
        me.team.length === 0 ? (
          <div className="state">
            <div className="state-title">Nobody reports to you</div>
            <div className="state-text">When someone is placed under you, their shares show here.</div>
          </div>
        ) : (
          <div className="ts-card">
            <div className="ts-card-title">{me.team.length} under you</div>
            <div className="ts-shares">
              {me.team.map((t) => (
                <span key={t.code} className="ts-share">
                  <span className={'ts-dot ts-seg-' + Math.min(t.level, 5)} aria-hidden="true" />
                  <strong>{t.name}</strong> {t.code} {G.middot} level {t.level}
                </span>
              ))}
            </div>
          </div>
        )
      ) : null}

      {own || me.team.length > 0 ? (
        <>
          <div className="ts-toolbar">
            <label className="ts-inline">
              Month
              <select className="ts-input" value={cycle} onChange={(e) => setCycle(e.target.value)}>
                <option value="">All months</option>
                {me.cycles.map((c) => <option key={c} value={c}>{cycleLabelLong(c.slice(0, 7))}</option>)}
              </select>
            </label>
            <span className="ts-toolbar-gap" />
            <button type="button" className="btn btn-secondary"
              disabled={!data || data.rows.length === 0} onClick={() => void download()}>
              Download as Excel
            </button>
          </div>
          {downloadError ? <div className="ts-inline-error" role="alert">{downloadError}</div> : null}

          {!data || !totals ? (
            <div className="state" aria-busy="true"><div className="state-title">Loading...</div></div>
          ) : (
            <>
              <div className="ts-tiles">
                <div className="ts-tile">
                  <div className="ts-tile-value">{formatMoney(totals.total)}</div>
                  <div className="ts-tile-label">{own ? 'Your share' : 'Your team\'s share'}, {totals.policies} {totals.policies === 1 ? 'policy' : 'policies'}</div>
                </div>
                <div className="ts-tile">
                  <div className="ts-tile-value">{formatMoney(totals.final)}</div>
                  <div className="ts-tile-label">Final</div>
                </div>
                <div className="ts-tile">
                  <div className="ts-tile-value">{formatMoney(totals.estimated)}</div>
                  <div className="ts-tile-label">Estimated, can still change</div>
                </div>
                <div className={'ts-tile' + (totals.reversed !== '0' && totals.reversed !== '0.00' ? ' ts-tile-hold' : '')}>
                  <div className="ts-tile-value">{formatMoney(totals.reversed)}</div>
                  <div className="ts-tile-label">Taken back on cancelled policies</div>
                </div>
              </div>

              {data.rows.length === 0 ? (
                <div className="state">
                  <div className="state-title">Nothing to show{cycle ? ' for this month' : ' yet'}</div>
                  <div className="state-text">
                    A policy shows here once its commission is worked out and split. A policy
                    that is on hold shows nothing until it is cleared.
                  </div>
                </div>
              ) : (
                <div className="ts-table-wrap">
                  <table className="ts-table">
                    <thead>
                      <tr>
                        <th>Month</th><th>Policy</th><th>Insurer</th><th>Product</th><th>Issued</th>
                        {own ? null : <th>Whose share</th>}
                        <th className="ts-num">Share</th><th className="ts-num">Amount</th><th>Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.rows.map((r, i) => (
                        <tr key={r.policy_no + r.cycle + r.member.code + i}
                          className={'ts-row' + (r.state === 'REVERSAL' ? ' ts-row-bad' : '')}>
                          <td className="ts-nowrap">{cycleLabelLong(r.cycle.slice(0, 7))}</td>
                          <td><code>{r.policy_no}</code></td>
                          <td>{r.insurer}</td>
                          <td>{r.product_label}</td>
                          <td className="ts-nowrap">{r.issue_date ? dateLabel(r.issue_date) : G.dash}</td>
                          {own ? null : <td>{r.member.name} ({r.member.code})</td>}
                          <td className="ts-num">{pctLabel(r.share_pct)}%</td>
                          <td className="ts-num ts-strong">{formatMoney(r.amount)}</td>
                          <td><span className={'ts-pill ' + STATE_TONE[r.state]}>{r.state_label}</span></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </>
          )}
        </>
      ) : null}
    </div>
  );
}
