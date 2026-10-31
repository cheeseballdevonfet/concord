import { useState } from 'react';
import { Link } from 'react-router-dom';
import type { VendorRow } from '../../api/types';
import { DetailDrawer } from '../../components/DetailDrawer';
import { G } from '../../lib/glyphs';
import { diffRows, drawerSub, vendorRowStatusMeta } from './vendorLogic';

// The row detail drawer (DR-3b spec section 4.5): the verbatim reason, the
// additive proposals, the current-vs-vendor diff table (differing fields
// highlighted; unknown master values are an honest dash - this screen never
// fetches or guesses partner state), and the raw payload item (provenance -
// the exact object the vendor sent, unknown keys included). READ-ONLY by
// design: nothing is fixed in place here (NOT a partner editor - a conflict
// resolves at the source or on the Partners screen).
export function VendorRowDrawer({ open, row, onClose }: {
  open: boolean;
  row: VendorRow | null;
  onClose: () => void;
}) {
  const [rawOpen, setRawOpen] = useState(false);

  const meta = row ? vendorRowStatusMeta(row.status) : null;
  const proposals = row?.diff.proposals ?? {};
  const identity = row?.diff.identity;
  const conflict = row?.status === 'CONFLICT';

  return (
    <DetailDrawer
      open={open}
      onClose={onClose}
      ariaLabel={row ? (row.name || 'Vendor row') + ' - payload row '
        + row.source_index : 'Vendor row'}
      badge={meta ? {
        label: meta.label, fg: meta.fg, bg: meta.bg, glyph: meta.glyph,
      } : null}
      heading={row ? (row.name || G.dash) : undefined}
      sub={row ? drawerSub(row) : undefined}
      actions={row ? (
        <>
          <span className="vs-d-foot">
            {conflict
              ? 'Read-only ' + G.dash + ' nothing is fixed in place here.'
              : 'Applied by the batch commit, not here.'}
          </span>
          {conflict ? (
            <Link to="/partners" className="btn btn-secondary vs-btn-sm">
              Resolve on Partners {G.neArrow}
            </Link>
          ) : null}
          <button
            type="button"
            className="btn btn-secondary vs-btn-sm"
            onClick={onClose}
          >
            Close
          </button>
        </>
      ) : null}
    >
      {row ? (
        <div>
          {row.reason ? (
            <div className="vs-d-alert" role="alert">
              <span aria-hidden="true">{G.triangle}</span>
              <span>{row.reason}</span>
            </div>
          ) : null}
          {row.commit_blocked_reason ? (
            <div className="vs-d-alert vs-d-blocked">
              <span aria-hidden="true">{G.doubleBar}</span>
              <span>
                Commit will skip this row: {row.commit_blocked_reason}
              </span>
            </div>
          ) : null}

          {identity ? (
            <div className="vs-d-alert" role="alert">
              <span aria-hidden="true">{G.triangle}</span>
              <span>
                Identity split: code resolves to{' '}
                <strong>{identity.code_partner}</strong> but the name resolves
                to <strong>{identity.name_partner}</strong>.
              </span>
            </div>
          ) : null}

          {row.diff.gstin_note ? (
            <div className="vs-d-alert" role="alert">
              <span aria-hidden="true">{G.triangle}</span>
              <span>{row.diff.gstin_note}</span>
            </div>
          ) : null}

          {row.diff.pan_note ? (
            <div className="vs-d-alert" role="alert">
              <span aria-hidden="true">{G.triangle}</span>
              <span>{row.diff.pan_note}</span>
            </div>
          ) : null}

          {row.diff.address_note ? (
            <div className="vs-d-alert" role="alert">
              <span aria-hidden="true">{G.triangle}</span>
              <span>{row.diff.address_note}</span>
            </div>
          ) : null}

          {row.diff.state_note ? (
            <div className="vs-d-alert" role="alert">
              <span aria-hidden="true">{G.triangle}</span>
              <span>{row.diff.state_note}</span>
            </div>
          ) : null}

          {proposals.code_fill || proposals.alias_add || proposals.state_fill
            || proposals.gstin_fill || proposals.pan_fill
            || proposals.address_fill ? (
            <div className="vs-d-proposals">
              <h3 className="vs-d-section">
                Additive proposals {G.middot} applied on commit
              </h3>
              {proposals.code_fill ? (
                <div className="vs-d-proposal">
                  <span className="vs-d-proposal-glyph" aria-hidden="true">
                    {G.check}
                  </span>
                  <div>
                    <div className="vs-d-proposal-title">
                      Will fill empty code:{' '}
                      <span className="mono">{proposals.code_fill}</span>
                    </div>
                    <div className="vs-d-proposal-text">
                      The partner has no code today; the vendor&apos;s code is
                      recorded. No existing value is overwritten.
                    </div>
                  </div>
                </div>
              ) : null}
              {proposals.alias_add ? (
                <div className="vs-d-proposal">
                  <span className="vs-d-proposal-glyph" aria-hidden="true">
                    {G.check}
                  </span>
                  <div>
                    <div className="vs-d-proposal-title">
                      Will add alias:{' '}
                      <span className="mono">{proposals.alias_add}</span>
                    </div>
                    <div className="vs-d-proposal-text">
                      The vendor&apos;s spelling is recorded as an alias of the
                      matched partner, so future files resolve to it.
                    </div>
                  </div>
                </div>
              ) : null}
              {proposals.gstin_fill ? (
                <div className="vs-d-proposal">
                  <span className="vs-d-proposal-glyph" aria-hidden="true">
                    {G.check}
                  </span>
                  <div>
                    <div className="vs-d-proposal-title">
                      Will fill GSTIN:{' '}
                      <span className="mono">{proposals.gstin_fill}</span>
                    </div>
                    <div className="vs-d-proposal-text">
                      The partner has no GSTIN on record; the vendor&apos;s is
                      recorded (printed on the payout advice when held). No
                      existing value is overwritten.
                    </div>
                  </div>
                </div>
              ) : null}
              {proposals.pan_fill ? (
                <div className="vs-d-proposal">
                  <span className="vs-d-proposal-glyph" aria-hidden="true">
                    {G.check}
                  </span>
                  <div>
                    <div className="vs-d-proposal-title">
                      Will fill PAN:{' '}
                      <span className="mono">{proposals.pan_fill}</span>
                    </div>
                    <div className="vs-d-proposal-text">
                      The partner has no PAN on record; the API&apos;s is
                      recorded and printed on the payout advice. It changes no
                      payout. No existing value is overwritten.
                    </div>
                  </div>
                </div>
              ) : null}
              {proposals.address_fill ? (
                <div className="vs-d-proposal">
                  <span className="vs-d-proposal-glyph" aria-hidden="true">
                    {G.check}
                  </span>
                  <div>
                    <div className="vs-d-proposal-title">
                      Will fill address:{' '}
                      <span>{proposals.address_fill}</span>
                    </div>
                    <div className="vs-d-proposal-text">
                      The partner has no address on record; the API&apos;s is
                      recorded and printed on the payout advice. It changes no
                      payout. No existing value is overwritten.
                    </div>
                  </div>
                </div>
              ) : null}
              {proposals.state_fill ? (
                <div className="vs-d-proposal">
                  <span className="vs-d-proposal-glyph" aria-hidden="true">
                    {G.check}
                  </span>
                  <div>
                    <div className="vs-d-proposal-title">
                      Will fill state:{' '}
                      <span className="mono">
                        {row.state || 'from GSTIN'} ({proposals.state_fill})
                      </span>
                    </div>
                    <div className="vs-d-proposal-text">
                      The partner has no place of supply on record; the
                      vendor&apos;s state maps to this GST code. It sets only how
                      the payout advice presents GST (CGST/SGST vs IGST), never
                      the amount. No existing value is overwritten.
                    </div>
                  </div>
                </div>
              ) : null}
            </div>
          ) : null}

          <h3 className="vs-d-section">Current vs vendor</h3>
          <div className="vs-difftable">
            <div className="vs-diffrow head">
              <span className="vs-diffcell">FIELD</span>
              <span className="vs-diffcell">PARTNER MASTER</span>
              <span className="vs-diffcell">VENDOR SENT</span>
            </div>
            {diffRows(row).map((d) => (
              <div
                key={d.field}
                className={'vs-diffrow'
                  + (d.highlight ? ' ' + d.highlight : '')}
              >
                <span className="vs-diffcell lab">{d.field}</span>
                <span className="vs-diffcell">{d.current}</span>
                <span className="vs-diffcell vendor">
                  {d.vendor}
                  {d.highlight ? (
                    <span className="vs-diff-tag">
                      {d.highlight === 'differs' ? 'DIFFERS' : 'FILL'}
                    </span>
                  ) : null}
                </span>
              </div>
            ))}
          </div>

          <div className="vs-d-note">
            {conflict
              ? 'A commit never applies a conflict. It stays surfaced here '
                + 'until a human changes it at the source or on the Partners '
                + 'screen.'
              : 'Master values are only shown where the classifier recorded '
                + 'them; a dash is honest absence, never a guess.'}
          </div>

          <div className="vs-d-raw">
            <button
              type="button"
              className="vs-d-rawtoggle"
              aria-expanded={rawOpen}
              onClick={() => setRawOpen((v) => !v)}
            >
              <span aria-hidden="true">
                {rawOpen ? G.caretDown : G.arrow}
              </span>
              RAW PAYLOAD ITEM
              <span className="vs-d-rawhint">
                the exact object the vendor sent
              </span>
            </button>
            {rawOpen ? (
              <pre className="vs-d-rawpre">
                {JSON.stringify(row.raw, null, 2)}
              </pre>
            ) : null}
          </div>
        </div>
      ) : null}
    </DetailDrawer>
  );
}
