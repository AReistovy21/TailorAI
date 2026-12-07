import { z } from 'zod';
import { COLAB_GPU_ACCELERATORS } from '@/features/machines/schemas';
import { isPublicHuggingFaceRepoId } from '@/features/quantization/schemas';
import type { TrainingTranslations } from './i18n';

export const MAX_DATASET_BYTES = 50 * 1024 * 1024;
export const MAX_SEED = 2147483647;

export const trainingMethodSchema = z.enum(['qlora', 'lora16']);
export type TrainingMethod = z.infer<typeof trainingMethodSchema>;

export const trainingGateSchema = z.object({
  method: trainingMethodSchema,
  allowed: z.boolean(),
  requiredVramGb: z.number(),
  freeVramGb: z.number().nullable(),
  reason: z.string().nullable(),
});
export type TrainingGate = z.infer<typeof trainingGateSchema>;

export const trainingDatasetFormatSchema = z.enum(['instruction', 'chat']);
export type TrainingDatasetFormat = z.infer<typeof trainingDatasetFormatSchema>;

export const trainingDatasetSchema = z.object({
  id: z.string().uuid(),
  name: z.string(),
  format: trainingDatasetFormatSchema,
  rows: z.number().int().min(0),
  sizeBytes: z.number().int().min(0),
  sha256: z.string(),
  createdAt: z.string(),
});
export type TrainingDataset = z.infer<typeof trainingDatasetSchema>;

export const trainingDatasetListSchema = z.object({
  items: z.array(trainingDatasetSchema),
  total: z.number().int().min(0),
});
export type TrainingDatasetList = z.infer<typeof trainingDatasetListSchema>;

export const trainingParamsSchema = z.object({
  method: trainingMethodSchema,
  rank: z.number().int().min(4).max(128),
  alpha: z.number().int().min(1).max(512),
  learningRate: z.number().gt(0).max(1),
  epochs: z.number().int().min(1).max(10),
  batchSize: z.number().int().min(1).max(64),
  maxSeqLength: z.number().int().min(128).max(8192),
  maxSteps: z.number().int().min(1).max(100000).nullable(),
  seed: z.number().int().min(0).max(MAX_SEED),
});
export type TrainingParams = z.infer<typeof trainingParamsSchema>;

export const trainingCreateSchema = z
  .object({
    baseModel: z.string().min(1).max(300),
    datasetId: z.string().uuid(),
    machineId: z.string().uuid().optional(),
    method: trainingMethodSchema,
    rank: z.number().int().min(4).max(128).optional(),
    alpha: z.number().int().min(1).max(512).optional(),
    learningRate: z.number().gt(0).max(1).optional(),
    epochs: z.number().int().min(1).max(10).optional(),
    batchSize: z.number().int().min(1).max(64).optional(),
    maxSeqLength: z.number().int().min(128).max(8192).optional(),
    maxSteps: z.number().int().min(1).max(100000).nullable().optional(),
    seed: z.number().int().min(0).max(MAX_SEED).optional(),
    accelerator: z.enum(COLAB_GPU_ACCELERATORS).nullable().optional(),
  })
  .strict()
  .superRefine((data, ctx) => {
    const rank = data.rank ?? 16;
    const alpha = data.alpha ?? 32;
    if (alpha > 8 * rank) {
      ctx.addIssue({
        code: z.ZodIssueCode.custom,
        path: ['alpha'],
        message: 'alpha cannot exceed 8 times rank',
      });
    }
  });
export type TrainingCreate = z.infer<typeof trainingCreateSchema>;

export const trainingRunStatusSchema = z.enum([
  'queued',
  'running',
  'succeeded',
  'failed',
  'cancelled',
]);
export type TrainingRunStatus = z.infer<typeof trainingRunStatusSchema>;

export const trainingRunSchema = z.object({
  id: z.string().uuid(),
  jobId: z.string().uuid(),
  baseModel: z.string(),
  datasetId: z.string().uuid(),
  machineId: z.string().uuid(),
  params: trainingParamsSchema,
  status: trainingRunStatusSchema,
  errorCode: z.string().nullable(),
  message: z.string().nullable(),
  createdAt: z.string(),
  durationSeconds: z.number().int().min(0).nullable(),
  finalLoss: z.number().nullable(),
  adapterArtifactId: z.string().uuid().nullable(),
});
export type TrainingRun = z.infer<typeof trainingRunSchema>;

export const trainingRunListSchema = z.object({
  items: z.array(trainingRunSchema),
  total: z.number().int().min(0),
});
export type TrainingRunList = z.infer<typeof trainingRunListSchema>;

export const trainingStepLogSchema = z.object({
  step: z.number().int().min(0),
  totalSteps: z.number().int().min(0),
  loss: z.number(),
  learningRate: z.number(),
});

export const trainingDoneLogSchema = z.object({
  done: z.object({
    steps: z.number().int().min(0),
    finalLoss: z.number().nullable(),
  }),
});

