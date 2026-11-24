import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ApiError } from '@/lib/http';
import {
  deleteProviderCredentials,
  listProviderInstances,
  listProviders,
  putProviderCredentials,
  startProviderInstance,
  stopProviderInstance,
} from '../api';
import type { ProviderRead, RemoteInstanceRead } from '../schemas';

export type ProvidersLoadStatus = 'loading' | 'ready' | 'error';

export type ProviderActionError =
  | { kind: 'invalid_provider_credentials' }
  | { kind: 'invalid_credential_fields' }
  | { kind: 'too_many_attempts'; retryAfterSeconds?: number }
  | { kind: 'credentials_unavailable' }
  | { kind: 'provider_unavailable' }
  | { kind: 'provider_not_found' }
  | { kind: 'provider_not_connected' }
  | { kind: 'instance_not_found' }
  | { kind: 'operation_not_supported' }
  | { kind: 'forbidden' }
  | { kind: 'csrf_invalid' }
  | { kind: 'generic' };

export interface ProviderInstancesState {
  status: 'idle' | 'loading' | 'ready' | 'error';
  items: RemoteInstanceRead[];
  error: ProviderActionError | null;
}

export function mapApiErrorToProviderError(error: unknown): ProviderActionError {
  if (!(error instanceof ApiError)) {
    return { kind: 'generic' };
  }
  if (error.status === 403) {
    return error.code === 'csrf_invalid' ? { kind: 'csrf_invalid' } : { kind: 'forbidden' };
  }
  switch (error.code) {
    case 'invalid_provider_credentials':
      return { kind: 'invalid_provider_credentials' };
    case 'invalid_credential_fields':
      return { kind: 'invalid_credential_fields' };
    case 'too_many_attempts':
      return { kind: 'too_many_attempts', retryAfterSeconds: error.retryAfterSeconds };
    case 'credentials_unavailable':
      return { kind: 'credentials_unavailable' };
    case 'provider_unavailable':
      return { kind: 'provider_unavailable' };
    case 'provider_not_found':
      return { kind: 'provider_not_found' };
    case 'provider_not_connected':
      return { kind: 'provider_not_connected' };
    case 'instance_not_found':
      return { kind: 'instance_not_found' };
    case 'operation_not_supported':
      return { kind: 'operation_not_supported' };
    default:
      return { kind: 'generic' };
  }
}

export interface UseCloudProvidersResult {
  providers: ProviderRead[];
  loadStatus: ProvidersLoadStatus;
  loadError: ProviderActionError | null;
  expandedProviderId: string | null;
  replacingProviderId: string | null;
  instancesByProvider: Record<string, ProviderInstancesState>;
  pendingInstanceActions: Record<string, 'starting' | 'stopping'>;
  isDisconnecting: boolean;
  reloadProviders: () => Promise<void>;
  toggleProvider: (provider: ProviderRead) => void;
  closePanel: () => void;
  startReplacingKeys: (providerId: string) => void;
  cancelReplacingKeys: () => void;
  saveCredentials: (
    providerId: string,
    credentials: Record<string, string>,
  ) => Promise<{ ok: boolean; error?: unknown }>;
  disconnectProvider: (providerId: string) => Promise<{ ok: boolean; error?: ProviderActionError }>;
  refreshInstances: (providerId: string) => Promise<void>;
  startInstance: (providerId: string, instanceId: string) => Promise<void>;
  stopInstance: (providerId: string, instanceId: string) => Promise<void>;
}

const EMPTY_INSTANCES_STATE: ProviderInstancesState = {
  status: 'idle',
  items: [],
  error: null,
};

