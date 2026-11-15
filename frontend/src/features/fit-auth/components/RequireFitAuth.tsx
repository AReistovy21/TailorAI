import { type ReactNode } from 'react';
import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { useFitAuth } from '../useFitAuth';

export interface RequireFitAuthProps {
  children?: ReactNode;
}

export function RequireFitAuth({ children }: RequireFitAuthProps) {
  const { status, errorMessage, refreshUser } = useFitAuth();
  const location = useLocation();

  if (status === 'loading') {
    return (
      <div
        role="status"
        aria-live="polite"
        className="flex min-h-[40vh] items-center justify-center px-4 text-sm text-[#94A3B8]"
      >
        Verifica sessione Tailor-Fit…
      </div>
    );
  }

  if (status === 'error') {
    return (
      <div className="mx-auto flex min-h-[40vh] max-w-md flex-col items-center justify-center gap-4 px-4 text-center">
        <p className="text-sm text-[#94A3B8]">
          {errorMessage ?? 'Impossibile verificare la sessione Tailor-Fit.'}
        </p>
        <button
          type="button"
          onClick={() => void refreshUser()}
          className="rounded-lg border border-borderSubtle bg-elevated px-4 py-2 text-sm font-medium text-[#F8FAFC]"
        >
          Riprova
        </button>
      </div>
    );
  }

  if (status === 'unauthenticated') {
    return <Navigate to="/fit/login" state={{ from: location }} replace />;
  }

  return children ? <>{children}</> : <Outlet />;
}