export const trainingElapsedLogSchema = z.object({
  elapsed: z.number().min(0),
});

export function createDatasetImportFormSchema(tt: TrainingTranslations) {
  return z.object({
    file: z
      .custom<File | null>((val) => val instanceof File, tt.datasets.validation.fileRequired)
      .refine((file): file is File => file instanceof File, tt.datasets.validation.fileRequired)
      .refine((file) => file.size <= MAX_DATASET_BYTES, tt.datasets.validation.fileTooLarge),
    name: z.string().trim().max(100, tt.datasets.validation.nameMax),
  });
}

export interface DatasetImportFormValues {
  file: File | null;
  name: string;
}

function parseOptionalInt(raw: string): number | null {
  const trimmed = raw.trim();
  if (trimmed.length === 0) {
    return null;
  }
  const parsed = Number(trimmed);
  return Number.isInteger(parsed) ? parsed : Number.NaN;
}

function parseRequiredInt(raw: string): number {
  const trimmed = raw.trim();
  if (trimmed.length === 0) {
    return Number.NaN;
  }
  const parsed = Number(trimmed);
  return Number.isInteger(parsed) ? parsed : Number.NaN;
}

function parseRequiredNumber(raw: string): number {
  const trimmed = raw.trim();
  if (trimmed.length === 0) {
    return Number.NaN;
  }
  return Number(trimmed);
}

export interface TrainingRunFormSchemaOptions {
  isColab?: boolean;
}

export function createTrainingRunFormSchema(
  tt: TrainingTranslations,
  options?: TrainingRunFormSchemaOptions,
) {
  const isColab = options?.isColab ?? false;
  return z
    .object({
      baseModel: z
        .string()
        .trim()
        .min(1, tt.form.validation.baseModelRequired)
        .max(300)
        .refine(
          (val) => !isColab || isPublicHuggingFaceRepoId(val),
          tt.form.validation.baseModelColabRepo,
        ),
      datasetId: z.string().trim().min(1, tt.form.validation.datasetRequired),
      machineId: z.string().trim(),
      method: trainingMethodSchema,
      rank: z
        .string()
        .refine((v) => Number.isInteger(parseRequiredInt(v)), tt.form.validation.rankInt)
        .refine((v) => {
          const n = parseRequiredInt(v);
          return n >= 4 && n <= 128;
        }, tt.form.validation.rankRange),
      alpha: z
        .string()
        .refine((v) => Number.isInteger(parseRequiredInt(v)), tt.form.validation.alphaInt)
        .refine((v) => {
          const n = parseRequiredInt(v);
          return n >= 1 && n <= 512;
        }, tt.form.validation.alphaRange),
      learningRate: z
        .string()
        .refine((v) => Number.isFinite(parseRequiredNumber(v)), tt.form.validation.learningRateNumber)
        .refine((v) => {
          const n = parseRequiredNumber(v);
          return n > 0 && n <= 1;
        }, tt.form.validation.learningRateRange),
      epochs: z
        .string()
        .refine((v) => Number.isInteger(parseRequiredInt(v)), tt.form.validation.epochsInt)
        .refine((v) => {
          const n = parseRequiredInt(v);
          return n >= 1 && n <= 10;
        }, tt.form.validation.epochsRange),
      batchSize: z
        .string()
        .refine((v) => Number.isInteger(parseRequiredInt(v)), tt.form.validation.batchSizeInt)
        .refine((v) => {
          const n = parseRequiredInt(v);
          return n >= 1 && n <= 64;
        }, tt.form.validation.batchSizeRange),
      maxSeqLength: z
        .string()
        .refine((v) => Number.isInteger(parseRequiredInt(v)), tt.form.validation.maxSeqLengthInt)
        .refine((v) => {
          const n = parseRequiredInt(v);
          return n >= 128 && n <= 8192;
        }, tt.form.validation.maxSeqLengthRange),
      maxSteps: z
        .string()
        .refine((v) => {
          const parsed = parseOptionalInt(v);
          return parsed === null || Number.isInteger(parsed);
        }, tt.form.validation.maxStepsInt)
        .refine((v) => {
          const parsed = parseOptionalInt(v);
          return parsed === null || (parsed >= 1 && parsed <= 100000);
        }, tt.form.validation.maxStepsRange),
      seed: z
        .string()
        .refine((v) => Number.isInteger(parseRequiredInt(v)), tt.form.validation.seedInt)
        .refine((v) => {
          const n = parseRequiredInt(v);
          return n >= 0 && n <= MAX_SEED;
        }, tt.form.validation.seedRange),
    })
    .superRefine((data, ctx) => {
      const rank = parseRequiredInt(data.rank);
      const alpha = parseRequiredInt(data.alpha);
      if (Number.isInteger(rank) && Number.isInteger(alpha) && alpha > 8 * rank) {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          path: ['alpha'],
          message: tt.form.validation.alphaExceedsRank,
        });
      }
    });
}

export type TrainingRunFormValues = z.infer<ReturnType<typeof createTrainingRunFormSchema>>;
