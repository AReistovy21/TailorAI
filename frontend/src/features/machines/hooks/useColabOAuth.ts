import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { ApiError } from '@/lib/http';
import { mapDomainErrorMessage, useT } from '@/lib/i18n';
import { disconnectColabOAuth, getColabOAuthStatus, startColabOAuth } from '../api';

export type ColabOAuthConnectionStatus =
  | 'loading'
  | 'connected'
  | 'not_connected'
  | 'not_configured'
  | 'error';

export type ColabToastKind = 'connected' | 'error';

export interface UseColabOAuthResult {
  status: ColabOAuthConnectionStatus;
  errorMessage: string | null;
  isStarting: boolean;
  isDisconnecting: boolean;
  toast: ColabToastKind | null;
  dismissToast: () => void;
  markNotConnected: () => void;
  refresh: () => Promise<boolean>;
  connect: () => Promise<void>;
  disconnect: () => Promise<boolean>;
}

function isColabNotConfiguredError(error: unknown): boolean {
  return (
    error instanceof ApiError &&
    error.status === 503 &&
    error.code === 'colab_oauth_not_configured'
  );
}

export function useColabOAuth(): UseColabOAuthResult {
  const navigate = useNavigate();
  const t = useT();
  const [searchParams, setSearchParams] = useSearchParams();
  const colabQuery = searchParams.get('colab');

  const [status, setStatus] = useState<ColabOAuthConnectionStatus>('loading');
  const [errorVal, setErrorVal] = useState<unknown>(null);
  const [isStarting, setIsStarting] = useState(false);
  const [isDisconnecting, setIsDisconnecting] = useState(false);
  const [toast, setToast] = useState<ColabToastKind | null>(null);

  const didInitialFetchRef = useRef(false);

  const refresh = useCallback(async (): Promise<boolean> => {
    setStatus('loading');
    setErrorVal(null);
    try {
      const result = await getColabOAuthStatus();
      setStatus(result.connected ? 'connected' : 'not_connected');
      return true;
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        navigate('/login', { replace: true });
        return false;
      }
      if (isColabNotConfiguredError(error)) {
        setStatus('not_configured');
        return true;
      }
      setErrorVal(error);
      setStatus('error');
      return true;
    }
  }, [navigate]);

  useEffect(() => {
    if (colabQuery !== 'connected' && colabQuery !== 'error') {
      return undefined;
    }
    didInitialFetchRef.current = true;
    setToast(colabQuery);

    let cancelled = false;
    void refresh().then((ok) => {
      if (cancelled || !ok) {
        return;
      }
      const nextParams = new URLSearchParams(searchParams);
      nextParams.delete('colab');
      setSearchParams(nextParams, { replace: true });
    });

    return () => {
      cancelled = true;
    };
  }, [colabQuery, refresh, searchParams, setSearchParams]);

  useEffect(() => {
    if (didInitialFetchRef.current) {
      return;
    }
    didInitialFetchRef.current = true;
    void refresh();
  }, [refresh]);

  const dismissToast = useCallback(() => {
    setToast(null);
  }, []);

  const markNotConnected = useCallback(() => {
    setErrorVal(null);
    setStatus('not_connected');
  }, []);

  const connect = useCallback(async () => {
    if (status === 'not_configured' || isStarting) {
      return;
    }
    setIsStarting(true);
    setErrorVal(null);
    try {
      const { authorizationUrl } = await startColabOAuth();
      window.location.assign(authorizationUrl);
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        navigate('/login', { replace: true });
        return;
      }
      if (isColabNotConfiguredError(error)) {
        setStatus('not_configured');
        return;
      }
      setErrorVal(error);
    } finally {
      setIsStarting(false);
    }
  }, [isStarting, navigate, status]);

  const disconnect = useCallback(async (): Promise<boolean> => {
    if (isDisconnecting) {
      return false;
    }
    setIsDisconnecting(true);
    setErrorVal(null);
    try {
      await disconnectColabOAuth();
      setStatus('not_connected');
      return true;
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        navigate('/login', { replace: true });
        return false;
      }
      if (isColabNotConfiguredError(error)) {
        setStatus('not_configured');
        return false;
      }
      setErrorVal(error);
      return false;
    } finally {
      setIsDisconnecting(false);
    }
  }, [isDisconnecting, navigate]);

  let errorMessage: string | null = null;
  if (errorVal !== null) {
    if (errorVal instanceof ApiError && errorVal.status === 403 && errorVal.code !== 'csrf_invalid') {
      errorMessage = t.machines.colab.forbiddenError;
    } else {
      const fallback = status === 'error' ? t.machines.colab.loadError : t.machines.colab.actionError;
      errorMessage = mapDomainErrorMessage(errorVal, t, fallback);
    }
  }

  return {
    status,
    errorMessage,
    isStarting,
    isDisconnecting,
    toast,
    dismissToast,
    markNotConnected,
    refresh,
    connect,
    disconnect,
  };
}
