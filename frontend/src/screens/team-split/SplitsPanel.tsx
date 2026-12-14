import { Fragment, useCallback, useEffect, useRef, useState } from 'react';
import { ApiError } from '../../api/client';
import { ModalShell } from '../../components/ModalShell';
import { cycleLabelLong } from '../../lib/cycles';
import { dateLabel, formatMoney } from '../../lib/format';
import { G } from '../../lib/glyphs';
import { SegmentedFilter } from '../rate-grids/SegmentedFilter';
import { staffTeam } from './teamSplitClient';
import type {
  Overview, RunCounts, SplitRow, SplitsPayload, TeamClient,
} from './teamSplitClient';
import { levelName, pctLabel } from './teamSplitLogic';

// One cycle's split: what the partner keeps and what its team gets, policy
// by policy. A figure here is the working behind what the PARTNER owes its
// team - BeyondSure pays the partner in full either way. A policy the split
// cannot read is HELD with its reason, never guessed.

const STATUS_TONE: Record<string, string> = {
  ESTIMATED: 'ts-pill-none', FINAL: 'ts-pill-ok', HOLD: 'ts-pill-hold',
  CANCELLED: 'ts-pill-none', REVERSED: 'ts-pill-bad',
};

type View = 'policies' | 'people';

export function SplitsPanel({ client, overview, partnerId }: {
  client: TeamClient; overview: Overview;
  /** Staff only: the partner whose split may be worked out from here. */
  partnerId: number | null;
}) {
  const [cycle, setCycle] = useState(overview.cycles[0] ?? '');
  const [status, setStatus] = useState('');
  const [view, setView] = useState<View>('policies');
  const [data, setData] = useState<SplitsPayload | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [open, setOpen] = useState<number | null>(null);
  const [runOpen, setRunOpen] = useState(false);
  const [ran, setRan] = useState<RunCounts | null>(null);
  const [downloadError, setDownloadError] = useState<string | null>(null);

  const load = useCallback(() => {
    if (!cycle) return;
    client.splits(cycle, status)
      .then((d) => { setData(d); setError(null); })
      .catch((e) => setError(e instanceof ApiError ? e.message : 'Could not load the split.'));
  }, [client, cycle, status]);
  useEffect(() => { setData(null); setOpen(null); load(); }, [load]);

  async function download(slug: 'splits' | 'statement') {
    setDownloadError(null);
    try {
      await client.download(slug, cycle);
    } catch (e) {
      setDownloadError(e instanceof ApiError ? e.message : 'Could not download the file.');
    }
  }

  if (overview.cycles.length === 0) {
    return (
      <div className="state">
        <div className="state-title">No business for this partner yet</div>
        <div className="state-text">A cycle appears here once its policy file is loaded.</div>
      </div>
    );
  }
  if (error) {
    return (
      <div className="state state-error" role="alert">
        <div className="state-title">Could not load the split</div>
        <div className="state-text">{error}</div>
      </div>
    );
  }

  const s = data?.summary;
  const count = (key: string) => s?.by_status.find((b) => b.status === key)?.count ?? 0;
  const segments = [
    { key: '', label: 'All' },
    ...(s?.by_status ?? []).filter((b) => b.count > 0 || b.status === 'HOLD')
      .map((b) => ({ key: b.status as string, label: b.label, count: b.count })),
  ];

  return (
    <div>
      <div className="ts-toolbar">
        <label className="ts-inline">
          Cycle
          <select className="ts-input" value={cycle} onChange={(e) => { setRan(null); setCycle(e.target.value); }}>
            {overview.cycles.map((c) => <option key={c} value={c}>{cycleLabelLong(c.slice(0, 7))}</option>)}
          </select>
        </label>
        <SegmentedFilter segments={[{ key: 'policies', label: 'By policy' }, { key: 'people', label: 'By person' }]}
          active={view} onChange={(k) => setView(k as View)} label="Split view" segWidth={96} />
        <span className="ts-toolbar-gap" />
        <button type="button" className="btn btn-secondary" disabled={!data || data.rows.length === 0}
          onClick={() => void download(view === 'people' ? 'statement' : 'splits')}>
          Download {view === 'people' ? 'statement' : 'split'}
        </button>
        {partnerId !== null && data?.can_run ? (
          <button type="button" className="btn btn-primary" onClick={() => setRunOpen(true)}>
            Work out the split
          </button>
        ) : null}
      </div>
      {downloadError ? <div className="ts-inline-error" role="alert">{downloadError}</div> : null}

      {ran ? (
        <div className="ts-flash" role="status">
          <span aria-hidden="true">{G.check}</span> Split worked out for {ran.records} priced
          {ran.records === 1 ? ' policy' : ' policies'}: {ran.estimated} estimated,
          {' '}{ran.final_now + ran.final_kept} final, {ran.hold} held
          {ran.cancelled + ran.reversed > 0 ? ', ' + (ran.cancelled + ran.reversed) + ' cancelled or reversed' : ''}
          {ran.not_priced > 0 ? '. ' + ran.not_priced + ' not priced by the payout run, so not split' : ''}.
        </div>
      ) : null}

      {!data || !s ? (
        <div className="state" aria-busy="true"><div className="state-title">Loading the split...</div></div>
      ) : (
        <>
          <div className="ts-tiles">
            <div className="ts-tile">
              <div className="ts-tile-value">{formatMoney(s.shared)}</div>
              <div className="ts-tile-label">
                {Number(s.less_taken_back) !== 0
                  ? formatMoney(s.commission_split) + ' split, less ' + formatMoney(s.less_taken_back) + ' taken back'
                  : 'Commission split, before GST and TDS'}
              </div>
            </div>
            <div className="ts-tile">
              <div className="ts-tile-value">{formatMoney(s.to_partner)}</div>
              <div className="ts-tile-label">The partner keeps</div>
            </div>
            <div className="ts-tile">
              <div className="ts-tile-value">{formatMoney(s.to_team)}</div>
              <div className="ts-tile-label">The team gets</div>
            </div>
            <div className={'ts-tile' + (count('HOLD') > 0 ? ' ts-tile-hold' : '')}>
              <div className="ts-tile-value">{count('HOLD')}</div>
              <div className="ts-tile-label">Held, not split</div>
            </div>
          </div>

          {s.not_yet_split > 0 ? (
            <div className="ts-banner" role="status">
              <span className="ts-banner-glyph" aria-hidden="true">{G.doubleBar}</span>
              <div>
                <div className="ts-banner-title">
                  {s.not_yet_split} priced {s.not_yet_split === 1 ? 'policy is' : 'policies are'} not split yet
                </div>
                <div className="ts-banner-text">
                  {partnerId !== null
                    ? 'Work out the split to bring this cycle up to date.'
                    : 'BeyondSure works the split out after the payout run.'}
                </div>
              </div>
            </div>
          ) : null}

          {s.holds.length > 0 ? (
            <div className="ts-card ts-holds" role="status">
              <div className="ts-holds-title">
                <span aria-hidden="true">{G.doubleBar}</span> Why {count('HOLD')}
                {count('HOLD') === 1 ? ' policy is' : ' policies are'} held
              </div>
              <ul className="ts-holds-list">
                {s.holds.map((h) => (
                  <li key={h.code}><strong>{h.count}</strong> {h.label}</li>
                ))}
              </ul>
              <div className="ts-faint">
                A held policy has no share for anyone until it is fixed and the split is worked out
                again. BeyondSure&apos;s payout to the partner is not held by this.
              </div>
            </div>
          ) : null}
          {s.taken_back_policies > 0 ? (
            <div className="ts-banner" role="status">
              <span className="ts-banner-glyph" aria-hidden="true">{G.doubleBar}</span>
              <div>
                <div className="ts-banner-title">
                  {formatMoney(s.taken_back)} taken back for {s.taken_back_policies}
                  {s.taken_back_policies === 1 ? ' policy' : ' policies'} cancelled after an earlier month was final
                </div>
                <div className="ts-banner-text">
                  The take-back counts in this month, the month of the recovery. It is in the
                  totals above and in the By person view; the policy stays listed under its own month.
                </div>
              </div>
            </div>
          ) : null}
          {s.final_base_changed > 0 ? (
            <div className="ts-banner" role="status">
              <span className="ts-banner-glyph" aria-hidden="true">{G.triangle}</span>
              <div>
                <div className="ts-banner-title">
                  {s.final_base_changed} final {s.final_base_changed === 1 ? 'split no longer matches' : 'splits no longer match'} the commission record
                </div>
                <div className="ts-banner-text">A final split is never re-worked. Check these with BeyondSure finance.</div>
              </div>
            </div>
          ) : null}

          {view === 'people' ? (
            <PeopleTable data={data} partnerName={overview.partner.name} />
          ) : (
            <>
              <div className="ts-filter">
                <SegmentedFilter segments={segments} active={status}
                  onChange={(k) => setStatus(k)} label="Split status" segWidth={112} />
              </div>
              {data.rows.length === 0 ? (
                <div className="state">
                  <div className="state-title">
                    {status ? 'No policy with this status' : 'No split worked out for this cycle yet'}
                  </div>
                  {!status ? (
                    <div className="state-text">
                      {s.priced_records} priced {s.priced_records === 1 ? 'policy' : 'policies'} in the cycle.
                    </div>
                  ) : null}
                </div>
              ) : (
                <div className="ts-table-wrap">
                  <table className="ts-table">
                    <thead>
                      <tr>
                        <th>Policy</th><th>Insurer</th><th>Product</th><th>Sold by</th>
                        <th className="ts-num">Commission</th>
                        <th className="ts-num">Partner keeps</th>
                        <th className="ts-num">Team gets</th><th>Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.rows.map((r) => (
                        <Fragment key={r.id}>
                          <tr className={'ts-row' + (r.status === 'HOLD' ? ' ts-row-hold' : '')
                            + (open === r.id ? ' is-open' : '')}>
                            <td>
                              <button type="button" className="ts-row-btn" aria-expanded={open === r.id}
                                onClick={() => setOpen(open === r.id ? null : r.id)}>
                                {r.policy_no}
                              </button>
                            </td>
                            <td>{r.insurer}</td>
                            <td>{r.product_label}</td>
                            <td>{r.seller ? r.seller.name + ' (' + r.seller.code + ')' : (r.seller_code ?? G.dash)}</td>
                            <td className="ts-num">{r.base_amount !== null ? formatMoney(r.base_amount) : G.dash}</td>
                            <td className="ts-num">{r.lines.length > 0 ? formatMoney(r.to_partner) : G.dash}</td>
                            <td className="ts-num">{r.lines.length > 0 ? formatMoney(r.to_team) : G.dash}</td>
                            <td>
                              <span className={'ts-pill ' + STATUS_TONE[r.status]}>
                                {r.status === 'HOLD' ? <span aria-hidden="true">{G.doubleBar} </span> : null}
                                {r.status_label}
                              </span>
                              {r.status !== 'HOLD' && r.hold_label ? (
                                <span className="ts-pill ts-pill-hold ts-pill-gap">{r.hold_label}</span>
                              ) : null}
                            </td>
                          </tr>
                          {open === r.id ? (
                            <tr className="ts-row-detail">
                              <td colSpan={8}><SplitDetail row={r} partnerName={overview.partner.name} /></td>
                            </tr>
                          ) : null}
                        </Fragment>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </>
          )}
        </>
      )}

      {runOpen && partnerId !== null ? (
        <RunDialog partnerId={partnerId} cycle={cycle} partnerName={overview.partner.name}
          onClose={() => setRunOpen(false)}
          onDone={(counts) => { setRunOpen(false); setRan(counts); load(); }} />
      ) : null}
    </div>
  );
}

function SplitDetail({ row, partnerName }: { row: SplitRow; partnerName: string }) {
  return (
    <div className="ts-detail">
      {row.hold_label ? (
        <div className="ts-detail-hold" role="status">
          <span aria-hidden="true">{G.doubleBar}</span>
          <div>
            <strong>{row.hold_label}</strong>
            {row.hold_detail ? <div>{row.hold_detail}</div> : null}
          </div>
        </div>
      ) : null}
      <div className="ts-detail-meta">
        <span>Issued {row.issue_date ? dateLabel(row.issue_date) : G.dash}</span>
        <span>Net premium {row.net_premium !== null ? formatMoney(row.net_premium) : G.dash}</span>
        <span>Seller code on the policy {row.seller_code ?? 'none'}</span>
        {row.rule ? (
          <span>Rule version {row.rule.version_no}, from {dateLabel(row.rule.effective_from)} ({row.rule.scope})</span>
        ) : null}
      </div>
      {row.chain.length > 0 ? (
        <div className="ts-chain" aria-label="The chain this policy was sold under">
          <span className="ts-chain-node">{partnerName}</span>
          {row.chain.map((c) => (
            <Fragment key={c.level}>
              <span className="ts-chain-arrow" aria-hidden="true">{G.arrow}</span>
              <span className="ts-chain-node">
                {c.member?.name ?? G.dash} <span className="ts-faint">L{c.level}</span>
              </span>
            </Fragment>
          ))}
          {row.chain_as_of ? <span className="ts-faint">as on {dateLabel(row.chain_as_of)}</span> : null}
        </div>
      ) : null}
      {row.lines.length > 0 ? (
        <table className="ts-table ts-table-plain">
          <thead>
            <tr><th>Goes to</th><th>For</th><th>Line</th><th className="ts-num">Share</th>
              <th className="ts-num">Amount</th></tr>
          </thead>
          <tbody>
            {row.lines.map((l) => (
              <tr key={l.id} className={l.kind === 'REVERSAL' ? 'ts-row-bad' : ''}>
                <td>{l.member ? l.member.name + ' (' + l.member.code + ')' : partnerName}</td>
                <td>{levelName(l.level)}</td>
                <td>{l.kind_label}</td>
                <td className="ts-num">{l.kind === 'ROUNDING' ? G.dash : pctLabel(l.share_pct) + '%'}</td>
                <td className="ts-num">{formatMoney(l.amount)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : null}
    </div>
  );
}

function PeopleTable({ data, partnerName }: { data: SplitsPayload; partnerName: string }) {
  const st = data.statement;
  if (st.members.length === 0) {
    return (
      <div className="state">
        <div className="state-title">Nobody is owed anything for this cycle yet</div>
      </div>
    );
  }
  return (
    <div className="ts-table-wrap ts-people">
      <table className="ts-table">
        <thead>
          <tr>
            <th>Member</th><th>Code</th><th className="ts-num">Level</th>
            <th className="ts-num">Policies</th><th className="ts-num">Estimated</th>
            <th className="ts-num">Final</th><th className="ts-num">Reversed</th>
            <th className="ts-num">Total</th>
          </tr>
        </thead>
        <tbody>
          {st.members.map((m) => (
            <tr key={m.member.id} className="ts-row">
              <td>{m.member.name}</td>
              <td><code>{m.member.code}</code></td>
              <td className="ts-num">{m.level ?? G.dash}</td>
              <td className="ts-num">{m.policies}</td>
              <td className="ts-num">{formatMoney(m.estimated)}</td>
              <td className="ts-num">{formatMoney(m.final)}</td>
              <td className="ts-num">{formatMoney(m.reversed)}</td>
              <td className="ts-num ts-strong">{formatMoney(m.total)}</td>
            </tr>
          ))}
          <tr className="ts-row ts-row-sum">
            <td>{partnerName} keeps</td><td /><td className="ts-num">0</td><td />
            <td className="ts-num">{formatMoney(st.partner_keeps.estimated)}</td>
            <td className="ts-num">{formatMoney(st.partner_keeps.final)}</td>
            <td className="ts-num">{formatMoney(st.partner_keeps.reversed)}</td>
            <td className="ts-num ts-strong">{formatMoney(st.partner_keeps.total)}</td>
          </tr>
        </tbody>
      </table>
    </div>
  );
}

function RunDialog({ partnerId, cycle, partnerName, onClose, onDone }: {
  partnerId: number; cycle: string; partnerName: string;
  onClose: () => void; onDone: (counts: RunCounts) => void;
}) {
  const [reread, setReread] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const confirmRef = useRef<HTMLButtonElement>(null);
  async function run() {
    if (busy) return;
    setBusy(true); setError(null);
    try {
      onDone((await staffTeam.run(partnerId, cycle, reread)).counts);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : 'Could not work out the split.');
      setBusy(false);
    }
  }
  return (
    <ModalShell title={'Work out the split for ' + cycleLabelLong(cycle.slice(0, 7)) + '?'}
      sub={partnerName}
      intro="Reads the priced commission records and splits each one down its seller's chain. It prices nothing and pays nothing. A final split is never touched."
      busy={busy} busyLine="Working it out..." error={error}
      onCancel={() => { if (!busy) onClose(); }} onConfirm={() => void run()}
      confirmLabel="Work it out" confirmRef={confirmRef}>
      <label className="ts-check">
        <input type="checkbox" checked={reread} disabled={busy}
          onChange={(e) => setReread(e.target.checked)} />
        Read the team list again for policies already split
      </label>
      <p className="ts-faint">
        Leave this off unless the team list was corrected for dates in this cycle. Off, each
        policy keeps the chain it was first read with.
      </p>
    </ModalShell>
  );
}
