import { createContext } from 'react';
import type {
  LoginRequest,
  SignupPendingRead,
  SignupRequest,
  UserRead,
  VerifyEmailRequest,
} from './schemas';

export type AuthStatus = 'loading' | 'authenticated' | 'unauthenticated' | 'error';

export interface AuthContextValue {
  user: UserRead | null;
  status: AuthStatus;
  errorMessage: string | null;
  signup: (payload: SignupRequest) => Promise<SignupPendingRead>;
  verifyEmail: (payload: VerifyEmailRequest) => Promise<UserRead>;
  login: (payload: LoginRequest) => Promise<UserRead>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
}

export const AuthContext = createContext<AuthContextValue | null>(null);
