import { type ReactNode } from 'react';
import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { useAuth } from '../useAuth';

export interface RequireAuthProps {
  children?: ReactNode;
}

export function RequireAuth({ children }: RequireAuthProps) {
  const { status, errorMessage, refreshUser } = useAuth();
  const location = useLocation();

  if (status === 'loading') {
    return (
      <div
        role="status"
        aria-live="polite"
        className="flex min-h-[40vh] items-center justify-center px-4 text-sm text-[#94A3B8]"
      >
        Verifica sessione…
      </div>
    );
  }

  if (status === 'error') {
    return (
      <div className="mx-auto flex min-h-[40vh] max-w-md flex-col items-center justify-center gap-4 px-4 text-center">
        <p className="text-sm text-[#94A3B8]">
          {errorMessage ?? 'Impossibile verificare la sessione.'}
        </p>
        <button
          type="button"
          onClick={() => void refreshUser()}
          className="rounded-lg border border-borderSubtle bg-elevated px-4 py-2 text-sm font-medium text-[#F8FAFC] transition-colors hover:border-borderHover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright"
        >
          Riprova
        </button>
      </div>
    );
  }

  if (status === 'unauthenticated') {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  return children ? <>{children}</> : <Outlet />;
}
