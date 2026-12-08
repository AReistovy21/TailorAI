import { zodResolver } from '@hookform/resolvers/zod';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useForm } from 'react-hook-form';
import { Link, Navigate, useNavigate } from 'react-router-dom';
import { ApiError } from '@/lib/http';
import { useT } from '@/lib/i18n';
import { forgotPassword, resetPassword } from '../api';
import { createCodeExpiredNotice, mapAuthErrorToNotice } from '../notice-mapping';
import {
  createForgotPasswordRequestSchema,
  createResetPasswordRequestSchema,
  type ForgotPasswordRequest,
} from '../schemas';
import { useAuth } from '../useAuth';
import { AuthFrame } from './AuthFrame';
import { AuthNotice } from './AuthNotice';
import { OTP_CODE_LENGTH, OtpCodeInput, type OtpCodeInputHandle } from './OtpCodeInput';
import { PasswordInput } from './PasswordInput';
import { PasswordPolicyHints } from './PasswordPolicyHints';

const RESEND_COOLDOWN_SECONDS = 60;
const CODE_EXPIRY_MS = 10 * 60 * 1000;

type NoticeState =
  | { kind: 'expired' }
  | { kind: 'error'; code: string }
  | null;

type CodeErrorState =
  | { kind: 'required' }
  | { kind: 'attempts_remaining'; count: number }
  | { kind: 'wrong_or_expired' }
  | null;

function formatCountdown(seconds: number): string {
  const mins = Math.floor(seconds / 60);
  const secs = seconds % 60;
  return `${mins}:${String(secs).padStart(2, '0')}`;
}

