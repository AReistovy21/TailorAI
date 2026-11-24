import { zodResolver } from '@hookform/resolvers/zod';
import { AlertCircle, Check, ExternalLink, EyeOff, Lock } from 'lucide-react';
import { useMemo } from 'react';
import { useForm } from 'react-hook-form';
import { createHfTokenWriteSchema, type HfTokenWrite } from '@/features/auth/schemas';
import { useT } from '@/lib/i18n';
import type { TranslationDictionary } from '@/lib/i18n/it';
import type { HfTokenErrorCode, UseHfTokenResult } from '../hooks/useHfToken';

const HF_TOKENS_URL = 'https://huggingface.co/settings/tokens';

function resolveBannerCopy(
  code: Exclude<HfTokenErrorCode, null>,
  t: TranslationDictionary,
): { title: string; helper: string } {
  switch (code) {
    case 'invalid_hf_token':
      return {
        title: t.settings.hfToken.rejectedTitle,
        helper: t.settings.hfToken.rejectedHelper,
      };
    case 'hf_token_unavailable':
      return {
        title: t.settings.hfToken.unavailableTitle,
        helper: t.settings.hfToken.unavailableHelper,
      };
    case 'hub_unavailable':
      return {
        title: t.settings.hfToken.hubUnavailableTitle,
        helper: t.settings.hfToken.hubUnavailableHelper,
      };
    case 'forbidden':
      return {
        title: t.settings.hfToken.forbiddenTitle,
        helper: t.settings.hfToken.forbiddenHelper,
      };
    case 'rate_limited':
      return {
        title: t.settings.hfToken.rateLimitedTitle,
        helper: t.settings.hfToken.rateLimitedHelper,
      };
    case 'unknown':
      return {
        title: t.settings.hfToken.genericErrorTitle,
        helper: t.settings.hfToken.genericErrorHelper,
      };
  }
}

export interface HfTokenCardProps {
  state: UseHfTokenResult;
}

