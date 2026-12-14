import { useEffect, useState } from 'react';
import { ApiError } from '../../api/client';
import { dateTimeShort } from '../../lib/format';
import { G } from '../../lib/glyphs';
import type { HistoryRow, TeamClient } from './teamSplitClient';
import { changeWords } from './teamSplitLogic';

// Who changed what on this partner's team and rules, newest first. Read
// straight from the audit log; nothing here can be edited.

export function ChangesPanel({ client }: { client: TeamClient }) {
  const [rows, setRows] = useState<HistoryRow[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [downloadError, setDownloadError] = useState<string | null>(null);

  useEffect(() => {
    let live = true;
    client.history()
      .then((d) => { if (live) setRows(d.rows); })
      .catch((e) => { if (live) setError(e instanceof ApiError ? e.message : 'Could not load the changes.'); });
    return () => { live = false; };
  }, [client]);

  async function download() {
    setDownloadError(null);
    try {
      await client.download('changes');
    } catch (e) {
      setDownloadError(e instanceof ApiError ? e.message : 'Could not download the file.');
    }
  }

  if (error) {
    return (
      <div className="state state-error" role="alert">
        <div className="state-title">Could not load the changes</div>
        <div className="state-text">{error}</div>
      </div>
    );
  }
  if (!rows) {
    return <div className="state" aria-busy="true"><div className="state-title">Loading the changes...</div></div>;
  }
  if (rows.length === 0) {
    return <div className="state"><div className="state-title">No changes yet</div></div>;
  }
  return (
    <div>
      <div className="ts-toolbar">
        <div className="ts-toolbar-note">
          The latest {rows.length} {rows.length === 1 ? 'change' : 'changes'}. The download has all of them.
        </div>
        <span className="ts-toolbar-gap" />
        <button type="button" className="btn btn-secondary" onClick={() => void download()}>
          Download changes
        </button>
      </div>
      {downloadError ? <div className="ts-inline-error" role="alert">{downloadError}</div> : null}
      <div className="ts-table-wrap">
        <table className="ts-table">
          <thead><tr><th>When</th><th>Who</th><th>What</th><th>Detail</th></tr></thead>
          <tbody>
            {rows.map((h, i) => (
              <tr key={h.when + i} className="ts-row">
                <td className="ts-nowrap">{dateTimeShort(h.when)}</td>
                <td>{h.who ?? G.dash}</td>
                <td className="ts-nowrap">{h.action_label}</td>
                <td className="ts-change">{changeWords(h.before, h.after) || G.dash}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