export function ForgotPasswordPage() {
  const { status } = useAuth();
  const t = useT();
  const navigate = useNavigate();

  const [step, setStep] = useState<'email' | 'reset'>('email');
  const [targetEmail, setTargetEmail] = useState<string>('');
  const [codeSentAt, setCodeSentAt] = useState<number | null>(null);
  const [isExpired, setIsExpired] = useState(false);

  const [digits, setDigits] = useState<string[]>(() => Array(OTP_CODE_LENGTH).fill(''));
  const [newPassword, setNewPassword] = useState('');
  const [newPasswordError, setNewPasswordError] = useState<string | null>(null);
  const [codeErrorState, setCodeErrorState] = useState<CodeErrorState>(null);
  const [hasCodeError, setHasCodeError] = useState(false);
  const [noticeState, setNoticeState] = useState<NoticeState>(null);
  const [isSubmittingReset, setIsSubmittingReset] = useState(false);
  const [isResending, setIsResending] = useState(false);
  const [resendSeconds, setResendSeconds] = useState(0);
  const [retryAfterSeconds, setRetryAfterSeconds] = useState(0);

  const otpRef = useRef<OtpCodeInputHandle | null>(null);
  const passwordRef = useRef<HTMLInputElement | null>(null);
  const noticeRef = useRef<HTMLDivElement | null>(null);

  const emailSchema = useMemo(() => createForgotPasswordRequestSchema(t), [t]);
  const resetSchema = useMemo(() => createResetPasswordRequestSchema(t), [t]);

  const {
    register,
    handleSubmit: handleEmailFormSubmit,
    setError: setEmailError,
    setFocus: setEmailFocus,
    formState: { errors: emailErrors, isSubmitting: isSendingEmail },
  } = useForm<ForgotPasswordRequest>({
    resolver: zodResolver(emailSchema),
    defaultValues: { email: '' },
  });

  useEffect(() => {
    if (step !== 'reset' || codeSentAt === null) {
      setIsExpired(false);
      return undefined;
    }
    const remainingMs = codeSentAt + CODE_EXPIRY_MS - Date.now();
    if (remainingMs <= 0) {
      setIsExpired(true);
      setNoticeState({ kind: 'expired' });
      return undefined;
    }
    setIsExpired(false);
    const timer = window.setTimeout(() => {
      setIsExpired(true);
      setNoticeState({ kind: 'expired' });
    }, remainingMs);
    return () => {
      window.clearTimeout(timer);
    };
  }, [step, codeSentAt]);

  useEffect(() => {
    if (resendSeconds <= 0) {
      return undefined;
    }
    const timer = window.setInterval(() => {
      setResendSeconds((prev) => (prev > 1 ? prev - 1 : 0));
    }, 1000);
    return () => {
      window.clearInterval(timer);
    };
  }, [resendSeconds]);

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
    if (!noticeState) {
      return null;
    }
    if (noticeState.kind === 'expired') {
      return createCodeExpiredNotice(t);
    }
    return mapAuthErrorToNotice(noticeState.code, t, { context: 'verify' });
  }, [noticeState, t]);

  useEffect(() => {
    if (notice) {
      noticeRef.current?.focus();
    }
  }, [notice]);

  const codeErrorText = useMemo(() => {
    if (!codeErrorState) {
      return null;
    }
    if (codeErrorState.kind === 'required') {
      return t.auth.validation.codeRequired;
    }
    if (codeErrorState.kind === 'attempts_remaining') {
      const count = codeErrorState.count;
      if (count === 1) {
        return t.auth.verify.attemptsRemainingOne;
      }
      return `${t.auth.verify.attemptsRemainingPrefix} ${count} ${t.auth.verify.attemptsRemainingSuffix}`;
    }
    return t.auth.verify.wrongCodeGeneric;
  }, [codeErrorState, t]);

  const handleResend = useCallback(async () => {
    if (!targetEmail || resendSeconds > 0 || isResending) {
      return;
    }
    setIsResending(true);
    setNoticeState(null);
    setCodeErrorState(null);
    setHasCodeError(false);
    setRetryAfterSeconds(0);
    try {
      await forgotPassword({ email: targetEmail });
      setIsExpired(false);
      setCodeSentAt(Date.now());
      setResendSeconds(RESEND_COOLDOWN_SECONDS);
    } catch (error) {
      if (error instanceof ApiError) {
        setNoticeState({ kind: 'error', code: error.code });
      } else {
        setNoticeState({ kind: 'error', code: 'unknown_error' });
      }
    } finally {
      setIsResending(false);
    }
  }, [targetEmail, resendSeconds, isResending]);

  if (status === 'authenticated') {
    return <Navigate to="/setup" replace />;
  }

  const onEmailSubmit = handleEmailFormSubmit(
    async (values) => {
      setNoticeState(null);
      try {
        await forgotPassword({ email: values.email });
        setTargetEmail(values.email);
        setDigits(Array(OTP_CODE_LENGTH).fill(''));
        setNewPassword('');
        setNewPasswordError(null);
        setCodeErrorState(null);
        setHasCodeError(false);
        setRetryAfterSeconds(0);
        setIsExpired(false);
        setCodeSentAt(Date.now());
        setStep('reset');
      } catch (error) {
        if (error instanceof ApiError) {
          if (error.status === 422 && error.validationErrors) {
            for (const item of error.validationErrors) {
              const last = item.loc[item.loc.length - 1];
              if (last === 'email') {
                setEmailError('email', { type: 'server', message: item.msg });
                setEmailFocus('email');
                return;
              }
            }
          }
          setNoticeState({ kind: 'error', code: error.code });
          return;
        }
        setNoticeState({ kind: 'error', code: 'unknown_error' });
      }
    },
    () => {
      if (emailErrors.email) {
        setEmailFocus('email');
      }
    },
  );

  const isLockedOut = retryAfterSeconds > 0;
  const resetDisabled = isLockedOut || isSubmittingReset;

  const clearCodeErrors = () => {
    setCodeErrorState(null);
    setHasCodeError(false);
    setNoticeState((prev) => (prev?.kind === 'expired' ? prev : null));
  };

  const handleResetSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!targetEmail || isLockedOut) {
      return;
    }

    const code = digits.join('');
    const parsed = resetSchema.safeParse({
      email: targetEmail,
      code,
      newPassword,
    });

    if (!parsed.success) {
      let focused = false;
      for (const issue of parsed.error.issues) {
        const field = issue.path[0];
        if (field === 'code') {
          setHasCodeError(true);
          setCodeErrorState({ kind: 'required' });
          if (!focused) {
            const firstEmpty = digits.findIndex((d) => d === '');
            otpRef.current?.focusBox(firstEmpty >= 0 ? firstEmpty : 0);
            focused = true;
          }
        } else if (field === 'newPassword') {
          setNewPasswordError(issue.message);
          if (!focused) {
            passwordRef.current?.focus();
            focused = true;
          }
        }
      }
      return;
    }

    setIsSubmittingReset(true);
    setCodeErrorState(null);
    setHasCodeError(false);
    setNewPasswordError(null);
    setNoticeState(isExpired ? { kind: 'expired' } : null);

    try {
      await resetPassword(parsed.data);
      navigate('/login', {
        replace: true,
        state: { passwordResetSuccess: true },
      });
    } catch (error) {
      if (error instanceof ApiError) {
        if (error.status === 422 && error.code === 'invalid_code') {
          setHasCodeError(true);
          if (typeof error.attemptsRemaining === 'number') {
            setCodeErrorState({ kind: 'attempts_remaining', count: error.attemptsRemaining });
          } else {
            setCodeErrorState({ kind: 'wrong_or_expired' });
          }
          otpRef.current?.focusBox(0);
          return;
        }
        if (error.status === 422 && error.validationErrors) {
          let focused = false;
          for (const item of error.validationErrors) {
            const last = item.loc[item.loc.length - 1];
            if (last === 'newPassword' || last === 'password') {
              setNewPasswordError(item.msg);
              if (!focused) {
                passwordRef.current?.focus();
                focused = true;
              }
            } else if (last === 'code') {
              setHasCodeError(true);
              setCodeErrorState({ kind: 'wrong_or_expired' });
              if (!focused) {
                otpRef.current?.focusBox(0);
                focused = true;
              }
            }
          }
          if (!focused) {
            setNoticeState({ kind: 'error', code: error.code });
          }
          return;
        }
        if (error.status === 429) {
          setHasCodeError(true);
          setRetryAfterSeconds(error.retryAfterSeconds ?? 60);
          setNoticeState({ kind: 'error', code: 'too_many_attempts' });
          return;
        }
        setNoticeState({ kind: 'error', code: error.code });
        return;
      }
      setNoticeState({ kind: 'error', code: 'unknown_error' });
    } finally {
      setIsSubmittingReset(false);
    }
  };

  if (step === 'email') {
    return (
      <AuthFrame subtitle={t.auth.forgot.subtitle}>
        <form onSubmit={(event) => void onEmailSubmit(event)} noValidate className="space-y-4">
          <div className="space-y-1.5">
            <h1 className="text-[20px] font-semibold tracking-tight text-ink">
              {t.auth.forgot.heading}
            </h1>
            <p className="text-[13px] leading-relaxed text-muted-foreground">
              {t.auth.forgot.description}
            </p>
          </div>

          {notice ? <AuthNotice ref={noticeRef} notice={notice} /> : null}

          <div className="space-y-1.5">
            <label htmlFor="forgot-email" className="block text-[12.5px] font-medium text-ink">
              {t.auth.emailLabel}
            </label>
            <input
              id="forgot-email"
              type="email"
              autoComplete="email"
              spellCheck={false}
              aria-invalid={emailErrors.email ? 'true' : 'false'}
              aria-describedby={emailErrors.email ? 'forgot-email-error' : undefined}
              {...register('email')}
              placeholder={t.auth.emailPlaceholder}
              className={`w-full rounded-field border bg-page px-3.5 py-2.5 text-[13px] text-ink placeholder:text-faint transition-colors focus:outline-none focus:ring-2 focus:ring-ring/30 ${
                emailErrors.email
                  ? 'border-danger focus:border-danger'
                  : 'border-border focus:border-ring'
              }`}
            />
            {emailErrors.email ? (
              <p id="forgot-email-error" className="text-[12px] text-danger">
                {emailErrors.email.message}
              </p>
            ) : null}
          </div>

          <button
            type="submit"
            disabled={isSendingEmail}
            className="inline-flex w-full items-center justify-center rounded-field bg-primary px-4 py-2.5 text-[13px] font-semibold text-primary-foreground transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:cursor-not-allowed disabled:opacity-50"
          >
            {isSendingEmail ? t.auth.forgot.sendingCodeButton : t.auth.forgot.submitEmailButton}
          </button>

          <p className="pt-1 text-center text-[12.5px] text-muted-foreground">
            <Link
              to="/login"
              className="font-medium text-foreground hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              {t.auth.forgot.backToSignIn}
            </Link>
          </p>
        </form>
      </AuthFrame>
    );
  }

  return (
    <AuthFrame subtitle={t.auth.forgot.subtitle}>
      <form onSubmit={(event) => void handleResetSubmit(event)} noValidate className="space-y-4">
        <div className="space-y-1.5">
          <h1 className="text-[20px] font-semibold tracking-tight text-ink">
            {t.auth.forgot.codeHeading}
          </h1>
          <p className="text-[13px] leading-relaxed text-muted-foreground">
            {t.auth.forgot.neutralSentLead}
            <span translate="no" className="text-ink">
              {targetEmail}
            </span>
            {t.auth.forgot.neutralSentTrail}
          </p>
        </div>

        {notice ? (
          <AuthNotice
            ref={noticeRef}
            notice={notice}
            onAction={noticeState?.kind === 'expired' ? () => void handleResend() : undefined}
            actionDisabled={isResending || resendSeconds > 0}
            footnote={isLockedOut ? `${t.auth.retryPrefix} ${retryAfterSeconds}s` : undefined}
          />
        ) : null}

        <div className="space-y-2">
          <OtpCodeInput
            ref={otpRef}
            digits={digits}
            onChange={setDigits}
            onClearError={clearCodeErrors}
            disabled={resetDisabled}
            hasError={hasCodeError}
          />

          {codeErrorText ? (
            <p role="alert" aria-live="polite" className="text-[12px] text-danger">
              {codeErrorText}
            </p>
          ) : (
            <p className="text-[11.5px] text-muted-foreground">{t.auth.verify.expiryFootnote}</p>
          )}
        </div>

        <div className="space-y-1.5">
          <label htmlFor="reset-new-password" className="block text-[12.5px] font-medium text-ink">
            {t.auth.forgot.newPasswordLabel}
          </label>
          <PasswordInput
            ref={passwordRef}
            id="reset-new-password"
            name="newPassword"
            autoComplete="new-password"
            disabled={resetDisabled}
            aria-invalid={newPasswordError ? 'true' : 'false'}
            aria-describedby={
              newPasswordError ? 'reset-password-error' : 'reset-password-hints'
            }
            value={newPassword}
            onChange={(event) => {
              setNewPassword(event.target.value);
              setNewPasswordError(null);
            }}
            placeholder={t.auth.forgot.newPasswordPlaceholder}
            className={`w-full rounded-field border bg-page px-3.5 py-2.5 text-[13px] text-ink placeholder:text-faint transition-colors focus:outline-none focus:ring-2 focus:ring-ring/30 disabled:cursor-not-allowed disabled:opacity-50 ${
              newPasswordError
                ? 'border-danger focus:border-danger'
                : 'border-border focus:border-ring'
            }`}
          />
          {newPasswordError ? (
            <p id="reset-password-error" className="text-[12px] text-danger">
              {newPasswordError}
            </p>
          ) : null}

          <PasswordPolicyHints id="reset-password-hints" password={newPassword} />
        </div>

        <button
          type="submit"
          disabled={resetDisabled}
          className="inline-flex w-full items-center justify-center rounded-field bg-primary px-4 py-2.5 text-[13px] font-semibold text-primary-foreground transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:cursor-not-allowed disabled:opacity-50"
        >
          {isSubmittingReset ? t.auth.forgot.resettingButton : t.auth.forgot.resetButton}
        </button>

        <div className="space-y-2 text-center text-[12.5px] text-muted-foreground">
          <p>
            {t.auth.verify.didntGetCode}{' '}
            <button
              type="button"
              disabled={resendSeconds > 0 || isResending}
              onClick={() => void handleResend()}
              className="font-medium text-foreground transition-colors hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:cursor-not-allowed disabled:text-faint disabled:no-underline"
            >
              {resendSeconds > 0
                ? `${t.auth.verify.resendInPrefix} ${formatCountdown(resendSeconds)}`
                : isResending
                  ? t.auth.verify.sending
                  : t.auth.verify.resend}
            </button>
          </p>
          <p>
            <button
              type="button"
              onClick={() => {
                setStep('email');
                setNoticeState(null);
                setCodeErrorState(null);
                setHasCodeError(false);
                setNewPasswordError(null);
              }}
              className="font-medium text-foreground hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              {t.auth.verify.useDifferentEmail}
            </button>
          </p>
        </div>
      </form>
    </AuthFrame>
  );
}
