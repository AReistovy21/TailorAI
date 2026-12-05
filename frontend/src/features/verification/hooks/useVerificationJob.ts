import { useCallback, useMemo, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { cancelJob, type JobRead } from '@/features/jobs/api';
import { useJobStream, type UseJobStreamResult } from '@/features/jobs/hooks/useJobStream';
import { ApiError, type ValidationErrorItem } from '@/lib/http';
import { useLanguage } from '@/lib/i18n';
import { getVerificationCopy, mapVerificationErrorMessage } from '../i18n';
import type { VerificationDomainError } from './useSandboxStatus';

interface RawErrorState {
  hasError: boolean;
  error: unknown;
  forbidden: boolean;
}

const EMPTY_RAW_ERROR: RawErrorState = { hasError: false, error: null, forbidden: false };

function toRawErrorState(error: unknown): RawErrorState {
  return {
    hasError: true,
    error,
    forbidden: error instanceof ApiError && error.status === 403 && error.code !== 'csrf_invalid',
  };
}

export interface UseVerificationJobResult<TInput> {
  activeJobId: string | null;
  isSubmitting: boolean;
  isCancelling: boolean;
  cancelledLocally: boolean;
  submitError: VerificationDomainError | null;
  cancelError: string | null;
  validationErrors: ValidationErrorItem[];
  stream: UseJobStreamResult;
  submit: (input: TInput) => Promise<void>;
  cancelActiveJob: () => Promise<void>;
}

export function useVerificationJob<TInput>(
  starter: (input: TInput) => Promise<JobRead>,
  fallbackErrorKey: 'verify' | 'generate',
): UseVerificationJobResult<TInput> {
  const navigate = useNavigate();
  const location = useLocation();
  const { language } = useLanguage();

  const [activeJobId, setActiveJobId] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isCancelling, setIsCancelling] = useState(false);
  const [cancelledLocally, setCancelledLocally] = useState(false);
  const [rawSubmitError, setRawSubmitError] = useState<RawErrorState>(EMPTY_RAW_ERROR);
  const [rawCancelError, setRawCancelError] = useState<RawErrorState>(EMPTY_RAW_ERROR);
  const [validationErrors, setValidationErrors] = useState<ValidationErrorItem[]>([]);

  const stream = useJobStream(activeJobId);

  const submit = useCallback(
    async (input: TInput) => {
      setIsSubmitting(true);
      setRawSubmitError(EMPTY_RAW_ERROR);
      setRawCancelError(EMPTY_RAW_ERROR);
      setValidationErrors([]);

      try {
        const job = await starter(input);
        setCancelledLocally(false);
        setActiveJobId(job.id);
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) {
          navigate('/login', { replace: true, state: { from: location } });
          return;
        }
        if (
          error instanceof ApiError &&
          error.validationErrors &&
          error.validationErrors.length > 0
        ) {
          setValidationErrors(error.validationErrors);
          return;
        }
        setRawSubmitError(toRawErrorState(error));
      } finally {
        setIsSubmitting(false);
      }
    },
    [starter, navigate, location],
  );

  const cancelActiveJob = useCallback(async () => {
    if (!activeJobId) {
      return;
    }
    setIsCancelling(true);
    setRawCancelError(EMPTY_RAW_ERROR);

    try {
      const updated = await cancelJob(activeJobId);
      if (updated.status === 'cancelled') {
        setCancelledLocally(true);
      }
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        navigate('/login', { replace: true, state: { from: location } });
        return;
      }
      setRawCancelError(toRawErrorState(error));
    } finally {
      setIsCancelling(false);
    }
  }, [activeJobId, navigate, location]);

  const submitError = useMemo<VerificationDomainError | null>(() => {
    if (!rawSubmitError.hasError) {
      return null;
    }
    const copy = getVerificationCopy(language);
    const fallback =
      fallbackErrorKey === 'verify'
        ? copy.verifyForm.submitErrorFallback
        : copy.generateForm.submitErrorFallback;

    if (rawSubmitError.forbidden) {
      return { code: 'forbidden', message: copy.errors.forbidden ?? fallback, serverMessage: null };
    }
    const err = rawSubmitError.error;
    if (err instanceof ApiError) {
      return {
        code: err.code,
        message: mapVerificationErrorMessage(err, language, fallback),
        serverMessage: err.code === 'http_error' ? null : err.message,
      };
    }
    return { code: null, message: fallback, serverMessage: null };
  }, [rawSubmitError, language, fallbackErrorKey]);

  const cancelError = useMemo<string | null>(() => {
    if (!rawCancelError.hasError) {
      return null;
    }
    const copy = getVerificationCopy(language);
    if (rawCancelError.forbidden) {
      return copy.errors.forbidden ?? copy.errors.job_failed ?? '';
    }
    return mapVerificationErrorMessage(
      rawCancelError.error,
      language,
      copy.errors.job_failed ?? '',
    );
  }, [rawCancelError, language]);

  return {
    activeJobId,
    isSubmitting,
    isCancelling,
    cancelledLocally,
    submitError,
    cancelError,
    validationErrors,
    stream,
    submit,
    cancelActiveJob,
  };
}
