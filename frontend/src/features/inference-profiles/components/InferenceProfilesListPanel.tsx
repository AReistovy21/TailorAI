import { AlertCircle, RefreshCw } from 'lucide-react';
import { GLASS_INSET_CLASS, GlassPanel } from '@/components/ui/GlassPanel';
import { StatusPill, type StatusPillTone } from '@/components/ui/StatusPill';
import type { RegisteredEngine } from '@/features/engines/schemas';
import { useLanguage } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import {
  formatProfileDate,
  formatProfileMeta,
  formatProfileOptionsSummary,
} from '../format';
import type { ProfilesErrorState, ProfilesLoadStatus } from '../hooks/useInferenceProfiles';
import type { InferenceProfile } from '../schemas';

export interface InferenceProfilesListPanelProps {
  profiles: InferenceProfile[];
  total: number;
  offset: number;
  pageSize: number;
  engines: RegisteredEngine[];
  status: ProfilesLoadStatus;
  isRefreshing: boolean;
  error: ProfilesErrorState | null;
  actionError: string | null;
  onDismissActionError: () => void;
  onPageChange: (nextOffset: number) => void;
  onRefresh: () => Promise<void>;
  onCreateClick: () => void;
  onEditClick: (profile: InferenceProfile) => void;
  onDeleteClick: (profile: InferenceProfile) => void;
}

function resolveEngineTone(engine: RegisteredEngine | undefined): StatusPillTone {
  if (!engine) {
    return 'neutral';
  }
  if (engine.kvCacheTypes.length > 0 && engine.cudaGraphs) {
    return 'success';
  }
  if (engine.kvCacheTypes.length > 0 || engine.cudaGraphs) {
    return 'info';
  }
  return 'neutral';
}

