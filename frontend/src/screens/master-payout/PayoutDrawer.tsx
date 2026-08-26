import { Link } from 'react-router-dom';
import type { PayoutDetail, PayoutDisplayStatus } from '../../api/types';
import { DetailDrawer } from '../../components/DetailDrawer';
import {
  AuditTimeline, ChainView, ProvenanceNotes, ReasonBanner,
} from '../../components/ChainView';
import { G } from '../../lib/glyphs';
import { payoutStatusMeta } from './statusMeta';

// The Master Payout derivation drawer: the SHARED DetailDrawer shell + the
// SHARED ChainView / AuditTimeline body (identical to the Approvals review
// pane). This screen is READ-ONLY - it never signs a record off; when a record
// is in the approval chain (current_step set) the action bar deep-links to the
// Approvals screen, which owns the decide flow (no duplicate decide path here).

export function PayoutDrawer({ open, detail, loading, error, gstPct, onClose }: {
  open: boolean;
  detail: PayoutDetail | null;
  loading: boolean;
  error: string | null;
  gstPct: string | null;
  onClose: () => void;
}) {
  const d = detail;
  const status: PayoutDisplayStatus = d?.display_status ?? 'calculated';
  const meta = payoutStatusMeta(status);
  const inChain = !!d?.current_step;

  return (
    <DetailDrawer
      open={open}
      onClose={onClose}
      loading={loading || !d}
      error={error}
      id={d?.policy_no}
      badge={d ? { label: meta.label, fg: meta.fg, bg: meta.bg, glyph: meta.glyph } : null}
      heading={d?.partner}
      sub={d
        ? `${d.product_label}${d.segment ? ` ${G.middot} ${d.segment}` : ''} ${G.middot} ${d.insurer}`
        : undefined}
      ariaLabel={d ? `Commission detail ${d.policy_no}` : 'Commission detail'}
      actions={inChain ? (
        <Link to="/approvals" className="btn btn-primary" onClick={onClose}>
          Review in Approvals <span aria-hidden="true">{G.neArrow}</span>
        </Link>
      ) : null}
    >
      {d ? (
        <>
          <ProvenanceNotes detail={d} />
          <ReasonBanner detail={d} />
          <ChainView detail={d} gstPct={gstPct} />
          <div className="cv-sec-label">AUDIT TRAIL</div>
          <AuditTimeline events={d.audit} />
        </>
      ) : null}
    </DetailDrawer>
  );
}
