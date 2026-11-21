import { z } from 'zod';

export const familyIdSchema = z.enum(['llm', 'bert', 'embedding', 'mdl']);

export const familySchema = z.object({
  id: familyIdSchema,
  label: z.string(),
});

export const familyListSchema = z.object({
  items: z.array(familySchema),
  total: z.number().int().min(0),
});

export const catalogModelSchema = z.object({
  id: z.string(),
  family: familyIdSchema,
  downloads: z.number().int().min(0),
  likes: z.number().int().min(0),
  gated: z.boolean(),
  license: z.string().nullable(),
  lastModified: z.string().nullable(),
});

export const catalogModelListSchema = z.object({
  items: z.array(catalogModelSchema),
  total: z.number().int().min(0),
});

export const weightFileFormatSchema = z.enum(['safetensors', 'gguf', 'bin']);

export const weightFileSchema = z.object({
  name: z.string(),
  sizeBytes: z.number().int().min(0),
  format: weightFileFormatSchema,
});

export const modelRequirementsSchema = z.object({
  modelId: z.string(),
  numHiddenLayers: z.number().int().min(1),
  numKeyValueHeads: z.number().int().min(1),
  headDim: z.number().int().min(1),
  maxPositionEmbeddings: z.number().int().min(1),
  gated: z.boolean(),
  license: z.string().nullable(),
  weightFiles: z.array(weightFileSchema),
  totalParameters: z.number().int().nullable(),
  activeParameters: z.number().int().nullable(),
  isMoe: z.boolean(),
  numExperts: z.number().int().nullable(),
  expertsPerToken: z.number().int().nullable(),
});

export const fitVerdictSchema = z.enum(['all_gpu', 'hybrid', 'too_big', 'unknown']);

export const kvBitsSchema = z.union([
  z.literal(4),
  z.literal(8),
  z.literal(16),
  z.literal(32),
]);

export const fitEstimateSchema = z.object({
  verdict: fitVerdictSchema,
  estimated: z.literal(true),
  weightBytes: z.number().int().min(0).nullable(),
  kvCacheBytes: z.number().int().min(0).nullable(),
  overheadBytes: z.number().int().min(0),
  requiredBytes: z.number().int().min(0).nullable(),
  gpuLayers: z.number().int().min(0),
  totalLayers: z.number().int().min(1),
  tokensPerSecond: z.number().nullable(),
  diskOk: z.boolean().nullable(),
  context: z.number().int().min(1),
  kvBits: z.number().int(),
  reason: z.string().nullable(),
});

export const runnableModelSchema = catalogModelSchema.extend({
  weightFile: z.string().nullable(),
  fit: fitEstimateSchema,
});

export const runnableModelListSchema = z.object({
  items: z.array(runnableModelSchema),
  total: z.number().int().min(0),
  scanned: z.number().int().min(0),
  skipped: z.number().int().min(0),
});

export const downloadJobStatusSchema = z.enum([
  'queued',
  'running',
  'succeeded',
  'failed',
  'cancelled',
]);

export const jobReadSchema = z.object({
  id: z.string().uuid(),
  kind: z.string(),
  machineId: z.string().uuid(),
  status: downloadJobStatusSchema,
  progress: z.number().int().min(0).max(100),
  message: z.string().nullable(),
  createdAt: z.string(),
});

export const modelDownloadCreateSchema = z.object({
  modelId: z
    .string()
    .regex(/^[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+$/)
    .max(200),
  fileName: z.string().min(1).max(300),
  machineId: z.string().uuid().nullable().optional(),
});

export const modelDownloadReadSchema = z.object({
  id: z.string().uuid(),
  modelId: z.string(),
  fileName: z.string(),
  sizeBytes: z.number().int().nullable(),
  sha256: z.string().regex(/^[0-9a-f]{64}$/).nullable(),
  status: downloadJobStatusSchema,
});

export const jobStreamStatusEventSchema = z.object({
  status: downloadJobStatusSchema,
  progress: z.number().int().min(0).max(100),
  message: z.string().nullable(),
});

export const jobStreamLogEventSchema = z.object({
  seq: z.number().int().min(0),
  line: z.string(),
});

export const jobStreamDoneEventSchema = z.object({
  status: z.literal('succeeded'),
  progress: z.literal(100),
  message: z.string().nullable(),
});

export const jobStreamErrorEventSchema = z.object({
  status: z.literal('failed'),
  code: z.string(),
  message: z.string(),
});

export type FamilyId = z.infer<typeof familyIdSchema>;
export type Family = z.infer<typeof familySchema>;
export type FamilyList = z.infer<typeof familyListSchema>;
export type CatalogModel = z.infer<typeof catalogModelSchema>;
export type CatalogModelList = z.infer<typeof catalogModelListSchema>;
export type WeightFile = z.infer<typeof weightFileSchema>;
export type ModelRequirements = z.infer<typeof modelRequirementsSchema>;
export type FitVerdict = z.infer<typeof fitVerdictSchema>;
export type KvBits = z.infer<typeof kvBitsSchema>;
export type FitEstimate = z.infer<typeof fitEstimateSchema>;
export type RunnableModel = z.infer<typeof runnableModelSchema>;
export type RunnableModelList = z.infer<typeof runnableModelListSchema>;
export type DownloadJobStatus = z.infer<typeof downloadJobStatusSchema>;
export type JobRead = z.infer<typeof jobReadSchema>;
export type ModelDownloadCreate = z.infer<typeof modelDownloadCreateSchema>;
export type ModelDownloadRead = z.infer<typeof modelDownloadReadSchema>;
export type JobStreamLogEvent = z.infer<typeof jobStreamLogEventSchema>;
