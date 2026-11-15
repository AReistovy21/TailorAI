import { ShieldAlert } from 'lucide-react';
import { type ReactNode } from 'react';
import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { useAuth } from '../useAuth';

export interface RequireAuthProps {
  requiredPermission?: string;
  children?: ReactNode;
}

export function RequireAuth({ requiredPermission, children }: RequireAuthProps) {
  const { status, errorMessage, refreshUser, hasPermission } = useAuth();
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
          {errorMessage ?? 'Impossibile verificare la sessione utente.'}
        </p>
        <button
          type="button"
          onClick={() => void refreshUser()}
          className="rounded-lg border border-borderSubtle bg-elevated px-4 py-2 text-sm font-medium text-[#F8FAFC] transition-colors hover:border-borderHover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-suiteBright"
        >
          Riprova
        </button>
      </div>
    );
  }

  if (status === 'unauthenticated') {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  if (requiredPermission && !hasPermission(requiredPermission)) {
    return (
      <main className="mx-auto flex min-h-[50vh] max-w-md items-center justify-center px-4">
        <section
          role="alert"
          className="w-full rounded-2xl border border-statusDanger/40 bg-surface p-6 text-center"
        >
          <ShieldAlert
            className="mx-auto mb-3 h-8 w-8 text-statusDanger"
            aria-hidden="true"
          />
          <h1 className="text-lg font-semibold text-[#F8FAFC]">Accesso negato</h1>
          <p className="mt-1 text-sm text-[#94A3B8]">
            Non hai i permessi per accedere a questa sezione.
          </p>
        </section>
      </main>
    );
  }

  return children ? <>{children}</> : <Outlet />;
}
