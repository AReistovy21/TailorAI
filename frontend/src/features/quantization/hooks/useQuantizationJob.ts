import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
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

export interface UseQuantizationJobResult {
  activeJobId: string | null;
  isSubmitting: boolean;
  submitError: QuantizationSubmitError | null;
  validationErrors: ValidationErrorItem[];
  stream: UseJobStreamResult;
  submitRecipe: (input: QuantizationCreate) => Promise<void>;
}

export function useQuantizationJob(onJobSucceeded: () => Promise<void> | void): UseQuantizationJobResult {
  const navigate = useNavigate();
  const t = useT();

  const [activeJobId, setActiveJobId] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [rawSubmitError, setRawSubmitError] = useState<{
    hasError: boolean;
    error: unknown;
    forbidden: boolean;
  }>({ hasError: false, error: null, forbidden: false });
  const [validationErrors, setValidationErrors] = useState<ValidationErrorItem[]>([]);

  const stream = useJobStream(activeJobId);
  const notifiedJobIdRef = useRef<string | null>(null);
  const onJobSucceededRef = useRef(onJobSucceeded);
  onJobSucceededRef.current = onJobSucceeded;

  useEffect(() => {
    if (stream.isComplete && activeJobId && notifiedJobIdRef.current !== activeJobId) {
      notifiedJobIdRef.current = activeJobId;
      void onJobSucceededRef.current();
    }
  }, [stream.isComplete, activeJobId]);

  const submitRecipe = useCallback(
    async (input: QuantizationCreate) => {
      setIsSubmitting(true);
      setRawSubmitError({ hasError: false, error: null, forbidden: false });
      setValidationErrors([]);

      try {
        const job = await startQuantization(input);
        notifiedJobIdRef.current = null;
        setActiveJobId(job.id);
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) {
          navigate('/login', { replace: true });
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
          forbidden: error instanceof ApiError && error.status === 403 && error.code !== 'csrf_invalid',
        });
      } finally {
        setIsSubmitting(false);
      }
    },
    [navigate],
  );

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

  return {
    activeJobId,
    isSubmitting,
    submitError,
    validationErrors,
    stream,
    submitRecipe,
  };
}
