import { zodResolver } from '@hookform/resolvers/zod';
import { AlertCircle, Lock, Mail, Sparkles } from 'lucide-react';
import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { Navigate, useNavigate } from 'react-router-dom';
import { SuiteApiError } from '@/lib/suite-http';
import {
  type FitLoginRequest,
  fitLoginSchema,
  type FitSignupRequest,
  fitSignupSchema,
} from '../schemas';
import { useFitAuth } from '../useFitAuth';

export interface FitAuthPageProps {
  initialMode?: 'login' | 'signup';
}

export function FitAuthPage({ initialMode = 'login' }: FitAuthPageProps) {
  const { status, login, signup } = useFitAuth();
  const navigate = useNavigate();
  const [mode, setMode] = useState<'login' | 'signup'>(initialMode);
  const [formError, setFormError] = useState<string | null>(null);

  const isSignup = mode === 'signup';

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<FitSignupRequest | FitLoginRequest>({
    resolver: zodResolver(isSignup ? fitSignupSchema : fitLoginSchema),
    defaultValues: { email: '', password: '' },
  });

  if (status === 'authenticated') {
    return <Navigate to="/fit" replace />;
  }

  const switchMode = (next: 'login' | 'signup') => {
    setMode(next);
    setFormError(null);
    reset({ email: '', password: '' });
  };

  const onSubmit = handleSubmit(async (values) => {
    setFormError(null);
    try {
      if (isSignup) {
        await signup(values);
      } else {
        await login(values);
      }
      navigate('/fit', { replace: true });
    } catch (error) {
      if (error instanceof SuiteApiError) {
        if (error.status === 401) {
          setFormError('Email o password non validi.');
          return;
        }
        if (error.status === 409 && error.code === 'email_taken') {
          setFormError('Esiste già un account Tailor-Fit con questa email.');
          return;
        }
        if (error.status === 429) {
          const wait = error.retryAfterSeconds ?? 60;
          setFormError(`Troppi tentativi falliti. Riprova tra ${wait} secondi.`);
          return;
        }
        setFormError(error.message);
        return;
      }
      setFormError('Errore imprevisto. Riprova.');
    }
  });

  return (
    <main className="flex min-h-screen items-center justify-center bg-canvas px-4 py-12">
      <section className="w-full max-w-md rounded-2xl border border-borderSubtle bg-surface p-6 sm:p-8">
        <header className="mb-6 space-y-3">
          <div className="inline-flex items-center gap-2 rounded-full border border-fitPrimary/30 bg-fitPrimary/10 px-3 py-1 text-xs font-medium text-fitBright">
            <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Tailor-Fit</span>
          </div>

          <div
            role="tablist"
            aria-label="Modalità accesso Tailor-Fit"
            className="grid grid-cols-2 rounded-full border border-borderSubtle bg-elevated p-1"
          >
            <button
              type="button"
              role="tab"
              aria-selected={!isSignup}
              onClick={() => switchMode('login')}
              className={`rounded-full px-3 py-1.5 text-xs font-medium transition-colors ${
                !isSignup ? 'bg-fitPrimary text-white' : 'text-[#94A3B8] hover:text-[#F8FAFC]'
              }`}
            >
              Accedi
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={isSignup}
              onClick={() => switchMode('signup')}
              className={`rounded-full px-3 py-1.5 text-xs font-medium transition-colors ${
                isSignup ? 'bg-fitPrimary text-white' : 'text-[#94A3B8] hover:text-[#F8FAFC]'
              }`}
            >
              Registrati
            </button>
          </div>

          <h1 className="text-balance text-2xl font-semibold tracking-tight text-[#F8FAFC]">
            {isSignup ? 'Crea il tuo account Fit' : 'Accedi a Tailor-Fit'}
          </h1>
        </header>

        <form onSubmit={(event) => void onSubmit(event)} noValidate className="space-y-4">
          {formError !== null ? (
            <div
              role="alert"
              className="flex items-start gap-3 rounded-xl border border-statusDanger/40 bg-statusDanger/10 px-4 py-3 text-sm text-[#F8FAFC]"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-statusDanger" aria-hidden="true" />
              <p>{formError}</p>
            </div>
          ) : null}

          <div className="space-y-1.5">
            <label htmlFor="fit-auth-email" className="block text-sm font-medium text-[#F8FAFC]">
              Email
            </label>
            <div className="relative">
              <Mail
                className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#64748B]"
                aria-hidden="true"
              />
              <input
                id="fit-auth-email"
                type="email"
                autoComplete="email"
                {...register('email')}
                placeholder="nome@esempio.it"
                className="w-full rounded-lg border border-borderSubtle bg-elevated py-2.5 pl-10 pr-3 text-sm text-[#F8FAFC] placeholder:text-[#64748B] focus:border-fitBright focus:outline-none focus:ring-2 focus:ring-fitBright/30"
              />
            </div>
            {errors.email ? (
              <p className="text-xs text-statusDanger">{errors.email.message}</p>
            ) : null}
          </div>

          <div className="space-y-1.5">
            <label htmlFor="fit-auth-password" className="block text-sm font-medium text-[#F8FAFC]">
              Password
            </label>
            <div className="relative">
              <Lock
                className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#64748B]"
                aria-hidden="true"
              />
              <input
                id="fit-auth-password"
                type="password"
                autoComplete={isSignup ? 'new-password' : 'current-password'}
                {...register('password')}
                placeholder={isSignup ? 'Almeno 8 caratteri' : 'Inserisci la password'}
                className="w-full rounded-lg border border-borderSubtle bg-elevated py-2.5 pl-10 pr-3 text-sm text-[#F8FAFC] placeholder:text-[#64748B] focus:border-fitBright focus:outline-none focus:ring-2 focus:ring-fitBright/30"
              />
            </div>
            {errors.password ? (
              <p className="text-xs text-statusDanger">{errors.password.message}</p>
            ) : null}
          </div>

          <button
            type="submit"
            disabled={isSubmitting}
            className="inline-flex w-full items-center justify-center rounded-lg bg-fitPrimary px-4 py-2.5 text-sm font-medium text-white transition-colors hover:bg-fitBright disabled:opacity-50"
          >
            {isSubmitting
              ? 'Attendere…'
              : isSignup
                ? 'Crea account'
                : 'Accedi'}
          </button>
        </form>
      </section>
    </main>
  );
}
