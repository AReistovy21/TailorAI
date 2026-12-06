import { zodResolver } from '@hookform/resolvers/zod';
import { useEffect, useMemo, useRef, useState } from 'react';
import { useForm } from 'react-hook-form';
import { Link, Navigate, useLocation, useNavigate, useSearchParams } from 'react-router-dom';
import { ApiError } from '@/lib/http';
import { useT } from '@/lib/i18n';
import { getOAuthStartUrl, listAuthProviders, resendCode } from '../api';
import {
  type AuthProvider,
  createLoginRequestSchema,
  createSignupRequestSchema,
  type LoginRequest,
  type SignupRequest,
} from '../schemas';
import { useAuth } from '../useAuth';
import {
  createPasswordResetSuccessNotice,
  mapAuthErrorToNotice,
} from '../notice-mapping';
import { AuthGlassFrame } from './AuthGlassFrame';
import { AuthNotice } from './AuthNotice';
import { PasswordInput } from './PasswordInput';
import { PasswordPolicyHints } from './PasswordPolicyHints';

export interface AuthPageProps {
  initialMode?: 'login' | 'signup';
}

interface NoticeDescriptor {
  kind: 'error' | 'password_reset_success';
  code?: string;
  context?: 'login' | 'signup' | 'verify';
  provider?: AuthProvider;
}

interface LoginLocationState {
  passwordResetSuccess?: boolean;
  from?: unknown;
}

function readPasswordResetSuccess(state: unknown): boolean {
  if (state && typeof state === 'object' && 'passwordResetSuccess' in state) {
    return (state as LoginLocationState).passwordResetSuccess === true;
  }
  return false;
}

function isSafeInternalPath(path: string): boolean {
  return path.startsWith('/') && !path.startsWith('//') && path !== '/login' && path !== '/signup';
}

function resolvePostLoginTarget(state: unknown): string {
  if (!state || typeof state !== 'object' || !('from' in state)) {
    return '/setup';
  }
  const from = (state as LoginLocationState).from;
  if (typeof from === 'string') {
    return isSafeInternalPath(from) ? from : '/setup';
  }
  if (from && typeof from === 'object' && 'pathname' in from) {
    const candidate = from as { pathname?: unknown; search?: unknown; hash?: unknown };
    if (typeof candidate.pathname !== 'string' || !isSafeInternalPath(candidate.pathname)) {
      return '/setup';
    }
    const search = typeof candidate.search === 'string' ? candidate.search : '';
    const hash = typeof candidate.hash === 'string' ? candidate.hash : '';
    return `${candidate.pathname}${search}${hash}`;
  }
  return '/setup';
}

function mapValidationField(loc: Array<string | number>): 'email' | 'password' | null {
  const last = loc[loc.length - 1];
  if (last === 'email' || last === 'password') {
    return last;
  }
  return null;
}

function parseProviderParam(raw: string | null): AuthProvider | undefined {
  if (raw === 'google' || raw === 'github') {
    return raw;
  }
  return undefined;
}

function GithubMark() {
  return (
    <svg viewBox="0 0 24 24" fill="currentColor" className="h-4 w-4 shrink-0" aria-hidden="true">
      <path d="M12 2C6.477 2 2 6.484 2 12.017c0 4.425 2.865 8.18 6.839 9.504.5.092.682-.217.682-.483 0-.237-.008-.868-.013-1.703-2.782.605-3.369-1.343-3.369-1.343-.454-1.158-1.11-1.466-1.11-1.466-.908-.62.069-.608.069-.608 1.003.07 1.53 1.032 1.53 1.032.892 1.53 2.341 1.088 2.91.832.092-.647.35-1.088.636-1.338-2.22-.253-4.555-1.113-4.555-4.951 0-1.093.39-1.988 1.029-2.688-.103-.253-.446-1.272.098-2.65 0 0 .84-.27 2.75 1.026A9.564 9.564 0 0112 6.844c.85.004 1.705.115 2.504.337 1.909-1.296 2.747-1.027 2.747-1.027.546 1.379.202 2.398.1 2.651.64.7 1.028 1.595 1.028 2.688 0 3.848-2.339 4.695-4.566 4.943.359.309.678.92.678 1.855 0 1.338-.012 2.419-.012 2.747 0 .268.18.58.688.482A10.019 10.019 0 0022 12.017C22 6.484 17.522 2 12 2z" />
    </svg>
  );
}

