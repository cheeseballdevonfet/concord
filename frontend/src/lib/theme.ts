// Theme: dark by default, persisted in localStorage['concord-theme'], applied
// as data-theme on <html> (index.html sets it pre-paint to avoid a flash).
import { useCallback, useState } from 'react';

export type Theme = 'dark' | 'light';
const KEY = 'concord-theme';

export function getTheme(): Theme {
  return document.documentElement.getAttribute('data-theme') === 'light'
    ? 'light' : 'dark';
}

export function setTheme(theme: Theme): void {
  document.documentElement.setAttribute('data-theme', theme);
  try {
    localStorage.setItem(KEY, theme);
  } catch {
    /* storage unavailable - the in-DOM attribute still applies for this tab */
  }
}

export function useTheme(): [Theme, () => void] {
  const [theme, setThemeState] = useState<Theme>(getTheme);
  const toggle = useCallback(() => {
    const next: Theme = getTheme() === 'light' ? 'dark' : 'light';
    setTheme(next);
    setThemeState(next);
  }, []);
  return [theme, toggle];
}
