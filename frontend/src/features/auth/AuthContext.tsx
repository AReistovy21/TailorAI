import { type ReactNode, useCallback, useEffect, useMemo, useState } from 'react';
import { ApiError, refreshCsrfToken } from '@/lib/http';
import {
  getMe,
  login as loginApi,
  logout as logoutApi,
  signup as signupApi,
} from './api';
import {
  AuthContext,
  type AuthContextValue,
  type AuthStatus,
} from './auth-context';
import type { LoginRequest, SignupRequest, UserRead } from './schemas';

export interface AuthProviderProps {
  children: ReactNode;
}

export function AuthProvider({ children }: AuthProviderProps) {
  const [user, setUser] = useState<UserRead | null>(null);
  const [status, setStatus] = useState<AuthStatus>('loading');
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const loadSession = useCallback(async () => {
    setStatus('loading');
    setErrorMessage(null);
    try {
      await refreshCsrfToken();
      const currentUser = await getMe();
      setUser(currentUser);
      setStatus('authenticated');
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        setUser(null);
        setStatus('unauthenticated');
        return;
      }
      setUser(null);
      setStatus('error');
      setErrorMessage('Impossibile verificare la sessione.');
    }
  }, []);

  useEffect(() => {
    void loadSession();
  }, [loadSession]);

  const signup = useCallback(async (payload: SignupRequest): Promise<UserRead> => {
    const createdUser = await signupApi(payload);
    setUser(createdUser);
    setErrorMessage(null);
    setStatus('authenticated');
    return createdUser;
  }, []);

  const login = useCallback(async (payload: LoginRequest): Promise<UserRead> => {
    const signedInUser = await loginApi(payload);
    setUser(signedInUser);
    setErrorMessage(null);
    setStatus('authenticated');
    return signedInUser;
  }, []);

  const logout = useCallback(async (): Promise<void> => {
    try {
      await logoutApi();
    } catch (error) {
      if (!(error instanceof ApiError && error.status === 401)) {
        throw error;
      }
    }
    setUser(null);
    setErrorMessage(null);
    setStatus('unauthenticated');
  }, []);

  const value = useMemo<AuthContextValue>(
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

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