function GoogleMark() {
  return (
    <svg viewBox="0 0 24 24" className="h-4 w-4 shrink-0" aria-hidden="true">
      <path
        fill="#EA4335"
        d="M12 5.04c1.64 0 3.12.56 4.28 1.66l3.2-3.2C17.54 1.68 14.98.6 12 .6 7.46.6 3.55 3.2 1.66 7l3.73 2.9C6.28 7.2 8.91 5.04 12 5.04z"
      />
      <path
        fill="#4285F4"
        d="M23.49 12.27c0-.79-.07-1.55-.2-2.27H12v4.31h6.44a5.5 5.5 0 01-2.39 3.61l3.67 2.85c2.14-1.97 3.77-4.88 3.77-8.5z"
      />
      <path
        fill="#FBBC05"
        d="M5.39 14.1a6.94 6.94 0 010-4.2L1.66 7a11.39 11.39 0 000 10l3.73-2.9z"
      />
      <path
        fill="#34A853"
        d="M12 23.4c3.06 0 5.63-1.01 7.51-2.74l-3.67-2.85c-1.01.68-2.31 1.09-3.84 1.09-3.09 0-5.72-2.16-6.61-5.05L1.66 17c1.89 3.8 5.8 6.4 10.34 6.4z"
      />
    </svg>
  );
}

