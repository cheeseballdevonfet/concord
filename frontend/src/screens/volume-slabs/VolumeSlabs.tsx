import { useCallback, useEffect, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { ApiError } from '../../api/client';
import { ModalShell, Field } from '../../components/ModalShell';
import { formatMoney, monthLabel } from '../../lib/format';
import { G } from '../../lib/glyphs';
import { volumeSlabs } from './volumeSlabsClient';
import type { PartnerMonth, Setting, VolumeMonth } from './volumeSlabsClient';
import {
  checkValue, conditionTone, conditionWords, heldCount, lineDropped, lineHeld,
  lineTone, monthIso, productLabel, settingsMissing,
} from './volumeSlabsLogic';
import './volume-slabs.css';

// Volume Slabs (VOLUME-GRIDS-1). A volume partner's grid pays more the more
// FRESH business the partner writes with an insurer in the month. This
// screen shows that month: the fresh premium with each insurer, the slab it
// earns, the slab the grid is read at, and the conditions that travel with
// the grid. Anything that cannot be settled is HELD and says why - the
// calculation holds the same policies for the same reason.

function thisMonth(): string {
  const now = new Date();
  return now.getFullYear() + '-' + String(now.getMonth() + 1).padStart(2, '0');
}

export function VolumeSlabs() {
  const [params, setParams] = useSearchParams();
  const month = monthIso(params.get('month') ?? '') ? (params.get('month') as string) : thisMonth();
  const everyone = params.get('all') === '1';
  const [data, setData] = useState<VolumeMonth | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [setting, setSetting] = useState<Setting | null>(null);
  const [flash, setFlash] = useState<string | null>(null);

  const load = useCallback(() => {
    setData(null);
    volumeSlabs.month(month, everyone)
      .then((d) => { setData(d); setError(null); })
      .catch((e) => setError(e instanceof ApiError ? e.message : 'Could not load Volume Slabs.'));
  }, [month, everyone]);
  useEffect(() => { load(); }, [load]);

  function go(nextMonth: string, nextEveryone: boolean) {
    setFlash(null);
    const next: Record<string, string> = { month: nextMonth };
    if (nextEveryone) next.all = '1';
    setParams(next);
  }

  const missing = data ? settingsMissing(data.settings) : [];
  const held = data ? heldCount(data.partners) : 0;

  return (
    <div className="vs-screen">
      <div className="vs-head">
        <div>
          <div className="vs-head-title">Volume Slabs</div>
          <div className="vs-head-sub">
            Fresh premium with each insurer in the month sets the slab a volume partner&apos;s grid is read at
          </div>
        </div>
        <div className="vs-toolbar">
          <label className="vs-inline" htmlFor="vs-month">
            Month
            <input id="vs-month" type="month" className="vs-input" value={month}
              onChange={(e) => { if (monthIso(e.target.value)) go(e.target.value, everyone); }} />
          </label>
          <label className="vs-check" htmlFor="vs-all">
            <input id="vs-all" type="checkbox" checked={everyone}
              onChange={(e) => go(month, e.target.checked)} />
            Show every partner
          </label>
        </div>
      </div>

      {error ? (
        <div className="state state-error" role="alert">
          <div className="state-title">Could not load Volume Slabs</div>
          <div className="state-text">{error}</div>
        </div>
      ) : data === null ? (
        <div className="state" aria-busy="true"><div className="state-title">Loading Volume Slabs...</div></div>
      ) : (
        <div className="vs-pane">
          {flash ? <div className="vs-flash" role="status"><span aria-hidden="true">{G.check}</span> {flash}</div> : null}

          {missing.length > 0 ? (
            <div className="vs-banner" role="alert">
              <span className="vs-banner-glyph" aria-hidden="true">{G.doubleBar}</span>
              <div>
                <div className="vs-banner-title">
                  {missing.length} of {data.settings.length} settings are not set for {monthLabel(data.cycle_month)}
                </div>
                <div className="vs-banner-text">
                  No slab can be worked out until every setting has a value. Until then a volume
                  partner&apos;s fresh health and motor policies are held, not paid at a guessed rate.
                </div>
              </div>
            </div>
          ) : data.config_reason ? (
            <div className="vs-banner" role="alert">
              <span className="vs-banner-glyph" aria-hidden="true">{G.doubleBar}</span>
              <div>
                <div className="vs-banner-title">The settings cannot be used</div>
                <div className="vs-banner-text">{data.config_reason}</div>
              </div>
            </div>
          ) : held > 0 ? (
            <div className="vs-banner" role="status">
              <span className="vs-banner-glyph" aria-hidden="true">{G.doubleBar}</span>
              <div>
                <div className="vs-banner-title">
                  {held} {held === 1 ? 'insurer line is' : 'insurer lines are'} held in {monthLabel(data.cycle_month)}
                </div>
                <div className="vs-banner-text">
                  Each says why below. The calculation holds the same policies for the same reason.
                </div>
              </div>
            </div>
          ) : null}

          <SettingsCard data={data} onSet={setSetting} />

          {data.partners.length === 0 ? (
            <div className="state">
              <div className="state-title">
                {everyone ? 'No partner has business in ' : 'No volume partner has business in '}
                {monthLabel(data.cycle_month)}
              </div>
              <div className="state-text">
                {everyone
                  ? 'Upload the month on the Closure screen first.'
                  : 'A partner shows here once it is on a volume grid for the month and its business is uploaded. Tick Show every partner to see what each partner would earn.'}
              </div>
            </div>
          ) : data.partners.map((p) => <PartnerCard key={p.partner_id} partner={p} />)}
        </div>
      )}

      {setting && data ? (
        <SetValueDialog setting={setting} month={month} everyone={everyone}
          onClose={() => setSetting(null)}
          onDone={(next) => {
            setData(next); setSetting(null);
            setFlash('Setting saved. Every slab below is worked out again with it.');
          }} />
      ) : null}
    </div>
  );
}

function unitValue(s: Setting, value: string): string {
  return s.unit === 'rupees' ? formatMoney(value) : value + '%';
}

function SettingsCard({ data, onSet }: { data: VolumeMonth; onSet: (s: Setting) => void }) {
  return (
    <div className="vs-card">
      <div className="vs-card-title">Settings in force for {monthLabel(data.cycle_month)}</div>
      <div className="vs-table-wrap">
        <table className="vs-table">
          <thead>
            <tr>
              <th>Setting</th>
              <th className="vs-num">Value</th>
              <th>From</th>
              <th>Note</th>
              {data.can_edit ? <th aria-label="Actions" /> : null}
            </tr>
          </thead>
          <tbody>
            {data.settings.map((s) => {
              const current = s.versions.find((v) => v.is_current) ?? null;
              return (
                <tr key={s.key} className={s.value === null ? 'vs-row-hold' : undefined}>
                  <td>
                    <span className="vs-setting-name">{s.name}</span>
                    <div className="vs-sub">{s.label}</div>
                  </td>
                  <td className="vs-num">
                    {s.value === null
                      ? <span className="vs-pill vs-pill-hold">Not set</span>
                      : <strong>{unitValue(s, s.value)}</strong>}
                  </td>
                  <td className="vs-nowrap">{current ? monthLabel(current.effective_month) : G.dash}</td>
                  <td className="vs-note">{current?.note || G.dash}</td>
                  {data.can_edit ? (
                    <td className="vs-num">
                      <button type="button" className="vs-link" onClick={() => onSet(s)}>
                        {s.value === null ? 'Set' : 'Change'}
                      </button>
                    </td>
                  ) : null}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="vs-faint">
        The values come from the slab grid books. A change applies from its month onward and is
        on the audit log; earlier values stay as they were.
        {data.can_edit ? '' : ' Finance and Admin set them.'}
      </p>
    </div>
  );
}

function PartnerCard({ partner }: { partner: PartnerMonth }) {
  return (
    <div className="vs-card">
      <div className="vs-partner-head">
        <div>
          <div className="vs-partner-name">{partner.partner_name}</div>
          <div className="vs-partner-sub">
            {partner.partner_code ? <code>{partner.partner_code}</code> : null}
            {partner.on_volume_grid
              ? <span className="vs-pill vs-pill-ok">On a volume grid</span>
              : <span className="vs-pill vs-pill-none">Not on a volume grid {G.middot} shown for reference</span>}
            <span>Book {formatMoney(partner.total_book)}</span>
            {Object.entries(partner.by_product).map(([product, amount]) => (
              <span key={product} className="vs-chip">{productLabel(product)} {formatMoney(amount)}</span>
            ))}
          </div>
        </div>
        {partner.lines_held > 0 ? (
          <span className="vs-pill vs-pill-hold">
            <span aria-hidden="true">{G.doubleBar}</span> {partner.lines_held} held
          </span>
        ) : null}
      </div>

      {partner.conditions.length > 0 ? (
        <div className="vs-conditions">
          {partner.conditions.map((c) => (
            <div key={c.code} className={'vs-condition vs-tone-' + conditionTone(c.status)}>
              <div className="vs-condition-top">
                <span className="vs-condition-label">{c.label}</span>
                <span className={'vs-pill vs-pill-' + conditionTone(c.status)}>{conditionWords(c.status)}</span>
              </div>
              <div className="vs-condition-detail">{c.detail}</div>
            </div>
          ))}
        </div>
      ) : null}

      {partner.lines.length === 0 ? (
        <p className="vs-faint">No health or motor business in the month.</p>
      ) : (
        <div className="vs-table-wrap">
          <table className="vs-table">
            <thead>
              <tr>
                <th>Product</th>
                <th>Insurer</th>
                <th className="vs-num">Fresh premium</th>
                <th className="vs-num">Other premium</th>
                <th>Slab earned</th>
                <th>Grid read at</th>
              </tr>
            </thead>
            <tbody>
              {partner.lines.map((ln) => {
                const tone = lineTone(ln);
                const why = lineHeld(ln) || lineDropped(ln) ? ln.paid_reason : '';
                return (
                  <tr key={ln.product + '|' + ln.insurer} className={lineHeld(ln) ? 'vs-row-hold' : undefined}>
                    <td>{productLabel(ln.product)}</td>
                    <td>
                      {ln.insurer}
                      <div className="vs-sub">
                        {ln.policies} {ln.policies === 1 ? 'policy' : 'policies'}
                        {ln.unsure_policies > 0
                          ? ' ' + G.middot + ' ' + ln.unsure_policies + ' with a plan type not settled as fresh'
                          : ''}
                      </div>
                    </td>
                    <td className="vs-num">
                      {formatMoney(ln.fresh)}
                      {ln.fresh_low !== ln.fresh_high ? (
                        <div className="vs-sub">{formatMoney(ln.fresh_low)} to {formatMoney(ln.fresh_high)}</div>
                      ) : null}
                    </td>
                    <td className="vs-num">{formatMoney(ln.other)}</td>
                    <td>{ln.earned_label ?? <span className="vs-pill vs-pill-hold">Not known</span>}</td>
                    <td>
                      {ln.paid_label
                        ? <span className={'vs-pill vs-pill-' + tone}>{ln.paid_label}</span>
                        : <span className="vs-pill vs-pill-hold"><span aria-hidden="true">{G.doubleBar}</span> Held</span>}
                      {why ? <div className="vs-why">{why}</div> : null}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function SetValueDialog({ setting, month, everyone, onClose, onDone }: {
  setting: Setting; month: string; everyone: boolean;
  onClose: () => void; onDone: (next: VolumeMonth) => void;
}) {
  const [value, setValue] = useState(setting.value ?? '');
  const [from, setFrom] = useState(month);
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [touched, setTouched] = useState(false);
  const confirmRef = useRef<HTMLButtonElement>(null);
  const checked = checkValue(setting, value);
  const fromIso = monthIso(from);

  async function save() {
    if (busy || !checked.ok || !fromIso) return;
    setBusy(true); setError(null);
    try {
      onDone(await volumeSlabs.setValue(month, everyone, {
        key: setting.key, value: checked.value, effective_month: fromIso, note: note.trim(),
      }));
    } catch (e) {
      setError(e instanceof ApiError ? e.message : 'Could not save the setting.');
      setBusy(false);
    }
  }

  return (
    <ModalShell
      title={setting.value === null ? 'Set this value' : 'Change this value'}
      sub={setting.name}
      intro={setting.label + '. It applies from the month you pick, to every volume partner. Earlier months keep the value they had.'}
      busy={busy} busyLine="Saving..." error={error}
      disabled={!checked.ok || !fromIso}
      onCancel={() => { if (!busy) onClose(); }} onConfirm={() => void save()}
      confirmLabel="Save" confirmRef={confirmRef}>
      <Field id="vs-set-value" label={setting.unit === 'rupees' ? 'Value in rupees' : 'Value in percent'}
        tag="REQUIRED" error={touched && !checked.ok ? checked.error : null}>
        <input id="vs-set-value" className="md-input" inputMode="decimal" value={value} disabled={busy}
          autoFocus onBlur={() => setTouched(true)} onChange={(e) => setValue(e.target.value)} />
      </Field>
      <Field id="vs-set-from" label="From month" tag="REQUIRED"
        error={fromIso ? null : 'Pick a month.'}>
        <input id="vs-set-from" type="month" className="md-input" value={from} disabled={busy}
          onChange={(e) => setFrom(e.target.value)} />
      </Field>
      <Field id="vs-set-note" label="Note" hint="Where the value comes from, for the audit log.">
        <input id="vs-set-note" className="md-input" value={note} maxLength={500} disabled={busy}
          onChange={(e) => setNote(e.target.value)} />
      </Field>
    </ModalShell>
  );
}
