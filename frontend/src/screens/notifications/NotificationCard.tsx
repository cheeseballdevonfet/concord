import type { NotificationItem } from '../../api/types';
import { G } from '../../lib/glyphs';
import { kindGlyph, severityMeta } from './notifMeta';
import { fmtWhen, humanEntity } from './time';

// One feed card (U-8). The severity drives the tone (icon colour + unread
// stripe); the kind drives the glyph. A card with a linked money record deep-
// links to the shared payout drawer (the same affordance the audit timeline
// uses). The recipient line is explicit that nothing is sent (seam (b)).

interface Props {
  item: NotificationItem;
  onOpen: (recordId: number) => void;
  onToggleRead: (item: NotificationItem) => void;
  busy: boolean;
}

export function NotificationCard({ item, onOpen, onToggleRead, busy }: Props) {
  const sev = severityMeta(item.severity);
  const deepLink = item.commission_record !== null;
  const provenance = item.entity_type
    ? humanEntity(item.entity_type) + ' #' + item.entity_id
    : '';
  const recipients = item.recipient_hint
    || (item.recipient_emails.length ? item.recipient_emails.join(', ') : '');

  return (
    <article className={'nt-card tone-' + sev.tone + (item.is_read ? '' : ' unread')}>
      <div
        className="nt-card-icon"
        style={{ color: sev.fg, background: sev.bg }}
        aria-hidden="true"
      >
        {kindGlyph(item.kind)}
      </div>

      <div className="nt-card-main">
        <div className="nt-card-top">
          {!item.is_read ? (
            <span className="nt-unread-dot" title="Unread" aria-label="Unread" />
          ) : null}
          <span className="nt-card-title">{item.title}</span>
        </div>

        {item.body ? <p className="nt-card-body">{item.body}</p> : null}

        <div className="nt-card-meta">
          <span className="nt-kind">{item.kind_label}</span>
          {provenance ? (
            <>
              <span className="nt-dot" aria-hidden="true">{G.middot}</span>
              <span className="mono">{provenance}</span>
            </>
          ) : null}
          <span className="nt-dot" aria-hidden="true">{G.middot}</span>
          <span>{item.actor ?? 'system'}</span>
          <span className="nt-dot" aria-hidden="true">{G.middot}</span>
          <span title={new Date(item.created_at).toLocaleString()}>
            {fmtWhen(item.created_at)}
          </span>
        </div>

        {recipients ? (
          <div
            className="nt-recipients"
            title="Staged only - no email is dispatched (no send path yet)"
          >
            <span className="nt-recip-label">Would notify</span>
            <span className="nt-recip-who">{recipients}</span>
            <span className="nt-staged-tag">staged</span>
          </div>
        ) : null}
      </div>

      <div className="nt-card-actions">
        {deepLink ? (
          <button
            type="button"
            className="nt-open"
            onClick={() => onOpen(item.commission_record as number)}
          >
            Open {G.neArrow}
          </button>
        ) : null}
        <button
          type="button"
          className="nt-readbtn"
          disabled={busy}
          onClick={() => onToggleRead(item)}
        >
          {item.is_read ? 'Mark unread' : 'Mark read'}
        </button>
      </div>
    </article>
  );
}
