import { useCallback, useMemo, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { z } from 'zod';
import { type JobRead, jobReadSchema } from '@/features/jobs/api';
import { useJobStream, type UseJobStreamResult } from '@/features/jobs/hooks/useJobStream';
import { ApiError, apiRequest, type ValidationErrorItem } from '@/lib/http';
import { mapDomainErrorMessage, useT } from '@/lib/i18n';
import type { TranslationDictionary } from '@/lib/i18n/it';

export const evaluationCreateSchema = z
  .object({
    artifactId: z.string().uuid(),
    benchmark: z.string().min(1).max(100),
    limit: z.number().int().min(1).optional(),
  })
  .strict();

export const kpiDeltaSchema = z.object({
  kpiId: z.string(),
  unit: z.string(),
  left: z.number(),
  right: z.number(),
  difference: z.number(),
  relative: z.number().nullable(),
  intervalsOverlap: z.boolean().nullable(),
  warnings: z.array(z.string()),
});

export const evaluationComparisonSchema = z.object({
  deltas: z.array(kpiDeltaSchema),
  onlyLeft: z.array(z.string()),
  onlyRight: z.array(z.string()),
});

export type EvaluationCreate = z.infer<typeof evaluationCreateSchema>;
export type KpiDelta = z.infer<typeof kpiDeltaSchema>;
export type EvaluationComparison = z.infer<typeof evaluationComparisonSchema>;

export interface CompareEvaluationsParams {
  leftArtifactId: string;
  rightArtifactId: string;
  dataset: string;
}

export interface EvaluationDomainError {
  code: string | null;
  message: string;
  serverMessage: string | null;
}

export type CompareStatus = 'idle' | 'loading' | 'ready' | 'error';

export function createEvaluationFormSchema(t: TranslationDictionary) {
  return z.object({
    artifactId: z.string().trim().min(1, t.evaluation.validation.artifactRequired),
    benchmark: z
      .string()
      .trim()
      .min(1, t.evaluation.validation.benchmarkRequired)
      .max(100, t.evaluation.validation.benchmarkMax),
    limit: z
      .string()
      .trim()
      .refine((value) => {
        if (value.length === 0) {
          return true;
        }
        const parsed = Number(value);
        return Number.isInteger(parsed);
      }, t.evaluation.validation.limitInvalid)
      .refine((value) => {
        if (value.length === 0) {
          return true;
        }
        return Number(value) >= 1;
      }, t.evaluation.validation.limitMin),
  });
}

export type EvaluationFormValues = z.infer<ReturnType<typeof createEvaluationFormSchema>>;

export function createCompareFormSchema(t: TranslationDictionary) {
  return z.object({
    leftArtifactId: z.string().trim().min(1, t.evaluation.validation.leftArtifactRequired),
    rightArtifactId: z.string().trim().min(1, t.evaluation.validation.rightArtifactRequired),
    dataset: z
      .string()
      .trim()
      .min(1, t.evaluation.validation.datasetRequired)
      .max(100, t.evaluation.validation.datasetMax),
  });
}

export type CompareFormValues = z.infer<ReturnType<typeof createCompareFormSchema>>;

export async function startEvaluation(input: EvaluationCreate): Promise<JobRead> {
  const payload = evaluationCreateSchema.parse(input);
  return apiRequest('/api/lab/evaluations', jobReadSchema, {
    method: 'POST',
    headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export async function compareEvaluations(
  params: CompareEvaluationsParams,
): Promise<EvaluationComparison> {
  const query = new URLSearchParams({
    leftArtifactId: params.leftArtifactId,
    rightArtifactId: params.rightArtifactId,
    dataset: params.dataset,
  });
  return apiRequest(`/api/lab/evaluations/compare?${query.toString()}`, evaluationComparisonSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}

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

function resolveDomainError(
  raw: RawErrorState,
  t: TranslationDictionary,
  fallback: string,
): EvaluationDomainError | null {
  if (!raw.hasError) {
    return null;
  }
  if (raw.forbidden) {
    return { code: 'forbidden', message: t.errors.forbidden, serverMessage: null };
  }
  const err = raw.error;
  if (err instanceof ApiError) {
    return {
      code: err.code,
      message: mapDomainErrorMessage(err, t, fallback),
      serverMessage: err.code === 'http_error' ? null : err.message,
    };
  }
  return { code: null, message: fallback, serverMessage: null };
}

export interface UseEvaluationJobResult {
  activeJobId: string | null;
  isSubmitting: boolean;
  submitError: EvaluationDomainError | null;
  validationErrors: ValidationErrorItem[];
  stream: UseJobStreamResult;
  submitEvaluation: (input: EvaluationCreate) => Promise<void>;
}

export function useEvaluationJob(): UseEvaluationJobResult {
  const navigate = useNavigate();
  const location = useLocation();
  const t = useT();

  const [activeJobId, setActiveJobId] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [rawSubmitError, setRawSubmitError] = useState<RawErrorState>(EMPTY_RAW_ERROR);
  const [validationErrors, setValidationErrors] = useState<ValidationErrorItem[]>([]);

  const stream = useJobStream(activeJobId);

  const submitEvaluation = useCallback(
    async (input: EvaluationCreate) => {
      setIsSubmitting(true);
      setRawSubmitError(EMPTY_RAW_ERROR);
      setValidationErrors([]);

      try {
        const job = await startEvaluation(input);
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
    [navigate, location],
  );

  const submitError = useMemo(
    () => resolveDomainError(rawSubmitError, t, t.evaluation.submitErrorFallback),
    [rawSubmitError, t],
  );

  return {
    activeJobId,
    isSubmitting,
    submitError,
    validationErrors,
    stream,
    submitEvaluation,
  };
}

export interface UseEvaluationCompareResult {
  comparison: EvaluationComparison | null;
  status: CompareStatus;
  error: EvaluationDomainError | null;
  validationErrors: ValidationErrorItem[];
  runCompare: (params: CompareEvaluationsParams) => Promise<void>;
}

export function useEvaluationCompare(): UseEvaluationCompareResult {
  const navigate = useNavigate();
  const location = useLocation();
  const t = useT();

  const [comparison, setComparison] = useState<EvaluationComparison | null>(null);
  const [status, setStatus] = useState<CompareStatus>('idle');
  const [rawError, setRawError] = useState<RawErrorState>(EMPTY_RAW_ERROR);
  const [validationErrors, setValidationErrors] = useState<ValidationErrorItem[]>([]);
  const reqIdRef = useRef(0);

  const runCompare = useCallback(
    async (params: CompareEvaluationsParams) => {
      const requestId = ++reqIdRef.current;
      setStatus('loading');
      setRawError(EMPTY_RAW_ERROR);
      setValidationErrors([]);

      try {
        const result = await compareEvaluations(params);
        if (reqIdRef.current !== requestId) {
          return;
        }
        setComparison(result);
        setStatus('ready');
      } catch (error) {
        if (reqIdRef.current !== requestId) {
          return;
        }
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
          setStatus('idle');
          return;
        }
        setComparison(null);
        setRawError(toRawErrorState(error));
        setStatus('error');
      }
    },
    [navigate, location],
  );

  const error = useMemo(
    () => resolveDomainError(rawError, t, t.evaluation.compare.compareErrorFallback),
    [rawError, t],
  );

  return {
    comparison,
    status,
    error,
    validationErrors,
    runCompare,
  };
}
