import { z } from 'zod';
import type { LayersDictionary } from './i18n';

export const CALIBRATION_PROFILES = ['programmer', 'finance', 'hr'] as const;
export const BASE_BITS_VALUES = [3, 4, 5, 6] as const;
export const LOW_BITS_VALUES = [2, 3, 4, 5] as const;
export const SENSITIVE_BITS_VALUES = [6, 8] as const;
export const ALLOWED_OVERRIDE_BITS = [2, 3, 4, 5, 6, 8, 16] as const;

const ALLOWED_OVERRIDE_BITS_SET = new Set<number>(ALLOWED_OVERRIDE_BITS);

export const calibrationProfileSchema = z.enum(CALIBRATION_PROFILES);
export type CalibrationProfile = z.infer<typeof calibrationProfileSchema>;

export const calibrationSetSchema = z.object({
  id: z.string().uuid(),
  profile: calibrationProfileSchema,
  name: z.string(),
  sha256: z.string(),
  domainShare: z.number().min(0).max(1),
  createdAt: z.string(),
});
export type CalibrationSet = z.infer<typeof calibrationSetSchema>;

export const calibrationSetListSchema = z.object({
  items: z.array(calibrationSetSchema),
  total: z.number().int().min(0),
});
export type CalibrationSetList = z.infer<typeof calibrationSetListSchema>;

export const calibrationSetCreateSchema = z
  .object({
    profile: calibrationProfileSchema,
    domainShare: z.number().min(0).max(1).optional(),
  })
  .strict();
export type CalibrationSetCreate = z.infer<typeof calibrationSetCreateSchema>;

export const layerContributionSchema = z.object({
  layer: z.number().int().min(0),
  contribution: z.number(),
  expertFrequency: z.array(z.number()).nullable().optional(),
});
export type LayerContribution = z.infer<typeof layerContributionSchema>;

export const layerAnalysisSchema = z.object({
  id: z.string().uuid(),
  artifactId: z.string().uuid(),
  calibrationSetId: z.string().uuid(),
  tokens: z.number().int().min(0),
  layers: z.array(layerContributionSchema),
  configHash: z.string(),
  createdAt: z.string(),
});
export type LayerAnalysis = z.infer<typeof layerAnalysisSchema>;

export const layerAnalysisListSchema = z.object({
  items: z.array(layerAnalysisSchema),
  total: z.number().int().min(0),
});
export type LayerAnalysisList = z.infer<typeof layerAnalysisListSchema>;

export const layerAnalysisCreateSchema = z
  .object({
    artifactId: z.string().uuid(),
    calibrationSetId: z.string().uuid(),
    maxTokens: z.number().int().min(1).max(8192).optional(),
  })
  .strict();
export type LayerAnalysisCreate = z.infer<typeof layerAnalysisCreateSchema>;

export const mixedRuleReasonSchema = z.enum(['sensitive', 'low_contribution']);
export type MixedRuleReason = z.infer<typeof mixedRuleReasonSchema>;

export const mixedRuleSchema = z.object({
  pattern: z.string(),
  bits: z.number().int(),
  reason: mixedRuleReasonSchema,
  layer: z.number().int().nullable(),
});
export type MixedRule = z.infer<typeof mixedRuleSchema>;

export const tensorOverridesSchema = z
  .record(
    z.string().min(1).max(200),
    z.number().int().refine((val) => ALLOWED_OVERRIDE_BITS_SET.has(val), {
      message: 'Unsupported override bit width',
    }),
  )
  .refine((record) => Object.keys(record).length <= 512, {
    message: 'Too many tensor overrides (max 512)',
  });
export type TensorOverrides = z.infer<typeof tensorOverridesSchema>;

export const mixedPlanCreateSchema = z
  .object({
    analysisId: z.string().uuid(),
    baseBits: z.union([z.literal(3), z.literal(4), z.literal(5), z.literal(6)]),
    lowBits: z.union([z.literal(2), z.literal(3), z.literal(4), z.literal(5)]).optional(),
    lowSharePercent: z.number().int().min(5).max(50).optional(),
    sensitiveBits: z.union([z.literal(6), z.literal(8)]).optional(),
  })
  .strict();
