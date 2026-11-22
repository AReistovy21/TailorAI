import { useCallback, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ApiError } from '@/lib/http';
import { useT } from '@/lib/i18n';
import { getFitEstimate, getModelRequirements } from '../api';
import { mapSetupErrorMessage } from '../format';
import type { FitEstimate, KvBits, ModelRequirements } from '../schemas';
import { DEFAULT_CONTEXT_LENGTH, DEFAULT_KV_BITS } from './useCatalogBrowser';

export type InspectorStatus = 'idle' | 'loading' | 'ready' | 'error';

export interface SelectModelOptions {
  modelId: string;
  initialWeightFile?: string | null;
  initialFit?: FitEstimate | null;
  context?: number;
  kvBits?: KvBits;
  gated?: boolean;
}

export interface UseModelInspectorResult {
  selectedModelId: string | null;
  selectedModelGated: boolean;
  requirementsStatus: InspectorStatus;
  requirementsError: string | null;
  requirements: ModelRequirements | null;

  selectedWeightFile: string;
  setSelectedWeightFile: (fileName: string) => void;
  context: number;
  setContext: (context: number) => void;
  kvBits: KvBits;
  setKvBits: (kvBits: KvBits) => void;

  fitStatus: InspectorStatus;
  fitError: string | null;
  fitEstimate: FitEstimate | null;

  inspectModel: (options: SelectModelOptions) => Promise<void>;
  recalculateFit: (overrides?: {
    weightFile?: string;
    context?: number;
    kvBits?: KvBits;
  }) => Promise<void>;
  clearSelection: () => void;
}

function pickInitialWeightFile(
  requirements: ModelRequirements,
  preferred: string | null | undefined,
): string {
  if (preferred && requirements.weightFiles.some((file) => file.name === preferred)) {
    return preferred;
  }
  const firstGguf = requirements.weightFiles.find((file) => file.format === 'gguf');
  if (firstGguf) {
    return firstGguf.name;
  }
  return requirements.weightFiles[0]?.name ?? '';
}

