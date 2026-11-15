import { zodResolver } from '@hookform/resolvers/zod';
import { AlertCircle, Lock, Mail } from 'lucide-react';
import { useEffect, useState } from 'react';
import { useForm } from 'react-hook-form';
import { SuiteApiError } from '@/lib/suite-http';
import { type LoginRequest, loginRequestSchema } from '../schemas';

export interface LoginFormProps {
  onSubmit: (values: LoginRequest) => Promise<void>;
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

export function LoginForm({ onSubmit }: LoginFormProps) {
  const [formError, setFormError] = useState<string | null>(null);
  const [retryAfterSeconds, setRetryAfterSeconds] = useState<number>(0);

  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<LoginRequest>({
    resolver: zodResolver(loginRequestSchema),
    defaultValues: {
      email: '',
      password: '',
    },
  });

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

  const handleFormSubmit = handleSubmit(async (values) => {
    setFormError(null);
    try {
      await onSubmit(values);
    } catch (error) {
      if (error instanceof SuiteApiError) {
        if (error.status === 401) {
          setFormError('Email o password non validi.');
          return;
        }
        if (error.status === 429) {
          const wait = error.retryAfterSeconds ?? 60;
          setRetryAfterSeconds(wait);
          setFormError(
            `Troppi tentativi falliti. Riprova tra ${formatRetryWait(wait)}.`,
          );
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
      setFormError('Errore imprevisto durante il login. Riprova.');
    }
  });

  const isRateLimited = retryAfterSeconds > 0;

  return (
    <form onSubmit={(event) => void handleFormSubmit(event)} noValidate className="space-y-5">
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
        <label htmlFor="suite-login-email" className="block text-sm font-medium text-[#F8FAFC]">
          Email
        </label>
        <div className="relative">
          <Mail
            className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#64748B]"
            aria-hidden="true"
          />
          <input
            id="suite-login-email"
            type="email"
            autoComplete="email"
            spellCheck={false}
            aria-invalid={errors.email ? 'true' : 'false'}
            aria-describedby={errors.email ? 'suite-login-email-error' : undefined}
            {...register('email')}
            placeholder="nome@quantlab.io"
            className="w-full rounded-lg border border-borderSubtle bg-elevated py-2.5 pl-10 pr-3 text-sm text-[#F8FAFC] placeholder:text-[#64748B] transition-colors focus:border-suiteBright focus:outline-none focus:ring-2 focus:ring-suiteBright/30"
          />
        </div>
        {errors.email ? (
          <p id="suite-login-email-error" className="text-xs text-statusDanger">
            {errors.email.message}
          </p>
        ) : null}
      </div>

      <div className="space-y-1.5">
        <label htmlFor="suite-login-password" className="block text-sm font-medium text-[#F8FAFC]">
          Password
        </label>
        <div className="relative">
          <Lock
            className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#64748B]"
            aria-hidden="true"
          />
          <input
            id="suite-login-password"
            type="password"
            autoComplete="current-password"
            aria-invalid={errors.password ? 'true' : 'false'}
            aria-describedby={errors.password ? 'suite-login-password-error' : undefined}
            {...register('password')}
            placeholder="Inserisci la tua password"
            className="w-full rounded-lg border border-borderSubtle bg-elevated py-2.5 pl-10 pr-3 text-sm text-[#F8FAFC] placeholder:text-[#64748B] transition-colors focus:border-suiteBright focus:outline-none focus:ring-2 focus:ring-suiteBright/30"
          />
        </div>
        {errors.password ? (
          <p id="suite-login-password-error" className="text-xs text-statusDanger">
            {errors.password.message}
          </p>
        ) : null}
      </div>

      <button
        type="submit"
        disabled={isSubmitting || isRateLimited}
        className="inline-flex w-full items-center justify-center rounded-lg bg-suitePrimary px-4 py-2.5 text-sm font-medium text-white transition-colors hover:bg-suiteBright focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-suiteBright disabled:cursor-not-allowed disabled:opacity-50"
      >
        {isSubmitting ? 'Accesso in corso…' : 'Accedi'}
      </button>
    </form>
  );
}
