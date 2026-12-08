import { useCallback, useEffect, useState } from 'react';
import { AI_MODEL_SUGGESTIONS, getAiSettings, type AiProvider } from '@/features/settings/aiApi';
import type { ModelChoice } from '../api';

const MODEL_STORAGE_KEY = 'tailorai.tutor.model';
const PROVIDERS: readonly string[] = ['anthropic', 'gemini', 'claude_code'];

export function readStoredModel(): ModelChoice | null {
  try {
    const raw = localStorage.getItem(MODEL_STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<ModelChoice>;
    if (
      typeof parsed.provider === 'string' &&
      PROVIDERS.includes(parsed.provider) &&
      typeof parsed.model === 'string' &&
      parsed.model.trim().length > 0
    ) {
      return { provider: parsed.provider, model: parsed.model };
    }
    return null;
  } catch {
    return null;
  }
}

/** The model of the next message: saved choice (localStorage) over the N1 preference over the first configured provider. */
export function useTutorModel() {
  const [configured, setConfigured] = useState<AiProvider[]>([]);
  const [selected, setSelected] = useState<ModelChoice | null>(() => readStoredModel());

  useEffect(() => {
    let alive = true;
    getAiSettings()
      .then((data) => {
        if (!alive) return;
        setConfigured(data.configured);
        setSelected((prev) => {
          if (prev && data.configured.includes(prev.provider)) return prev;
          if (data.provider && data.configured.includes(data.provider)) {
            return { provider: data.provider, model: data.model ?? AI_MODEL_SUGGESTIONS[data.provider][0] ?? '' };
          }
          const first = data.configured[0];
          return first ? { provider: first, model: AI_MODEL_SUGGESTIONS[first][0] ?? '' } : null;
        });
      })
      .catch(() => {
        // The picker simply stays hidden; sending still works with the saved preference.
      });
    return () => {
      alive = false;
    };
  }, []);

  const select = useCallback((next: ModelChoice) => {
    setSelected(next);
    try {
      localStorage.setItem(MODEL_STORAGE_KEY, JSON.stringify(next));
    } catch {
      // Ignore storage quota/access errors.
    }
  }, []);

  return { configured, selected, select };
}
