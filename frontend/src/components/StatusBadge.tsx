// Status chip: colored label on a matching tinted background. The LABEL is a
// redundant, non-color cue (WCAG: status is never conveyed by color alone).
// size 'lg' is the slightly larger detail-header variant (per the prototype).
export function StatusBadge({ label, fg, bg, size = 'sm' }: {
  label: string; fg: string; bg: string; size?: 'sm' | 'lg';
}) {
  return (
    <span
      className={'status-badge' + (size === 'lg' ? ' lg' : '')}
      style={{ color: fg, background: bg }}
    >
      {label}
    </span>
  );
}
