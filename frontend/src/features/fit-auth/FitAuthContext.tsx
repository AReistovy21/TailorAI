import { type ReactNode, useCallback, useEffect, useMemo, useState } from 'react';
import { refreshFitCsrfToken } from '@/lib/fit-http';
import { SuiteApiError } from '@/lib/suite-http';
import {
  fitGetMe,
  fitLogin as fitLoginApi,
  fitLogout as fitLogoutApi,
  fitSignup as fitSignupApi,
} from './api';
import {
  FitAuthContext,
  type FitAuthContextValue,
  type FitAuthStatus,
} from './fit-auth-context';
import type { FitLoginRequest, FitSignupRequest, FitUserRead } from './schemas';

export interface FitAuthProviderProps {
  children: ReactNode;
}

export function FitAuthProvider({ children }: FitAuthProviderProps) {
  const [user, setUser] = useState<FitUserRead | null>(null);
  const [status, setStatus] = useState<FitAuthStatus>('loading');
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const loadSession = useCallback(async () => {
    setStatus('loading');
    setErrorMessage(null);
    try {
      await refreshFitCsrfToken();
      const currentUser = await fitGetMe();
      setUser(currentUser);
      setStatus('authenticated');
    } catch (error) {
      if (error instanceof SuiteApiError && error.status === 401) {
        setUser(null);
        setStatus('unauthenticated');
        return;
      }
      setUser(null);
      setStatus('error');
      setErrorMessage('Impossibile verificare la sessione Tailor-Fit.');
    }
  }, []);

  useEffect(() => {
    void loadSession();
  }, [loadSession]);

  const signup = useCallback(async (payload: FitSignupRequest): Promise<FitUserRead> => {
    const createdUser = await fitSignupApi(payload);
    setUser(createdUser);
    setErrorMessage(null);
    setStatus('authenticated');
    return createdUser;
  }, []);

  const login = useCallback(async (payload: FitLoginRequest): Promise<FitUserRead> => {
    const signedInUser = await fitLoginApi(payload);
    setUser(signedInUser);
    setErrorMessage(null);
    setStatus('authenticated');
    return signedInUser;
  }, []);

  const logout = useCallback(async (): Promise<void> => {
    try {
      await fitLogoutApi();
    } catch (error) {
      if (!(error instanceof SuiteApiError && error.status === 401)) {
        throw error;
      }
    }
    setUser(null);
    setErrorMessage(null);
    setStatus('unauthenticated');
  }, []);

  const value = useMemo<FitAuthContextValue>(
    () => ({
      user,
      status,
      errorMessage,
      signup,
      login,
      logout,
      refreshUser: loadSession,
    }),
    [user, status, errorMessage, signup, login, logout, loadSession],
  );

  return <FitAuthContext.Provider value={value}>{children}</FitAuthContext.Provider>;
}
