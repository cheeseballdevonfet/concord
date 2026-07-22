import { BrandMark } from './BrandMark';
import './brand-splash.css';

// A full-screen brand moment: the animated open-book mark over the app
// background, with a title + subtitle. Used for the app boot hold and the
// post-login welcome. `leaving` triggers the fade-out (the caller unmounts
// after the fade via useTimedSplash). The mark loops the whole time the
// splash is up - its 4s cycle is independent of how long the splash holds.
export function BrandSplash({
  title = 'Concord',
  subtitle = 'Commission & payout workspace',
  leaving = false,
  live = false,
  width = 132,
}: {
  title?: string;
  subtitle?: string;
  leaving?: boolean;
  /** Announce the title/subtitle to assistive tech (welcome message only). */
  live?: boolean;
  width?: number;
}) {
  return (
    <div
      className={'brand-splash concord-app' + (leaving ? ' leaving' : '')}
      role={live ? 'status' : undefined}
      aria-live={live ? 'polite' : undefined}
      aria-hidden={live ? undefined : true}
    >
      <div className="brand-splash-inner">
        <BrandMark mode="loop" width={width} />
        <div className="brand-splash-title">{title}</div>
        {subtitle && <div className="brand-splash-sub">{subtitle}</div>}
      </div>
    </div>
  );
}
