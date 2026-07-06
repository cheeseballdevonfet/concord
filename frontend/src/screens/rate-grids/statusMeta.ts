import type { GridStatus } from './synthesize';

export interface StatusMeta { label: string; fg: string; bg: string; dot: string; }

// Status vocabulary from the design's meta() (minus the invented "draft").
// Hold-blue for scheduled, green for active, faint for expired.
export function gridStatusMeta(status: GridStatus): StatusMeta {
  switch (status) {
    case 'active':
      return { label: 'Active', fg: 'var(--ok)', bg: 'var(--ok-bg)', dot: 'var(--ok)' };
    case 'scheduled':
      return { label: 'Scheduled', fg: 'var(--hold)', bg: 'var(--hold-bg)', dot: 'var(--hold)' };
    case 'expired':
      return { label: 'Expired', fg: 'var(--faint)', bg: 'var(--chip)', dot: 'var(--faint-2)' };
  }
}
