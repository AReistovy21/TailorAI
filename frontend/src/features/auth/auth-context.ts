import { createContext } from 'react';
import type { LoginRequest, UserRead } from './schemas';

export type AuthStatus = 'loading' | 'authenticated' | 'unauthenticated' | 'error';

export interface AuthContextValue {
  user: UserRead | null;
  status: AuthStatus;
  errorMessage: string | null;
  login: (payload: LoginRequest) => Promise<UserRead>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
  hasPermission: (permission: string) => boolean;
}

export const AuthContext = createContext<AuthContextValue | null>(null);
