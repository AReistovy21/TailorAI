import { LogOut, UserCheck } from 'lucide-react';
import { type ReactNode, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '../useAuth';

export interface SuiteShellProps {
  children: ReactNode;
}

export function SuiteShell({ children }: SuiteShellProps) {
  const { user, logout, hasPermission } = useAuth();
  const navigate = useNavigate();
  const [isLoggingOut, setIsLoggingOut] = useState(false);

  const handleLogout = async (): Promise<void> => {
    setIsLoggingOut(true);
    try {
      await logout();
      navigate('/login', { replace: true });
    } finally {
      setIsLoggingOut(false);
    }
  };

  return (
    <div className="min-h-screen bg-canvas">
      <header className="border-b border-borderSubtle bg-sidebar">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6 lg:px-8">
          <div className="flex items-center gap-4">
            <div className="flex items-center gap-2">
              <span className="text-sm font-semibold tracking-tight text-[#F8FAFC]">
                TailorAI
              </span>
              <span className="rounded-full border border-suitePrimary/30 bg-suitePrimary/10 px-2.5 py-0.5 text-xs font-medium text-suiteBright">
                Suite
              </span>
            </div>
            <nav aria-label="Navigazione Suite" className="flex items-center gap-3 text-xs">
              <Link to="/" className="text-[#94A3B8] transition-colors hover:text-[#F8FAFC]">
                Job
              </Link>
              <Link
                to="/api-keys"
                className="text-[#94A3B8] transition-colors hover:text-[#F8FAFC]"
              >
                API Key
              </Link>
              <Link
                to="/privacy"
                className="text-[#94A3B8] transition-colors hover:text-[#F8FAFC]"
              >
                Privacy
              </Link>
              <Link
                to="/security"
                className="text-[#94A3B8] transition-colors hover:text-[#F8FAFC]"
              >
                Sicurezza
              </Link>
              {hasPermission('users:manage') ? (
                <Link
                  to="/users"
                  className="text-[#94A3B8] transition-colors hover:text-[#F8FAFC]"
                >
                  Utenti
                </Link>
              ) : null}
              {hasPermission('groups:manage') ? (
                <Link
                  to="/groups"
                  className="text-[#94A3B8] transition-colors hover:text-[#F8FAFC]"
                >
                  Gruppi
                </Link>
              ) : null}
            </nav>
          </div>

          {user ? (
            <div className="flex items-center gap-3">
              <div className="flex items-center gap-2 rounded-full border border-borderSubtle bg-elevated px-3 py-1 text-xs text-[#F8FAFC]">
                <UserCheck className="h-3.5 w-3.5 text-suiteBright" aria-hidden="true" />
                <span>{user.email}</span>
                <span className="rounded-full bg-surface px-2 py-0.5 font-mono text-[11px] text-[#94A3B8]">
                  {user.role}
                </span>
              </div>
              <button
                type="button"
                onClick={() => void handleLogout()}
                disabled={isLoggingOut}
                className="inline-flex items-center gap-1.5 rounded-lg border border-borderSubtle bg-elevated px-3 py-1.5 text-xs font-medium text-[#F8FAFC] transition-colors hover:border-borderHover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-suiteBright disabled:cursor-not-allowed disabled:opacity-50"
              >
                <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
                <span>{isLoggingOut ? 'Uscita…' : 'Esci'}</span>
              </button>
            </div>
          ) : null}
        </div>
      </header>
      {children}
    </div>
  );
}
