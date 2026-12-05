import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { cancelJob } from '@/features/jobs/api';
import { useJobStream, type UseJobStreamResult } from '@/features/jobs/hooks/useJobStream';
import { listArtifacts } from '@/features/quantization/api';
import type { Artifact } from '@/features/quantization/schemas';
import { ApiError, type ValidationErrorItem } from '@/lib/http';
import { useLanguage } from '@/lib/i18n';
import {
  getLayerAnalysis,
  type LayersDomainError,
  listLayerAnalyses,
  resolveLayersDomainError,
  startLayerAnalysis,
} from '../api';
import { getLayersCopy } from '../i18n';
import type { LayerAnalysis, LayerAnalysisCreate } from '../schemas';

export type AnalysisSetupStatus = 'loading' | 'ready' | 'error';

export interface UseLayerAnalysisResult {
  setupStatus: AnalysisSetupStatus;
  setupError: LayersDomainError | null;
  artifacts: Artifact[];
  analyses: LayerAnalysis[];
  selectedAnalysisId: string;
  setSelectedAnalysisId: (analysisId: string) => void;
  selectedAnalysis: LayerAnalysis | null;
  isLoadingDetail: boolean;
  detailError: LayersDomainError | null;
  isSubmitting: boolean;
  submitError: LayersDomainError | null;
  validationErrors: ValidationErrorItem[];
  activeJobId: string | null;
  isCancelling: boolean;
  stream: UseJobStreamResult;
  reloadAll: () => Promise<void>;
  submitAnalysis: (input: LayerAnalysisCreate) => Promise<void>;
  cancelActiveJob: () => Promise<void>;
}

