import { ApiError } from '@/lib/http';
import { mapDomainErrorMessage } from '@/lib/i18n';
import type { TranslationDictionary } from '@/lib/i18n/it';

/** File-specific codes first, then the shared mapper; a bare 413 (proxy) is also the size error. */
export function fileErrorMessage(error: unknown, t: TranslationDictionary, fallback: string): string {
  if (error instanceof ApiError) {
    const codes: Record<string, string> = t.files.errors;
    if (Object.prototype.hasOwnProperty.call(codes, error.code)) return codes[error.code] ?? fallback;
    if (error.status === 413) return t.files.uploadTooLarge;
  }
  return mapDomainErrorMessage(error, t, fallback);
}

export function formatSize(bytes: number | null): string {
  if (bytes === null) return '';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KiB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MiB`;
}
