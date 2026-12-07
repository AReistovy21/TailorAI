import { z } from 'zod';
import { COLAB_GPU_ACCELERATORS } from '@/features/machines/schemas';
import { it as defaultDict, type TranslationDictionary } from '@/lib/i18n/it';

export const COLAB_MACHINE_ID = '00000000-0000-0000-0000-0000000000c1';
export const COLAB_METHOD = 'gguf';
export const COLAB_ALLOWED_FORMATS = ['Q4_K_M', 'Q5_K_M', 'Q6_K', 'Q8_0'] as const;
const COLAB_ALLOWED_FORMATS_SET = new Set<string>(COLAB_ALLOWED_FORMATS);

const HF_REPO_SEGMENT_RE = /^[A-Za-z0-9](?:[A-Za-z0-9_.-]*[A-Za-z0-9])?$/;
const RESERVED_DEVICE_NAMES = new Set([
  'CON',
  'PRN',
  'AUX',
  'NUL',
  'CONIN$',
  'CONOUT$',
  ...Array.from({ length: 9 }, (_, i) => `COM${i + 1}`),
  ...Array.from({ length: 9 }, (_, i) => `LPT${i + 1}`),
]);

function isReservedDeviceName(segment: string): boolean {
  const base = segment.split('.')[0] ?? '';
  return RESERVED_DEVICE_NAMES.has(base.toUpperCase());
}

export function isPublicHuggingFaceRepoId(value: string): boolean {
  const trimmed = value.trim();
  if (trimmed.length < 3 || trimmed.length > 200) {
    return false;
  }
  for (let i = 0; i < trimmed.length; i += 1) {
    const code = trimmed.charCodeAt(i);
    if (code < 0x20 || /\s/.test(trimmed[i]!)) {
      return false;
    }
  }
  const parts = trimmed.split('/');
  if (parts.length !== 2) {
    return false;
  }
  return parts.every(
    (segment) =>
      segment.length > 0 &&
      !segment.includes('..') &&
      HF_REPO_SEGMENT_RE.test(segment) &&
      !isReservedDeviceName(segment),
  );
}

export interface ColabEligibilityInput {
  colabConnected: boolean;
  sourceModel: string;
  method: string;
  format: string;
  calibrationDataset?: string | null;
  tensorOverrides?: Record<string, unknown> | null;
}

export function canRunOnColabRecipe(input: ColabEligibilityInput): boolean {
  if (!input.colabConnected) {
    return false;
  }
  if (input.method !== COLAB_METHOD || !COLAB_ALLOWED_FORMATS_SET.has(input.format)) {
    return false;
  }
  if ((input.calibrationDataset ?? '').trim().length > 0) {
    return false;
  }
  if (input.tensorOverrides && Object.keys(input.tensorOverrides).length > 0) {
    return false;
  }
  return isPublicHuggingFaceRepoId(input.sourceModel);
}

export function isColabAllowedOption(option: QuantizationOption): boolean {
  return option.method === COLAB_METHOD && COLAB_ALLOWED_FORMATS_SET.has(option.format);
}

export const quantizationCalibrationSchema = z.enum(['none', 'optional', 'required']);
export type QuantizationCalibration = z.infer<typeof quantizationCalibrationSchema>;

export const quantizationOutputSchema = z.enum(['file', 'folder']);
export type QuantizationOutput = z.infer<typeof quantizationOutputSchema>;

export const quantizationOptionSchema = z.object({
  method: z.string(),
  label: z.string(),
  output: quantizationOutputSchema,
  format: z.string(),
  enabled: z.boolean(),
  blockedReason: z.string().nullable(),
  calibration: quantizationCalibrationSchema,
  typicalSeconds: z.number().int().min(0),
});

export const quantizationOptionListSchema = z.object({
  items: z.array(quantizationOptionSchema),
});

export const quantizationCreateSchema = z
  .object({
    sourceModel: z.string().min(1).max(300),
    method: z.string().min(1).max(50),
    format: z.string().min(1).max(50),
    engine: z.string().min(1).max(100),
    calibrationDataset: z.string().max(300).nullable().optional(),
    gpuArch: z
      .string()
      .regex(/^[0-9]+\.[0-9]+$/)
      .nullable()
      .optional(),
    machineId: z.string().uuid().nullable().optional(),
    accelerator: z.enum(COLAB_GPU_ACCELERATORS).nullable().optional(),
  })
  .strict();

export const artifactSchema = z.object({
  id: z.string().uuid(),
  sourceModel: z.string(),
  method: z.string(),
  format: z.string(),
  recipeHash: z.string(),
  sizeBytes: z.number().int().min(0),
  sha256: z.string(),
  isFolder: z.boolean(),
  createdAt: z.string(),
});

