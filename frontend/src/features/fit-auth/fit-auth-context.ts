import { createContext } from 'react';
import type { FitLoginRequest, FitSignupRequest, FitUserRead } from './schemas';

export type FitAuthStatus = 'loading' | 'authenticated' | 'unauthenticated' | 'error';

export interface FitAuthContextValue {
  user: FitUserRead | null;
  status: FitAuthStatus;
  errorMessage: string | null;
  signup: (payload: FitSignupRequest) => Promise<FitUserRead>;
  login: (payload: FitLoginRequest) => Promise<FitUserRead>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
}

export const FitAuthContext = createContext<FitAuthContextValue | null>(null);
