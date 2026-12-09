import { useEffect } from 'react';
import { useT } from '@/lib/i18n';

/** Closing the tab or following a link inside the app with unsaved text asks first. */
export function useUnsavedGuard(dirty: boolean): void {
  const t = useT();
  useEffect(() => {
    if (!dirty) return;
    const beforeUnload = (e: BeforeUnloadEvent) => e.preventDefault();
    const onClick = (e: MouseEvent) => {
      const a = e.target instanceof Element ? e.target.closest('a[href]') : null;
      if (a && !a.getAttribute('href')?.startsWith('http') && !window.confirm(t.files.leaveConfirm)) {
        e.preventDefault();
        e.stopPropagation();
      }
    };
    window.addEventListener('beforeunload', beforeUnload);
    document.addEventListener('click', onClick, true);
    return () => {
      window.removeEventListener('beforeunload', beforeUnload);
      document.removeEventListener('click', onClick, true);
    };
  }, [dirty, t]);
}
