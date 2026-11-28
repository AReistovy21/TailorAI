import type { RegisteredEngine } from '@/features/engines/schemas';
import { getLocale, type Language } from '@/lib/i18n';
import { it as defaultDict, type TranslationDictionary } from '@/lib/i18n/it';
import type { InferenceProfile } from './schemas';

export function formatEngineCapabilityLabel(
  engine: RegisteredEngine | undefined,
  t: TranslationDictionary = defaultDict,
): string {
  if (!engine) {
    return t.inferenceProfiles.capNone;
  }
  const hasKv = engine.kvCacheTypes.length > 0;
  const hasCuda = engine.cudaGraphs;
  if (hasKv && hasCuda) {
    return t.inferenceProfiles.capKvAndCuda;
  }
  if (hasKv) {
    return t.inferenceProfiles.capKvOnly;
  }
  if (hasCuda) {
    return t.inferenceProfiles.capCudaOnly;
  }
  return t.inferenceProfiles.capNone;
}

export function formatProfileOptionsSummary(
  profile: InferenceProfile,
  t: TranslationDictionary = defaultDict,
  variant: 'list' | 'dialog' = 'list',
): string {
  const parts: string[] = [];

  if (profile.kvCacheType !== null) {
    parts.push(`kv=${profile.kvCacheType}`);
  }
  if (profile.cudaGraphs) {
    parts.push(variant === 'dialog' ? 'CUDA graphs' : 'cuda_graphs=on');
  }
  if (profile.contextSize !== null) {
    parts.push(`ctx=${profile.contextSize}`);
  }
  if (profile.temperature !== null) {
    parts.push(`temp=${profile.temperature}`);
  }
  if (profile.topP !== null) {
    parts.push(`top_p=${profile.topP}`);
  }
  if (profile.topK !== null) {
    parts.push(`top_k=${profile.topK}`);
  }

  if (profile.kvCacheType === null && !profile.cudaGraphs) {
    parts.push(t.inferenceProfiles.engineDefaultsSummary);
  }

  return parts.join(' · ');
}

export function formatProfileMeta(
  profile: InferenceProfile,
  engine: RegisteredEngine | undefined,
  t: TranslationDictionary = defaultDict,
): string {
  const capLabel = engine
    ? formatEngineCapabilityLabel(engine, t)
    : profile.kvCacheType || profile.cudaGraphs
      ? profile.cudaGraphs
        ? t.inferenceProfiles.capKvAndCuda
        : t.inferenceProfiles.capKvOnly
      : t.inferenceProfiles.capNone;

  const hasTemp = profile.temperature !== null;
  const hasTopP = profile.topP !== null;
  const hasTopK = profile.topK !== null;
  const hasCtx = profile.contextSize !== null;

  let samplingPart: string;
  if (hasTemp && hasTopP && hasTopK) {
    samplingPart = t.inferenceProfiles.summaryFullSampling;
  } else if (hasTemp || hasTopP || hasTopK) {
    samplingPart = t.inferenceProfiles.summarySampling;
  } else if (hasCtx) {
    samplingPart = t.inferenceProfiles.summaryContextOnly;
  } else {
    samplingPart = t.inferenceProfiles.summaryDefaultsOnly;
  }

  return `${capLabel} · ${samplingPart}`;
}

export function formatProfileDate(
  iso: string | null | undefined,
  language: Language = 'it',
  t: TranslationDictionary = defaultDict,
): string {
  if (!iso) {
    return t.common.unknownDate;
  }
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) {
    return t.common.unknownDate;
  }
  return new Intl.DateTimeFormat(getLocale(language), {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(parsed);
}
