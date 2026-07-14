import type { ReactNode } from 'react';
import type { PartnerDetail } from '../../api/types';
import { DetailDrawer } from '../../components/DetailDrawer';
import { monthLabel } from '../../lib/format';
import { G } from '../../lib/glyphs';

// The partner detail pane (spec screen 10), rendered in the SHARED DetailDrawer
// shell (same slide-in + focus discipline as Master Payout / Approvals). Reads
// only: it shows every master field, the alias mappings, and the effective-
// dated slab provenance. An UNRESOLVED slab is LOUD (its exact reason), never a
// borrowed one (NO SILENT WRONG PAYOUT). This increment shows the record; the
// write actions (alias add/remove, slab assignment) are a later increment.

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="pd-field">
      <div className="pd-field-label">{label}</div>
      <div className="pd-field-value">{children}</div>
    </div>
  );
}

export function PartnerDrawer({ open, detail, loading, error, onClose }: {
  open: boolean;
  detail: PartnerDetail | null;
  loading: boolean;
  error: string | null;
  onClose: () => void;
}) {
  const res = detail?.slab_resolution;
  const resolved = !!res?.slab_code;

  return (
    <DetailDrawer
      open={open}
      onClose={onClose}
      loading={loading}
      error={error}
      ariaLabel={detail ? `${detail.name} details` : 'Partner details'}
      id={detail?.partner_code ?? undefined}
      heading={detail?.name}
      sub={detail
        ? `${detail.partner_type_label}${detail.partner_code ? ''
          : ` ${G.middot} no partner code yet`}`
        : undefined}
    >
      {detail ? (
        <>
          {/* master fields */}
          <div className="pd-section">
            <div className="pd-section-title">Master record</div>
            <div className="pd-grid">
              <Field label="GST registration">
                <span className={'pt-pill ' + (detail.gst_registered ? 'yes' : 'no')}>
                  {detail.gst_registered ? 'Registered' : 'Not registered'}
                </span>
              </Field>
              <Field label="TDS basis">{detail.tds_basis_label}</Field>
              <Field label="Relationship manager">
                {detail.rm || <span className="pt-dash">{G.dash}</span>}
              </Field>
              <Field label="Renewal-only">
                {detail.renewal_hold_flag ? 'Yes (partial-release hold rule)' : 'No'}
              </Field>
              <Field label="Partner code">
                {detail.partner_code
                  ? <span className="mono">{detail.partner_code}</span>
                  : <span className="pt-dash" title="Arrives in the partner-data Excels">{G.dash}</span>}
              </Field>
              <Field label="Notification emails">
                {detail.emails.length
                  ? <span className="mono pd-emails">{detail.emails.join(', ')}</span>
                  : <span className="pt-dash">{G.dash}</span>}
              </Field>
            </div>
          </div>

          {/* slab provenance */}
          <div className="pd-section">
            <div className="pd-section-title">Slab (which grid this partner reads)</div>
            {resolved ? (
              <div className="pd-slab-resolved">
                <span className="mono pd-slab-code">{res?.slab_code}</span>
                <span className="pd-slab-meta">
                  {res?.slab_label} {G.middot} source {res?.source === 'ASSIGNMENT'
                    ? 'effective-dated assignment' : 'legacy pointer'}
                  {' '}{G.middot} as of {res?.as_of}
                </span>
              </div>
            ) : (
              <div className="pd-slab-hold" role="note">
                <span className="pd-slab-hold-glyph" aria-hidden="true">{G.doubleBar}</span>
                <div>
                  <div className="pd-slab-hold-title">No slab resolves as of {res?.as_of}</div>
                  <div className="pd-slab-hold-reason">{res?.reason}</div>
                </div>
              </div>
            )}

            {detail.slab_assignments.length ? (
              <div className="pd-assign-list">
                {detail.slab_assignments.map((a) => (
                  <div key={a.id} className={'pd-assign' + (a.is_archived ? ' archived' : '')}>
                    <span className="mono pd-assign-slab">{a.slab_code}</span>
                    <span className="pd-assign-from">
                      from {monthLabel(a.effective_month)}
                      {a.is_archived ? ' (archived)' : ''}
                    </span>
                    {a.note ? <span className="pd-assign-note">{a.note}</span> : null}
                  </div>
                ))}
              </div>
            ) : (
              <div className="pd-empty">
                No effective-dated assignments {G.middot} resolves via the legacy
                pointer (or holds if none).
              </div>
            )}
          </div>

          {/* aliases */}
          <div className="pd-section">
            <div className="pd-section-title">
              Alias mappings {detail.aliases.length ? `(${detail.aliases.length})` : ''}
            </div>
            {detail.aliases.length ? (
              <div className="pd-alias-list">
                {detail.aliases.map((al) => (
                  <div key={al.id} className="pd-alias">
                    <span className="pd-alias-raw">
                      {G.quoteL}{al.raw_name}{G.quoteR}
                    </span>
                    <span className="pd-alias-arrow" aria-hidden="true">{G.arrow}</span>
                    <span className="pd-alias-canon mono">{detail.name}</span>
                  </div>
                ))}
              </div>
            ) : (
              <div className="pd-empty">
                No aliases. Inbound spellings must match the canonical name
                exactly, or they HOLD at ingestion (never auto-created).
              </div>
            )}
          </div>
        </>
      ) : null}
    </DetailDrawer>
  );
}
