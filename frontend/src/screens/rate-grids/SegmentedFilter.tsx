import { useRef } from 'react';

// Animated segmented filter: an accent thumb slides under the active segment
// (transform .32s overshoot). Fixed-width segments keep the thumb math trivial
// (matches the design prototypes exactly - Rate Grids uses 88px, Master Payout
// 120px, so the width is a prop). It is a SINGLE-select control, so it uses
// radiogroup/radio semantics with roving tabindex + arrow-key navigation (WCAG:
// a tablist would require a tabpanel + this keyboard model).
// count is optional: a filter uses it (a per-segment tally); a plain PICKER
// (e.g. the Reports report-selector) omits it, and the count badge is hidden.
export interface Segment { key: string; label: string; count?: number; }

export function SegmentedFilter({
  segments, active, onChange, label, segWidth = 88, disabled = false,
}: {
  segments: Segment[];
  active: string;
  onChange: (key: string) => void;
  label: string;
  segWidth?: number;
  // Optional (default false, so every existing caller is unchanged): while
  // disabled, no segment takes focus or fires - used to freeze the control
  // during an in-flight action (e.g. the ledger record modal's PAID/PARTIAL
  // toggle during the POST), so it is never a focusable node inside a busy /
  // aria-hidden region.
  disabled?: boolean;
}) {
  const idx = Math.max(0, segments.findIndex((s) => s.key === active));
  const refs = useRef<Array<HTMLButtonElement | null>>([]);

  function move(to: number) {
    const n = segments.length;
    const next = ((to % n) + n) % n;
    onChange(segments[next].key);
    refs.current[next]?.focus();
  }

  function onKeyDown(e: React.KeyboardEvent<HTMLDivElement>) {
    if (disabled) return;
    switch (e.key) {
      case 'ArrowRight':
      case 'ArrowDown': e.preventDefault(); move(idx + 1); break;
      case 'ArrowLeft':
      case 'ArrowUp': e.preventDefault(); move(idx - 1); break;
      case 'Home': e.preventDefault(); move(0); break;
      case 'End': e.preventDefault(); move(segments.length - 1); break;
      default: break;
    }
  }

  return (
    <div
      className={'segmented' + (disabled ? ' is-disabled' : '')}
      role="radiogroup"
      aria-label={label}
      aria-disabled={disabled || undefined}
      onKeyDown={onKeyDown}
    >
      <span
        className="segmented-thumb"
        style={{ transform: `translateX(${idx * segWidth}px)`, width: segWidth }}
        aria-hidden="true"
      />
      {segments.map((s, i) => (
        <button
          key={s.key}
          type="button"
          role="radio"
          aria-checked={s.key === active}
          // While disabled every segment leaves the tab order (never a
          // focusable node inside a busy region); the disabled attribute also
          // blocks the click + pointer.
          tabIndex={disabled ? -1 : (s.key === active ? 0 : -1)}
          disabled={disabled}
          ref={(el) => { refs.current[i] = el; }}
          className={'segmented-btn' + (s.key === active ? ' active' : '')}
          style={{ width: segWidth }}
          onClick={() => onChange(s.key)}
        >
          {s.label}
          {s.count !== undefined ? (
            <span className="segmented-count">{s.count}</span>
          ) : null}
        </button>
      ))}
    </div>
  );
}
