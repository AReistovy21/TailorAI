import { AlertCircle, KeyRound, Plus, RefreshCw } from 'lucide-react';
import { useState } from 'react';
import { Badge } from '@/components/ui/badge';
import { StatusPill, type StatusPillTone } from '@/components/ui/StatusPill';
import { ConfirmActionDialog } from '@/features/providers/components/ConfirmActionDialog';
import { useT } from '@/lib/i18n';
import { useModelProviders } from '../hooks/useModelProviders';
import type { ModelProvider, ModelProviderStatus } from '../schemas';
import { formatModelProviderError } from './error-messages';
import { ModelProviderForm } from './ModelProviderForm';

function getStatusTone(status: ModelProviderStatus): StatusPillTone {
  switch (status) {
    case 'authenticated':
      return 'success';
    case 'not_authenticated':
      return 'danger';
    case 'not_found':
      return 'warning';
    case 'unknown':
      return 'neutral';
  }
}

export function ModelProvidersSection() {
  const t = useT();
  const {
    providers,
    loadStatus,
    actionError,
    refreshingIds,
    togglingIds,
    isDeleting,
    clearActionError,
    reloadProviders,
    addProvider,
    editProvider,
    toggleEnabled,
    removeProvider,
    refreshProvider,
  } = useModelProviders();

  const [isAdding, setIsAdding] = useState(false);
  const [editingProviderId, setEditingProviderId] = useState<string | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<ModelProvider | null>(null);

  const editingProvider =
    providers.find((item) => item.id === editingProviderId) ?? null;

  const handleOpenAdd = () => {
    clearActionError();
    setEditingProviderId(null);
    setIsAdding(true);
  };

  const handleOpenEdit = (provider: ModelProvider) => {
    clearActionError();
    setIsAdding(false);
    setEditingProviderId(provider.id);
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget) {
      return;
    }
    const result = await removeProvider(deleteTarget.id);
    if (result.ok && editingProviderId === deleteTarget.id) {
      setEditingProviderId(null);
    }
    setDeleteTarget(null);
  };

  return (
    <section
      aria-labelledby="model-providers-heading"
      className="max-w-2xl rounded-panel border border-border bg-surface p-6"
    >
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h2 id="model-providers-heading" className="text-[16px] font-semibold text-ink">
            {t.settings.modelProviders.title}
          </h2>
          <p className="mt-1.5 text-[13px] leading-relaxed text-muted">
            {t.settings.modelProviders.description}
          </p>
        </div>

        {loadStatus === 'ready' && !isAdding ? (
          <button
            type="button"
            onClick={handleOpenAdd}
            className="inline-flex h-9 shrink-0 items-center gap-1.5 rounded-control bg-accent px-3.5 text-[13px] font-semibold text-page transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            <Plus className="h-4 w-4" aria-hidden="true" />
            <span>{t.settings.modelProviders.addButton}</span>
          </button>
        ) : null}
      </div>

      {loadStatus === 'loading' ? (
        <div className="mt-5 rounded-field border border-border bg-page px-4 py-3 text-[13px] text-muted">
          {t.settings.modelProviders.loading}
        </div>
      ) : null}

      {loadStatus === 'error' ? (
        <div
          role="alert"
          className="mt-5 flex flex-wrap items-center justify-between gap-3 rounded-field border border-bannerErrorBorder bg-bannerErrorBg px-4 py-3 text-[13px] text-bannerErrorTitle"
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
      ) : null}

      {loadStatus === 'ready' && actionError ? (
        <div
          role="alert"
          aria-live="polite"
          className="mt-4 flex items-start gap-2.5 rounded-field border border-bannerErrorBorder bg-bannerErrorBg px-3.5 py-3 text-[13px] text-bannerErrorTitle"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
          <span>{formatModelProviderError(actionError, t)}</span>
        </div>
      ) : null}

      {loadStatus === 'ready' && isAdding ? (
        <ModelProviderForm
          mode="create"
          onCreate={addProvider}
          onCancel={() => setIsAdding(false)}
        />
      ) : null}

      {loadStatus === 'ready' && editingProvider ? (
        <ModelProviderForm
          key={editingProvider.id}
          mode="edit"
          initialProvider={editingProvider}
          onUpdate={editProvider}
          onCancel={() => setEditingProviderId(null)}
        />
      ) : null}

      {loadStatus === 'ready' && providers.length === 0 && !isAdding ? (
        <div className="mt-5 rounded-field border border-border bg-page px-4 py-5 text-center">
          <p className="text-[13.5px] font-semibold text-ink">
            {t.settings.modelProviders.emptyTitle}
          </p>
          <p className="mt-1 text-[12.5px] text-muted">
            {t.settings.modelProviders.emptyDescription}
          </p>
        </div>
      ) : null}

      {loadStatus === 'ready' && providers.length > 0 ? (
        <ul className="mt-5 space-y-3">
          {providers.map((provider) => {
            const isRefreshing = Boolean(refreshingIds[provider.id]);
            const isToggling = Boolean(togglingIds[provider.id]);
            const statusLabel = t.settings.modelProviders.statuses[provider.status];
            const driverLabel = t.settings.modelProviders.drivers[provider.driver];

            return (
              <li
                key={provider.id}
                className="rounded-field border border-border bg-page p-4"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0 flex-1 space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="truncate text-[14px] font-semibold text-ink">
                        {provider.label}
                      </span>
                      <Badge variant="neutral" translate="no">
                        {driverLabel}
                      </Badge>
                      <StatusPill tone={getStatusTone(provider.status)} label={statusLabel} />
                      {provider.hasSecret ? (
                        <Badge variant="info">
                          <KeyRound className="h-3 w-3" aria-hidden="true" />
                          <span>{t.settings.modelProviders.secretSavedBadge}</span>
                        </Badge>
                      ) : null}
                    </div>

                    <p
                      translate="no"
                      className="truncate font-mono text-[12px] text-muted"
                    >
                      {provider.baseUrl}
                    </p>

                    {provider.models.length > 0 ? (
                      <p className="text-[12px] text-faint">
                        {t.settings.modelProviders.modelsCountLabel.replace(
                          '{count}',
                          String(provider.models.length),
                        )}
                      </p>
                    ) : null}
                  </div>

                  <div className="flex items-center gap-2">
                    <span className="text-[12px] text-muted">
                      {t.settings.modelProviders.enabledLabel}
                    </span>
                    <button
                      type="button"
                      role="switch"
                      aria-checked={provider.enabled}
                      aria-label={t.settings.modelProviders.enabledSwitchAria.replace(
                        '{label}',
                        provider.label,
                      )}
                      disabled={isToggling}
                      onClick={() => void toggleEnabled(provider)}
                      className={`relative inline-flex h-6 w-11 shrink-0 items-center rounded-full border transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50 ${
                        provider.enabled
                          ? 'border-accent/60 bg-accent'
                          : 'border-borderRaised bg-raised'
                      }`}
                    >
                      <span
                        aria-hidden="true"
                        className={`inline-block h-4 w-4 rounded-full bg-page transition-transform motion-reduce:transition-none ${
                          provider.enabled ? 'translate-x-6' : 'translate-x-1'
                        }`}
                      />
                    </button>
                  </div>
                </div>

                <div className="mt-3.5 flex flex-wrap items-center gap-2 border-t border-border pt-3">
                  <button
                    type="button"
                    disabled={isRefreshing}
                    onClick={() => void refreshProvider(provider.id)}
                    className="inline-flex h-8 items-center gap-1.5 rounded-control border border-borderRaised bg-raised px-3 text-xs font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
                  >
                    <RefreshCw
                      className={`h-3.5 w-3.5 ${isRefreshing ? 'animate-spin motion-reduce:animate-none' : ''}`}
                      aria-hidden="true"
                    />
                    <span>
                      {isRefreshing
                        ? t.settings.modelProviders.refreshingButton
                        : t.settings.modelProviders.refreshButton}
                    </span>
                  </button>

                  <button
                    type="button"
                    onClick={() => handleOpenEdit(provider)}
                    className="inline-flex h-8 items-center rounded-control border border-borderRaised bg-raised px-3 text-xs font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                  >
                    {t.settings.modelProviders.editButton}
                  </button>

                  <button
                    type="button"
                    onClick={() => setDeleteTarget(provider)}
                    className="inline-flex h-8 items-center rounded-control border border-bannerErrorBorder bg-bannerErrorBg px-3 text-xs font-medium text-bannerErrorTitle transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                  >
                    {t.settings.modelProviders.deleteButton}
                  </button>
                </div>
              </li>
            );
          })}
        </ul>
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