export function HfTokenCard({ state }: HfTokenCardProps) {
  const t = useT();
  const schema = useMemo(() => createHfTokenWriteSchema(t), [t]);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<HfTokenWrite>({
    resolver: zodResolver(schema),
    defaultValues: { token: '' },
  });

  const showSavedView = state.loadStatus === 'ready' && state.isSet && !state.isReplacing;
  const showFormView = state.loadStatus === 'ready' && (!state.isSet || state.isReplacing);
  const banner = state.errorCode ? resolveBannerCopy(state.errorCode, t) : null;
  const fieldError = errors.token?.message ?? state.validationMessage;
  const inputHasError = Boolean(fieldError) || state.errorCode === 'invalid_hf_token';

  const onSubmit = handleSubmit(async (values) => {
    const ok = await state.saveToken(values.token);
    if (ok) {
      // Clear plaintext token from form memory right after save.
      reset({ token: '' });
    }
  });

  const handleStartReplacing = () => {
    reset({ token: '' });
    state.startReplacing();
  };

  const handleCancelReplacing = () => {
    reset({ token: '' });
    state.cancelReplacing();
  };

  return (
    <section
      aria-labelledby="hf-token-heading"
      className="max-w-2xl rounded-panel border border-border bg-surface p-6"
    >
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h2 id="hf-token-heading" className="text-[16px] font-semibold text-ink">
          {t.settings.hfToken.title}
        </h2>

        {state.loadStatus === 'ready' ? (
          state.isSet ? (
            <span className="inline-flex items-center gap-1.5 rounded-full border border-ok/30 bg-ok/10 px-2.5 py-1 text-[11.5px] font-medium text-ok">
              <Check className="h-3 w-3" aria-hidden="true" />
              <span>{t.settings.hfToken.savedPill}</span>
            </span>
          ) : (
            <span className="inline-flex items-center rounded-full border border-border bg-raised px-2.5 py-1 text-[11.5px] font-medium text-muted">
              {t.settings.hfToken.notSetPill}
            </span>
          )
        ) : null}
      </div>

      <p className="mt-1.5 text-[13px] leading-relaxed text-muted">
        {t.settings.hfToken.description}
      </p>

      {state.loadStatus === 'loading' ? (
        <div className="mt-5 rounded-field border border-border bg-page px-4 py-3 text-[13px] text-muted">
          {t.settings.loadingStatus}
        </div>
      ) : null}

      {state.loadStatus === 'error' ? (
        <div
          role="alert"
          className="mt-5 flex flex-wrap items-center justify-between gap-3 rounded-field border border-bannerErrorBorder bg-bannerErrorBg px-4 py-3 text-[13px] text-bannerErrorTitle"
        >
          <div className="flex items-start gap-2.5">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
            <span>{t.settings.loadErrorFallback}</span>
          </div>
          <button
            type="button"
            onClick={() => void state.reloadStatus()}
            className="rounded-control border border-borderRaised bg-raised px-3 py-1.5 text-xs font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            {t.common.retry}
          </button>
        </div>
      ) : null}

      {state.loadStatus === 'ready' && banner ? (
        <div
          role="alert"
          aria-live="polite"
          className="mt-4 flex items-start gap-2.5 rounded-field border border-bannerErrorBorder bg-bannerErrorBg px-3.5 py-3"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
          <div className="space-y-0.5">
            <p className="text-[13px] font-semibold text-bannerErrorTitle">{banner.title}</p>
            <p className="text-[12px] leading-snug text-muted">{banner.helper}</p>
          </div>
        </div>
      ) : null}

      {showSavedView ? (
        <>
          <div className="mt-5 flex items-start gap-3 rounded-field border border-border bg-page px-4 py-3.5">
            <div
              aria-hidden="true"
              className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full border border-ok/30 bg-ok/10 text-ok"
            >
              <Check className="h-3 w-3" />
            </div>
            <div>
              <p className="text-[13.5px] font-semibold text-ink">
                {t.settings.hfToken.savedTitle}
              </p>
              <p className="mt-1 text-[12px] leading-relaxed text-muted">
                {t.settings.hfToken.encryptionNote}
              </p>
            </div>
          </div>

          <div className="mt-5 flex flex-wrap items-center justify-between gap-4 border-t border-border pt-4">
            <div className="flex items-center gap-2.5">
              <button
                type="button"
                disabled={state.isRemoving}
                onClick={handleStartReplacing}
                className="inline-flex h-9 items-center justify-center rounded-control border border-borderRaised bg-raised px-4 text-[13px] font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
              >
                {t.settings.hfToken.replaceButton}
              </button>
              <button
                type="button"
                disabled={state.isRemoving}
                onClick={() => void state.removeToken()}
                className="inline-flex h-9 items-center justify-center rounded-control border border-bannerErrorBorder bg-bannerErrorBg px-4 text-[13px] font-medium text-bannerErrorTitle transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
              >
                {state.isRemoving
                  ? t.settings.hfToken.removingButton
                  : t.settings.hfToken.removeButton}
              </button>
            </div>

            <span className="inline-flex items-center gap-1.5 text-[12.5px] text-muted">
              <span>{t.settings.hfToken.manageTokenPrefix}</span>
              <a
                href={HF_TOKENS_URL}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 font-medium text-accent hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
              >
                <span>{t.settings.hfToken.tokenLinkText}</span>
                <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
              </a>
            </span>
          </div>
        </>
      ) : null}

      {showFormView ? (
        <form onSubmit={(event) => void onSubmit(event)} noValidate className="mt-5">
          <div>
            <label
              htmlFor="hf-token-input"
              className="mb-2 block text-[12.5px] font-medium text-muted"
            >
              {t.settings.hfToken.accessTokenLabel}
            </label>
            <div className="relative">
              <input
                id="hf-token-input"
                type="password"
                autoComplete="off"
                spellCheck={false}
                aria-invalid={inputHasError ? 'true' : 'false'}
                aria-describedby={
                  fieldError ? 'hf-token-error hf-token-note' : 'hf-token-note'
                }
                {...register('token', {
                  onChange: () => {
                    state.clearError();
                  },
                })}
                placeholder={t.settings.hfToken.accessTokenPlaceholder}
                className={`h-11 w-full rounded-field border bg-page pl-3.5 pr-10 font-mono text-[13px] text-ink placeholder:text-faint transition-colors focus:outline-none focus:ring-2 focus:ring-accent/30 ${
                  inputHasError
                    ? 'border-danger focus:border-danger'
                    : 'border-border focus:border-accent'
                }`}
              />
              <EyeOff
                aria-hidden="true"
                className={`pointer-events-none absolute right-3.5 top-1/2 h-4 w-4 -translate-y-1/2 ${
                  inputHasError ? 'text-danger opacity-85' : 'text-faint'
                }`}
              />
            </div>

            {fieldError ? (
              <p id="hf-token-error" className="mt-2 text-[12px] text-danger">
                {fieldError}
              </p>
            ) : null}

            <p
              id="hf-token-note"
              className="mt-2.5 flex items-center gap-1.5 text-[12px] leading-relaxed text-muted"
            >
              <Lock className="h-3.5 w-3.5 shrink-0 text-faint" aria-hidden="true" />
              <span>{t.settings.hfToken.encryptionNote}</span>
            </p>
          </div>

          <div className="mt-5 flex flex-wrap items-center justify-between gap-4 border-t border-border pt-4">
            <div className="flex items-center gap-2.5">
              <button
                type="submit"
                disabled={state.isSaving}
                className="inline-flex h-9 items-center justify-center rounded-control bg-accent px-4 text-[13px] font-semibold text-page transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
              >
                {state.isSaving
                  ? t.settings.hfToken.savingButton
                  : t.settings.hfToken.saveButton}
              </button>
              {state.isReplacing ? (
                <button
                  type="button"
                  disabled={state.isSaving}
                  onClick={handleCancelReplacing}
                  className="inline-flex h-9 items-center justify-center rounded-control border border-borderRaised bg-raised px-4 text-[13px] font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
                >
                  {t.common.cancel}
                </button>
              ) : null}
            </div>

            <span className="inline-flex items-center gap-1.5 text-[12.5px] text-muted">
              <span>{t.settings.hfToken.createTokenPrefix}</span>
              <a
                href={HF_TOKENS_URL}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 font-medium text-accent hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
              >
                <span>{t.settings.hfToken.tokenLinkText}</span>
                <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
              </a>
            </span>
          </div>
        </form>
      ) : null}
    </section>
  );
}