export const artifactListSchema = z.object({
  items: z.array(artifactSchema),
  total: z.number().int().min(0),
});

export const quantizationRunStatusSchema = z.enum([
  'queued',
  'running',
  'succeeded',
  'failed',
  'cancelled',
]);

export const quantizationRunSchema = z.object({
  id: z.string().uuid(),
  jobId: z.string().uuid(),
  sourceModel: z.string(),
  method: z.string(),
  format: z.string(),
  engine: z.string(),
  calibrationDataset: z.string().nullable(),
  recipeHash: z.string(),
  machineId: z.string().uuid(),
  status: quantizationRunStatusSchema,
  errorCode: z.string().nullable(),
  message: z.string().nullable(),
  createdAt: z.string(),
  durationSeconds: z.number().int().min(0).nullable(),
  artifactId: z.string().uuid().nullable(),
});

export const quantizationRunListSchema = z.object({
  items: z.array(quantizationRunSchema),
  total: z.number().int().min(0),
});

export type QuantizationOption = z.infer<typeof quantizationOptionSchema>;
export type QuantizationOptionList = z.infer<typeof quantizationOptionListSchema>;
export type QuantizationCreate = z.infer<typeof quantizationCreateSchema>;
export type Artifact = z.infer<typeof artifactSchema>;
export type ArtifactList = z.infer<typeof artifactListSchema>;
export type QuantizationRunStatus = z.infer<typeof quantizationRunStatusSchema>;
export type QuantizationRun = z.infer<typeof quantizationRunSchema>;
export type QuantizationRunList = z.infer<typeof quantizationRunListSchema>;

export const GPU_ARCH_PATTERN = /^[0-9]+\.[0-9]+$/;

export function buildOptionKey(method: string, format: string): string {
  return `${method}::${format}`;
}

export function mergeQuantizationOptions(
  localOptions: QuantizationOption[],
  colabOptions: QuantizationOption[],
): QuantizationOption[] {
  if (colabOptions.length === 0) {
    return localOptions;
  }
  const seen = new Set(localOptions.map((opt) => buildOptionKey(opt.method, opt.format)));
  const merged = [...localOptions];
  for (const opt of colabOptions) {
    const key = buildOptionKey(opt.method, opt.format);
    if (!seen.has(key)) {
      seen.add(key);
      merged.push(opt);
    }
  }
  return merged;
}

export function parseOptionKey(key: string): { method: string; format: string } | null {
  const sep = key.indexOf('::');
  if (sep <= 0 || sep + 2 >= key.length) {
    return null;
  }
  return {
    method: key.slice(0, sep),
    format: key.slice(sep + 2),
  };
}

export function createQuantizationFormSchema(
  t: TranslationDictionary,
  options: QuantizationOption[],
  preferHfRequiredMessage = false,
) {
  return z
    .object({
      sourceModel: z
        .string()
        .trim()
        .min(
          1,
          preferHfRequiredMessage
            ? t.quantization.validation.sourceModelHfRequired
            : t.quantization.validation.sourceModelRequired,
        )
        .max(300, t.quantization.validation.sourceModelMax),
      machineId: z.string().trim(),
      engine: z
        .string()
        .trim()
        .min(1, t.quantization.validation.engineRequired)
        .max(100, t.quantization.validation.engineMax),
      method: z.string().trim(),
      optionKey: z.string().min(1, t.quantization.validation.optionRequired),
      gpuArch: z
        .string()
        .trim()
        .refine(
          (value) => value.length === 0 || GPU_ARCH_PATTERN.test(value),
          t.quantization.validation.gpuArchInvalid,
        ),
      calibrationDataset: z.string().max(300, t.quantization.validation.calibrationMax),
    })
    .superRefine((data, ctx) => {
      const parsed = parseOptionKey(data.optionKey);
      const selected = parsed
        ? options.find((opt) => opt.method === parsed.method && opt.format === parsed.format)
        : undefined;

      if (!selected) {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          path: ['optionKey'],
          message: t.quantization.validation.optionRequired,
        });
        return;
      }

      if (!selected.enabled) {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          path: ['optionKey'],
          message: selected.blockedReason ?? t.quantization.validation.optionBlocked,
        });
      }

      if (selected.calibration === 'required' && data.calibrationDataset.trim().length === 0) {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          path: ['calibrationDataset'],
          message: t.quantization.validation.calibrationRequired,
        });
      }
    });
}

export const quantizationFormSchema = createQuantizationFormSchema(defaultDict, []);

export type QuantizationFormValues = z.infer<typeof quantizationFormSchema>;
