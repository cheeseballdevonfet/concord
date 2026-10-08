// REL-1: the Renewal holds drawer - the test (quarter and year so far), the
// held records, what a release pays, and the one action or the reason there
// is none. Every figure and sentence is the server's (core/hold_release.py);
// this renders them. The Release button is ABSENT, never disabled, for a
// role that may not release or a partner that cannot be released.
import type { RenewalHoldDetail, RenewalHoldGroup, RenewalHoldRow, RenewalHoldTest } from '../../api/types';
import { DetailDrawer } from '../../components/DetailDrawer';
import { useModalKeys } from '../closure/useModal';
import { dateTimeShort, formatMoney } from '../../lib/format';
import { G } from '../../lib/glyphs';
import {
  bareMoney, isMeets, leftOutLine, resultMeta, sharePct, testVerdict,
} from './renewalHoldsLogic';

function Chip({ result, word }: { result: RenewalHoldRow['result']; word: string }) {
  const m = resultMeta(result);
  return (
    <span className="rh-chip" style={{ color: m.fg, background: m.bg,
      border: m.border, borderRadius: m.shape }}>
      <span aria-hidden="true">{m.glyph}</span> {word}
    </span>
  );
}

function TestTable({ test }: { test: RenewalHoldTest }) {
  const verdict = testVerdict(test);
  const cell = (v: string | null) => (v === null ? G.dash : bareMoney(v));
  return (
    <div className={'rh-test' + (test.releases ? ' is-releasing' : '')}>
      <div className="rh-test-head">
        <span className="rh-test-name">{test.name}</span>
        <span className="rh-test-range">{test.range}</span>
      </div>
      {test.releases ? (
        <div className="rh-test-mark">
          <span aria-hidden="true">{G.check}</span> this is what releases
        </div>
      ) : null}
      <dl className="rh-kv">
        <div><dt>Total health premium</dt><dd>{cell(test.total_premium)}</dd></div>
        <div><dt>Fresh premium counted</dt><dd>{cell(test.fresh_premium)}</dd></div>
        <div className="is-sub"><dt>of which portability</dt><dd>{cell(test.portability_premium)}</dd></div>
        <div className="is-sub"><dt>of which Top Up</dt><dd>{cell(test.top_up_premium)}</dd></div>
        <div><dt>Fresh left out, under 5 lakh sum insured</dt><dd>{leftOutLine(test)}</dd></div>
        <div className="is-strong"><dt>Share</dt><dd>{sharePct(test)}</dd></div>
        <div><dt>Needed</dt><dd>{test.needed}%</dd></div>
        <div><dt>Result</dt><dd><Chip result={verdict.result} word={verdict.word} /></dd></div>
      </dl>
    </div>
  );
}