export function useModelInspector(): UseModelInspectorResult {
  const navigate = useNavigate();
  const t = useT();

  const [selectedModelId, setSelectedModelId] = useState<string | null>(null);
  const [selectedModelGated, setSelectedModelGated] = useState<boolean>(false);

  const [requirementsStatus, setRequirementsStatus] = useState<InspectorStatus>('idle');
  const [requirementsErrorVal, setRequirementsErrorVal] = useState<unknown>(null);
  const [hasRequirementsError, setHasRequirementsError] = useState(false);
  const [requirements, setRequirements] = useState<ModelRequirements | null>(null);

  const [selectedWeightFile, setSelectedWeightFile] = useState<string>('');
  const [context, setContext] = useState<number>(DEFAULT_CONTEXT_LENGTH);
  const [kvBits, setKvBits] = useState<KvBits>(DEFAULT_KV_BITS);

  const [fitStatus, setFitStatus] = useState<InspectorStatus>('idle');
  const [fitErrorVal, setFitErrorVal] = useState<unknown>(null);
  const [hasFitError, setHasFitError] = useState(false);
  const [fitEstimate, setFitEstimate] = useState<FitEstimate | null>(null);

  const requestSeq = useRef(0);

  const fetchFitFor = useCallback(
    async (
      modelId: string,
      weightFile: string,
      nextContext: number,
      nextKvBits: KvBits,
      seqId: number,
    ) => {
      setFitStatus('loading');
      setHasFitError(false);
      setFitErrorVal(null);
      try {
        const estimate = await getFitEstimate({
          modelId,
          weightFile: weightFile || undefined,
          context: nextContext,
          kvBits: nextKvBits,
        });
        if (requestSeq.current !== seqId) {
          return;
        }
        setFitEstimate(estimate);
        setFitStatus('ready');
      } catch (error) {
        if (requestSeq.current !== seqId) {
          return;
        }
        if (error instanceof ApiError && error.status === 401) {
          navigate('/login', { replace: true });
          return;
        }
        setFitErrorVal(error);
        setHasFitError(true);
        setFitStatus('error');
      }
    },
    [navigate],
  );

  const inspectModel = useCallback(
    async (options: SelectModelOptions) => {
      const seqId = ++requestSeq.current;
      const nextContext = options.context ?? DEFAULT_CONTEXT_LENGTH;
      const nextKvBits = options.kvBits ?? DEFAULT_KV_BITS;

      setSelectedModelId(options.modelId);
      setSelectedModelGated(options.gated ?? false);
      setContext(nextContext);
      setKvBits(nextKvBits);
      setRequirementsStatus('loading');
      setHasRequirementsError(false);
      setRequirementsErrorVal(null);
      setRequirements(null);
      setSelectedWeightFile(options.initialWeightFile ?? '');

      if (options.initialFit) {
        setFitEstimate(options.initialFit);
        setFitStatus('ready');
        setHasFitError(false);
        setFitErrorVal(null);
      } else {
        setFitEstimate(null);
        setFitStatus('loading');
        setHasFitError(false);
        setFitErrorVal(null);
      }

      try {
        const reqs = await getModelRequirements(options.modelId);
        if (requestSeq.current !== seqId) {
          return;
        }
        setRequirements(reqs);
        setSelectedModelGated(reqs.gated);
        setRequirementsStatus('ready');

        const chosenFile = pickInitialWeightFile(reqs, options.initialWeightFile);
        setSelectedWeightFile(chosenFile);

        if (reqs.fitStatus === 'unknown') {
          if (!options.initialFit) {
            setFitEstimate(null);
            setFitStatus('idle');
            setHasFitError(false);
            setFitErrorVal(null);
          }
          return;
        }

        await fetchFitFor(options.modelId, chosenFile, nextContext, nextKvBits, seqId);
      } catch (error) {
        if (requestSeq.current !== seqId) {
          return;
        }
        if (error instanceof ApiError && error.status === 401) {
          navigate('/login', { replace: true });
          return;
        }
        setRequirementsErrorVal(error);
        setHasRequirementsError(true);
        setRequirementsStatus('error');
        if (!options.initialFit) {
          setFitStatus('idle');
        }
      }
    },
    [fetchFitFor, navigate],
  );

  const recalculateFit = useCallback(
    async (overrides?: { weightFile?: string; context?: number; kvBits?: KvBits }) => {
      if (!selectedModelId || requirements?.fitStatus === 'unknown') {
        return;
      }
      const seqId = ++requestSeq.current;
      const nextFile = overrides?.weightFile ?? selectedWeightFile;
      const nextContext = overrides?.context ?? context;
      const nextKvBits = overrides?.kvBits ?? kvBits;

      await fetchFitFor(selectedModelId, nextFile, nextContext, nextKvBits, seqId);
    },
    [selectedModelId, requirements?.fitStatus, selectedWeightFile, context, kvBits, fetchFitFor],
  );

  const clearSelection = useCallback(() => {
    ++requestSeq.current;
    setSelectedModelId(null);
    setSelectedModelGated(false);
    setRequirementsStatus('idle');
    setHasRequirementsError(false);
    setRequirementsErrorVal(null);
    setRequirements(null);
    setSelectedWeightFile('');
    setFitStatus('idle');
    setHasFitError(false);
    setFitErrorVal(null);
    setFitEstimate(null);
  }, []);

  const requirementsError = hasRequirementsError
    ? mapSetupErrorMessage(requirementsErrorVal, t.setup.detail.requirementsErrorFallback, t)
    : null;
  const fitError = hasFitError
    ? mapSetupErrorMessage(fitErrorVal, t.setup.detail.fitErrorFallback, t)
    : null;

  return {
    selectedModelId,
    selectedModelGated,
    requirementsStatus,
    requirementsError,
    requirements,
    selectedWeightFile,
    setSelectedWeightFile,
    context,
    setContext,
    kvBits,
    setKvBits,
    fitStatus,
    fitError,
    fitEstimate,
    inspectModel,
    recalculateFit,
    clearSelection,
  };
}