export function useLayerAnalysis(): UseLayerAnalysisResult {
  const navigate = useNavigate();
  const location = useLocation();
  const { language } = useLanguage();
  const copy = useMemo(() => getLayersCopy(language), [language]);

  const [setupStatus, setSetupStatus] = useState<AnalysisSetupStatus>('loading');
  const [hasSetupError, setHasSetupError] = useState(false);
  const [rawSetupError, setRawSetupError] = useState<unknown>(null);

  const [artifacts, setArtifacts] = useState<Artifact[]>([]);
  const [analyses, setAnalyses] = useState<LayerAnalysis[]>([]);
  const [selectedAnalysisId, setSelectedAnalysisId] = useState('');
  const [selectedAnalysis, setSelectedAnalysis] = useState<LayerAnalysis | null>(null);
  const [isLoadingDetail, setIsLoadingDetail] = useState(false);
  const [hasDetailError, setHasDetailError] = useState(false);
  const [rawDetailError, setRawDetailError] = useState<unknown>(null);

  const [isSubmitting, setIsSubmitting] = useState(false);
  const [hasSubmitError, setHasSubmitError] = useState(false);
  const [rawSubmitError, setRawSubmitError] = useState<unknown>(null);
  const [validationErrors, setValidationErrors] = useState<ValidationErrorItem[]>([]);

  const [activeJobId, setActiveJobId] = useState<string | null>(null);
  const [isCancelling, setIsCancelling] = useState(false);

  const stream = useJobStream(activeJobId);
  const setupReqRef = useRef(0);
  const detailReqRef = useRef(0);
  const completedJobRef = useRef<string | null>(null);

  const reloadAll = useCallback(async () => {
    const requestId = ++setupReqRef.current;
    setSetupStatus('loading');
    setHasSetupError(false);
    setRawSetupError(null);

    try {
      const [artifactsRes, analysesRes] = await Promise.all([
        listArtifacts(50, 0),
        listLayerAnalyses(20, 0),
      ]);
      if (setupReqRef.current !== requestId) {
        return;
      }

      const sortedArtifacts = [...artifactsRes.items].sort(
        (a, b) => Number(b.isFolder) - Number(a.isFolder),
      );
      setArtifacts(sortedArtifacts);
      setAnalyses(analysesRes.items);
      setSelectedAnalysisId((prev) => {
        if (prev && analysesRes.items.some((item) => item.id === prev)) {
          return prev;
        }
        return analysesRes.items[0]?.id ?? '';
      });
      setSetupStatus('ready');
    } catch (error) {
      if (setupReqRef.current !== requestId) {
        return;
      }
      if (error instanceof ApiError && error.status === 401) {
        navigate('/login', { replace: true, state: { from: location } });
        return;
      }
      setSetupStatus('error');
      setHasSetupError(true);
      setRawSetupError(error);
    }
  }, [navigate, location]);

  useEffect(() => {
    void reloadAll();
  }, [reloadAll]);

  useEffect(() => {
    if (!selectedAnalysisId) {
      setSelectedAnalysis(null);
      setHasDetailError(false);
      setRawDetailError(null);
      return;
    }

    const requestId = ++detailReqRef.current;
    setIsLoadingDetail(true);
    setHasDetailError(false);
    setRawDetailError(null);

    void getLayerAnalysis(selectedAnalysisId)
      .then((detail) => {
        if (detailReqRef.current !== requestId) {
          return;
        }
        setSelectedAnalysis(detail);
        setIsLoadingDetail(false);
      })
      .catch((error: unknown) => {
        if (detailReqRef.current !== requestId) {
          return;
        }
        if (error instanceof ApiError && error.status === 401) {
          navigate('/login', { replace: true, state: { from: location } });
          return;
        }
        setIsLoadingDetail(false);
        setHasDetailError(true);
        setRawDetailError(error);
      });
  }, [selectedAnalysisId, navigate, location]);

  const isJobSucceeded = stream.isComplete || stream.status === 'succeeded';

  useEffect(() => {
    if (!isJobSucceeded || !activeJobId || completedJobRef.current === activeJobId) {
      return;
    }
    completedJobRef.current = activeJobId;

    void listLayerAnalyses(20, 0)
      .then((res) => {
        setAnalyses(res.items);
        if (res.items[0]?.id) {
          setSelectedAnalysisId(res.items[0].id);
        }
      })
      .catch((error: unknown) => {
        if (error instanceof ApiError && error.status === 401) {
          navigate('/login', { replace: true, state: { from: location } });
        }
      });
  }, [isJobSucceeded, activeJobId, navigate, location]);

  const submitAnalysis = useCallback(
    async (input: LayerAnalysisCreate) => {
      setIsSubmitting(true);
      setHasSubmitError(false);
      setRawSubmitError(null);
      setValidationErrors([]);

      try {
        const job = await startLayerAnalysis(input);
        completedJobRef.current = null;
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
        setHasSubmitError(true);
        setRawSubmitError(error);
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
    try {
      await cancelJob(activeJobId);
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        navigate('/login', { replace: true, state: { from: location } });
      }
    } finally {
      setIsCancelling(false);
    }
  }, [activeJobId, navigate, location]);

  const setupError = useMemo(
    () =>
      hasSetupError
        ? resolveLayersDomainError(rawSetupError, copy, copy.analysis.loadErrorFallback)
        : null,
    [hasSetupError, rawSetupError, copy],
  );

  const detailError = useMemo(
    () =>
      hasDetailError
        ? resolveLayersDomainError(rawDetailError, copy, copy.analysis.loadErrorFallback)
        : null,
    [hasDetailError, rawDetailError, copy],
  );

  const submitError = useMemo(
    () =>
      hasSubmitError
        ? resolveLayersDomainError(rawSubmitError, copy, copy.analysis.submitErrorFallback)
        : null,
    [hasSubmitError, rawSubmitError, copy],
  );

  return {
    setupStatus,
    setupError,
    artifacts,
    analyses,
    selectedAnalysisId,
    setSelectedAnalysisId,
    selectedAnalysis,
    isLoadingDetail,
    detailError,
    isSubmitting,
    submitError,
    validationErrors,
    activeJobId,
    isCancelling,
    stream,
    reloadAll,
    submitAnalysis,
    cancelActiveJob,
  };
}