function Groups({ groups }: { groups: RenewalHoldGroup[] }) {
  return (
    <>
      {groups.map((g) => (
        <div className="rh-group" key={g.label}>
          <div className="rh-group-head">
            <span>
              {g.label}{g.earlier ? ' ' + G.middot + ' earlier quarter' : ''}
              {' '}{G.middot} {g.count} {g.count === 1 ? 'record' : 'records'}
            </span>
            <span className="rh-mono">{bareMoney(g.total)}</span>
          </div>
          <table className="rh-records">
            <caption className="sr-only">Held records, {g.label}</caption>
            <thead className="sr-only">
              <tr>
                <th scope="col">Policy</th><th scope="col">Month</th>
                <th scope="col">Insurer</th><th scope="col">Held gross</th>
              </tr>
            </thead>
            <tbody>
              {g.records.map((r) => (
                <tr key={r.hold_id}>
                  <td className="rh-mono">{r.policy_no}</td>
                  <td>{r.month_label}</td>
                  <td>{r.insurer}</td>
                  <td className="rh-mono rh-num">{bareMoney(r.held_amount)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ))}
    </>
  );
}

export function RenewalHoldDrawer({ open, row, detail, loading, error, busy,
  stacked, onClose, onRelease }: {
  open: boolean;
  row: RenewalHoldRow | null;
  detail: RenewalHoldDetail | null;
  loading: boolean;
  error: string | null;
  busy: boolean;
  /** A dialog is open on top: Escape belongs to it, not to the drawer. */
  stacked: boolean;
  onClose: () => void;
  onRelease: () => void;
}) {
  useModalKeys(busy, onClose, '.dd-drawer.open', open && !stacked);
  if (row === null) {
    return <DetailDrawer open={open} onClose={onClose} ariaLabel="Renewal hold" />;
  }
  const d = detail && detail.partner_id === row.partner_id ? detail : null;
  const result = d ? d.result : row.result;
  const meta = resultMeta(result);
  const pays = d?.pays ?? null;
  const meets = isMeets(result);
  const released = result === 'RELEASED';

  return (
    <DetailDrawer
      open={open}
      onClose={onClose}
      busy={busy}
      loading={loading && !d}
      error={error}
      ariaLabel={'Renewal hold for ' + row.partner}
      heading={row.partner}
      sub={row.partner_type_label + ' ' + G.middot + ' as of ' + (d ? d.month_label : '')}
      badge={{ label: (d ? d.result_label : row.result_label).toUpperCase(),
        fg: meta.fg, bg: meta.bg, glyph: meta.glyph }}
      actions={d && d.can_release && pays && pays.net ? (
        <div className="rh-actions">
          <button type="button" className="btn btn-primary" id="rel-release"
            onClick={onRelease} disabled={busy}>
            Release {formatMoney(pays.net)}
          </button>
          <span className="rh-actions-note">
            Opens a confirmation with a required note. Nothing is released by
            this click.
          </span>
        </div>
      ) : undefined}
    >
      {d ? (
        <>
          {d.releases.map((rel) => (
            <div className="rh-released" role="note" key={rel.adjustment_id ?? rel.released_at}>
              <span className="rh-released-glyph" aria-hidden="true">{G.arrow}</span>
              <div>
                <strong>
                  Released{rel.released_by ? ' by ' + rel.released_by : ''}
                  {' '}{G.middot} {dateTimeShort(rel.released_at)}
                </strong>
                <div className="rh-released-note">{G.quoteL}{rel.note}{G.quoteR}</div>
                <div className="rh-released-sub">
                  {rel.count} {rel.count === 1 ? 'record' : 'records'} {G.middot} held gross{' '}
                  {formatMoney(rel.gross)} {G.middot} net {formatMoney(rel.net)}.{' '}
                  {rel.paid_on
                    ? 'Paid on the ' + rel.paid_on.month_label + ' payout.'
                    : 'It prints on the partner' + G.quoteSR + 's next payout - generate it on Invoices.'}
                </div>
              </div>
            </div>
          ))}

          <div className="adj-sect-cap">THE TEST</div>
          {d.cannot_test_reason ? (
            <div className="rh-cannot" role="note">
              <span aria-hidden="true">{G.doubleBar}</span> {d.cannot_test_reason}
            </div>
          ) : null}
          <div className="rh-tests">
            {d.tests.map((t) => <TestTable test={t} key={t.key} />)}
          </div>
          <p className="rh-note">{d.test_note}</p>

          {d.held.count > 0 ? (
            <>
              <div className="adj-sect-cap">
                HELD <span className="rh-cap-sub">{G.middot} the {d.held.period}, {d.held.period_label}</span>
              </div>
              <Groups groups={d.held.groups} />
              <div className="rh-total">
                <span>
                  {meets ? 'Held, to be released' : 'Held'} {G.middot} {d.held.count}{' '}
                  {d.held.count === 1 ? 'record' : 'records'}
                </span>
                <span className="rh-mono">{formatMoney(d.held.total)}</span>
              </div>

              <div className="adj-sect-cap">
                {meets ? 'WHAT A RELEASE PAYS' : 'WHAT A RELEASE WOULD PAY'}
              </div>
              <dl className="rh-kv rh-pays">
                <div><dt>Held gross</dt><dd>{formatMoney(d.held.total)}</dd></div>
                {pays && !pays.error ? (
                  <>
                    <div>
                      <dt>GST on it
                        <span className="rh-prov">
                          {pays.gst_registered
                            ? Number(pays.gst_pct) + '% ' + G.middot + ' partner GST-registered'
                            : 'partner not GST-registered'}
                        </span>
                      </dt>
                      <dd>{pays.gst_registered ? '+ ' + formatMoney(pays.gst_amount) : G.dash}</dd>
                    </div>
                    <div>
                      <dt>TDS on it
                        <span className="rh-prov">
                          {Number(pays.tds_pct)}% {G.middot} {(pays.tds_basis_label ?? '').toLowerCase()} basis
                        </span>
                      </dt>
                      <dd>{G.minus} {formatMoney(pays.tds_amount)}</dd>
                    </div>
                    <div className="is-strong"><dt>Net to pay</dt><dd>{formatMoney(pays.net)}</dd></div>
                  </>
                ) : (
                  <>
                    <div>
                      <dt>GST on it<span className="rh-prov">{pays?.error ? 'cannot be worked out' : 'not computed ' + G.middot + ' the 30% is not met'}</span></dt>
                      <dd>{G.dash}</dd>
                    </div>
                    <div>
                      <dt>TDS on it<span className="rh-prov">{pays?.error ? 'cannot be worked out' : 'not computed ' + G.middot + ' the 30% is not met'}</span></dt>
                      <dd>{G.dash}</dd>
                    </div>
                    <div className="is-strong">
                      <dt>Net to pay<span className="rh-prov">nothing would be paid as of {d.month_label}</span></dt>
                      <dd>{G.dash}</dd>
                    </div>
                  </>
                )}
              </dl>
              {meets && pays && !pays.error ? (
                <p className="rh-note">
                  Paid as a line on {d.partner}{G.quoteSR}s next payout, where it is
                  generated on Invoices, staged, and recorded in the Ledger.
                </p>
              ) : null}
            </>
          ) : !released ? (
            <>
              <div className="adj-sect-cap">HELD</div>
              <p className="rh-note">Nothing is held for this partner in {d.held.period_label}.</p>
            </>
          ) : null}

          {d.say ? (
            <div className={'rh-say' + (result === 'CANNOT_TEST' ? ' is-hold' : '')} role="note">
              {d.say}
            </div>
          ) : null}
        </>
      ) : null}
    </DetailDrawer>
  );
}
