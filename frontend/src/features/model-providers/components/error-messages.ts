import type { TranslationDictionary } from '@/lib/i18n/it';
import type { ModelProviderActionError } from '../hooks/useModelProviders';

export function formatModelProviderError(
  error: ModelProviderActionError,
  t: TranslationDictionary,
): string {
  switch (error.kind) {
    case 'too_many_providers':
      return t.settings.modelProviders.errors.tooManyProviders;
    case 'invalid_base_url':
      return t.settings.modelProviders.errors.invalidBaseUrl;
    case 'model_provider_not_found':
      return t.settings.modelProviders.errors.notFound;
    case 'credentials_unavailable':
      return t.settings.modelProviders.errors.credentialsUnavailable;
    case 'too_many_attempts':
      if (error.retryAfterSeconds !== undefined) {
        return t.settings.modelProviders.errors.tooManyAttemptsWithSeconds.replace(
          '{seconds}',
          String(error.retryAfterSeconds),
        );
      }
      return t.settings.modelProviders.errors.tooManyAttempts;
    case 'forbidden':
      return t.settings.modelProviders.errors.forbidden;
    case 'csrf_invalid':
      return t.errors.codes.csrf_invalid;
    case 'generic':
      return t.settings.modelProviders.errors.generic;
  }
}
