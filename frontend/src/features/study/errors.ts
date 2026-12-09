import { ApiError } from '@/lib/http';
import { mapDomainErrorMessage } from '@/lib/i18n';
import type { TranslationDictionary } from '@/lib/i18n/it';

/** Study-specific codes first, then the shared mapper. */
export function studyError(error: unknown, t: TranslationDictionary, fallback: string): string {
  if (error instanceof ApiError) {
    const codes: Record<string, string> = t.study.errors;
    if (Object.prototype.hasOwnProperty.call(codes, error.code)) return codes[error.code] ?? fallback;
  }
  return mapDomainErrorMessage(error, t, fallback);
}