export type MixedPlanCreate = z.infer<typeof mixedPlanCreateSchema>;

export const mixedPlanSchema = z.object({
  analysisId: z.string().uuid(),
  layers: z.number().int().min(0),
  baseBits: z.number().int(),
  tensorOverrides: tensorOverridesSchema,
  rules: z.array(mixedRuleSchema),
  estimatedBitsPerWeight: z.number(),
});
export type MixedPlan = z.infer<typeof mixedPlanSchema>;

export const quantizationWithOverridesCreateSchema = z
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
    tensorOverrides: tensorOverridesSchema.optional(),
  })
  .strict();
export type QuantizationWithOverridesCreate = z.infer<typeof quantizationWithOverridesCreateSchema>;

export function createCalibrationSetFormSchema(copy: LayersDictionary) {
  return z.object({
    profile: calibrationProfileSchema,
    domainShare: z
      .string()
      .trim()
      .refine((value) => {
        if (value.length === 0) {
          return true;
        }
        const num = Number(value);
        return Number.isFinite(num);
      }, copy.calibration.validation.domainShareInvalid)
      .refine((value) => {
        if (value.length === 0) {
          return true;
        }
        const num = Number(value);
        return num >= 0 && num <= 1;
      }, copy.calibration.validation.domainShareRange),
  });
}

export type CalibrationSetFormValues = z.infer<ReturnType<typeof createCalibrationSetFormSchema>>;

export function createLayerAnalysisFormSchema(copy: LayersDictionary) {
  return z.object({
    artifactId: z.string().trim().min(1, copy.analysis.validation.artifactRequired),
    calibrationSetId: z.string().trim().min(1, copy.analysis.validation.calibrationSetRequired),
    maxTokens: z
      .string()
      .trim()
      .refine((value) => {
        if (value.length === 0) {
          return true;
        }
        const num = Number(value);
        return Number.isInteger(num);
      }, copy.analysis.validation.maxTokensInteger)
      .refine((value) => {
        if (value.length === 0) {
          return true;
        }
        const num = Number(value);
        return num >= 1 && num <= 8192;
      }, copy.analysis.validation.maxTokensRange),
  });
}

export type LayerAnalysisFormValues = z.infer<ReturnType<typeof createLayerAnalysisFormSchema>>;

export function createMixedPlanFormSchema(copy: LayersDictionary) {
  return z
    .object({
      analysisId: z.string().trim().min(1, copy.mixed.validation.analysisRequired),
      baseBits: z.string().trim(),
      lowBits: z.string().trim(),
      lowSharePercent: z
        .string()
        .trim()
        .refine((value) => {
          const num = Number(value);
          return Number.isInteger(num) && num >= 5 && num <= 50;
        }, copy.mixed.validation.lowShareRange),
      sensitiveBits: z.string().trim(),
    })
    .superRefine((data, ctx) => {
      const base = Number(data.baseBits);
      const low = Number(data.lowBits);
      if (Number.isFinite(base) && Number.isFinite(low) && low >= base) {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          path: ['lowBits'],
          message: copy.mixed.validation.lowBitsBelowBase,
        });
      }
    });
}

export type MixedPlanFormValues = z.infer<ReturnType<typeof createMixedPlanFormSchema>>;

export function createMixedQuantizeFormSchema(copy: LayersDictionary) {
  return z.object({
    sourceModel: z.string().trim().min(1, copy.mixed.validation.sourceModelRequired),
    engine: z.string().trim().min(1, copy.mixed.validation.engineRequired),
    format: z.string().trim().min(1, copy.mixed.validation.formatRequired),
    calibrationDataset: z.string().trim(),
    machineId: z.string().trim(),
  });
}

export type MixedQuantizeFormValues = z.infer<ReturnType<typeof createMixedQuantizeFormSchema>>;
