// Status chip: colored label on a matching tinted background. The LABEL is a
// redundant, non-color cue (WCAG: status is never conveyed by color alone); an
// optional decorative glyph (aria-hidden) adds a redundant SHAPE cue. size 'lg'
// is the slightly larger detail-header variant (per the prototype).
export function StatusBadge({ label, fg, bg, glyph, size = 'sm' }: {
  label: string; fg: string; bg: string; glyph?: string; size?: 'sm' | 'lg';
}) {
  return (
    <span
      className={'status-badge' + (size === 'lg' ? ' lg' : '')}
      style={{ color: fg, background: bg }}
    >
      {glyph ? <span aria-hidden="true">{glyph}</span> : null}
      {label}
    </span>
  );
}
