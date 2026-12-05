import { type JobRead, jobReadSchema } from '@/features/jobs/api';
import { ApiError, apiRequest } from '@/lib/http';
import type { LayersDictionary } from './i18n';
import {
  type CalibrationSet,
  type CalibrationSetCreate,
  calibrationSetCreateSchema,
  type CalibrationSetList,
  calibrationSetListSchema,
  calibrationSetSchema,
  type LayerAnalysis,
  type LayerAnalysisCreate,
  layerAnalysisCreateSchema,
  type LayerAnalysisList,
  layerAnalysisListSchema,
  layerAnalysisSchema,
  type MixedPlan,
  type MixedPlanCreate,
  mixedPlanCreateSchema,
  mixedPlanSchema,
  type QuantizationWithOverridesCreate,
  quantizationWithOverridesCreateSchema,
} from './schemas';

export interface LayersDomainError {
  code: string | null;
  message: string;
  serverMessage: string | null;
}

export function resolveLayersDomainError(
  error: unknown,
  copy: LayersDictionary,
  fallback: string,
): LayersDomainError {
  if (error instanceof ApiError) {
    if (error.status === 403 && error.code !== 'csrf_invalid') {
      return {
        code: 'forbidden',
        message: copy.forbiddenError,
        serverMessage: null,
      };
    }
    const mapped = Object.prototype.hasOwnProperty.call(copy.errorCodes, error.code)
      ? copy.errorCodes[error.code]
      : undefined;
    return {
      code: error.code,
      message: mapped ?? fallback,
      serverMessage: error.code === 'http_error' ? null : error.message,
    };
  }

  return {
    code: null,
    message: fallback,
    serverMessage: null,
  };
}

export async function listCalibrationSets(limit = 20, offset = 0): Promise<CalibrationSetList> {
  const query = new URLSearchParams({ limit: String(limit), offset: String(offset) });
  return apiRequest(`/api/lab/calibration-sets?${query.toString()}`, calibrationSetListSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}

export async function createCalibrationSet(input: CalibrationSetCreate): Promise<CalibrationSet> {
  const payload = calibrationSetCreateSchema.parse(input);
  return apiRequest('/api/lab/calibration-sets', calibrationSetSchema, {
    method: 'POST',
    headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export async function listLayerAnalyses(limit = 20, offset = 0): Promise<LayerAnalysisList> {
  const query = new URLSearchParams({ limit: String(limit), offset: String(offset) });
  return apiRequest(`/api/lab/layer-analyses?${query.toString()}`, layerAnalysisListSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}

export async function getLayerAnalysis(analysisId: string): Promise<LayerAnalysis> {
  return apiRequest(
    `/api/lab/layer-analyses/${encodeURIComponent(analysisId)}`,
    layerAnalysisSchema,
    {
      method: 'GET',
      headers: { Accept: 'application/json' },
    },
  );
}

export async function startLayerAnalysis(input: LayerAnalysisCreate): Promise<JobRead> {
  const payload = layerAnalysisCreateSchema.parse(input);
  return apiRequest('/api/lab/layer-analyses', jobReadSchema, {
    method: 'POST',
    headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export async function createMixedPlan(input: MixedPlanCreate): Promise<MixedPlan> {
  const payload = mixedPlanCreateSchema.parse(input);
  return apiRequest('/api/lab/mixed-plans', mixedPlanSchema, {
    method: 'POST',
    headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export async function startMixedQuantization(
  input: QuantizationWithOverridesCreate,
): Promise<JobRead> {
  const payload = quantizationWithOverridesCreateSchema.parse(input);
  return apiRequest('/api/lab/quantizations', jobReadSchema, {
    method: 'POST',
    headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}