export function useCloudProviders(): UseCloudProvidersResult {
  const navigate = useNavigate();
  const [providers, setProviders] = useState<ProviderRead[]>([]);
  const [loadStatus, setLoadStatus] = useState<ProvidersLoadStatus>('loading');
  const [loadError, setLoadError] = useState<ProviderActionError | null>(null);
  const [expandedProviderId, setExpandedProviderId] = useState<string | null>(null);
  const [replacingProviderId, setReplacingProviderId] = useState<string | null>(null);
  const [instancesByProvider, setInstancesByProvider] = useState<
    Record<string, ProviderInstancesState>
  >({});
  const [pendingInstanceActions, setPendingInstanceActions] = useState<
    Record<string, 'starting' | 'stopping'>
  >({});
  const [isDisconnecting, setIsDisconnecting] = useState(false);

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

  const reloadProviders = useCallback(async () => {
    setLoadStatus('loading');
    setLoadError(null);
    try {
      const response = await listProviders();
      setProviders(response.items);
      setLoadStatus('ready');
    } catch (error) {
      if (handleUnauthorized(error)) {
        return;
      }
      setLoadError(mapApiErrorToProviderError(error));
      setLoadStatus('error');
    }
  }, [handleUnauthorized]);

  useEffect(() => {
    void reloadProviders();
  }, [reloadProviders]);

  const refreshInstances = useCallback(
    async (providerId: string) => {
      setInstancesByProvider((prev) => ({
        ...prev,
        [providerId]: {
          status: 'loading',
          items: prev[providerId]?.items ?? [],
          error: null,
        },
      }));

      try {
        const list = await listProviderInstances(providerId);
        setInstancesByProvider((prev) => ({
          ...prev,
          [providerId]: {
            status: 'ready',
            items: list.items,
            error: null,
          },
        }));
      } catch (error) {
        if (handleUnauthorized(error)) {
          return;
        }
        const mapped = mapApiErrorToProviderError(error);
        setInstancesByProvider((prev) => ({
          ...prev,
          [providerId]: {
            status: 'error',
            items: prev[providerId]?.items ?? [],
            error: mapped,
          },
        }));
      }
    },
    [handleUnauthorized],
  );

  const toggleProvider = useCallback(
    (provider: ProviderRead) => {
      if (expandedProviderId === provider.id) {
        setExpandedProviderId(null);
        setReplacingProviderId(null);
        return;
      }
      setExpandedProviderId(provider.id);
      setReplacingProviderId(null);
      if (provider.isConnected) {
        const current = instancesByProvider[provider.id] ?? EMPTY_INSTANCES_STATE;
        if (current.status === 'idle' || current.status === 'error') {
          void refreshInstances(provider.id);
        }
      }
    },
    [expandedProviderId, instancesByProvider, refreshInstances],
  );

  const closePanel = useCallback(() => {
    setExpandedProviderId(null);
    setReplacingProviderId(null);
  }, []);

  const startReplacingKeys = useCallback((providerId: string) => {
    setReplacingProviderId(providerId);
  }, []);

  const cancelReplacingKeys = useCallback(() => {
    setReplacingProviderId(null);
  }, []);

  const saveCredentials = useCallback(
    async (providerId: string, credentials: Record<string, string>) => {
      try {
        const updated = await putProviderCredentials(providerId, credentials);
        setProviders((prev) =>
          prev.map((item) => (item.id === updated.id ? updated : item)),
        );
        setReplacingProviderId(null);
        setExpandedProviderId(updated.id);
        await refreshInstances(updated.id);
        return { ok: true };
      } catch (error) {
        if (handleUnauthorized(error)) {
          return { ok: false };
        }
        return { ok: false, error };
      }
    },
    [handleUnauthorized, refreshInstances],
  );

  const disconnectProvider = useCallback(
    async (providerId: string) => {
      setIsDisconnecting(true);
      try {
        await deleteProviderCredentials(providerId);
        setProviders((prev) =>
          prev.map((item) =>
            item.id === providerId ? { ...item, isConnected: false } : item,
          ),
        );
        setInstancesByProvider((prev) => {
          const next = { ...prev };
          delete next[providerId];
          return next;
        });
        setReplacingProviderId(null);
        return { ok: true };
      } catch (error) {
        if (handleUnauthorized(error)) {
          return { ok: false };
        }
        return { ok: false, error: mapApiErrorToProviderError(error) };
      } finally {
        setIsDisconnecting(false);
      }
    },
    [handleUnauthorized],
  );

  const startInstance = useCallback(
    async (providerId: string, instanceId: string) => {
      const actionKey = `${providerId}:${instanceId}`;
      setPendingInstanceActions((prev) => ({ ...prev, [actionKey]: 'starting' }));
      setInstancesByProvider((prev) => ({
        ...prev,
        [providerId]: {
          ...(prev[providerId] ?? EMPTY_INSTANCES_STATE),
          error: null,
        },
      }));

      try {
        const updated = await startProviderInstance(providerId, instanceId);
        setInstancesByProvider((prev) => {
          const current = prev[providerId] ?? EMPTY_INSTANCES_STATE;
          return {
            ...prev,
            [providerId]: {
              status: 'ready',
              items: current.items.map((item) =>
                item.instanceId === updated.instanceId ? updated : item,
              ),
              error: null,
            },
          };
        });
      } catch (error) {
        if (handleUnauthorized(error)) {
          return;
        }
        const mapped = mapApiErrorToProviderError(error);
        setInstancesByProvider((prev) => ({
          ...prev,
          [providerId]: {
            ...(prev[providerId] ?? EMPTY_INSTANCES_STATE),
            error: mapped,
          },
        }));
      } finally {
        setPendingInstanceActions((prev) => {
          const next = { ...prev };
          delete next[actionKey];
          return next;
        });
      }
    },
    [handleUnauthorized],
  );

  const stopInstance = useCallback(
    async (providerId: string, instanceId: string) => {
      const actionKey = `${providerId}:${instanceId}`;
      setPendingInstanceActions((prev) => ({ ...prev, [actionKey]: 'stopping' }));
      setInstancesByProvider((prev) => ({
        ...prev,
        [providerId]: {
          ...(prev[providerId] ?? EMPTY_INSTANCES_STATE),
          error: null,
        },
      }));

      try {
        await stopProviderInstance(providerId, instanceId);
        await refreshInstances(providerId);
      } catch (error) {
        if (handleUnauthorized(error)) {
          return;
        }
        const mapped = mapApiErrorToProviderError(error);
        setInstancesByProvider((prev) => ({
          ...prev,
          [providerId]: {
            ...(prev[providerId] ?? EMPTY_INSTANCES_STATE),
            error: mapped,
          },
        }));
      } finally {
        setPendingInstanceActions((prev) => {
          const next = { ...prev };
          delete next[actionKey];
          return next;
        });
      }
    },
    [handleUnauthorized, refreshInstances],
  );

  return {
    providers,
    loadStatus,
    loadError,
    expandedProviderId,
    replacingProviderId,
    instancesByProvider,
    pendingInstanceActions,
    isDisconnecting,
    reloadProviders,
    toggleProvider,
    closePanel,
    startReplacingKeys,
    cancelReplacingKeys,
    saveCredentials,
    disconnectProvider,
    refreshInstances,
    startInstance,
    stopInstance,
  };
}
