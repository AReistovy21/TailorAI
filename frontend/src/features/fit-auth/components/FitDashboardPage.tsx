import { LogOut, Sparkles } from 'lucide-react';
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useFitAuth } from '../useFitAuth';

export function FitDashboardPage() {
  const { user, logout } = useFitAuth();
  const navigate = useNavigate();
  const [isLoggingOut, setIsLoggingOut] = useState(false);

  const handleLogout = async () => {
    setIsLoggingOut(true);
    try {
      await logout();
      navigate('/fit/login', { replace: true });
    } finally {
      setIsLoggingOut(false);
    }
  };

  return (
    <div className="min-h-screen bg-canvas">
      <header className="border-b border-borderSubtle bg-sidebar">
        <div className="mx-auto flex max-w-5xl items-center justify-between px-4 py-3 sm:px-6 lg:px-8">
          <div className="flex items-center gap-2">
            <span className="text-sm font-semibold text-[#F8FAFC]">TailorAI</span>
            <span className="inline-flex items-center gap-1 rounded-full border border-fitPrimary/30 bg-fitPrimary/10 px-2.5 py-0.5 text-xs font-medium text-fitBright">
              <Sparkles className="h-3 w-3" aria-hidden="true" />
              <span>Tailor-Fit</span>
            </span>
          </div>
          {user ? (
            <div className="flex items-center gap-3">
              <span className="text-xs text-[#94A3B8]">{user.email}</span>
              <button
                type="button"
                disabled={isLoggingOut}
                onClick={() => void handleLogout()}
                className="inline-flex items-center gap-1.5 rounded-lg border border-borderSubtle bg-elevated px-3 py-1.5 text-xs font-medium text-[#F8FAFC] hover:border-borderHover"
              >
                <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Esci</span>
              </button>
            </div>
          ) : null}
        </div>
      </header>
      <main className="mx-auto max-w-5xl px-4 py-8 sm:px-6 lg:px-8">
        <h1 className="text-2xl font-semibold tracking-tight text-[#F8FAFC]">
          Area Tailor-Fit
        </h1>
        <p className="mt-1 text-sm text-[#94A3B8]">
          Sessione attiva per {user?.email}.
        </p>
      </main>
    </div>
  );
}
