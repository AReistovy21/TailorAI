import { createContext, useContext } from 'react';
import { ApiError } from '@/lib/http';
import { it, type TranslationDictionary } from './it';

export type Language = 'it' | 'en';

export const LANGUAGE_STORAGE_KEY = 'tailorai.language';

export interface I18nContextValue {
  language: Language;
  setLanguage: (next: Language) => void;
  t: TranslationDictionary;
}

const DEFAULT_I18N_VALUE: I18nContextValue = {
  language: 'it',
  setLanguage: () => undefined,
  t: it,
};

export const I18nContext = createContext<I18nContextValue>(DEFAULT_I18N_VALUE);

export function useLanguage(): I18nContextValue {
  return useContext(I18nContext);
}

export function useT(): TranslationDictionary {
  return useContext(I18nContext).t;
}

export function getLocale(language: Language): string {
  return language === 'it' ? 'it-IT' : 'en-US';
}

/**
 * Maps an error to a localized message strictly by HTTP status / error code.
 * Server `detail.message` is never displayed to the user.
 */
export function mapDomainErrorMessage(
  error: unknown,
  t: TranslationDictionary,
  fallback: string,
): string {
  if (error instanceof ApiError) {
    if (error.status === 403 && error.code !== 'csrf_invalid') {
      return t.errors.forbidden;
    }
    const codes: Record<string, string> = t.errors.codes;
    if (Object.prototype.hasOwnProperty.call(codes, error.code)) {
      return codes[error.code] ?? fallback;
    }
    return fallback;
  }
  return fallback;
}

export function mapErrorCodeMessage(
  code: string | null | undefined,
  t: TranslationDictionary,
  fallback: string,
): string {
  if (!code) {
    return fallback;
  }
  const codes: Record<string, string> = t.errors.codes;
  if (Object.prototype.hasOwnProperty.call(codes, code)) {
    return codes[code] ?? fallback;
  }
  return fallback;
}
