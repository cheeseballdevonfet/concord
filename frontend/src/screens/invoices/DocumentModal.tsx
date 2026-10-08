import { useEffect } from 'react';
import type { MisDocument, PayoutAdviceDocument } from '../../api/types';
import { formatMoney } from '../../lib/format';
import { G } from '../../lib/glyphs';
import {
  ADJUSTMENT_LABEL, AMOUNT_PAYABLE_LABEL, REFERRAL_FEES_LABEL, adjustmentBlockHeadline,
  adjustmentLineText, holdBlockHeadline, holdLineLabel, holdMarkerText, misCellClass,
  misCellText, recoveryBlockHeadline, recoveryLineLabel,
} from './documentLogic';

// The two outbound documents rendered as branded pages. This is the one piece
// with NO in-app equivalent (the LEGO rule's sanctioned exception): a partner-
// facing document. Concord (the platform) is NOT branded here - the PAYING
// ENTITY's TEXT WORDMARK stands in until its real logo + font are supplied
// (a build-time drop-in, ON HOLD per Tanish). The entity name is server
// config (D-14 / PAY-4), never a literal in this file. Every figure comes
// from the backend; a held policy shows an em-dash (never a fabricated number),
// and the payout advice net reconciles to the MIS net. The GST lines render the
// SERVER's resolved place of supply - the UI never infers intra-vs-inter from
// which amounts happen to be non-null.

// ' @ 18.00%' for a resolved GST rate, '' when the SERVER withheld it. s98:
// these lines used to hardcode the rate while the amount came from config, so
// a versioned GST change would have shown the old rate beside the new figure.
// A null pct means the server could not resolve one rate for every row on the
// document - the rate is then OMITTED, never defaulted back to 18.
const rateSuffix = (pct: string | null) => (pct ? ` @ ${pct}%` : '');

type Doc =
  | { kind: 'mis'; data: MisDocument }
  | { kind: 'invoice'; data: PayoutAdviceDocument };

