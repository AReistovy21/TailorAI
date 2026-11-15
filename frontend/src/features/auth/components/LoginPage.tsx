import { ShieldCheck } from 'lucide-react';
import { Navigate, useLocation, useNavigate } from 'react-router-dom';
import type { LoginRequest } from '../schemas';
import { useAuth } from '../useAuth';
import { LoginForm } from './LoginForm';

function getRedirectTarget(state: unknown): string {
  if (typeof state !== 'object' || state === null || !('from' in state)) {
    return '/';
  }
  const { from } = state;
  if (typeof from !== 'object' || from === null || !('pathname' in from)) {
    return '/';
  }
  if (typeof from.pathname !== 'string' || from.pathname === '/login') {
    return '/';
  }
  const search = 'search' in from && typeof from.search === 'string' ? from.search : '';
  return `${from.pathname}${search}`;
}

function getNotice(state: unknown): string | null {
  if (typeof state !== 'object' || state === null || !('notice' in state)) {
    return null;
  }
  return typeof state.notice === 'string' && state.notice.length > 0
    ? state.notice
    : null;
}

export function LoginPage() {
  const { status, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const redirectTo = getRedirectTarget(location.state);
  const notice = getNotice(location.state);

  if (status === 'authenticated') {
    return <Navigate to={redirectTo} replace />;
  }

  const handleLogin = async (values: LoginRequest): Promise<void> => {
    await login(values);
    navigate(redirectTo, { replace: true });
  };

  return (
    <main className="flex min-h-[85vh] items-center justify-center px-4 py-12">
      <section className="w-full max-w-md rounded-2xl border border-borderSubtle bg-surface p-6 sm:p-8">
        <header className="mb-6 space-y-2">
          <div className="inline-flex items-center gap-2 rounded-full border border-suitePrimary/30 bg-suitePrimary/10 px-3 py-1 text-xs font-medium text-suiteBright">
            <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
            <span>TailorAI Suite</span>
          </div>
          <h1 className="text-balance text-2xl font-semibold tracking-tight text-[#F8FAFC]">
            Accedi alla Suite
          </h1>
          <p className="text-sm text-[#94A3B8]">
            Inserisci le tue credenziali QuantLab per continuare.
          </p>
        </header>

        {notice !== null ? (
          <div
            role="status"
            className="mb-4 rounded-xl border border-statusSuccess/40 bg-statusSuccess/10 px-4 py-3 text-sm text-[#F8FAFC]"
          >
            {notice}
          </div>
        ) : null}

        <LoginForm onSubmit={handleLogin} />

        <p className="mt-6 border-t border-borderSubtle pt-4 text-xs text-[#64748B]">
          Accesso riservato al team. Gli account Suite vengono gestiti dagli amministratori.
        </p>
      </section>
    </main>
  );
}
