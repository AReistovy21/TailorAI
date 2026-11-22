import { type ReactNode, useCallback, useEffect, useMemo, useState } from 'react';
import { I18nContext, type I18nContextValue, type Language, LANGUAGE_STORAGE_KEY } from './context';
import { en } from './en';
import { it, type TranslationDictionary } from './it';

const DICTIONARIES: Record<Language, TranslationDictionary> = {
  it,
  en,
};

function readStoredLanguage(): Language {
  try {
    const raw = window.localStorage.getItem(LANGUAGE_STORAGE_KEY);
    if (raw === 'it' || raw === 'en') {
      return raw;
    }
  } catch {
    // Storage may be unavailable or disabled; fall back to default Italian.
  }
  return 'it';
}

function writeStoredLanguage(lang: Language): void {
  try {
    window.localStorage.setItem(LANGUAGE_STORAGE_KEY, lang);
  } catch {
    // Ignore storage write errors when storage is disabled.
  }
}

export function I18nProvider({ children }: { children: ReactNode }) {
  const [language, setLanguageState] = useState<Language>(() => readStoredLanguage());

  const setLanguage = useCallback((next: Language) => {
    setLanguageState(next);
    writeStoredLanguage(next);
  }, []);

  const t = DICTIONARIES[language];

  useEffect(() => {
    document.documentElement.lang = language;
    document.title = t.common.documentTitle;
  }, [language, t.common.documentTitle]);

  const value = useMemo<I18nContextValue>(
    () => ({ language, setLanguage, t }),
    [language, setLanguage, t],
  );

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}
