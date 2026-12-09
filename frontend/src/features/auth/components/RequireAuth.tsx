import { type ReactNode } from 'react';
import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { useT } from '@/lib/i18n';
import { useAuth } from '../useAuth';

export interface RequireAuthProps {
  children?: ReactNode;
}

export function RequireAuth({ children }: RequireAuthProps) {
  const { status, errorMessage, refreshUser } = useAuth();
  const t = useT();
  const location = useLocation();

  if (status === 'loading') {
    return (
      <div
        role="status"
        aria-live="polite"
        className="flex min-h-[40vh] items-center justify-center px-4 text-sm text-muted-foreground"
      >
        {t.nav.checkingSession}
      </div>
    );
  }

  if (status === 'error') {
    return (
      <div className="mx-auto flex min-h-[40vh] max-w-md flex-col items-center justify-center gap-4 px-4 text-center">
        <p className="text-sm text-muted-foreground">
          {errorMessage ?? t.nav.sessionVerifyError}
        </p>
        <button
          type="button"
          onClick={() => void refreshUser()}
          className="rounded-control border border-borderRaised bg-raised px-4 py-2 text-sm font-medium text-ink transition-colors hover:border-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          {t.common.tryAgain}
        </button>
      </div>
    );
  }

  if (status === 'unauthenticated') {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  return children ? <>{children}</> : <Outlet />;
}
