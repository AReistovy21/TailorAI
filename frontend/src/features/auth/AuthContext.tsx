import { type ReactNode, useCallback, useEffect, useMemo, useState } from 'react';
import { ApiError, refreshCsrfToken } from '@/lib/http';
import { useT } from '@/lib/i18n';
import {
  getMe,
  login as loginApi,
  logout as logoutApi,
  signup as signupApi,
  verifyEmail as verifyEmailApi,
} from './api';
import {
  AuthContext,
  type AuthContextValue,
  type AuthStatus,
} from './auth-context';
import type {
  LoginRequest,
  SignupPendingRead,
  SignupRequest,
  UserRead,
  VerifyEmailRequest,
} from './schemas';

export interface AuthProviderProps {
  children: ReactNode;
}

export function AuthProvider({ children }: AuthProviderProps) {
  const t = useT();
  const [user, setUser] = useState<UserRead | null>(null);
  const [status, setStatus] = useState<AuthStatus>('loading');
  const [hasLoadError, setHasLoadError] = useState(false);

  const loadSession = useCallback(async () => {
    setStatus('loading');
    setHasLoadError(false);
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
      setHasLoadError(true);
    }
  }, []);

  useEffect(() => {
    void loadSession();
  }, [loadSession]);

  const signup = useCallback(async (payload: SignupRequest): Promise<SignupPendingRead> => {
    return signupApi(payload);
  }, []);

  const verifyEmail = useCallback(async (payload: VerifyEmailRequest): Promise<UserRead> => {
    const verifiedUser = await verifyEmailApi(payload);
    setUser(verifiedUser);
    setHasLoadError(false);
    setStatus('authenticated');
    return verifiedUser;
  }, []);

  const login = useCallback(async (payload: LoginRequest): Promise<UserRead> => {
    const signedInUser = await loginApi(payload);
    setUser(signedInUser);
    setHasLoadError(false);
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
    setHasLoadError(false);
    setStatus('unauthenticated');
  }, []);

  const errorMessage = hasLoadError ? t.nav.sessionVerifyError : null;

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      status,
      errorMessage,
      signup,
      verifyEmail,
      login,
      logout,
      refreshUser: loadSession,
    }),
    [user, status, errorMessage, signup, verifyEmail, login, logout, loadSession],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