export function InferenceProfilesListPanel({
  profiles,
  total,
  offset,
  pageSize,
  engines,
  status,
  isRefreshing,
  error,
  actionError,
  onDismissActionError,
  onPageChange,
  onRefresh,
  onCreateClick,
  onEditClick,
  onDeleteClick,
}: InferenceProfilesListPanelProps) {
  const { language, t } = useLanguage();
  const hasProfiles = status === 'ready' && profiles.length > 0;
  const rangeStart = offset + 1;
  const rangeEnd = Math.min(offset + profiles.length, total);
  const engineMap = new Map(engines.map((engine) => [engine.name, engine]));

  return (
    <GlassPanel
      aria-labelledby="profiles-list-heading"
      aria-busy={status === 'loading' || isRefreshing}
      className="space-y-4"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2
            id="profiles-list-heading"
            className="text-[17px] font-semibold tracking-tight text-ink"
          >
            {t.inferenceProfiles.listHeading}
          </h2>
          <p className="mt-0.5 text-xs text-muted">{t.inferenceProfiles.listSubtitle}</p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {status === 'loading' ? (
            <StatusPill tone="info" label={t.inferenceProfiles.loadingBadge} />
          ) : null}
          {status === 'error' ? (
            <StatusPill tone="danger" label={t.inferenceProfiles.errorBadge} />
          ) : null}

          <button
            type="button"
            disabled={status === 'loading' || isRefreshing}
            onClick={() => void onRefresh()}
            className="inline-flex items-center gap-1.5 rounded-xl border border-white/20 bg-white/5 px-3.5 py-2 text-xs font-medium text-ink transition-colors hover:border-white/35 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
          >
            <RefreshCw
              className={cn('h-3.5 w-3.5', isRefreshing && 'motion-safe:animate-spin')}
              aria-hidden="true"
            />
            <span>{t.common.refresh}</span>
          </button>

          <button
            type="button"
            disabled={status === 'loading'}
            onClick={onCreateClick}
            className="inline-flex items-center gap-1.5 rounded-xl bg-accent px-4 py-2 text-xs font-semibold text-page transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
          >
            <span>{t.inferenceProfiles.newProfileButton}</span>
          </button>
        </div>
      </div>

      {actionError ? (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-[14px] border border-bannerErrorBorder bg-bannerErrorBg p-3.5 text-xs text-bannerErrorTitle"
        >
          <div className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
            <span>{actionError}</span>
          </div>
          <button
            type="button"
            onClick={onDismissActionError}
            className="rounded-full border border-white/15 bg-white/5 px-3 py-1 text-xs font-medium text-ink transition-colors hover:border-white/30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            {t.common.cancel}
          </button>
        </div>
      ) : null}

      {status === 'loading' ? (
        <div className="space-y-3">
          <div className={cn(GLASS_INSET_CLASS, 'px-4 py-3 text-xs text-muted')}>
            {t.inferenceProfiles.loadingBanner}
          </div>
          <div className="space-y-2.5" aria-hidden="true">
            {[0, 1, 2].map((idx) => (
              <div
                key={idx}
                className={cn(
                  GLASS_INSET_CLASS,
                  'flex items-center justify-between gap-4 px-4 py-4 motion-safe:animate-pulse',
                )}
              >
                <div className="space-y-2">
                  <div className="h-3 w-44 rounded-full bg-white/10" />
                  <div className="h-2.5 w-56 rounded-full bg-white/5" />
                </div>
                <div className="h-6 w-20 rounded-full bg-white/10" />
                <div className="hidden h-3 w-64 rounded-full bg-white/10 md:block" />
              </div>
            ))}
          </div>
        </div>
      ) : null}

      {status === 'error' && error ? (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-bannerErrorBorder bg-bannerErrorBg p-5 text-xs text-bannerErrorTitle"
        >
          <div className="flex items-start gap-3">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
            <div className="space-y-1">
              <p className="text-sm font-semibold text-ink">
                {t.inferenceProfiles.loadErrorTitle}
              </p>
              <p className="text-bannerErrorTitle">{error.message}</p>
              {error.code ? (
                <p className="font-mono text-[11px] text-bannerErrorTitle">
                  {t.inferenceProfiles.errorCodePrefix}{' '}
                  <code translate="no">{error.code}</code>
                </p>
              ) : null}
            </div>
          </div>
          <button
            type="button"
            onClick={() => void onRefresh()}
            className="inline-flex items-center gap-1.5 rounded-xl border border-white/25 bg-white/10 px-4 py-2 text-xs font-semibold text-ink transition-colors hover:border-white/40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>{t.common.retry}</span>
          </button>
        </div>
      ) : null}

      {status === 'ready' && profiles.length === 0 ? (
        <div className={cn(GLASS_INSET_CLASS, 'space-y-3 p-6')}>
          <StatusPill tone="neutral" label={t.inferenceProfiles.emptyPill} />
          <div className="space-y-1">
            <h3 className="text-base font-semibold text-ink">
              {t.inferenceProfiles.emptyTitle}
            </h3>
            <p className="max-w-2xl text-xs leading-relaxed text-muted">
              {t.inferenceProfiles.emptyDescription}
            </p>
          </div>
          <button
            type="button"
            onClick={onCreateClick}
            className="inline-flex items-center gap-1.5 rounded-xl bg-accent px-4 py-2 text-xs font-semibold text-page transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            <span>{t.inferenceProfiles.newProfileButton}</span>
          </button>
        </div>
      ) : null}

      {hasProfiles ? (
        <>
          <div className="hidden grid-cols-12 gap-3 px-4 text-[11px] font-medium text-faint lg:grid">
            <span className="col-span-3">{t.inferenceProfiles.colProfile}</span>
            <span className="col-span-2">{t.inferenceProfiles.colEngine}</span>
            <span className="col-span-4">{t.inferenceProfiles.colOptionsSummary}</span>
            <span className="col-span-1">{t.inferenceProfiles.colUpdated}</span>
            <span className="col-span-2 text-right">{t.inferenceProfiles.colActions}</span>
          </div>

          <ul className="space-y-2.5">
            {profiles.map((profile) => {
              const engine = engineMap.get(profile.engine);
              const tone = resolveEngineTone(engine);
              const metaText = formatProfileMeta(profile, engine, t);
              const summaryText = formatProfileOptionsSummary(profile, t, 'list');

              return (
                <li
                  key={profile.id}
                  className={cn(
                    GLASS_INSET_CLASS,
                    'grid grid-cols-1 gap-3 px-4 py-3.5 lg:grid-cols-12 lg:items-center',
                  )}
                >
                  <div className="min-w-0 lg:col-span-3">
                    <p translate="no" className="truncate text-[13.5px] font-semibold text-ink">
                      {profile.name}
                    </p>
                    <p className="mt-0.5 truncate text-[11.5px] text-muted">{metaText}</p>
                  </div>

                  <div className="lg:col-span-2">
                    <StatusPill
                      tone={tone}
                      label={profile.engine}
                      className="font-mono text-[11px] font-bold"
                    />
                  </div>

                  <div className="min-w-0 lg:col-span-4">
                    <p
                      translate="no"
                      className="break-words font-mono text-xs text-ink/85"
                    >
                      {summaryText}
                    </p>
                  </div>

                  <div className="text-xs tabular-nums text-muted lg:col-span-1">
                    {formatProfileDate(profile.updatedAt, language, t)}
                  </div>

                  <div className="flex flex-wrap items-center gap-2 lg:col-span-2 lg:justify-end">
                    <button
                      type="button"
                      onClick={() => onEditClick(profile)}
                      className="rounded-control border border-white/20 bg-white/5 px-3 py-1.5 text-[11.5px] font-semibold text-ink transition-colors hover:border-white/35 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                    >
                      {t.inferenceProfiles.editButton}
                    </button>
                    <button
                      type="button"
                      onClick={() => onDeleteClick(profile)}
                      className="rounded-control border border-rose-400/50 bg-rose-500/10 px-3 py-1.5 text-[11.5px] font-semibold text-rose-300 transition-colors hover:bg-rose-500/20 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                    >
                      {t.inferenceProfiles.deleteButton}
                    </button>
                  </div>
                </li>
              );
            })}
          </ul>

          <div className="flex flex-wrap items-center justify-between gap-3 pt-1 text-xs text-muted">
            <span className="font-mono tabular-nums">
              {rangeStart}–{rangeEnd} {t.inferenceProfiles.rangeOf} {total}
            </span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={offset === 0}
                onClick={() => onPageChange(Math.max(0, offset - pageSize))}
                className="rounded-control border border-white/15 bg-white/5 px-3.5 py-1.5 text-xs font-medium text-ink transition-colors hover:border-white/30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-45"
              >
                {t.common.previous}
              </button>
              <button
                type="button"
                disabled={offset + profiles.length >= total}
                onClick={() => onPageChange(offset + pageSize)}
                className="rounded-control border border-white/15 bg-white/5 px-3.5 py-1.5 text-xs font-medium text-ink transition-colors hover:border-white/30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-45"
              >
                {t.common.next}
              </button>
            </div>
          </div>
        </>
      ) : null}
    </GlassPanel>
  );
}
