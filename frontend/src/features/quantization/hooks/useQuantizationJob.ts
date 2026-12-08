import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { cancelJob } from '@/features/jobs/api';
import { useJobStream, type UseJobStreamResult } from '@/features/jobs/hooks/useJobStream';
import { ApiError, type ValidationErrorItem } from '@/lib/http';
import { mapDomainErrorMessage, useT } from '@/lib/i18n';
import { startQuantization } from '../api';
import type { QuantizationCreate } from '../schemas';

export interface QuantizationSubmitError {
  code: string | null;
  message: string;
  serverMessage: string | null;
}

export interface QuantizationActiveJobMeta {
  sourceModel: string;
  method: string;
  format: string;
  engine: string;
}

export interface UseQuantizationJobResult {
  activeJobId: string | null;
  activeJobMeta: QuantizationActiveJobMeta | null;
  isSubmitting: boolean;
  isCancelling: boolean;
  cancelledLocally: boolean;
  cancelError: string | null;
  submitError: QuantizationSubmitError | null;
  submitAttempt: number;
  validationErrors: ValidationErrorItem[];
  stream: UseJobStreamResult;
  submitRecipe: (input: QuantizationCreate) => Promise<void>;
  cancelActiveJob: () => Promise<void>;
  retryLastRecipe: () => Promise<void>;
}

export function useQuantizationJob(
  onJobSucceeded: () => Promise<void> | void,
  onJobFinished?: () => Promise<void> | void,
): UseQuantizationJobResult {
  const navigate = useNavigate();
  const location = useLocation();
  const t = useT();

  const [activeJobId, setActiveJobId] = useState<string | null>(null);
  const [activeRecipe, setActiveRecipe] = useState<QuantizationCreate | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isCancelling, setIsCancelling] = useState(false);
  const [cancelledLocally, setCancelledLocally] = useState(false);
  const [rawCancelError, setRawCancelError] = useState<{
    hasError: boolean;
    error: unknown;
    forbidden: boolean;
  }>({ hasError: false, error: null, forbidden: false });
  const [rawSubmitError, setRawSubmitError] = useState<{
    hasError: boolean;
    error: unknown;
    forbidden: boolean;
  }>({ hasError: false, error: null, forbidden: false });
  const [submitAttempt, setSubmitAttempt] = useState(0);
  const [validationErrors, setValidationErrors] = useState<ValidationErrorItem[]>([]);

  const stream = useJobStream(activeJobId);
  const notifiedSucceededRef = useRef<string | null>(null);
  const notifiedFinishedRef = useRef<string | null>(null);
  const onJobSucceededRef = useRef(onJobSucceeded);
  onJobSucceededRef.current = onJobSucceeded;
  const onJobFinishedRef = useRef(onJobFinished);
  onJobFinishedRef.current = onJobFinished;

  const isSucceeded = stream.isComplete || stream.status === 'succeeded';

  useEffect(() => {
    if (isSucceeded && activeJobId && notifiedSucceededRef.current !== activeJobId) {
      notifiedSucceededRef.current = activeJobId;
      void onJobSucceededRef.current();
    }
  }, [isSucceeded, activeJobId]);

  const isTerminal =
    isSucceeded ||
    stream.isError ||
    cancelledLocally ||
    stream.status === 'failed' ||
    stream.status === 'cancelled';

  useEffect(() => {
    if (isTerminal && activeJobId && notifiedFinishedRef.current !== activeJobId) {
      notifiedFinishedRef.current = activeJobId;
      void onJobFinishedRef.current?.();
    }
  }, [isTerminal, activeJobId]);

  const submitRecipe = useCallback(
    async (input: QuantizationCreate) => {
      setIsSubmitting(true);
      setSubmitAttempt((prev) => prev + 1);
      setRawSubmitError({ hasError: false, error: null, forbidden: false });
      setRawCancelError({ hasError: false, error: null, forbidden: false });
      setValidationErrors([]);
      setActiveRecipe(input);

      try {
        const job = await startQuantization(input);
        notifiedSucceededRef.current = null;
        notifiedFinishedRef.current = null;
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
        setRawSubmitError({
          hasError: true,
          error,
          forbidden:
            error instanceof ApiError && error.status === 403 && error.code !== 'csrf_invalid',
        });
      } finally {
        setIsSubmitting(false);
      }
    },
    [navigate, location],
  );

  const cancelActiveJob = useCallback(async () => {
    if (!activeJobId) {
      return;
    }
    setIsCancelling(true);
    setRawCancelError({ hasError: false, error: null, forbidden: false });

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
      setRawCancelError({
        hasError: true,
        error,
        forbidden:
          error instanceof ApiError && error.status === 403 && error.code !== 'csrf_invalid',
      });
    } finally {
      setIsCancelling(false);
    }
  }, [activeJobId, navigate, location]);

  const retryLastRecipe = useCallback(async () => {
    if (!activeRecipe) {
      return;
    }
    await submitRecipe(activeRecipe);
  }, [activeRecipe, submitRecipe]);

  const submitError = useMemo<QuantizationSubmitError | null>(() => {
    if (!rawSubmitError.hasError) {
      return null;
    }
    if (rawSubmitError.forbidden) {
      return {
        code: 'forbidden',
        message: t.errors.forbidden,
        serverMessage: null,
      };
    }
    const err = rawSubmitError.error;
    if (err instanceof ApiError) {
      return {
        code: err.code,
        message: mapDomainErrorMessage(err, t, t.quantization.submitErrorFallback),
        serverMessage: err.message,
      };
    }
    return {
      code: null,
      message: t.quantization.submitErrorFallback,
      serverMessage: null,
    };
  }, [rawSubmitError, t]);

  const cancelError = useMemo<string | null>(() => {
    if (!rawCancelError.hasError) {
      return null;
    }
    if (rawCancelError.forbidden) {
      return t.errors.forbidden;
    }
    return mapDomainErrorMessage(rawCancelError.error, t, t.quantization.cancelJobErrorFallback);
  }, [rawCancelError, t]);

  const activeJobMeta = useMemo<QuantizationActiveJobMeta | null>(() => {
    if (!activeRecipe) {
      return null;
    }
    return {
      sourceModel: activeRecipe.sourceModel,
      method: activeRecipe.method,
      format: activeRecipe.format,
      engine: activeRecipe.engine,
    };
  }, [activeRecipe]);

  return {
    activeJobId,
    activeJobMeta,
    isSubmitting,
    isCancelling,
    cancelledLocally,
    cancelError,
    submitError,
    submitAttempt,
    validationErrors,
    stream,
    submitRecipe,
    cancelActiveJob,
    retryLastRecipe,
  };
}
