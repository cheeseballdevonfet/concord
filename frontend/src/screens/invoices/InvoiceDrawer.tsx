import type { InvoiceDetail } from '../../api/types';
import { DetailDrawer } from '../../components/DetailDrawer';
import { DASH, dateLabel, formatMoney } from '../../lib/format';
import { G } from '../../lib/glyphs';
import { adjustmentBlockHeadline } from './documentLogic';
import { invoiceStatusMeta } from './invoiceStatusMeta';

// The per-partner batch drawer: the SHARED DetailDrawer shell + a batch summary,
// a net card, the two documents (each with Preview), the held-excluded note, a
// delivery block and the role-aware actions. An ON-HOLD partner cannot generate
// - the drawer explains why (slab / motor basis unresolved), never a fabricated
// zero (NO SILENT WRONG PAYOUT). Stage is STAGED only (seam b).
export function InvoiceDrawer({
  open, detail, loading, error, busy, actionError,
  signedBusy, signedError,
  onClose, onPreview, onGenerate, onStage, onWithdraw,
  onUploadSigned, onDownloadSigned,
}: {
  open: boolean;
  detail: InvoiceDetail | null;
  loading: boolean;
  error: string | null;
  busy: 'generate' | 'stage' | 'withdraw' | null;
  actionError: string | null;
  /** SIGNED-INVOICE-1: the signed-copy upload/download state + acts. */
  signedBusy: boolean;
  signedError: string | null;
  onClose: () => void;
  onPreview: (kind: 'mis' | 'invoice') => void;
  onGenerate: () => void;
  onStage: () => void;
  onWithdraw: () => void;
  onUploadSigned: (file: File) => void;
  onDownloadSigned: () => void;
}) {
  const d = detail;
  const meta = d ? invoiceStatusMeta(d.status) : null;
  const generated = d?.status === 'generated' || d?.status === 'staged';

  const actions = d ? (
    <>
      {d.can_generate ? (
        <button
          type="button"
          className="btn btn-primary"
          disabled={busy !== null}
          onClick={onGenerate}
        >
          {busy === 'generate' ? 'Generating...'
            : generated ? 'Regenerate' : 'Generate documents'}
        </button>
      ) : null}
      {d.can_stage ? (
        <button
          type="button"
          className="btn btn-secondary"
          disabled={busy !== null}
          onClick={onStage}
        >
          {busy === 'stage' ? 'Staging...' : 'Stage for send'}
        </button>
      ) : null}
      {d.can_withdraw ? (
        // Slice 5: the way back out of staging. Without it a staged batch is
        // terminal - it cannot be corrected, killed or re-footed by any route.
        <button
          type="button"
          className="btn btn-secondary"
          disabled={busy !== null}
          onClick={onWithdraw}
        >
          {busy === 'withdraw' ? 'Withdrawing...' : 'Withdraw from send'}
        </button>
      ) : null}
    </>
  ) : null;

  return (
    <DetailDrawer
      open={open}
      onClose={onClose}
      busy={busy !== null}
      loading={loading || !d}
      error={error}
      id={d?.partner.partner_code ?? undefined}
      badge={d && meta ? { label: meta.label, fg: meta.fg, bg: meta.bg, glyph: meta.glyph } : null}
      heading={d?.partner.name}
      sub={d
        ? `${d.partner.partner_type_label} ${G.middot} ${d.partner.gst_registered ? 'GST' : 'Non-GST'} ${G.middot} ${d.cycle_label}`
        : undefined}
      ariaLabel={d ? `Payout batch ${d.partner.name}` : 'Payout batch'}
      actions={actions}
    >
      {d ? (
        <>
          {d.generate_blocked_reason ? (
            // On-hold partner OR an E7 refused hold plan (rule fires but
            // RENEWAL_HOLD_PCT unset / a record failed the consistency
            // belt): the server's reason renders verbatim, LOUD.
            <div className="iv-dr-blocked" role="note">
              <span className="iv-dr-blocked-glyph" aria-hidden="true">{G.doubleBar}</span>
              <span>{d.generate_blocked_reason}</span>
            </div>
          ) : null}

          {/* PAY-12: why "Stage for send" is not offered - a stale figure or
              an unsigned member. The server produced this field from the day
              drift was added but NOTHING rendered it, so the action simply
              vanished with no reason attached; with a signature gate on the
              same seam that silence would be a trap. Suppressed once the
              batch is already staged, when its absence is not a refusal. */}
          {d.stage_blocked_reason && d.status !== 'staged' ? (
            <div className="iv-dr-blocked" role="note">
              <span className="iv-dr-blocked-glyph" aria-hidden="true">{G.doubleBar}</span>
              <span>{d.stage_blocked_reason}</span>
            </div>
          ) : null}

          {/* net card + derivation */}
          <div className="iv-dr-net">
            <div className="iv-dr-net-label">NET PAYABLE {G.middot} {d.policies} polic{d.policies === 1 ? 'y' : 'ies'}</div>
            <div className="iv-dr-net-fig">
              {d.net.net_payable === null ? DASH : formatMoney(d.net.net_payable)}
            </div>
            {d.net.net_payable !== null ? (
              <div className="iv-dr-deriv">
                <span className="iv-dr-chip">Gross {formatMoney(d.net.gross)}</span>
                <span>+GST</span>
                <span className="iv-dr-chip">{formatMoney(d.net.gst)}</span>
                <span>{G.minus}TDS</span>
                <span className="iv-dr-chip">{formatMoney(d.net.tds)}</span>
                <span>=</span>
                <span className="iv-dr-chip strong">{formatMoney(d.net.net_payable)}</span>
              </div>
            ) : (
              <div className="iv-dr-deriv-none">
                Nothing payable this cycle - every policy is held or unresolved.
              </div>
            )}
            {d.renewal_hold ? (
              // E7: the 50/50 renewal-hold rollup - the withheld money is
              // stated on the same card as the net it was withheld from.
              <div className="iv-dr-hold5050">
                <span aria-hidden="true">{G.doubleBar}</span>{' '}
                50/50 renewal hold {G.middot}{' '}
                {d.renewal_hold.held_total !== null
                  ? formatMoney(d.renewal_hold.held_total) : DASH} withheld
                across {d.renewal_hold.count} health renewal
                {d.renewal_hold.count === 1 ? '' : 's'} {G.middot} released on
                a qualifying fresh policy (finance rule, 2026-08-05).
              </div>
            ) : null}
            {d.carried_in && d.carried_in.count > 0 ? (
              // LATE-RELEASE-1: the policies carried in from an earlier
              // month, INSIDE the figures above ('of which') - each named
              // with the month it belongs to. Nothing computed here.
              <div className="iv-dr-recov" role="note">
                <div className="iv-dr-recov-line strong">
                  <span>
                    Of which carried from {d.carried_in.from.join(' and ')}{' '}
                    ({d.carried_in.count})
                  </span>
                  <span className="iv-dr-chip">
                    {d.carried_in.net === null ? DASH : formatMoney(d.carried_in.net)}
                  </span>
                </div>
                {(d.carried_in.rows ?? []).map((r) => (
                  <div key={r.record_id} className="iv-dr-recov-line">
                    <span><span className="mono">{r.policy_no}</span> {G.middot} {r.label}</span>
                    <span className="mono">{r.net === null ? DASH : formatMoney(r.net)}</span>
                  </div>
                ))}
                <div className="iv-dr-recov-list">{d.carried_in.note}</div>
              </div>
            ) : null}
            {d.carried_in && d.carried_in.held_back.length > 0 ? (
              // LATE-RELEASE-1: a policy that WOULD carry here but a later
              // sheet lists its number again. Held back, never paid twice;
              // the server's sentence names both rows and the way out.
              <div className="iv-dr-unapproved">
                <span aria-hidden="true">{G.doubleBar}</span>{' '}
                <strong>
                  {d.carried_in.held_back.length} polic
                  {d.carried_in.held_back.length === 1 ? 'y' : 'ies'} held
                  back from this payout
                </strong>
                {d.carried_in.held_back.map((h) => (
                  <div key={h.policy_no} className="iv-dr-unapproved-note">{h.reason}</div>
                ))}
              </div>
            ) : null}
            {d.carried_forward ? (
              // LATE-RELEASE-1: this payout's own policies it does NOT pay -
              // released after it closed. Each row says whether it is still
              // waiting or which later payout paid it.
              <div className="iv-dr-unapproved">
                <span aria-hidden="true">{G.doubleBar}</span>{' '}
                <strong>
                  {d.carried_forward.count} polic
                  {d.carried_forward.count === 1 ? 'y' : 'ies'} released after
                  this payout closed
                </strong>{' '}
                {G.middot}{' '}
                {d.carried_forward.net === null ? DASH : formatMoney(d.carried_forward.net)}
                <div className="iv-dr-unapproved-note">{d.carried_forward.note}</div>
                <details className="iv-dr-recov-list">
                  <summary>Which policies</summary>
                  <ul>
                    {(d.carried_forward.rows ?? []).map((r) => (
                      <li key={r.record_id}>
                        <span className="mono">{r.policy_no}</span>
                        {' '}{G.middot}{' '}
                        <span className="mono">{r.net === null ? DASH : formatMoney(r.net)}</span>
                        {' '}{G.middot} {r.reason}
                      </li>
                    ))}
                  </ul>
                </details>
              </div>
            ) : null}
            {d.recoveries ? (
              // GAP-S5a R2 / REC-1 addendum: the recoveries netted into this
              // payout - the deduction beside the net it comes off, and what
              // is actually paid after it. Absent when nothing nets.
              <div className="iv-dr-recov" role="note">
                <div className="iv-dr-recov-line">
                  <span>Less: recoveries ({d.recoveries.count})</span>
                  <span className="mono">{G.minus}{formatMoney(d.recoveries.total)}</span>
                </div>
                <div className="iv-dr-recov-line strong">
                  <span>Amount payable</span>
                  <span className="iv-dr-chip strong">{formatMoney(d.net.amount_payable)}</span>
                </div>
                <details className="iv-dr-recov-list">
                  <summary>
                    {d.recoveries.count} cancelled {d.recoveries.count === 1 ? 'policy' : 'policies'}
                  </summary>
                  <ul>
                    {d.recoveries.rows.map((r) => (
                      <li key={r.recovery_id}>
                        <span className="mono">{r.policy_no}</span>
                        {' '}{G.middot} cancelled {dateLabel(r.cancelled_on)}
                        {' '}{G.middot} net paid <span className="mono">{formatMoney(r.net)}</span>
                      </li>
                    ))}
                  </ul>
                </details>
              </div>
            ) : null}
            {d.adjustments ? (
              // ADJ-1 build note 4: the released adjustment lines footed INTO
              // the figures above ('of which') - each its own line with its
              // net, and an expandable list with the reasons and each line's
              // own gross / GST / TDS. Nothing computed here.
              <div className="iv-dr-recov" role="note">
                <div className="iv-dr-recov-line strong">
                  <span>Of which adjustments ({d.adjustments.count})</span>
                  <span className="iv-dr-chip">{formatMoney(d.net.adjustments)}</span>
                </div>
                {d.adjustments.rows.map((r) => (
                  <div key={r.adjustment_id} className="iv-dr-recov-line">
                    <span>{r.label}</span>
                    <span className="mono">{formatMoney(r.net)}</span>
                  </div>
                ))}
                <details className="iv-dr-recov-list">
                  <summary>{adjustmentBlockHeadline(d.adjustments)}</summary>
                  <ul>
                    {d.adjustments.rows.map((r) => (
                      <li key={r.adjustment_id}>
                        {r.label} {G.middot} {r.reason}
                        {' '}{G.middot} gross <span className="mono">{formatMoney(r.gross)}</span>
                        {' '}{G.middot} GST <span className="mono">{formatMoney(r.gst)}</span>
                        {' '}{G.middot} TDS <span className="mono">{formatMoney(r.tds)}</span>
                      </li>
                    ))}
                  </ul>
                </details>
              </div>
            ) : null}
            {d.unapproved ? (
              // s71: the unsigned members, NAMED, on the same card as the net
              // they add up to. PAY-12 (2026-08-15) changed what this costs:
              // it no longer only marks the gap - an unsigned member now
              // REFUSES the stage, so this block is the reader's first sight
              // of what is holding the package up.
              <div className="iv-dr-unapproved">
                <span aria-hidden="true">{G.doubleBar}</span>{' '}
                <strong>
                  {d.unapproved.count} of {d.unapproved.total} paid policies
                  are not approved
                </strong>{' '}
                {G.middot} {d.unapproved.policy_nos.join(', ')}
                <div className="iv-dr-unapproved-note">{d.unapproved.note}</div>
              </div>
            ) : null}
          </div>

          {/* documents (hidden when nothing is payable - an on-hold partner
              has no document to preview; the blocked banner explains why) */}
          {d.documents.some((doc) => doc.available) ? (
            <>
              <div className="iv-dr-seclabel">DOCUMENTS</div>
              <div className="iv-dr-docs">
                {d.documents.map((doc) => (
                  <div className="iv-dr-doc" key={doc.kind}>
                    <span className="iv-dr-doc-name">{doc.label}</span>
                    <button
                      type="button"
                      className="btn btn-secondary iv-btn-sm"
                      disabled={!doc.available}
                      title="Preview this document"
                      onClick={() => onPreview(doc.kind)}
                    >
                      Preview
                    </button>
                  </div>
                ))}
              </div>
            </>
          ) : null}

          {/* SIGNED-INVOICE-1: the partner-signed copy coming BACK. Shown
              once a batch exists (there is something to sign); upload is
              role-gated by the server-sent flag. Nothing is dispatched -
              this is an inbound record of the partner's signature. */}
          {d.batch_id !== null ? (
            <>
              <div className="iv-dr-seclabel">SIGNED INVOICE</div>
              <div className="iv-dr-docs">
                {d.signed_invoice ? (
                  <div className="iv-dr-doc">
                    <span className="iv-dr-doc-name" title={d.signed_invoice.filename}>
                      {d.signed_invoice.filename}
                      <span className="iv-dr-signed-meta">
                        {' '}{G.middot} {dateLabel(d.signed_invoice.uploaded_at)}
                        {d.signed_invoice.uploaded_by
                          ? <> {G.middot} by {d.signed_invoice.uploaded_by}</> : null}
                      </span>
                    </span>
                    <button
                      type="button"
                      className="btn btn-secondary iv-btn-sm"
                      disabled={signedBusy}
                      onClick={onDownloadSigned}
                    >
                      Download
                    </button>
                  </div>
                ) : (
                  <div className="iv-dr-doc">
                    <span className="iv-dr-doc-name">
                      Not received yet {G.middot} the partner signs the payout
                      advice and the signed PDF is attached here
                    </span>
                  </div>
                )}
                {d.can_upload_signed ? (
                  <label className={'btn btn-secondary iv-btn-sm iv-dr-signed-upload'
                    + (signedBusy ? ' disabled' : '')}>
                    {signedBusy ? 'Uploading...'
                      : d.signed_invoice ? 'Replace signed PDF' : 'Upload signed PDF'}
                    <input
                      type="file"
                      accept="application/pdf,.pdf"
                      style={{ display: 'none' }}
                      disabled={signedBusy}
                      onChange={(e) => {
                        const f = e.target.files?.[0];
                        e.target.value = '';
                        if (f) onUploadSigned(f);
                      }}
                    />
                  </label>
                ) : null}
                {signedError ? (
                  <div className="state state-error" role="alert">
                    <div className="state-text">{signedError}</div>
                  </div>
                ) : null}
              </div>
            </>
          ) : null}

          {/* held-excluded */}
          {d.held.length > 0 ? (
            <>
              <div className="iv-dr-seclabel">
                EXCLUDED ({d.held.length} held)
              </div>
              <div className="iv-dr-held">
                {d.held.map((h) => (
                  <div className="iv-dr-held-row" key={h.policy_no}>
                    <span className="iv-dr-held-id">{h.policy_no}</span>
                    <span className="iv-dr-held-prod">{h.product}</span>
                    <span className="iv-dr-held-reason" title={h.reason}>{h.reason}</span>
                  </div>
                ))}
                <div className="iv-dr-held-note">
                  A held policy is never paid on an estimate - it is excluded
                  from the payout total and surfaced here.
                </div>
              </div>
            </>
          ) : null}

          {/* delivery (seam b: staged only) */}
          <div className="iv-dr-seclabel">DELIVERY</div>
          <div className="iv-dr-delivery">
            <div className="iv-dr-delivery-row">
              <span className="iv-dr-delivery-label">Would reach</span>
              <span className="iv-dr-delivery-val">
                {d.delivery.recipient_emails.length > 0
                  ? d.delivery.recipient_emails.join(', ')
                  : `${d.delivery.recipient_hint} ${G.middot} no email on file`}
              </span>
            </div>
            <div className="iv-dr-delivery-note">
              <span aria-hidden="true">{G.doubleBar}</span> Email delivery is not
              enabled - staging never dispatches. Nothing leaves the platform.
            </div>
          </div>

          {actionError ? (
            <div className="state state-error" role="alert" style={{ marginTop: 12 }}>
              <div className="state-text">{actionError}</div>
            </div>
          ) : null}
        </>
      ) : null}
    </DetailDrawer>
  );
}
