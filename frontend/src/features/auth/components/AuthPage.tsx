import { zodResolver } from '@hookform/resolvers/zod';
import { AlertCircle, Lock, Mail } from 'lucide-react';
import { useEffect, useState } from 'react';
import { useForm } from 'react-hook-form';
import { Link, Navigate, useNavigate } from 'react-router-dom';
import { ApiError } from '@/lib/http';
import {
  type LoginRequest,
  loginRequestSchema,
  type SignupRequest,
  signupRequestSchema,
} from '../schemas';
import { useAuth } from '../useAuth';

export interface AuthPageProps {
  initialMode?: 'login' | 'signup';
}

function formatRetryWait(seconds: number): string {
  if (seconds >= 60) {
    const minutes = Math.ceil(seconds / 60);
    return minutes === 1 ? '1 minuto' : `${minutes} minuti`;
  }
  return seconds === 1 ? '1 secondo' : `${seconds} secondi`;
}

function mapValidationField(loc: Array<string | number>): 'email' | 'password' | null {
  const last = loc[loc.length - 1];
  if (last === 'email' || last === 'password') {
    return last;
  }
  return null;
}

export function AuthPage({ initialMode = 'login' }: AuthPageProps) {
  const { status, login, signup } = useAuth();
  const navigate = useNavigate();
  const [formError, setFormError] = useState<string | null>(null);
  const [retryAfterSeconds, setRetryAfterSeconds] = useState<number>(0);

  const isSignup = initialMode === 'signup';

  const {
    register,
    handleSubmit,
    reset,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<SignupRequest | LoginRequest>({
    resolver: zodResolver(isSignup ? signupRequestSchema : loginRequestSchema),
    defaultValues: { email: '', password: '' },
  });

  useEffect(() => {
    setFormError(null);
    setRetryAfterSeconds(0);
    reset({ email: '', password: '' });
  }, [initialMode, reset]);

  useEffect(() => {
    if (retryAfterSeconds <= 0) {
      return undefined;
    }
    const timer = window.setInterval(() => {
      setRetryAfterSeconds((prev) => (prev > 1 ? prev - 1 : 0));
    }, 1000);
    return () => {
      window.clearInterval(timer);
    };
  }, [retryAfterSeconds]);

  if (status === 'authenticated') {
    return <Navigate to="/setup" replace />;
  }

  const onSubmit = handleSubmit(async (values) => {
    setFormError(null);
    try {
      if (isSignup) {
        await signup(values);
      } else {
        await login(values);
      }
      navigate('/setup', { replace: true });
    } catch (error) {
      if (error instanceof ApiError) {
        if (error.status === 401) {
          setFormError('Email o password non validi.');
          return;
        }
        if (error.status === 409 && error.code === 'email_taken') {
          setFormError('Esiste già un account con questa email.');
          return;
        }
        if (error.status === 429) {
          const wait = error.retryAfterSeconds ?? 60;
          setRetryAfterSeconds(wait);
          setFormError(`Troppi tentativi falliti. Riprova tra ${formatRetryWait(wait)}.`);
          return;
        }
        if (error.status === 422 && error.validationErrors) {
          let mappedAny = false;
          for (const item of error.validationErrors) {
            const field = mapValidationField(item.loc);
            if (field) {
              setError(field, { type: 'server', message: item.msg });
              mappedAny = true;
            }
          }
          if (!mappedAny) {
            setFormError(error.message);
          }
          return;
        }
        setFormError(error.message);
        return;
      }
      setFormError('Errore imprevisto. Riprova.');
    }
  });

  const isRateLimited = retryAfterSeconds > 0;

  return (
    <main className="flex min-h-screen items-center justify-center bg-canvas px-4 py-12">
      <section className="w-full max-w-md rounded-2xl border border-borderSubtle bg-surface p-6 sm:p-8">
        <header className="mb-6 space-y-4">
          <div className="flex items-center justify-between">
            <span className="text-sm font-semibold tracking-tight text-[#F8FAFC]">
              TailorAI
            </span>
          </div>

          <nav
            aria-label="Modalità di accesso"
            className="grid grid-cols-2 rounded-full border border-borderSubtle bg-elevated p-1"
          >
            <Link
              to="/login"
              aria-current={!isSignup ? 'page' : undefined}
              className={`rounded-full px-3 py-1.5 text-center text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright ${
                !isSignup ? 'bg-primary text-white' : 'text-[#94A3B8] hover:text-[#F8FAFC]'
              }`}
            >
              Accedi
            </Link>
            <Link
              to="/signup"
              aria-current={isSignup ? 'page' : undefined}
              className={`rounded-full px-3 py-1.5 text-center text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright ${
                isSignup ? 'bg-primary text-white' : 'text-[#94A3B8] hover:text-[#F8FAFC]'
              }`}
            >
              Registrati
            </Link>
          </nav>

          <h1 className="text-balance text-2xl font-semibold tracking-tight text-[#F8FAFC]">
            {isSignup ? 'Crea account' : 'Accedi'}
          </h1>
        </header>

        <form onSubmit={(event) => void onSubmit(event)} noValidate className="space-y-4">
          {formError !== null ? (
            <div
              role="alert"
              aria-live="polite"
              className="flex items-start gap-3 rounded-xl border border-statusDanger/40 bg-statusDanger/10 px-4 py-3 text-sm text-[#F8FAFC]"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-statusDanger" aria-hidden="true" />
              <div className="space-y-1">
                <p>{formError}</p>
                {isRateLimited ? (
                  <p className="font-mono text-xs tabular-nums text-[#94A3B8]">
                    Attesa residua: {retryAfterSeconds}s
                  </p>
                ) : null}
              </div>
            </div>
          ) : null}

          <div className="space-y-1.5">
            <label htmlFor="auth-email" className="block text-sm font-medium text-[#F8FAFC]">
              Email
            </label>
            <div className="relative">
              <Mail
                className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#64748B]"
                aria-hidden="true"
              />
              <input
                id="auth-email"
                type="email"
                autoComplete="email"
                spellCheck={false}
                aria-invalid={errors.email ? 'true' : 'false'}
                aria-describedby={errors.email ? 'auth-email-error' : undefined}
                {...register('email')}
                placeholder="nome@esempio.it…"
                className="w-full rounded-lg border border-borderSubtle bg-elevated py-2.5 pl-10 pr-3 text-sm text-[#F8FAFC] placeholder:text-[#64748B] transition-colors focus:border-primaryBright focus:outline-none focus:ring-2 focus:ring-primaryBright/30"
              />
            </div>
            {errors.email ? (
              <p id="auth-email-error" className="text-xs text-statusDanger">
                {errors.email.message}
              </p>
            ) : null}
          </div>

          <div className="space-y-1.5">
            <label htmlFor="auth-password" className="block text-sm font-medium text-[#F8FAFC]">
              Password
            </label>
            <div className="relative">
              <Lock
                className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#64748B]"
                aria-hidden="true"
              />
              <input
                id="auth-password"
                type="password"
                autoComplete={isSignup ? 'new-password' : 'current-password'}
                aria-invalid={errors.password ? 'true' : 'false'}
                aria-describedby={errors.password ? 'auth-password-error' : undefined}
                {...register('password')}
                placeholder={isSignup ? 'Almeno 8 caratteri…' : 'Inserisci la password…'}
                className="w-full rounded-lg border border-borderSubtle bg-elevated py-2.5 pl-10 pr-3 text-sm text-[#F8FAFC] placeholder:text-[#64748B] transition-colors focus:border-primaryBright focus:outline-none focus:ring-2 focus:ring-primaryBright/30"
              />
            </div>
            {errors.password ? (
              <p id="auth-password-error" className="text-xs text-statusDanger">
                {errors.password.message}
              </p>
            ) : null}
          </div>

          <button
            type="submit"
            disabled={isSubmitting || isRateLimited}
            className="inline-flex w-full items-center justify-center rounded-lg bg-primary px-4 py-2.5 text-sm font-medium text-white transition-colors hover:bg-primaryBright focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright disabled:cursor-not-allowed disabled:opacity-50"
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
