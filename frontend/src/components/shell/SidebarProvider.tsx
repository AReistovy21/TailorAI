// Derived from LearnHarness (AGPL-3.0, Amos Blomqvist, github.com/amosblomqvist/learnharness); see NOTICE.md.
import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react';
import { SidebarContext } from './sidebar-context';

const STORAGE_KEY = 'tailorai:sidebar-open';
/** Below this width the sidebar auto-closes and auto-restores (640px page floor + 288px sidebar). */
export const SIDEBAR_AUTOCLOSE = 928;

function readPref(): boolean {
  try {
    return window.localStorage.getItem(STORAGE_KEY) !== 'false';
  } catch {
    return true;
  }
}

/** rendered = pref && !narrow; manual closes persist, auto-close does not touch the preference. */
export function SidebarProvider({ children }: { children: ReactNode }) {
  const [pref, setPref] = useState(readPref);
  const [narrow, setNarrow] = useState(() => window.innerWidth < SIDEBAR_AUTOCLOSE);

  useEffect(() => {
    const onResize = () => setNarrow(window.innerWidth < SIDEBAR_AUTOCLOSE);
    window.addEventListener('resize', onResize);
    return () => window.removeEventListener('resize', onResize);
  }, []);

  const open = pref && !narrow;
  const toggle = useCallback(() => {
    // Opening while narrow: the user said so, so open it and keep it open.
    const next = !open;
    setPref(next);
    setNarrow(false);
    try {
      window.localStorage.setItem(STORAGE_KEY, String(next));
    } catch {
      /* storage unavailable: the choice lasts for this page only */
    }
  }, [open]);

  const value = useMemo(() => ({ open, toggle }), [open, toggle]);
  return <SidebarContext.Provider value={value}>{children}</SidebarContext.Provider>;
}
