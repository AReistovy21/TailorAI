import { z } from 'zod';
import { it as defaultDict, type TranslationDictionary } from '@/lib/i18n/it';

export const quantizationCalibrationSchema = z.enum(['none', 'optional', 'required']);
export type QuantizationCalibration = z.infer<typeof quantizationCalibrationSchema>;

export const quantizationOptionSchema = z.object({
  method: z.string(),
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
  createdAt: z.string(),
});

export const artifactListSchema = z.object({
  items: z.array(artifactSchema),
  total: z.number().int().min(0),
});

export type QuantizationOption = z.infer<typeof quantizationOptionSchema>;
export type QuantizationOptionList = z.infer<typeof quantizationOptionListSchema>;
export type QuantizationCreate = z.infer<typeof quantizationCreateSchema>;
export type Artifact = z.infer<typeof artifactSchema>;
export type ArtifactList = z.infer<typeof artifactListSchema>;

export const GPU_ARCH_PATTERN = /^[0-9]+\.[0-9]+$/;

export function buildOptionKey(method: string, format: string): string {
  return `${method}::${format}`;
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
) {
  return z
    .object({
      sourceModel: z
        .string()
        .trim()
        .min(1, t.quantization.validation.sourceModelRequired)
        .max(300, t.quantization.validation.sourceModelMax),
      engine: z
        .string()
        .trim()
        .min(1, t.quantization.validation.engineRequired)
        .max(100, t.quantization.validation.engineMax),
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
