import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { cancelJob } from '@/features/jobs/api';
import { useJobStream, type UseJobStreamResult } from '@/features/jobs/hooks/useJobStream';
import { ApiError, type ValidationErrorItem } from '@/lib/http';
import { startTrainingRun } from '../api';
import { mapTrainingErrorMessage, useTrainingT } from '../i18n';
import type { TrainingCreate, TrainingMethod } from '../schemas';
import type { TrainingErrorState } from './useTrainingSetup';

export interface ActiveTrainingJobMeta {
  baseModel: string;
  method: TrainingMethod;
  rank: number;
  alpha: number;
  machineId?: string;
}

export interface UseTrainingJobResult {
  activeJobId: string | null;
  activeJobMeta: ActiveTrainingJobMeta | null;
  isSubmitting: boolean;
  isCancelling: boolean;
  cancelledLocally: boolean;
  cancelError: string | null;
  submitError: TrainingErrorState | null;
  submitAttempt: number;
  validationErrors: ValidationErrorItem[];
  stream: UseJobStreamResult;
  submitRun: (input: TrainingCreate) => Promise<void>;
  cancelActiveJob: () => Promise<void>;
}

interface RawErrorSource {
  hasError: boolean;
  error: unknown;
  forbidden: boolean;
}

const EMPTY_RAW_ERROR: RawErrorSource = { hasError: false, error: null, forbidden: false };

export function useTrainingJob(
  onJobFinished?: () => Promise<void> | void,
): UseTrainingJobResult {
  const navigate = useNavigate();
  const location = useLocation();
  const { t, tt } = useTrainingT();

  const [activeJobId, setActiveJobId] = useState<string | null>(null);
  const [activeJobMeta, setActiveJobMeta] = useState<ActiveTrainingJobMeta | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isCancelling, setIsCancelling] = useState(false);
  const [cancelledLocally, setCancelledLocally] = useState(false);
  const [rawSubmitError, setRawSubmitError] = useState<RawErrorSource>(EMPTY_RAW_ERROR);
  const [submitAttempt, setSubmitAttempt] = useState(0);
  const [rawCancelError, setRawCancelError] = useState<RawErrorSource>(EMPTY_RAW_ERROR);
  const [validationErrors, setValidationErrors] = useState<ValidationErrorItem[]>([]);

  const stream = useJobStream(activeJobId);
  const notifiedFinishedRef = useRef<string | null>(null);
  const onJobFinishedRef = useRef(onJobFinished);
  onJobFinishedRef.current = onJobFinished;

  const isTerminal =
    stream.isComplete ||
    stream.isError ||
    cancelledLocally ||
    stream.status === 'succeeded' ||
    stream.status === 'failed' ||
    stream.status === 'cancelled';

  useEffect(() => {
    if (isTerminal && activeJobId && notifiedFinishedRef.current !== activeJobId) {
      notifiedFinishedRef.current = activeJobId;
      void onJobFinishedRef.current?.();
    }
  }, [isTerminal, activeJobId]);

  const submitRun = useCallback(
    async (input: TrainingCreate) => {
      setIsSubmitting(true);
      setSubmitAttempt((prev) => prev + 1);
      setRawSubmitError(EMPTY_RAW_ERROR);
      setRawCancelError(EMPTY_RAW_ERROR);
      setValidationErrors([]);

      try {
        const job = await startTrainingRun(input);
        notifiedFinishedRef.current = null;
        setCancelledLocally(false);
        setActiveJobMeta({
          baseModel: input.baseModel,
          method: input.method,
          rank: input.rank ?? 16,
          alpha: input.alpha ?? 32,
          machineId: input.machineId,
        });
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

  const submitError = useMemo<TrainingErrorState | null>(() => {
    if (!rawSubmitError.hasError) {
      return null;
    }
    if (rawSubmitError.forbidden) {
      return { code: 'forbidden', message: t.errors.forbidden, serverMessage: null };
    }
    const err = rawSubmitError.error;
    if (err instanceof ApiError) {
      return {
        code: err.code,
        message: mapTrainingErrorMessage(err, t, tt, tt.form.submitErrorFallback),
        serverMessage: err.code === 'http_error' ? null : err.message,
      };
    }
    return { code: null, message: tt.form.submitErrorFallback, serverMessage: null };
  }, [rawSubmitError, t, tt]);

  const cancelError = useMemo<string | null>(() => {
    if (!rawCancelError.hasError) {
      return null;
    }
    if (rawCancelError.forbidden) {
      return t.errors.forbidden;
    }
    return mapTrainingErrorMessage(rawCancelError.error, t, tt, tt.job.cancelErrorFallback);
  }, [rawCancelError, t, tt]);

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
    submitRun,
    cancelActiveJob,
  };
}