export function AuthPage({ initialMode = 'login' }: AuthPageProps) {
  const { status, login, signup } = useAuth();
  const t = useT();
  const location = useLocation();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();

  const [noticeDescriptor, setNoticeDescriptor] = useState<NoticeDescriptor | null>(null);
  const [credentialsInvalid, setCredentialsInvalid] = useState(false);
  const [unverifiedEmail, setUnverifiedEmail] = useState<string | null>(null);
  const [isResendingForLogin, setIsResendingForLogin] = useState(false);
  const [retryAfterSeconds, setRetryAfterSeconds] = useState<number>(0);
  const [providers, setProviders] = useState<AuthProvider[]>([]);

  const noticeRef = useRef<HTMLDivElement | null>(null);
  const isSignup = initialMode === 'signup';

  const activeSchema = useMemo(
    () => (isSignup ? createSignupRequestSchema(t) : createLoginRequestSchema(t)),
    [isSignup, t],
  );

  const {
    register,
    handleSubmit,
    reset,
    watch,
    setError,
    setFocus,
    formState: { errors, isSubmitting },
  } = useForm<SignupRequest | LoginRequest>({
    resolver: zodResolver(activeSchema),
    defaultValues: { email: '', password: '', rememberMe: false },
  });

  const watchedPassword = watch('password');

  useEffect(() => {
    let cancelled = false;
    void listAuthProviders()
      .then((list) => {
        if (!cancelled) {
          setProviders(list);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setProviders([]);
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    setCredentialsInvalid(false);
    setUnverifiedEmail(null);
    setRetryAfterSeconds(0);
    reset({ email: '', password: '', rememberMe: false });
    setNoticeDescriptor(
      !isSignup && readPasswordResetSuccess(location.state)
        ? { kind: 'password_reset_success' }
        : null,
    );
  }, [initialMode, isSignup, location.state, reset]);

  useEffect(() => {
    const queryError = searchParams.get('error');
    if (!queryError || isSignup) {
      return;
    }
    const queryProvider = parseProviderParam(searchParams.get('provider'));
    setNoticeDescriptor({
      kind: 'error',
      code: queryError,
      context: 'login',
      provider: queryProvider,
    });

    const nextParams = new URLSearchParams(searchParams);
    nextParams.delete('error');
    nextParams.delete('provider');
    setSearchParams(nextParams, { replace: true });
  }, [isSignup, searchParams, setSearchParams]);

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

  const notice = useMemo(() => {
    if (!noticeDescriptor) {
      return null;
    }
    if (noticeDescriptor.kind === 'password_reset_success') {
      return createPasswordResetSuccessNotice(t);
    }
    return mapAuthErrorToNotice(noticeDescriptor.code ?? 'unknown_error', t, {
      context: noticeDescriptor.context,
      provider: noticeDescriptor.provider,
    });
  }, [noticeDescriptor, t]);

  useEffect(() => {
    if (notice) {
      noticeRef.current?.focus();
    }
  }, [notice]);

  const postLoginTarget = resolvePostLoginTarget(location.state);

  if (status === 'authenticated') {
    return <Navigate to={postLoginTarget} replace />;
  }

  const handleInvalidSubmit = () => {
    if (errors.email) {
      setFocus('email');
    } else if (errors.password) {
      setFocus('password');
    }
  };

  const onSubmit = handleSubmit(async (values) => {
    setNoticeDescriptor(null);
    setCredentialsInvalid(false);
    setUnverifiedEmail(null);

    try {
      if (isSignup) {
        const pending = await signup({ email: values.email, password: values.password });
        navigate('/verify-email', {
          replace: true,
          state: { email: pending.email, codeSentAt: Date.now() },
        });
        return;
      }

      const rememberMe = 'rememberMe' in values ? Boolean(values.rememberMe) : false;
      await login({ email: values.email, password: values.password, rememberMe });
      navigate(postLoginTarget, { replace: true });
    } catch (error) {
      if (error instanceof ApiError) {
        if (error.status === 401) {
          setCredentialsInvalid(true);
          setNoticeDescriptor({ kind: 'error', code: 'invalid_credentials', context: 'login' });
          return;
        }
        if (error.status === 403 && error.code === 'email_not_verified') {
          setUnverifiedEmail(values.email);
          setNoticeDescriptor({ kind: 'error', code: 'email_not_verified', context: 'login' });
          return;
        }
        if (error.status === 409 && error.code === 'email_taken') {
          setNoticeDescriptor({ kind: 'error', code: 'email_taken', context: 'signup' });
          return;
        }
        if (error.status === 429) {
          setRetryAfterSeconds(error.retryAfterSeconds ?? 60);
          setNoticeDescriptor({
            kind: 'error',
            code: 'too_many_attempts',
            context: isSignup ? 'signup' : 'login',
          });
          return;
        }
        if (error.status === 422 && error.validationErrors) {
          let firstField: 'email' | 'password' | null = null;
          for (const item of error.validationErrors) {
            const field = mapValidationField(item.loc);
            if (field) {
              setError(field, { type: 'server', message: item.msg });
              if (!firstField) {
                firstField = field;
              }
            }
          }
          if (firstField) {
            setFocus(firstField);
          } else {
            setNoticeDescriptor({ kind: 'error', code: error.code });
          }
          return;
        }
        setNoticeDescriptor({
          kind: 'error',
          code: error.code,
          context: isSignup ? 'signup' : 'login',
        });
        return;
      }
      setNoticeDescriptor({ kind: 'error', code: 'unknown_error' });
    }
  }, handleInvalidSubmit);

  const handleGoToVerifyFromLogin = async () => {
    if (!unverifiedEmail) {
      return;
    }
    setIsResendingForLogin(true);
    try {
      await resendCode({ email: unverifiedEmail });
      navigate('/verify-email', { state: { email: unverifiedEmail, codeSentAt: Date.now() } });
    } catch (error) {
      if (error instanceof ApiError) {
        setNoticeDescriptor({ kind: 'error', code: error.code, context: 'login' });
      } else {
        setNoticeDescriptor({ kind: 'error', code: 'unknown_error' });
      }
    } finally {
      setIsResendingForLogin(false);
    }
  };

  const isRateLimited = retryAfterSeconds > 0;
  const emailHasError = Boolean(errors.email) || credentialsInvalid;
  const passwordHasError = Boolean(errors.password) || credentialsInvalid;

  return (
    <AuthGlassFrame subtitle={isSignup ? t.auth.signUpSubtitle : t.auth.signInSubtitle}>
      <h1 className="sr-only">{isSignup ? t.auth.signUpTitle : t.auth.signInTitle}</h1>

      <nav
        aria-label={t.auth.modeNavLabel}
        className="mb-5 grid grid-cols-2 rounded-field border border-border bg-page p-1"
      >
        <Link
          to="/login"
          aria-current={!isSignup ? 'page' : undefined}
          className={`rounded-control px-3 py-1.5 text-center text-[13px] font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent ${
            !isSignup ? 'bg-raised text-ink' : 'text-muted hover:text-ink'
          }`}
        >
          {t.auth.signInTitle}
        </Link>
        <Link
          to="/signup"
          aria-current={isSignup ? 'page' : undefined}
          className={`rounded-control px-3 py-1.5 text-center text-[13px] font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent ${
            isSignup ? 'bg-raised text-ink' : 'text-muted hover:text-ink'
          }`}
        >
          {t.auth.signUpTitle}
        </Link>
      </nav>

      <form onSubmit={(event) => void onSubmit(event)} noValidate className="space-y-4">
        {notice ? (
          <AuthNotice
            ref={noticeRef}
            notice={notice}
            onAction={unverifiedEmail ? () => void handleGoToVerifyFromLogin() : undefined}
            actionDisabled={isResendingForLogin}
            footnote={isRateLimited ? `${t.auth.retryPrefix} ${retryAfterSeconds}s` : undefined}
          />
        ) : null}

        <div className="space-y-1.5">
          <label htmlFor="auth-email" className="block text-[12.5px] font-medium text-ink">
            {t.auth.emailLabel}
          </label>
          <input
            id="auth-email"
            type="email"
            autoComplete="email"
            spellCheck={false}
            aria-invalid={emailHasError ? 'true' : 'false'}
            aria-describedby={errors.email ? 'auth-email-error' : undefined}
            {...register('email')}
            placeholder={t.auth.emailPlaceholder}
            className={`w-full rounded-field border bg-page px-3.5 py-2.5 text-[13px] text-ink placeholder:text-faint transition-colors focus:outline-none focus:ring-2 focus:ring-accent/30 ${
              emailHasError
                ? 'border-danger focus:border-danger'
                : 'border-border focus:border-accent'
            }`}
          />
          {errors.email ? (
            <p id="auth-email-error" className="text-[12px] text-danger">
              {errors.email.message}
            </p>
          ) : null}
        </div>

        <div className="space-y-1.5">
          <div className="flex items-center justify-between gap-2">
            <label htmlFor="auth-password" className="block text-[12.5px] font-medium text-ink">
              {t.auth.passwordLabel}
            </label>
            {!isSignup ? (
              <Link
                to="/forgot-password"
                className="text-[12px] font-medium text-accent hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
              >
                {t.auth.forgotPasswordLink}
              </Link>
            ) : null}
          </div>
          <PasswordInput
            id="auth-password"
            autoComplete={isSignup ? 'new-password' : 'current-password'}
            aria-invalid={passwordHasError ? 'true' : 'false'}
            aria-describedby={
              errors.password
                ? 'auth-password-error'
                : isSignup
                  ? 'auth-password-hints'
                  : undefined
            }
            {...register('password')}
            placeholder={
              isSignup ? t.auth.passwordSignupPlaceholder : t.auth.passwordLoginPlaceholder
            }
            className={`w-full rounded-field border bg-page px-3.5 py-2.5 text-[13px] text-ink placeholder:text-faint transition-colors focus:outline-none focus:ring-2 focus:ring-accent/30 ${
              passwordHasError
                ? 'border-danger focus:border-danger'
                : 'border-border focus:border-accent'
            }`}
          />
          {errors.password ? (
            <p id="auth-password-error" className="text-[12px] text-danger">
              {errors.password.message}
            </p>
          ) : null}

          {isSignup ? (
            <PasswordPolicyHints id="auth-password-hints" password={watchedPassword ?? ''} />
          ) : null}
        </div>

        {!isSignup ? (
          <label
            htmlFor="auth-remember-me"
            className="flex cursor-pointer items-center gap-2.5 text-[12.5px] text-muted select-none"
          >
            <input
              id="auth-remember-me"
              type="checkbox"
              {...register('rememberMe')}
              className="h-4 w-4 rounded border border-border bg-page accent-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            />
            <span>{t.auth.rememberMeLabel}</span>
          </label>
        ) : null}

        <button
          type="submit"
          disabled={isSubmitting || isRateLimited}
          className="inline-flex w-full items-center justify-center rounded-field bg-accent px-4 py-2.5 text-[13px] font-semibold text-page transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-surface disabled:cursor-not-allowed disabled:opacity-50"
        >
          {isSubmitting
            ? t.auth.submitting
            : isSignup
              ? t.auth.submitSignUp
              : t.auth.submitSignIn}
        </button>

        {providers.length > 0 ? (
          <>
            <div className="relative flex items-center py-1">
              <div className="flex-grow border-t border-border" />
              <span className="mx-3 shrink-0 text-[12px] text-muted">{t.common.orSeparator}</span>
              <div className="flex-grow border-t border-border" />
            </div>

            <div className="space-y-2.5">
              {providers.includes('github') ? (
                <button
                  type="button"
                  onClick={() => window.location.assign(getOAuthStartUrl('github'))}
                  className="inline-flex w-full items-center justify-center gap-2.5 rounded-field border border-borderRaised bg-raised px-4 py-2.5 text-[13px] font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                >
                  <GithubMark />
                  <span>{t.auth.continueWithGithub}</span>
                </button>
              ) : null}
              {providers.includes('google') ? (
                <button
                  type="button"
                  onClick={() => window.location.assign(getOAuthStartUrl('google'))}
                  className="inline-flex w-full items-center justify-center gap-2.5 rounded-field border border-borderRaised bg-raised px-4 py-2.5 text-[13px] font-medium text-ink transition-colors hover:border-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                >
                  <GoogleMark />
                  <span>{t.auth.continueWithGoogle}</span>
                </button>
              ) : null}
            </div>
          </>
        ) : null}

        <p className="pt-1 text-center text-[12.5px] text-muted">
          {isSignup ? (
            <>
              {t.auth.alreadyHaveAccount}{' '}
              <Link
                to="/login"
                className="font-medium text-accent hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
              >
                {t.auth.signInLink}
              </Link>
            </>
          ) : (
            <>
              {t.auth.noAccount}{' '}
              <Link
                to="/signup"
                className="font-medium text-accent hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
              >
                {t.auth.createAccountLink}
              </Link>
            </>
          )}
        </p>
      </form>
    </AuthGlassFrame>
  );
}
