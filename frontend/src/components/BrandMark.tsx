import { useState } from 'react';
import spriteUrl from '../assets/concord-book-sprite.webp';
import './brandmark.css';

// The animated Concord brand mark: the hand-drawn open-book loop (supplied as
// an mp4, 2026-07-21) rebuilt as a 96-frame (48-col x 2-row) transparent
// sprite at 24fps. The source video bakes a gray "transparency" checkerboard
// into its pixels (mp4 carries no alpha channel), so the checker was keyed out
// offline and the frames recomposed onto real alpha - the mark sits directly
// on any surface in BOTH themes. A composed CSS steps() pair plays it (see
// brandmark.css): no <video> element, no audio track, one cached image
// request.
//
//   loop  - plays continuously (login card, boot screen)
//   hover - rests on frame 0, plays while pointer-hovered (the rail brand)
//   none  - static resting frame
//
// prefers-reduced-motion always wins (see brandmark.css) and shows the
// resting frame. Decorative by construction (aria-hidden): the accessible
// name lives on whatever labelled control or heading accompanies the mark.
export type BrandMarkMode = 'loop' | 'hover' | 'none';

export function BrandMark({ mode = 'loop', width, className }: {
  mode?: BrandMarkMode;
  /** Rendered width in px; height follows the sprite's 320:189 frame. */
  width: number;
  className?: string;
}) {
  const [hovered, setHovered] = useState(false);
  const playing = mode === 'loop' || (mode === 'hover' && hovered);
  return (
    <span
      className={'brandmark' + (playing ? '' : ' brandmark-static')
        + (className ? ' ' + className : '')}
      style={{ width }}
      aria-hidden="true"
      onMouseEnter={mode === 'hover' ? () => setHovered(true) : undefined}
      onMouseLeave={mode === 'hover' ? () => setHovered(false) : undefined}
    >
      <img className="brandmark-strip" src={spriteUrl} alt="" draggable={false} />
    </span>
  );
}
