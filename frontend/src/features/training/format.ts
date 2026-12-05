import {
  formatArtifactDate,
  formatBytes,
  formatDurationSeconds,
  shortenHashCompact,
} from '@/features/quantization/format';
import { getLocale, type Language } from '@/lib/i18n';
import type { TrainingTranslations } from './i18n';
import { trainingDoneLogSchema, trainingStepLogSchema } from './schemas';

export { formatArtifactDate, formatBytes, formatDurationSeconds, shortenHashCompact };

export type ParsedTrainingLog =
  | {
      kind: 'step';
      step: number;
      totalSteps: number;
      loss: number;
      learningRate: number;
    }
  | {
      kind: 'done';
      steps: number;
      finalLoss: number | null;
    }
  | {
      kind: 'raw';
      text: string;
    };

export function parseTrainingLogLine(line: string): ParsedTrainingLog {
  const trimmed = line.trim();
  if (!trimmed.startsWith('{')) {
    return { kind: 'raw', text: line };
  }
  try {
    const parsed: unknown = JSON.parse(trimmed);
    const stepResult = trainingStepLogSchema.safeParse(parsed);
    if (stepResult.success) {
      return { kind: 'step', ...stepResult.data };
    }
    const doneResult = trainingDoneLogSchema.safeParse(parsed);
    if (doneResult.success) {
      return { kind: 'done', ...doneResult.data.done };
    }
    return { kind: 'raw', text: line };
  } catch {
    return { kind: 'raw', text: line };
  }
}

export function formatTrainingLogLine(line: string, tt: TrainingTranslations): string {
  const parsed = parseTrainingLogLine(line);
  if (parsed.kind === 'step') {
    const stepPart = `${tt.job.stepLabel} ${parsed.step}/${parsed.totalSteps}`;
    const lossPart = `${tt.job.lossLabel} ${parsed.loss.toFixed(4)}`;
    const lrPart = `${tt.job.lrLabel} ${parsed.learningRate.toExponential(1)}`;
    return `${stepPart} · ${lossPart} · ${lrPart}`;
  }
  if (parsed.kind === 'done') {
    const base = `${tt.job.doneStepsLabel} ${parsed.steps} ${tt.job.stepLabel.toLowerCase()}`;
    if (parsed.finalLoss !== null) {
      return `${base} · ${tt.job.finalLossLabel} ${parsed.finalLoss.toFixed(4)}`;
    }
    return base;
  }
  return parsed.text;
}

export function formatLoss(
  loss: number | null | undefined,
  language: Language,
  fallback: string,
): string {
  if (loss === null || loss === undefined || !Number.isFinite(loss)) {
    return fallback;
  }
  return new Intl.NumberFormat(getLocale(language), {
    minimumFractionDigits: 4,
    maximumFractionDigits: 4,
  }).format(loss);
}

export function formatVramGb(
  gb: number | null | undefined,
  language: Language,
  fallback: string,
): string {
  if (gb === null || gb === undefined || !Number.isFinite(gb)) {
    return fallback;
  }
  return `${new Intl.NumberFormat(getLocale(language), {
    minimumFractionDigits: 1,
    maximumFractionDigits: 1,
  }).format(gb)} GB`;
}

export function formatIntegerCount(value: number, language: Language): string {
  return new Intl.NumberFormat(getLocale(language), {
    maximumFractionDigits: 0,
  }).format(value);
}
