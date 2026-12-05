import { useState, useEffect, useCallback } from 'react';

const THEME_PREF_KEY = 'career_bhaiya_theme_pref';
const LEGACY_THEME_KEY = 'campus_atelier_theme';

export type ThemePreference = 'light' | 'dark' | 'system';
export type ResolvedThemeMode = 'light' | 'dark';

function detectSystemTheme(): ResolvedThemeMode {
  try {
    if (typeof window !== 'undefined' && window.matchMedia?.('(prefers-color-scheme: dark)').matches) {
      return 'dark';
    }
  } catch {
    // Ignore matchMedia restrictions in test environments
  }
  return 'light';
}

function readStoredPreference(): ThemePreference {
  try {
    const saved = window.localStorage?.getItem(THEME_PREF_KEY);
    if (saved === 'light' || saved === 'dark' || saved === 'system') return saved;
    const legacy = window.localStorage?.getItem(LEGACY_THEME_KEY);
    if (legacy === 'light' || legacy === 'dark') return legacy;
  } catch {
    // Ignore storage restrictions
  }
  return 'system';
}

export function useTheme() {
  const [preference, setPreferenceState] = useState<ThemePreference>(() => readStoredPreference());
  const [systemTheme, setSystemTheme] = useState<ResolvedThemeMode>(() => detectSystemTheme());

  useEffect(() => {
    if (typeof window === 'undefined' || !window.matchMedia) return;
    const mq = window.matchMedia('(prefers-color-scheme: dark)');
    const handler = (e: MediaQueryListEvent) => setSystemTheme(e.matches ? 'dark' : 'light');
    if (mq.addEventListener) {
      mq.addEventListener('change', handler);
      return () => mq.removeEventListener('change', handler);
    }
    return undefined;
  }, []);

  const theme: ResolvedThemeMode = preference === 'system' ? systemTheme : preference;

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) {
      meta.setAttribute('content', theme === 'dark' ? '#191918' : '#f8f7f3');
    }
  }, [theme]);

  useEffect(() => {
    const refresh = (event: StorageEvent) => {
      if (!event.key || event.key === THEME_PREF_KEY) setPreferenceState(readStoredPreference());
    };
    window.addEventListener('storage', refresh);
    return () => window.removeEventListener('storage', refresh);
  }, []);

  const [themeIssue, setThemeIssue] = useState(false);
  const setThemePreference = useCallback((next: ThemePreference) => {
    setPreferenceState(next);
    try {
      localStorage.setItem(THEME_PREF_KEY, next);
      setThemeIssue(false);
    } catch { setThemeIssue(true); }
  }, []);

  const toggleTheme = useCallback(() => {
    setThemePreference(theme === 'dark' ? 'light' : 'dark');
  }, [theme, setThemePreference]);

  return {
    theme, themeIssue,
    preference,
    setThemePreference,
    toggleTheme,
  };
}
