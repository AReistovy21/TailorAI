import { useContext } from 'react';
import { AuthContext, type AuthContextValue } from './auth-context';

/** Access the current Suite authentication state and actions. */
export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (context === null) {
    throw new Error('useAuth deve essere usato dentro AuthProvider');
  }
  return context;
}
