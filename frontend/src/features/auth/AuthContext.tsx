import {
  type ReactNode,
  useCallback,
  useEffect,
  useMemo,
  useState,
} from 'react';
import { SuiteApiError } from '@/lib/suite-http';
import { getMe, login as loginApi, logout as logoutApi } from './api';
import { AuthContext, type AuthContextValue, type AuthStatus } from './auth-context';
import type { LoginRequest, UserRead } from './schemas';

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
      const currentUser = await getMe();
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
      setErrorMessage('Impossibile verificare la sessione utente.');
    }
  }, []);

  useEffect(() => {
    void loadSession();
  }, [loadSession]);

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
      // If the session was already revoked or expired on the server, still clear local state.
      if (!(error instanceof SuiteApiError && error.status === 401)) {
        throw error;
      }
    }
    setUser(null);
    setErrorMessage(null);
    setStatus('unauthenticated');
  }, []);

  const hasPermission = useCallback(
    (permission: string): boolean => {
      return user?.permissions.includes(permission) ?? false;
    },
    [user],
  );

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      status,
      errorMessage,
      login,
      logout,
      refreshUser: loadSession,
      hasPermission,
    }),
    [user, status, errorMessage, login, logout, loadSession, hasPermission],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
