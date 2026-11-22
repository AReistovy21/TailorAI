import {
  type ClipboardEvent,
  type KeyboardEvent,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from 'react';
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom';
import { ApiError } from '@/lib/http';
import { useT } from '@/lib/i18n';
import { resendCode } from '../api';
import { useAuth } from '../useAuth';
import { createCodeExpiredNotice, mapAuthErrorToNotice } from '../notice-mapping';
import { AuthGlassFrame } from './AuthGlassFrame';
import { AuthNotice } from './AuthNotice';

const CODE_LENGTH = 6;
const RESEND_COOLDOWN_SECONDS = 60;
const CODE_EXPIRY_MS = 10 * 60 * 1000;

interface VerifyLocationState {
  email?: string;
  codeSentAt?: number;
}

function readEmailFromState(state: unknown): string | null {
  if (state && typeof state === 'object' && 'email' in state) {
    const candidate = (state as VerifyLocationState).email;
    if (typeof candidate === 'string' && candidate.trim().length > 0) {
      return candidate.trim();
    }
  }
  return null;
}

function readCodeSentAtFromState(state: unknown): number | null {
  if (state && typeof state === 'object' && 'codeSentAt' in state) {
    const candidate = (state as VerifyLocationState).codeSentAt;
    if (typeof candidate === 'number' && Number.isFinite(candidate)) {
      return candidate;
    }
  }
  return null;
}

function formatCountdown(seconds: number): string {
  const mins = Math.floor(seconds / 60);
  const secs = seconds % 60;
  return `${mins}:${String(secs).padStart(2, '0')}`;
}

type VerifyNoticeState =
  | { kind: 'expired' }
  | { kind: 'error'; code: string }
  | null;

type InlineErrorState =
  | { kind: 'required' }
  | { kind: 'attempts_remaining'; count: number }
  | { kind: 'wrong_or_expired' }
  | null;

export function VerifyEmailPage() {
  const { status, verifyEmail } = useAuth();
  const t = useT();
  const location = useLocation();
  const navigate = useNavigate();

  const email = readEmailFromState(location.state);
  const [codeSentAt, setCodeSentAt] = useState<number | null>(() =>
    readCodeSentAtFromState(location.state),
  );
  const [isExpired, setIsExpired] = useState(false);

  const [digits, setDigits] = useState<string[]>(() => Array(CODE_LENGTH).fill(''));
  const [inlineErrorState, setInlineErrorState] = useState<InlineErrorState>(null);
  const [hasCodeError, setHasCodeError] = useState(false);
  const [noticeState, setNoticeState] = useState<VerifyNoticeState>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isResending, setIsResending] = useState(false);
  const [resendSeconds, setResendSeconds] = useState(0);
  const [retryAfterSeconds, setRetryAfterSeconds] = useState(0);

  const inputRefs = useRef<Array<HTMLInputElement | null>>([]);
  const noticeRef = useRef<HTMLDivElement | null>(null);

  // Client-side 10-minute expiry timer when the send time is known in component state.
  useEffect(() => {
    if (codeSentAt === null) {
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
  }, [codeSentAt]);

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

  const inlineError = useMemo(() => {
    if (!inlineErrorState) {
      return null;
    }
    if (inlineErrorState.kind === 'required') {
      return t.auth.validation.codeRequired;
    }
    if (inlineErrorState.kind === 'attempts_remaining') {
      const count = inlineErrorState.count;
      if (count === 1) {
        return t.auth.verify.attemptsRemainingOne;
      }
      return `${t.auth.verify.attemptsRemainingPrefix} ${count} ${t.auth.verify.attemptsRemainingSuffix}`;
    }
    return t.auth.verify.wrongCodeGeneric;
  }, [inlineErrorState, t]);

  useEffect(() => {
    if (notice) {
      noticeRef.current?.focus();
    }
  }, [notice]);

  const handleResend = useCallback(async () => {
    if (!email || resendSeconds > 0 || isResending) {
      return;
    }
    setIsResending(true);
    setNoticeState(null);
    setInlineErrorState(null);
    setHasCodeError(false);
    setRetryAfterSeconds(0);
    try {
      await resendCode({ email });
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
  }, [email, resendSeconds, isResending]);

  if (status === 'authenticated') {
    return <Navigate to="/setup" replace />;
  }

  const isLockedOut = retryAfterSeconds > 0;
  const boxesDisabled = isLockedOut || isSubmitting;

  const focusBox = (index: number) => {
    const clamped = Math.max(0, Math.min(CODE_LENGTH - 1, index));
    inputRefs.current[clamped]?.focus();
  };

  const clearNonExpiryNotices = () => {
    setInlineErrorState(null);
    setHasCodeError(false);
    setNoticeState((prev) => (prev?.kind === 'expired' ? prev : null));
  };

  const handleDigitChange = (index: number, rawValue: string) => {
    if (isLockedOut) {
      return;
    }
    const clean = rawValue.replace(/\D/g, '');
    clearNonExpiryNotices();

    if (clean.length === 0) {
      setDigits((prev) => {
        const next = [...prev];
        next[index] = '';
        return next;
      });
      return;
    }

    if (clean.length > 1) {
      const chars = clean.slice(0, CODE_LENGTH - index).split('');
      setDigits((prev) => {
        const next = [...prev];
        chars.forEach((ch, offset) => {
          next[index + offset] = ch;
        });
        return next;
      });
      focusBox(Math.min(CODE_LENGTH - 1, index + chars.length));
      return;
    }

    setDigits((prev) => {
      const next = [...prev];
      next[index] = clean;
      return next;
    });
    if (index < CODE_LENGTH - 1) {
      focusBox(index + 1);
    }
  };

  const handleKeyDown = (index: number, event: KeyboardEvent<HTMLInputElement>) => {
    if (isLockedOut) {
      return;
    }
    if (event.key === 'Backspace') {
      if (digits[index]) {
        event.preventDefault();
        setDigits((prev) => {
          const next = [...prev];
          next[index] = '';
          return next;
        });
        return;
      }
      if (index > 0) {
        event.preventDefault();
        setDigits((prev) => {
          const next = [...prev];
          next[index - 1] = '';
          return next;
        });
        focusBox(index - 1);
      }
      return;
    }

    if (event.key === 'ArrowLeft' && index > 0) {
      event.preventDefault();
      focusBox(index - 1);
    } else if (event.key === 'ArrowRight' && index < CODE_LENGTH - 1) {
      event.preventDefault();
      focusBox(index + 1);
    }
  };

  const handlePaste = (index: number, event: ClipboardEvent<HTMLInputElement>) => {
    if (isLockedOut) {
      return;
    }
    const pasted = event.clipboardData.getData('text').replace(/\D/g, '');
    if (pasted.length === 0) {
      return;
    }
    event.preventDefault();
    clearNonExpiryNotices();

    const start = pasted.length >= CODE_LENGTH ? 0 : index;
    const chars = pasted.slice(0, CODE_LENGTH - start).split('');
    setDigits((prev) => {
      const next = [...prev];
      chars.forEach((ch, offset) => {
        next[start + offset] = ch;
      });
      return next;
    });
    focusBox(Math.min(CODE_LENGTH - 1, start + chars.length - 1));
  };

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!email || isLockedOut) {
      return;
    }
    const code = digits.join('');
    if (!/^[0-9]{6}$/.test(code)) {
      setHasCodeError(true);
      setInlineErrorState({ kind: 'required' });
      const firstEmpty = digits.findIndex((d) => d === '');
      focusBox(firstEmpty >= 0 ? firstEmpty : 0);
      return;
    }

    setIsSubmitting(true);
    setInlineErrorState(null);
    setHasCodeError(false);
    setNoticeState(isExpired ? { kind: 'expired' } : null);

    try {
      await verifyEmail({ email, code });
      navigate('/setup', { replace: true });
    } catch (error) {
      if (error instanceof ApiError) {
        if (error.status === 422 && error.code === 'invalid_code') {
          setHasCodeError(true);
          if (typeof error.attemptsRemaining === 'number') {
            setInlineErrorState({ kind: 'attempts_remaining', count: error.attemptsRemaining });
          } else {
            setInlineErrorState({ kind: 'wrong_or_expired' });
          }
          focusBox(0);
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
      setIsSubmitting(false);
    }
  };

  if (!email) {
    return (
      <AuthGlassFrame subtitle={t.auth.verifySubtitle}>
        <div className="space-y-4">
          <h1 className="text-[20px] font-semibold tracking-tight text-ink">
            {t.auth.verify.heading}
          </h1>
          <p className="text-[13px] leading-relaxed text-muted">
            {t.auth.verify.noEmailDescription}
          </p>
          <Link
            to="/signup"
            className="inline-flex w-full items-center justify-center rounded-field bg-accent px-4 py-2.5 text-[13px] font-semibold text-page transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            {t.auth.verify.backToSignUp}
          </Link>
        </div>
      </AuthGlassFrame>
    );
  }

  return (
    <AuthGlassFrame subtitle={t.auth.verifySubtitle}>
      <form onSubmit={(event) => void handleSubmit(event)} noValidate className="space-y-5">
        <div className="space-y-1.5">
          <h1 className="text-[20px] font-semibold tracking-tight text-ink">
            {t.auth.verify.heading}
          </h1>
          <p className="text-[13px] leading-relaxed text-muted">
            {t.auth.verify.sentLead}
            <span translate="no" className="text-ink">
              {email}
            </span>
            {t.auth.verify.sentTrail}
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
          <div className="grid grid-cols-6 gap-2.5">
            {digits.map((digit, index) => (
              <input
                key={index}
                ref={(el) => {
                  inputRefs.current[index] = el;
                }}
                type="text"
                inputMode="numeric"
                pattern="[0-9]*"
                autoComplete={index === 0 ? 'one-time-code' : 'off'}
                spellCheck={false}
                maxLength={CODE_LENGTH}
                disabled={boxesDisabled}
                aria-label={`${t.auth.verify.digitAriaPrefix} ${index + 1} ${t.auth.verify.digitAriaOf} ${CODE_LENGTH}`}
                aria-invalid={hasCodeError ? 'true' : 'false'}
                value={digit}
                onChange={(event) => handleDigitChange(index, event.target.value)}
                onKeyDown={(event) => handleKeyDown(index, event)}
                onPaste={(event) => handlePaste(index, event)}
                className={`h-12 w-full rounded-field border bg-page text-center font-mono text-lg font-semibold tabular-nums text-ink transition-colors focus:outline-none focus:ring-2 focus:ring-accent/30 disabled:cursor-not-allowed disabled:opacity-50 ${
                  hasCodeError
                    ? 'border-danger focus:border-danger'
                    : 'border-border focus:border-accent'
                }`}
              />
            ))}
          </div>

          {inlineError ? (
            <p role="alert" aria-live="polite" className="text-[12px] text-danger">
              {inlineError}
            </p>
          ) : (
            <p className="text-[11.5px] text-muted">{t.auth.verify.expiryFootnote}</p>
          )}
        </div>

        <button
          type="submit"
          disabled={boxesDisabled}
          className="inline-flex w-full items-center justify-center rounded-field bg-accent px-4 py-2.5 text-[13px] font-semibold text-page transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-50"
        >
          {isSubmitting ? t.auth.verify.submittingButton : t.auth.verify.submitButton}
        </button>

        <div className="space-y-2 text-center text-[12.5px] text-muted">
          <p>
            {t.auth.verify.didntGetCode}{' '}
            <button
              type="button"
              disabled={resendSeconds > 0 || isResending}
              onClick={() => void handleResend()}
              className="font-medium text-accent transition-colors hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:text-faint disabled:no-underline"
            >
              {resendSeconds > 0
                ? `${t.auth.verify.resendInPrefix} ${formatCountdown(resendSeconds)}`
                : isResending
                  ? t.auth.verify.sending
                  : t.auth.verify.resend}
            </button>
          </p>
          <p>
            <Link
              to="/signup"
              className="font-medium text-accent hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              {t.auth.verify.useDifferentEmail}
            </Link>
          </p>
        </div>
      </form>
    </AuthGlassFrame>
  );
}
