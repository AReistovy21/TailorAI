import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { listAllModelDownloads } from '@/features/downloads/api';
import type { ModelDownloadRead } from '@/features/downloads/schemas';
import { listEngines } from '@/features/engines/api';
import type { RegisteredEngine } from '@/features/engines/schemas';
import { cancelJob } from '@/features/jobs/api';
import { useJobStream, type UseJobStreamResult } from '@/features/jobs/hooks/useJobStream';
import { listMachines } from '@/features/machines/api';
import type { Machine } from '@/features/machines/schemas';
import { listQuantizationOptions } from '@/features/quantization/api';
import type { QuantizationOption } from '@/features/quantization/schemas';
import { ApiError, type ValidationErrorItem } from '@/lib/http';
import { useLanguage } from '@/lib/i18n';
import {
  createMixedPlan,
  type LayersDomainError,
  resolveLayersDomainError,
  startMixedQuantization,
} from '../api';
import { getLayersCopy } from '../i18n';
import type {
  MixedPlan,
  MixedPlanCreate,
  MixedRuleReason,
  QuantizationWithOverridesCreate,
  TensorOverrides,
} from '../schemas';

export interface EditableMixedRule {
  pattern: string;
  bits: number;
  reason: MixedRuleReason;
  layer: number | null;
  enabled: boolean;
}

export type QuantizeSetupStatus = 'loading' | 'ready' | 'error';

export interface UseMixedPrecisionResult {
  isPreviewing: boolean;
  previewError: LayersDomainError | null;
  previewValidationErrors: ValidationErrorItem[];
  plan: MixedPlan | null;
  editableRules: EditableMixedRule[];
  activeTensorOverrides: TensorOverrides;
  lowPlanLayers: Set<number>;
  previewPlan: (input: MixedPlanCreate) => Promise<void>;
  toggleRule: (index: number) => void;
  setRuleBits: (index: number, bits: number) => void;
  quantizeSetupStatus: QuantizeSetupStatus;
  folderDownloads: ModelDownloadRead[];
  engines: RegisteredEngine[];
  machines: Machine[];
  selectedEngine: string;
  setSelectedEngine: (engine: string) => void;
  selectedMachineId: string;
  setSelectedMachineId: (machineId: string) => void;
  ggufOptions: QuantizationOption[];
  isLoadingOptions: boolean;
  isStartingQuantization: boolean;
  quantizeError: LayersDomainError | null;
  quantizeValidationErrors: ValidationErrorItem[];
  quantizeJobId: string | null;
  isCancellingQuantize: boolean;
  quantizeStream: UseJobStreamResult;
  submitQuantization: (
    params: Omit<QuantizationWithOverridesCreate, 'method' | 'tensorOverrides'>,
  ) => Promise<void>;
  cancelQuantizeJob: () => Promise<void>;
}

function deduplicateFolderDownloads(items: ModelDownloadRead[]): ModelDownloadRead[] {
  const seen = new Set<string>();
  const folders: ModelDownloadRead[] = [];
  for (const item of items) {
    if (item.kind !== 'folder' || item.status !== 'succeeded' || seen.has(item.modelId)) {
      continue;
    }
    seen.add(item.modelId);
    folders.push(item);
  }
  return folders;
}

function pickDefaultEngine(engines: RegisteredEngine[]): string {
  const llama = engines.find((e) => e.name === 'llama.cpp');
  if (llama) {
    return llama.name;
  }
  const installed = engines.find((e) => e.installed);
  return installed?.name ?? engines[0]?.name ?? '';
}

