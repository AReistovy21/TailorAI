import { AlertCircle, Plus, RefreshCw } from 'lucide-react';
import { useState } from 'react';
import { GlassPanel } from '@/components/ui/GlassPanel';
import { ConfirmActionDialog } from '@/features/providers/components/ConfirmActionDialog';
import { useT } from '@/lib/i18n';
import { useModelProviders } from '../hooks/useModelProviders';
import type { ModelProvider } from '../schemas';
import { formatModelProviderError } from './error-messages';
import { ProviderAddPane } from './ProviderAddPane';
import { ProviderDetailPane } from './ProviderDetailPane';
import { ProviderListPane } from './ProviderListPane';
import { formatCheckedAtRelative, getLatestCheckedAt } from './relative-time';

export function ModelProvidersSection() {
  const t = useT();
  const {
    providers,
    loadStatus,
    actionError,
    refreshingIds,
    refreshErrors,
    isRefreshingAll,
    togglingIds,
    isDeleting,
    clearActionError,
    reloadProviders,
    addProvider,
    editProvider,
    toggleEnabled,
    removeProvider,
    refreshProvider,
    refreshAllProviders,
  } = useModelProviders();

  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [isAddMode, setIsAddMode] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<ModelProvider | null>(null);

  const effectiveSelectedId =
    selectedId && providers.some((item) => item.id === selectedId)
      ? selectedId
      : (providers[0]?.id ?? null);

  const selectedProvider =
    providers.find((item) => item.id === effectiveSelectedId) ?? null;

  const latestCheckedAt = getLatestCheckedAt(providers);
  const latestCheckedLabel = formatCheckedAtRelative(latestCheckedAt, t);

  const handleSelectProvider = (providerId: string) => {
    clearActionError();
    setIsAddMode(false);
    setSelectedId(providerId);
  };

  const handleOpenAdd = () => {
    clearActionError();
    setIsAddMode(true);
  };

  const handleCreated = (created: ModelProvider) => {
    setSelectedId(created.id);
    setIsAddMode(false);
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget) {
      return;
    }
    const targetId = deleteTarget.id;
    const result = await removeProvider(targetId);
    if (result.ok && effectiveSelectedId === targetId) {
      const remaining = providers.filter((item) => item.id !== targetId);
      setSelectedId(remaining[0]?.id ?? null);
    }
    setDeleteTarget(null);
  };

  return (
    <section aria-labelledby="model-providers-heading" className="max-w-5xl space-y-4">
      {/* T3-style title row */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-1.5">
          <h2 id="model-providers-heading" className="text-[18px] font-semibold text-ink">
            {t.settings.modelProviders.title}
          </h2>
          {loadStatus === 'ready' ? (
            <button
              type="button"
              aria-label={t.settings.modelProviders.addButtonAria}
              onClick={handleOpenAdd}
              className="inline-flex h-7 w-7 items-center justify-center rounded-control text-muted transition-colors hover:bg-white/[0.06] hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              <Plus className="h-4 w-4" aria-hidden="true" />
            </button>
          ) : null}
        </div>

        {loadStatus === 'ready' ? (
          <button
            type="button"
            aria-label={t.settings.modelProviders.refreshAllAria}
            disabled={isRefreshingAll || providers.length === 0}
            onClick={() => void refreshAllProviders()}
            className="inline-flex items-center gap-1.5 rounded-control px-2 py-1 text-[12.5px] text-muted transition-colors hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
          >
            <RefreshCw
              className={`h-3.5 w-3.5 ${isRefreshingAll ? 'animate-spin motion-reduce:animate-none' : ''}`}
              aria-hidden="true"
            />
            <span>{latestCheckedLabel}</span>
          </button>
        ) : null}
      </div>

      {loadStatus === 'loading' ? (
        <GlassPanel as="div" className="p-6 text-[13px] text-muted">
          {t.settings.modelProviders.loading}
        </GlassPanel>
      ) : null}

      {loadStatus === 'error' ? (
        <GlassPanel as="div" className="p-5">
          <div
            role="alert"
            className="flex flex-wrap items-center justify-between gap-3 rounded-field border border-bannerErrorBorder bg-bannerErrorBg px-4 py-3 text-[13px] text-bannerErrorTitle"
          >
            <div className="flex items-start gap-2.5">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
              <span>{t.settings.modelProviders.loadError}</span>
            </div>
            <button
              type="button"
              onClick={() => void reloadProviders()}
              className="rounded-control border border-borderRaised bg-raised px-3 py-1.5 text-xs font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              {t.common.retry}
            </button>
          </div>
        </GlassPanel>
      ) : null}

      {loadStatus === 'ready' && actionError && isAddMode ? (
        <div
          role="alert"
          aria-live="polite"
          className="flex items-start gap-2.5 rounded-field border border-bannerErrorBorder bg-bannerErrorBg px-3.5 py-2.5 text-[13px] text-bannerErrorTitle"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
          <span>{formatModelProviderError(actionError, t)}</span>
        </div>
      ) : null}

      {loadStatus === 'ready' ? (
        <GlassPanel as="div" className="overflow-hidden p-0">
          <div className="flex flex-col md:flex-row">
            <ProviderListPane
              providers={providers}
              selectedId={effectiveSelectedId}
              isAddMode={isAddMode}
              togglingIds={togglingIds}
              onSelect={handleSelectProvider}
              onToggleEnabled={(provider) => void toggleEnabled(provider)}
              onOpenAdd={handleOpenAdd}
            />

            {isAddMode || providers.length === 0 ? (
              <ProviderAddPane
                isEmptyState={providers.length === 0}
                canCancel={providers.length > 0}
                onCreate={addProvider}
                onCreated={handleCreated}
                onCancel={() => setIsAddMode(false)}
              />
            ) : selectedProvider ? (
              <ProviderDetailPane
                provider={selectedProvider}
                isRefreshing={Boolean(refreshingIds[selectedProvider.id])}
                refreshError={refreshErrors[selectedProvider.id]}
                onUpdate={editProvider}
                onRefresh={refreshProvider}
                onRequestDelete={setDeleteTarget}
              />
            ) : null}
          </div>
        </GlassPanel>
      ) : null}

      <ConfirmActionDialog
        open={deleteTarget !== null}
        title={t.settings.modelProviders.dialogs.deleteTitle}
        description={t.settings.modelProviders.dialogs.deleteDescription}
        subject={deleteTarget?.label}
        confirmLabel={t.settings.modelProviders.dialogs.deleteConfirm}
        pendingLabel={t.settings.modelProviders.dialogs.deletingConfirm}
        isPending={isDeleting}
        onConfirm={() => void handleConfirmDelete()}
        onCancel={() => setDeleteTarget(null)}
      />
    </section>
  );
}