export function DocumentModal({
  open, doc, loading, error, exporting, exportError, onExport, onClose,
}: {
  open: boolean;
  doc: Doc | null;
  loading: boolean;
  error: string | null;
  exporting: boolean;
  /** LEDGER-UX-1: why the last Download did not start (the server's words). */
  exportError: string | null;
  onExport: () => void;
  onClose: () => void;
}) {
  useEffect(() => {
    if (!open) return undefined;
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose(); };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  if (!open) return null;
  // PAY-4 / AUD-P3-005: the entity name comes from document config (D-14) and
  // NOWHERE else. This line used to fall back to the literal 'BeyondSure',
  // which meant one surface could still render the old name after the server
  // had been corrected. With no document there is no entity to name yet, so
  // the placeholder says exactly that rather than guessing a company.
  const company = doc?.data.brand.company ?? '';

  return (
    <div className="iv-doc-backdrop" role="presentation" onClick={onClose}>
      <div
        className="iv-doc-modal"
        role="dialog"
        aria-modal="true"
        aria-label={doc ? doc.data.title : 'Document'}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="iv-doc-bar">
          <span className="iv-doc-bar-title">
            {doc ? doc.data.title : 'Preview'}
          </span>
          <div className="iv-doc-bar-actions">
            <button
              type="button"
              className="btn btn-secondary iv-btn-sm"
              onClick={onExport}
              disabled={!doc || exporting}
            >
              {exporting ? 'Exporting...' : 'Download .xlsx'}
            </button>
            <button
              type="button"
              className="btn btn-secondary iv-btn-sm"
              onClick={onClose}
            >
              Close
            </button>
          </div>
        </div>

        {exportError ? (
          <div className="iv-doc-export-err" role="alert">
            <span className="iv-doc-export-err-glyph" aria-hidden="true">{G.triangle}</span>
            <span>The download did not start. {exportError}</span>
          </div>
        ) : null}

        <div className="iv-doc-scroll mp-scroll">
          {loading ? (
            <div className="iv-doc-page">
              <div className="skeleton" style={{ height: 40, width: '40%', marginBottom: 18 }} />
              <div className="skeleton" style={{ height: 140, marginBottom: 16 }} />
              <div className="skeleton" style={{ height: 120 }} />
            </div>
          ) : error ? (
            <div className="iv-doc-page">
              <div className="state state-error" role="alert">
                <div className="state-title">Could not build the document</div>
                <div className="state-text">{error}</div>
              </div>
            </div>
          ) : doc ? (
            <div className="iv-doc-page">
              <Letterhead company={company} label={
                doc.kind === 'mis' ? 'Payout MIS' : 'Payout Advice'} />
              {doc.kind === 'mis'
                ? <MisBody data={doc.data} />
                : <AdviceBody data={doc.data} />}
              <div className="iv-doc-brandnote">
                {company} wordmark is a placeholder {G.middot} the final brand
                mark + typeface are a build-time drop-in.
              </div>
            </div>
          ) : null}
        </div>
      </div>
    </div>
  );
}

function Letterhead({ company, label }: { company: string; label: string }) {
  return (
    <div className="iv-doc-head">
      <div className="iv-doc-wordmark">{company}</div>
      <div className="iv-doc-kicker">Insurance Brokers {G.middot} {label}</div>
    </div>
  );
}

// ---- Partner Payout MIS ----------------------------------------------------

function MisBody({ data }: { data: MisDocument }) {
  // ADVICE FOOT: the explicit signed paisa line under the totals row so it
  // cross-foots (gross + GST - TDS + adjustment = net). Server-computed;
  // absent when the arithmetic is clean.
  const adjustment = adjustmentLineText(data.rounding_adjustment);
  return (
    <>
      <div className="iv-doc-meta">
        <div>
          <div className="iv-doc-meta-label">Partner</div>
          <div className="iv-doc-meta-val">{data.partner.name}</div>
          <div className="iv-doc-meta-sub">
            {data.partner.gst_registered ? 'GST-registered' : 'Not GST-registered'}
            {' '}{G.middot} TDS: {data.partner.tds_basis_label}
          </div>
        </div>
        <div className="iv-doc-meta-right">
          <div className="iv-doc-meta-label">Cycle</div>
          <div className="iv-doc-meta-val">{data.cycle_label}</div>
        </div>
      </div>

      <div className="iv-tablewrap mp-scroll">
        <table className="iv-doc-table">
          <thead>
            <tr>
              {data.columns.map((c) => (
                <th key={c.key} className={misCellClass(c, true)}>
                  {c.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {data.rows.map((row) => (
              <tr key={row.id} className={row.paid ? '' : 'iv-doc-held'}>
                {data.columns.map((c) => (
                  <td
                    key={c.key}
                    className={misCellClass(c, row.paid)}
                    title={c.kind === 'text' && row.cells[c.key]
                      ? String(row.cells[c.key]) : undefined}
                  >
                    {c.kind === 'tag' && row.paid && row.cells[c.key] ? (
                      // MOTOR-MIS-1: the Net/OD word-chip - monochrome,
                      // never status colour; the footnote is its authority.
                      <span className="basis-chip">
                        {misCellText(c, row.cells[c.key], row.paid)}
                      </span>
                    ) : misCellText(c, row.cells[c.key], row.paid)}
                    {c.key === 'policy_no' && row.hold ? (
                      // E7: this row's money cells are the PAID-HALF figures;
                      // the marker says so LOUDLY (held gross in the block
                      // below, never folded into a money cell).
                      <span className="iv-doc-holdchip">
                        {holdMarkerText(row.hold)}
                      </span>
                    ) : null}
                    {c.key === 'policy_no' && row.carried ? (
                      // LATE-RELEASE-1: paid here for an EARLIER month. A
                      // monochrome chip - information, not a status.
                      <span className="iv-doc-carrychip">{row.carried.label}</span>
                    ) : null}
                  </td>
                ))}
              </tr>
            ))}
            {data.totals ? (
              <tr className="iv-doc-total">
                {data.columns.map((c) => (
                  <td key={c.key} className={misCellClass(c, true)}>
                    {c.kind === 'tag' ? '' : misCellText(c, data.totals![c.key], true)}
                  </td>
                ))}
              </tr>
            ) : null}
            {data.totals && adjustment ? (
              <tr className="iv-doc-adjust">
                {data.columns.map((c, i) => (
                  <td key={c.key} className={misCellClass(c, true)}>
                    {i === 0 ? ADJUSTMENT_LABEL
                      : c.key === 'net' ? adjustment : ''}
                  </td>
                ))}
              </tr>
            ) : null}
            {data.totals && data.recoveries ? (
              // GAP-S5a R2: the recoveries deduction under the totals row
              // and the amount payable after it - the totals row stays the
              // members' net (the advice reconciles to it).
              <>
                <tr className="iv-doc-adjust">
                  {data.columns.map((c, i) => (
                    <td key={c.key} className={misCellClass(c, true)}>
                      {i === 0 ? recoveryLineLabel(data.recoveries!.count)
                        : c.key === 'net' ? `${G.minus}${formatMoney(data.recoveries!.total)}` : ''}
                    </td>
                  ))}
                </tr>
                <tr className="iv-doc-total">
                  {data.columns.map((c, i) => (
                    <td key={c.key} className={misCellClass(c, true)}>
                      {i === 0 ? AMOUNT_PAYABLE_LABEL
                        : c.key === 'net' ? formatMoney(data.amount_payable) : ''}
                    </td>
                  ))}
                </tr>
              </>
            ) : null}
          </tbody>
        </table>
      </div>
      {data.footnote ? (
        // MOTOR-MIS-1: the Base column's provenance, one line, directly
        // under the table (the signed-off mockup's placement).
        <p className="iv-doc-footnote">{data.footnote}</p>
      ) : null}
      {data.recoveries ? (
        // GAP-S5a R2: the cancelled policies whose paid fee is deducted.
        <div className="iv-doc-excluded">
          <span className="iv-doc-excluded-glyph" aria-hidden="true">{G.minus}</span>
          <div>
            <strong>Recoveries {G.middot} {recoveryBlockHeadline(data.recoveries)}.</strong>{' '}
            {data.recoveries.rows.map((r) => (
              <span key={r.recovery_id}>
                {r.policy_no} (cancelled {r.cancelled_on}, net paid {formatMoney(r.net)}).{' '}
              </span>
            ))}
            {data.recoveries.note}
          </div>
        </div>
      ) : null}
      {data.adjustments ? (
        // ADJ-1 build note 4: the released adjustment lines are ROWS above
        // (status 'adjustment', footed into the totals row); this block
        // carries each line's reason and figures - the server's words.
        <div className="iv-doc-excluded">
          <span className="iv-doc-excluded-glyph" aria-hidden="true">{G.plus}</span>
          <div>
            <strong>Adjustments {G.middot} {adjustmentBlockHeadline(data.adjustments)}.</strong>{' '}
            {data.adjustments.rows.map((r) => (
              <span key={r.adjustment_id}>
                {r.label} {G.dash} {r.reason} (gross {formatMoney(r.gross)}, GST{' '}
                {formatMoney(r.gst)}, TDS {formatMoney(r.tds)}, net {formatMoney(r.net)}).{' '}
              </span>
            ))}
            {data.adjustments.note}
          </div>
        </div>
      ) : null}

      {data.carried_in && data.carried_in.count > 0 ? (
        // LATE-RELEASE-1: the carried policies - which, from which month,
        // and that the totals above already include them.
        <div className="iv-doc-carried">
          <div>
            <strong>
              Carried from {data.carried_in.from.join(' and ')} {G.middot}{' '}
              {data.carried_in.count} polic{data.carried_in.count === 1 ? 'y' : 'ies'}
              {data.carried_in.net !== null
                ? ', net ' + formatMoney(data.carried_in.net) : ''}.
            </strong>{' '}
            {data.carried_in.note}
          </div>
        </div>
      ) : null}
      {data.carried_forward ? (
        // LATE-RELEASE-1: this payout's own policies released after it
        // closed - not on it, paid with the partner's next payout.
        <div className="iv-doc-excluded">
          <span className="iv-doc-excluded-glyph" aria-hidden="true">{G.doubleBar}</span>
          <div>
            <strong>{data.carried_forward.note}</strong>{' '}
            {(data.carried_forward.rows ?? []).map((r) => r.policy_no).join(', ')}
          </div>
        </div>
      ) : null}
      {data.renewal_hold ? (
        // E7: the 50/50 renewal-hold block - LOUD, with the full provenance
        // (the row cells above already carry the paid-half figures).
        <div className="iv-doc-excluded">
          <span className="iv-doc-excluded-glyph" aria-hidden="true">{G.doubleBar}</span>
          <div>
            <strong>
              50/50 renewal hold {G.middot}{' '}
              {holdBlockHeadline(data.renewal_hold)}.
            </strong>{' '}
            {data.renewal_hold.note}
          </div>
        </div>
      ) : null}
      {data.zero_payout ? (
        // PAY-3 (AUD-P3-003): the audit generated and STORED a Rs 0.00 advice
        // + MIS for a real partner, with no marker on either document - a nil
        // row looked exactly like a row that paid. The whole-document case is
        // the loud one: it is an advice that advises no payment.
        <div className={'iv-doc-excluded' + (data.zero_payout.whole_document
          || data.zero_payout.unexplained_rows > 0 ? ' zero' : '')}>
          <span className="iv-doc-excluded-glyph" aria-hidden="true">{G.doubleBar}</span>
          <div>
            <strong>
              {data.zero_payout.whole_document
                ? 'This document totals ZERO.'
                : 'Pays nothing ' + G.middot + ' ' + data.zero_payout.rows
                  + ' polic' + (data.zero_payout.rows === 1 ? 'y' : 'ies') + '.'}
            </strong>{' '}
            {data.zero_payout.note}
          </div>
        </div>
      ) : null}
      {data.unapproved ? (
        // s71: the unapproved-members marker, in the document's own hold
        // treatment. The figures below are correct as calculated; what is
        // missing is a signature, and the document says so.
        <div className="iv-doc-excluded">
          <span className="iv-doc-excluded-glyph" aria-hidden="true">{G.doubleBar}</span>
          <div>
            <strong>
              Not yet approved {G.middot} {data.unapproved.count} of{' '}
              {data.unapproved.total} polic
              {data.unapproved.total === 1 ? 'y' : 'ies'}:{' '}
              {data.unapproved.policy_nos.join(', ')}.
            </strong>{' '}
            {data.unapproved.note}
          </div>
        </div>
      ) : null}
      {data.held_excluded.length > 0 ? (
        <div className="iv-doc-excluded">
          <span className="iv-doc-excluded-glyph" aria-hidden="true">{G.doubleBar}</span>
          <div>
            <strong>
              {data.held_excluded.length} held polic
              {data.held_excluded.length === 1 ? 'y' : 'ies'} excluded from the total.
            </strong>{' '}
            A held policy is surfaced but never paid on an estimate:{' '}
            {data.held_excluded.map((h) => `${h.policy_no} (${h.reason})`).join('; ')}.
          </div>
        </div>
      ) : null}
      <div className="iv-doc-note">{data.note}</div>
    </>
  );
}

// ---- Partner Payout Advice -------------------------------------------------

// A field finance has not supplied yet. Said plainly on the document rather
// than left blank (which reads as "nil") or invented.
const NOT_ON_RECORD = 'Not on record';

function AdviceBody({ data }: { data: PayoutAdviceDocument }) {
  const gst = data.gst;
  const supply = data.place_of_supply;
  // ADVICE FOOT: the explicit signed paisa line so the vertical arithmetic
  // foots (taxable + GST - TDS + adjustment = net). Server-computed; absent
  // when clean. Rides the non-net side - net is never adjusted.
  const adjustment = adjustmentLineText(data.rounding_adjustment);
  return (
    <>
      <div className="iv-doc-meta">
        <div>
          <div className="iv-doc-meta-label">Partner (referral services)</div>
          <div className="iv-doc-meta-val">{data.supplier.name}</div>
          <div className="iv-doc-meta-sub">
            {data.supplier.address ?? 'Registered address: ' + NOT_ON_RECORD}
          </div>
          <div className="iv-doc-meta-sub">
            GSTIN: {data.supplier.gstin ?? NOT_ON_RECORD} {G.middot}{' '}
            PAN: {data.supplier.pan ?? NOT_ON_RECORD} {G.middot}{' '}
            State: {data.supplier.state ?? NOT_ON_RECORD}
          </div>
        </div>
        <div className="iv-doc-meta-right">
          <div className="iv-doc-meta-label">Advice no.</div>
          <div className="iv-doc-meta-val mono">{data.advice_no}</div>
          <div className="iv-doc-meta-sub">{data.cycle_label}</div>
          <div className="iv-doc-meta-sub">
            Advice date: {data.advice_date_label}
          </div>
        </div>
      </div>
      <div className="iv-doc-recipient">
        Raised by <strong>{data.recipient.name}</strong>
        {' '}({data.recipient.state ?? NOT_ON_RECORD}) {G.middot}{' '}
        HSN/SAC: {data.hsn_sac ?? NOT_ON_RECORD} {G.middot}{' '}
        Terms: {data.payment_terms ?? NOT_ON_RECORD}
        <div>
          {data.recipient.address ?? 'Registered address: ' + NOT_ON_RECORD}
        </div>
        <div>
          GSTIN: {data.recipient.gstin ?? NOT_ON_RECORD} {G.middot}{' '}
          PAN: {data.recipient.pan ?? NOT_ON_RECORD}
        </div>
      </div>

      <table className="iv-doc-summary">
        <tbody>
          {data.renewal_hold ? (
            // E7: the hold provenance prints ABOVE the taxable value - gross
            // before hold, less the withheld half, equals the taxable value
            // the GST/TDS below are computed on (statutory on the paid half).
            <>
              <tr>
                <td>Gross referral (before renewal hold)</td>
                <td className="num mono">
                  {formatMoney(data.renewal_hold.full_gross)}
                </td>
              </tr>
              <tr className="iv-doc-holdline">
                <td>{holdLineLabel(data.renewal_hold)}</td>
                <td className="num mono">
                  {G.minus}{formatMoney(data.renewal_hold.held_total)}
                </td>
              </tr>
            </>
          ) : null}
          {data.adjustments ? (
            // ADJ-1 build note 4: the taxable value's composition - the
            // policy rows' referral fees, then each released adjustment as
            // ITS OWN line (the server's label) - so the figure below
            // visibly foots them. GST, TDS and net are the whole document's.
            <>
              <tr className="iv-doc-holdline">
                <td>{REFERRAL_FEES_LABEL}</td>
                <td className="num mono">{formatMoney(data.referral_fees)}</td>
              </tr>
              {data.adjustments.rows.map((line) => (
                <tr key={line.adjustment_id} className="iv-doc-holdline">
                  <td>{line.label}</td>
                  <td className="num mono">{formatMoney(line.gross)}</td>
                </tr>
              ))}
            </>
          ) : null}
          <tr>
            <td>Taxable value (referral fees)</td>
            <td className="num mono">{formatMoney(data.taxable_value)}</td>
          </tr>
          {!gst.applicable ? (
            <tr>
              <td>GST</td>
              <td className="num iv-doc-na">Not applicable</td>
            </tr>
          ) : gst.split_withheld ? (
            // The AMOUNT is certain; only its CGST/SGST-vs-IGST attribution is
            // not. Show the total, withhold the split (see the notice below).
            <tr>
              <td>GST{rateSuffix(gst.igst_pct)}</td>
              <td className="num mono">{formatMoney(gst.total)}</td>
            </tr>
          ) : gst.intra_state ? (
            <>
              <tr>
                <td>CGST{rateSuffix(gst.cgst_pct)}</td>
                <td className="num mono">{formatMoney(gst.cgst)}</td>
              </tr>
              <tr>
                <td>SGST{rateSuffix(gst.sgst_pct)}</td>
                <td className="num mono">{formatMoney(gst.sgst)}</td>
              </tr>
            </>
          ) : (
            <tr>
              <td>IGST{rateSuffix(gst.igst_pct)}</td>
              <td className="num mono">{formatMoney(gst.igst)}</td>
            </tr>
          )}
          <tr>
            <td>
              TDS u/s {data.tds.section}
              {data.tds.pct ? ` @ ${data.tds.pct}%` : ''}
              {' '}({data.tds.basis_label})
            </td>
            <td className="num mono">{G.minus}{formatMoney(data.tds.amount)}</td>
          </tr>
          {adjustment ? (
            <tr>
              <td>{ADJUSTMENT_LABEL}</td>
              <td className="num mono">{adjustment}</td>
            </tr>
          ) : null}
          <tr className="iv-doc-summary-net">
            <td>Net payable</td>
            <td className="num mono">{formatMoney(data.net_payable)}</td>
          </tr>
          {data.recoveries ? (
            // GAP-S5a R2: net payable stays the members' net (it reconciles
            // to the MIS); the deduction and the amount payable print under it.
            <>
              <tr className="iv-doc-holdline">
                <td>Less: recoveries ({data.recoveries.count})</td>
                <td className="num mono">{G.minus}{formatMoney(data.recoveries.total)}</td>
              </tr>
              <tr className="iv-doc-summary-net">
                <td>Amount payable</td>
                <td className="num mono">{formatMoney(data.amount_payable)}</td>
              </tr>
            </>
          ) : null}
        </tbody>
      </table>

      <div className="iv-doc-reconcile">
        <span aria-hidden="true">{G.check}</span> Reconciles to the Partner
        Payout MIS net ({formatMoney(data.reconciles_to_mis)}).
      </div>
      {data.adjustments ? (
        // ADJ-1 build note 4: the adjustments block on the advice too - every
        // line with its reason and its own GST / TDS (the server's words).
        <div className="iv-doc-excluded">
          <span className="iv-doc-excluded-glyph" aria-hidden="true">{G.plus}</span>
          <div>
            <strong>Adjustments {G.middot} {adjustmentBlockHeadline(data.adjustments)}.</strong>{' '}
            {data.adjustments.rows.map((r) => (
              <span key={r.adjustment_id}>
                {r.label} {G.dash} {r.reason} (gross {formatMoney(r.gross)}, GST{' '}
                {formatMoney(r.gst)}, TDS {formatMoney(r.tds)}, net {formatMoney(r.net)}).{' '}
              </span>
            ))}
            {data.adjustments.note}
          </div>
        </div>
      ) : null}
      {data.carried_in && data.carried_in.count > 0 ? (
        // LATE-RELEASE-1: the same sentence the MIS carries - the two
        // documents leave together.
        <div className="iv-doc-carried">
          <div>
            <strong>
              Carried from {data.carried_in.from.join(' and ')} {G.middot}{' '}
              {data.carried_in.count} polic{data.carried_in.count === 1 ? 'y' : 'ies'}
              {data.carried_in.net !== null
                ? ', net ' + formatMoney(data.carried_in.net) : ''}.
            </strong>{' '}
            {data.carried_in.note}
          </div>
        </div>
      ) : null}
      {data.renewal_hold ? (
        <div className="iv-doc-excluded">
          <span className="iv-doc-excluded-glyph" aria-hidden="true">{G.doubleBar}</span>
          <div>
            <strong>
              50/50 renewal hold {G.middot}{' '}
              {holdBlockHeadline(data.renewal_hold)}.
            </strong>{' '}
            {data.renewal_hold.note}
          </div>
        </div>
      ) : null}
      {data.zero_payout ? (
        // PAY-3 (AUD-P3-003): the audit generated and STORED a Rs 0.00 advice
        // + MIS for a real partner, with no marker on either document - a nil
        // row looked exactly like a row that paid. The whole-document case is
        // the loud one: it is an advice that advises no payment.
        <div className={'iv-doc-excluded' + (data.zero_payout.whole_document
          || data.zero_payout.unexplained_rows > 0 ? ' zero' : '')}>
          <span className="iv-doc-excluded-glyph" aria-hidden="true">{G.doubleBar}</span>
          <div>
            <strong>
              {data.zero_payout.whole_document
                ? 'This document totals ZERO.'
                : 'Pays nothing ' + G.middot + ' ' + data.zero_payout.rows
                  + ' polic' + (data.zero_payout.rows === 1 ? 'y' : 'ies') + '.'}
            </strong>{' '}
            {data.zero_payout.note}
          </div>
        </div>
      ) : null}
      {data.unapproved ? (
        // s71: the unapproved-members marker, in the document's own hold
        // treatment. The figures below are correct as calculated; what is
        // missing is a signature, and the document says so.
        <div className="iv-doc-excluded">
          <span className="iv-doc-excluded-glyph" aria-hidden="true">{G.doubleBar}</span>
          <div>
            <strong>
              Not yet approved {G.middot} {data.unapproved.count} of{' '}
              {data.unapproved.total} polic
              {data.unapproved.total === 1 ? 'y' : 'ies'}:{' '}
              {data.unapproved.policy_nos.join(', ')}.
            </strong>{' '}
            {data.unapproved.note}
          </div>
        </div>
      ) : null}
      {gst.split_withheld ? (
        // LOUD, in the document's hold treatment: a withheld split must never
        // read as a quiet omission.
        <div className="iv-doc-excluded">
          <span className="iv-doc-excluded-glyph" aria-hidden="true">{G.doubleBar}</span>
          <div>
            <strong>GST split withheld.</strong> {supply.note}
          </div>
        </div>
      ) : null}
      {data.gst_not_applicable_note ? (
        <div className="iv-doc-note">{data.gst_not_applicable_note}</div>
      ) : null}
      {gst.split_withheld ? null : (
        <div className="iv-doc-note">{supply.note}</div>
      )}
      <div className="iv-doc-note">{data.legal_note}</div>
    </>
  );
}
