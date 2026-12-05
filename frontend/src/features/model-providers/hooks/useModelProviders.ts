import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ApiError } from '@/lib/http';
import {
  createModelProvider,
  deleteModelProvider,
  listModelProviders,
  refreshModelProvider,
  updateModelProvider,
} from '../api';
import type {
  ModelProvider,
  ModelProviderCreatePayload,
  ModelProviderUpdatePayload,
} from '../schemas';

export type ModelProvidersLoadStatus = 'loading' | 'ready' | 'error';

export type ModelProviderActionError =
  | { kind: 'too_many_providers' }
  | { kind: 'invalid_base_url' }
  | { kind: 'model_provider_not_found' }
  | { kind: 'credentials_unavailable' }
  | { kind: 'too_many_attempts'; retryAfterSeconds?: number }
  | { kind: 'forbidden' }
  | { kind: 'csrf_invalid' }
  | { kind: 'generic' };

export function mapApiErrorToModelProviderError(error: unknown): ModelProviderActionError {
  if (!(error instanceof ApiError)) {
    return { kind: 'generic' };
  }
  if (error.status === 403) {
    return error.code === 'csrf_invalid' ? { kind: 'csrf_invalid' } : { kind: 'forbidden' };
  }
  if (error.status === 429 || error.code === 'too_many_attempts') {
    return { kind: 'too_many_attempts', retryAfterSeconds: error.retryAfterSeconds };
  }
  switch (error.code) {
    case 'too_many_providers':
      return { kind: 'too_many_providers' };
    case 'invalid_base_url':
      return { kind: 'invalid_base_url' };
    case 'model_provider_not_found':
      return { kind: 'model_provider_not_found' };
    case 'credentials_unavailable':
      return { kind: 'credentials_unavailable' };
    default:
      return { kind: 'generic' };
  }
}

export interface MutationResult {
  ok: boolean;
  provider?: ModelProvider;
  error?: unknown;
}

export interface UseModelProvidersResult {
  providers: ModelProvider[];
  loadStatus: ModelProvidersLoadStatus;
  loadError: ModelProviderActionError | null;
  actionError: ModelProviderActionError | null;
  refreshingIds: Record<string, boolean>;
  refreshErrors: Record<string, ModelProviderActionError | undefined>;
  isRefreshingAll: boolean;
  togglingIds: Record<string, boolean>;
  isDeleting: boolean;
  clearActionError: () => void;
  reloadProviders: () => Promise<void>;
  addProvider: (payload: ModelProviderCreatePayload) => Promise<MutationResult>;
  editProvider: (providerId: string, payload: ModelProviderUpdatePayload) => Promise<MutationResult>;
  toggleEnabled: (provider: ModelProvider) => Promise<void>;
  removeProvider: (providerId: string) => Promise<MutationResult>;
  refreshProvider: (providerId: string) => Promise<void>;
  refreshAllProviders: () => Promise<void>;
}

