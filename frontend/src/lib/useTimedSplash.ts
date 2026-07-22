import { useEffect, useState } from 'react';

// The overlay fade-out duration - must match brand-splash.css .leaving.
export const SPLASH_FADE_MS = 500;

export interface SplashState {
  visible: boolean;  // render the overlay
  leaving: boolean;  // add the .leaving class (fading out)
}

/**
 * Drives a brand-splash overlay's lifecycle. The overlay stays fully shown
 * while `show` is true; once BOTH the minimum `holdMs` has elapsed AND `ready`
 * is true, it fades for SPLASH_FADE_MS and then unmounts (visible -> false),
 * calling `onGone` once at the end.
 *
 *   boot:    useTimedSplash(true, authResolved, 2200)  // wait out a slow cold start
 *   welcome: useTimedSplash(justLoggedIn, true, 2400, clearJustLoggedIn)
 *
 * `ready` gates the EARLIEST the splash may leave (auth resolved); `holdMs`
 * gates the SOONEST - so a fast local load still shows the mark for a beat and
 * a slow Render cold start simply extends it. Re-triggering `show` (a fresh
 * login after logout) restarts the cycle.
 */
export function useTimedSplash(
  show: boolean,
  ready: boolean,
  holdMs: number,
  onGone?: () => void,
): SplashState {
  const [held, setHeld] = useState(false);
  const [gone, setGone] = useState(false);

  // (Re)start the hold each time the splash is (re)triggered.
  useEffect(() => {
    if (!show) return;
    setHeld(false);
    setGone(false);
    const t = setTimeout(() => setHeld(true), holdMs);
    return () => clearTimeout(t);
  }, [show, holdMs]);

  const leaving = show && held && ready && !gone;

  useEffect(() => {
    if (!leaving) return;
    const t = setTimeout(() => {
      setGone(true);
      onGone?.();
    }, SPLASH_FADE_MS);
    return () => clearTimeout(t);
  }, [leaving, onGone]);

  return { visible: show && !gone, leaving };
}