export function useMixedPrecision(): UseMixedPrecisionResult {
  const navigate = useNavigate();
  const location = useLocation();
  const { language } = useLanguage();
  const copy = useMemo(() => getLayersCopy(language), [language]);

  const [isPreviewing, setIsPreviewing] = useState(false);
  const [hasPreviewError, setHasPreviewError] = useState(false);
  const [rawPreviewError, setRawPreviewError] = useState<unknown>(null);
  const [previewValidationErrors, setPreviewValidationErrors] = useState<ValidationErrorItem[]>([]);
  const [plan, setPlan] = useState<MixedPlan | null>(null);
  const [editableRules, setEditableRules] = useState<EditableMixedRule[]>([]);

  const [quantizeSetupStatus, setQuantizeSetupStatus] = useState<QuantizeSetupStatus>('loading');
  const [folderDownloads, setFolderDownloads] = useState<ModelDownloadRead[]>([]);
  const [engines, setEngines] = useState<RegisteredEngine[]>([]);
  const [machines, setMachines] = useState<Machine[]>([]);
  const [selectedEngine, setSelectedEngine] = useState('');
  const [selectedMachineId, setSelectedMachineId] = useState('');
  const [ggufOptions, setGgufOptions] = useState<QuantizationOption[]>([]);
  const [isLoadingOptions, setIsLoadingOptions] = useState(false);

  const [isStartingQuantization, setIsStartingQuantization] = useState(false);
  const [hasQuantizeError, setHasQuantizeError] = useState(false);
  const [rawQuantizeError, setRawQuantizeError] = useState<unknown>(null);
  const [quantizeValidationErrors, setQuantizeValidationErrors] = useState<ValidationErrorItem[]>(
    [],
  );
  const [quantizeJobId, setQuantizeJobId] = useState<string | null>(null);
  const [isCancellingQuantize, setIsCancellingQuantize] = useState(false);

  const quantizeStream = useJobStream(quantizeJobId);
  const setupReqRef = useRef(0);
  const optionsReqRef = useRef(0);

  useEffect(() => {
    const requestId = ++setupReqRef.current;
    setQuantizeSetupStatus('loading');

    const machinesPromise = listMachines().catch((err: unknown) => {
      if (err instanceof ApiError && err.status === 401) {
        throw err;
      }
      return null;
    });

    void Promise.all([listAllModelDownloads(), listEngines(), machinesPromise])
      .then(([downloadsRes, enginesRes, machinesRes]) => {
        if (setupReqRef.current !== requestId) {
          return;
        }
        setFolderDownloads(deduplicateFolderDownloads(downloadsRes.items));
        setEngines(enginesRes.items);
        setSelectedEngine((prev) =>
          prev && enginesRes.items.some((item) => item.name === prev)
            ? prev
            : pickDefaultEngine(enginesRes.items),
        );
        if (machinesRes && machinesRes.items.length > 0) {
          setMachines(machinesRes.items);
          setSelectedMachineId((prev) => {
            if (prev && machinesRes.items.some((m) => m.id === prev)) {
              return prev;
            }
            const local = machinesRes.items.find((m) => m.isLocal);
            return local?.id ?? machinesRes.items[0]?.id ?? '';
          });
        } else {
          setMachines([]);
          setSelectedMachineId('');
        }
        setQuantizeSetupStatus('ready');
      })
      .catch((error: unknown) => {
        if (setupReqRef.current !== requestId) {
          return;
        }
        if (error instanceof ApiError && error.status === 401) {
          navigate('/login', { replace: true, state: { from: location } });
          return;
        }
        setQuantizeSetupStatus('error');
      });
  }, [navigate, location]);

  useEffect(() => {
    if (quantizeSetupStatus !== 'ready' || !selectedEngine) {
      setGgufOptions([]);
      return;
    }

    const requestId = ++optionsReqRef.current;
    setIsLoadingOptions(true);

    void listQuantizationOptions({
      engine: selectedEngine,
      machineId: selectedMachineId || undefined,
    })
      .then((res) => {
        if (optionsReqRef.current !== requestId) {
          return;
        }
        setGgufOptions(res.items.filter((opt) => opt.method === 'gguf' && opt.enabled));
        setIsLoadingOptions(false);
      })
      .catch((error: unknown) => {
        if (optionsReqRef.current !== requestId) {
          return;
        }
        if (error instanceof ApiError && error.status === 401) {
          navigate('/login', { replace: true, state: { from: location } });
          return;
        }
        setGgufOptions([]);
        setIsLoadingOptions(false);
      });
  }, [quantizeSetupStatus, selectedEngine, selectedMachineId, navigate, location]);

  const previewPlan = useCallback(
    async (input: MixedPlanCreate) => {
      setIsPreviewing(true);
      setHasPreviewError(false);
      setRawPreviewError(null);
      setPreviewValidationErrors([]);

      try {
        const result = await createMixedPlan(input);
        setPlan(result);
        setEditableRules(
          result.rules.map((rule) => ({
            pattern: rule.pattern,
            bits: rule.bits,
            reason: rule.reason,
            layer: rule.layer,
            enabled: true,
          })),
        );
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
          setPreviewValidationErrors(error.validationErrors);
          return;
        }
        setPlan(null);
        setEditableRules([]);
        setHasPreviewError(true);
        setRawPreviewError(error);
      } finally {
        setIsPreviewing(false);
      }
    },
    [navigate, location],
  );

  const toggleRule = useCallback((index: number) => {
    setEditableRules((prev) =>
      prev.map((rule, idx) => (idx === index ? { ...rule, enabled: !rule.enabled } : rule)),
    );
  }, []);

  const setRuleBits = useCallback((index: number, bits: number) => {
    setEditableRules((prev) =>
      prev.map((rule, idx) => (idx === index ? { ...rule, bits } : rule)),
    );
  }, []);

  const activeTensorOverrides = useMemo<TensorOverrides>(() => {
    const overrides: TensorOverrides = {};
    for (const rule of editableRules) {
      if (rule.enabled) {
        overrides[rule.pattern] = rule.bits;
      }
    }
    return overrides;
  }, [editableRules]);

  const lowPlanLayers = useMemo(() => {
    const set = new Set<number>();
    for (const rule of editableRules) {
      if (rule.enabled && rule.reason === 'low_contribution' && rule.layer !== null) {
        set.add(rule.layer);
      }
    }
    return set;
  }, [editableRules]);

  const submitQuantization = useCallback(
    async (params: Omit<QuantizationWithOverridesCreate, 'method' | 'tensorOverrides'>) => {
      setIsStartingQuantization(true);
      setHasQuantizeError(false);
      setRawQuantizeError(null);
      setQuantizeValidationErrors([]);

      try {
        const job = await startMixedQuantization({
          ...params,
          method: 'gguf',
          tensorOverrides: activeTensorOverrides,
        });
        setQuantizeJobId(job.id);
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
          setQuantizeValidationErrors(error.validationErrors);
          return;
        }
        setHasQuantizeError(true);
        setRawQuantizeError(error);
      } finally {
        setIsStartingQuantization(false);
      }
    },
    [activeTensorOverrides, navigate, location],
  );

  const cancelQuantizeJob = useCallback(async () => {
    if (!quantizeJobId) {
      return;
    }
    setIsCancellingQuantize(true);
    try {
      await cancelJob(quantizeJobId);
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        navigate('/login', { replace: true, state: { from: location } });
      }
    } finally {
      setIsCancellingQuantize(false);
    }
  }, [quantizeJobId, navigate, location]);

  const previewError = useMemo(
    () =>
      hasPreviewError
        ? resolveLayersDomainError(rawPreviewError, copy, copy.mixed.previewErrorFallback)
        : null,
    [hasPreviewError, rawPreviewError, copy],
  );

  const quantizeError = useMemo(
    () =>
      hasQuantizeError
        ? resolveLayersDomainError(rawQuantizeError, copy, copy.mixed.quantizeErrorFallback)
        : null,
    [hasQuantizeError, rawQuantizeError, copy],
  );

  return {
    isPreviewing,
    previewError,
    previewValidationErrors,
    plan,
    editableRules,
    activeTensorOverrides,
    lowPlanLayers,
    previewPlan,
    toggleRule,
    setRuleBits,
    quantizeSetupStatus,
    folderDownloads,
    engines,
    machines,
    selectedEngine,
    setSelectedEngine,
    selectedMachineId,
    setSelectedMachineId,
    ggufOptions,
    isLoadingOptions,
    isStartingQuantization,
    quantizeError,
    quantizeValidationErrors,
    quantizeJobId,
    isCancellingQuantize,
    quantizeStream,
    submitQuantization,
    cancelQuantizeJob,
  };
}
