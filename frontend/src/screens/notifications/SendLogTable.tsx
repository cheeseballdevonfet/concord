import type { NotificationItem } from '../../api/types';
import { G } from '../../lib/glyphs';
import { severityMeta } from './notifMeta';
import { fmtWhen } from './time';

// The send-log view (U-8, spec screen 11). A dispatch-oriented framing of the
// SAME staged rows: who a message WOULD reach, and its delivery status. Every
// row is STAGED because no dispatch path exists (seam (b)) - the status column
// is built for the future SENT / FAILED states a gated-sends sprint will write.

interface Props {
  items: NotificationItem[];
  onOpen: (recordId: number) => void;
}

export function SendLogTable({ items, onOpen }: Props) {
  return (
    <div className="nt-logwrap">
      <table className="nt-log">
        <thead>
          <tr>
            <th className="nt-nowrap">Staged</th>
            <th>Event</th>
            <th>Message</th>
            <th>Would notify</th>
            <th className="nt-nowrap">Status</th>
          </tr>
          <tr className="nt-head-rule"><td colSpan={5} /></tr>
        </thead>
        <tbody>
          {items.map((item) => {
            const sev = severityMeta(item.severity);
            const recipients = item.recipient_hint
              || (item.recipient_emails.length
                ? item.recipient_emails.join(', ') : '-');
            return (
              <tr key={item.id} className="nt-log-row">
                <td className="nt-nowrap mono muted"
                    title={new Date(item.created_at).toLocaleString()}>
                  {fmtWhen(item.created_at)}
                </td>
                <td className="nt-nowrap">
                  <span className="nt-sev-dot" style={{ background: sev.fg }}
                        aria-hidden="true" />
                  {item.kind_label}
                </td>
                <td>
                  {item.commission_record !== null ? (
                    <button
                      type="button"
                      className="nt-log-link"
                      onClick={() => onOpen(item.commission_record as number)}
                    >
                      {item.title} {G.neArrow}
                    </button>
                  ) : (
                    <span>{item.title}</span>
                  )}
                </td>
                <td className="muted">{recipients}</td>
                <td className="nt-nowrap">
                  <span className="nt-status-pill">{item.status_label}</span>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