export function useModelProviders(): UseModelProvidersResult {
  const navigate = useNavigate();
  const [providers, setProviders] = useState<ModelProvider[]>([]);
  const [loadStatus, setLoadStatus] = useState<ModelProvidersLoadStatus>('loading');
  const [loadError, setLoadError] = useState<ModelProviderActionError | null>(null);
  const [actionError, setActionError] = useState<ModelProviderActionError | null>(null);
  const [refreshingIds, setRefreshingIds] = useState<Record<string, boolean>>({});
  const [refreshErrors, setRefreshErrors] = useState<
    Record<string, ModelProviderActionError | undefined>
  >({});
  const [isRefreshingAll, setIsRefreshingAll] = useState(false);
  const [togglingIds, setTogglingIds] = useState<Record<string, boolean>>({});
  const [isDeleting, setIsDeleting] = useState(false);

  const handleUnauthorized = useCallback(
    (error: unknown): boolean => {
      if (error instanceof ApiError && error.status === 401) {
        navigate('/login', { replace: true });
        return true;
      }
      return false;
    },
    [navigate],
  );

  const clearActionError = useCallback(() => {
    setActionError(null);
  }, []);

  const reloadProviders = useCallback(async () => {
    setLoadStatus('loading');
    setLoadError(null);
    try {
      const result = await listModelProviders();
      setProviders(result.items);
      setLoadStatus('ready');
    } catch (error) {
      if (handleUnauthorized(error)) {
        return;
      }
      setLoadError(mapApiErrorToModelProviderError(error));
      setLoadStatus('error');
    }
  }, [handleUnauthorized]);

  useEffect(() => {
    void reloadProviders();
  }, [reloadProviders]);

  const addProvider = useCallback(
    async (payload: ModelProviderCreatePayload): Promise<MutationResult> => {
      setActionError(null);
      try {
        const created = await createModelProvider(payload);
        setProviders((prev) => [...prev, created]);
        return { ok: true, provider: created };
      } catch (error) {
        if (handleUnauthorized(error)) {
          return { ok: false };
        }
        return { ok: false, error };
      }
    },
    [handleUnauthorized],
  );

  const editProvider = useCallback(
    async (
      providerId: string,
      payload: ModelProviderUpdatePayload,
    ): Promise<MutationResult> => {
      setActionError(null);
      try {
        const updated = await updateModelProvider(providerId, payload);
        setProviders((prev) =>
          prev.map((item) => (item.id === updated.id ? updated : item)),
        );
        return { ok: true, provider: updated };
      } catch (error) {
        if (handleUnauthorized(error)) {
          return { ok: false };
        }
        return { ok: false, error };
      }
    },
    [handleUnauthorized],
  );

  const toggleEnabled = useCallback(
    async (provider: ModelProvider): Promise<void> => {
      setActionError(null);
      setTogglingIds((prev) => ({ ...prev, [provider.id]: true }));
      try {
        const updated = await updateModelProvider(provider.id, {
          enabled: !provider.enabled,
        });
        setProviders((prev) =>
          prev.map((item) => (item.id === updated.id ? updated : item)),
        );
      } catch (error) {
        if (handleUnauthorized(error)) {
          return;
        }
        const mapped = mapApiErrorToModelProviderError(error);
        setActionError(mapped);
        if (mapped.kind === 'model_provider_not_found') {
          setProviders((prev) => prev.filter((item) => item.id !== provider.id));
        }
      } finally {
        setTogglingIds((prev) => {
          const next = { ...prev };
          delete next[provider.id];
          return next;
        });
      }
    },
    [handleUnauthorized],
  );

  const removeProvider = useCallback(
    async (providerId: string): Promise<MutationResult> => {
      setIsDeleting(true);
      setActionError(null);
      try {
        await deleteModelProvider(providerId);
        setProviders((prev) => prev.filter((item) => item.id !== providerId));
        return { ok: true };
      } catch (error) {
        if (handleUnauthorized(error)) {
          return { ok: false };
        }
        const mapped = mapApiErrorToModelProviderError(error);
        setActionError(mapped);
        if (mapped.kind === 'model_provider_not_found') {
          setProviders((prev) => prev.filter((item) => item.id !== providerId));
        }
        return { ok: false, error };
      } finally {
        setIsDeleting(false);
      }
    },
    [handleUnauthorized],
  );

  const refreshSingle = useCallback(
    async (providerId: string): Promise<'ok' | 'unauthorized' | 'error'> => {
      setRefreshingIds((prev) => ({ ...prev, [providerId]: true }));
      setRefreshErrors((prev) => {
        if (!prev[providerId]) {
          return prev;
        }
        const next = { ...prev };
        delete next[providerId];
        return next;
      });
      try {
        const updated = await refreshModelProvider(providerId);
        setProviders((prev) =>
          prev.map((item) => (item.id === updated.id ? updated : item)),
        );
        return 'ok';
      } catch (error) {
        if (handleUnauthorized(error)) {
          return 'unauthorized';
        }
        const mapped = mapApiErrorToModelProviderError(error);
        setRefreshErrors((prev) => ({ ...prev, [providerId]: mapped }));
        setActionError(mapped);
        if (mapped.kind === 'model_provider_not_found') {
          setProviders((prev) => prev.filter((item) => item.id !== providerId));
        }
        return 'error';
      } finally {
        setRefreshingIds((prev) => {
          const next = { ...prev };
          delete next[providerId];
          return next;
        });
      }
    },
    [handleUnauthorized],
  );

  const refreshProvider = useCallback(
    async (providerId: string): Promise<void> => {
      setActionError(null);
      await refreshSingle(providerId);
    },
    [refreshSingle],
  );

  const refreshAllProviders = useCallback(async (): Promise<void> => {
    if (providers.length === 0) {
      return;
    }
    setActionError(null);
    setIsRefreshingAll(true);
    try {
      for (const provider of providers) {
        const outcome = await refreshSingle(provider.id);
        if (outcome === 'unauthorized') {
          break;
        }
      }
    } finally {
      setIsRefreshingAll(false);
    }
  }, [providers, refreshSingle]);

  return {
    providers,
    loadStatus,
    loadError,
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
  };
}
