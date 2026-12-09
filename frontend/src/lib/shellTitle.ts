import { useSyncExternalStore, type ReactNode } from 'react';

// The page sets a custom title for the shell's top bar; no portal, so leaving the page is safe.
let current: ReactNode = null;
const listeners = new Set<() => void>();

export function setShellTitle(node: ReactNode): void {
  current = node;
  listeners.forEach((l) => l());
}

export function useShellTitle(): ReactNode {
  return useSyncExternalStore(
    (l) => {
      listeners.add(l);
      return () => listeners.delete(l);
    },
    () => current,
  );
}
