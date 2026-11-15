import { useContext } from 'react';
import { FitAuthContext, type FitAuthContextValue } from './fit-auth-context';

export function useFitAuth(): FitAuthContextValue {
  const context = useContext(FitAuthContext);
  if (context === null) {
    throw new Error('useFitAuth deve essere usato dentro FitAuthProvider');
  }
  return context;
}
