import { useCallback, useState } from 'react';

const MODE_STORAGE_KEY = 'tailorai.tutor.mode';
export const CHAT_MODES = ['tutor', 'explain', 'research'] as const;
export type ChatMode = (typeof CHAT_MODES)[number];
/** Only these modes can be chosen until the backend supports the others. */
// Providers known to have no web access: Explain and Research modes need one with web.
export const NO_WEB_PROVIDERS: readonly string[] = ['bedrock', 'agy_gemini'];
export const AVAILABLE_MODES: readonly ChatMode[] = ['tutor', 'explain', 'research'];

function readStoredMode(): ChatMode {
  try {
    const raw = localStorage.getItem(MODE_STORAGE_KEY);
    return AVAILABLE_MODES.find((m) => m === raw) ?? 'tutor';
  } catch {
    return 'tutor';
  }
}

export function useChatMode() {
  const [mode, setModeState] = useState<ChatMode>(() => readStoredMode());
  const setMode = useCallback((next: ChatMode) => {
    if (!AVAILABLE_MODES.includes(next)) return;
    setModeState(next);
    try {
      localStorage.setItem(MODE_STORAGE_KEY, next);
    } catch {
      // Ignore storage quota/access errors.
    }
  }, []);
  return { mode, setMode };
}
