import { useEffect, useState } from 'react';
import { ApiError, api } from '../../api/client';
import { useAuth } from '../../api/auth';
import type { PartnerRow } from '../../api/types';
import { G } from '../../lib/glyphs';
import { SegmentedFilter } from '../rate-grids/SegmentedFilter';
import { CallGuide } from './CallGuide';
import { KeyPanel } from './KeyPanel';
import { LeadCheck } from './LeadCheck';
import { QuoteTry } from './QuoteTry';
import { gridApi } from './gridApiClient';
import type { QuoteReference } from './gridApiClient';
import './grid-api.css';

// Grid API (GRID-API-1): the commission estimate the Beyond platform shows a
// partner on a quote. Four views of one feature - try a quote, check it on
// their live leads, the keys, and how to call it. The estimate comes from
// the same engine as the monthly run; this screen computes nothing.

type Tab = 'try' | 'leads' | 'keys' | 'guide';

export function GridApi() {
  const { state } = useAuth();
  const isAdmin = state.status === 'authed' && state.user.role === 'ADMIN';
  const [tab, setTab] = useState<Tab>('try');
  const [reference, setReference] = useState<QuoteReference | null>(null);
  const [partners, setPartners] = useState<PartnerRow[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let live = true;
    gridApi.reference()
      .then((r) => { if (live) setReference(r); })
      .catch((e) => {
        if (live) setError(e instanceof ApiError ? e.message : 'Could not load the Grid API.');
      });
    api.getPartners().then((p) => { if (live) setPartners(p); }).catch(() => undefined);
    return () => { live = false; };
  }, []);

  const segments = [
    { key: 'try', label: 'Try a quote' },
    { key: 'leads', label: 'Beyond leads' },
    ...(isAdmin ? [{ key: 'keys', label: 'API keys' }] : []),
    { key: 'guide', label: 'How to call it' },
  ];

  return (
    <div className="ga-screen">
      <div className="ga-head">
        <div>
          <div className="ga-head-title">Grid API</div>
          <div className="ga-head-sub">
            Live commission estimate for the Beyond platform {G.middot} same
            engine as the monthly run
          </div>
        </div>
        <SegmentedFilter segments={segments} active={tab}
          onChange={(k) => setTab(k as Tab)} label="Grid API view" segWidth={124} />
      </div>

      <div className="ga-banner">
        <span className="ga-banner-glyph" aria-hidden="true">{G.doubleBar}</span>
        <div>
          <div className="ga-banner-title">An estimate, never a guess</div>
          <div className="ga-banner-text">
            A quote is priced on the grid in force, by the rules the payout
            run uses. Where the run would hold, the answer is Not available.
            Nothing is saved and no customer detail is taken.
          </div>
        </div>
      </div>

      {error ? (
        <div className="state state-error" role="alert">
          <div className="state-title">Could not load the Grid API</div>
          <div className="state-text">{error}</div>
        </div>
      ) : reference === null ? (
        <div className="state" aria-busy="true">
          <div className="state-title">Loading the Grid API...</div>
        </div>
      ) : (
        <div className="ga-pane" key={tab}>
          {tab === 'try' ? <QuoteTry reference={reference} partners={partners} /> : null}
          {tab === 'leads' ? <LeadCheck /> : null}
          {tab === 'keys' && isAdmin ? <KeyPanel /> : null}
          {tab === 'guide' ? <CallGuide reference={reference} /> : null}
        </div>
      )}
    </div>
  );
}
