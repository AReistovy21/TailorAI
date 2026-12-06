import { useSyncExternalStore } from 'react';

export const PAGE_TRANSITION_KEY = 'tailorai.pageTransition';

const listeners = new Set<() => void>();

export function readPageTransition(): boolean {
  try {
    return window.localStorage.getItem(PAGE_TRANSITION_KEY) !== 'off';
  } catch {
    return true;
  }
}

export function writePageTransition(enabled: boolean): void {
  try {
    window.localStorage.setItem(PAGE_TRANSITION_KEY, enabled ? 'on' : 'off');
  } catch {
    // Storage disabled: the choice only lasts until reload.
  }
  listeners.forEach((l) => l());
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function usePageTransitionPref(): [boolean, (enabled: boolean) => void] {
  return [useSyncExternalStore(subscribe, readPageTransition), writePageTransition];
}
