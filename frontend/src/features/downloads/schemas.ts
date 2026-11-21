import { z } from 'zod';

const modelIdSchema = z
  .string()
  .regex(/^[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+$/)
  .max(200);

export const modelDownloadKindSchema = z.enum(['file', 'folder']);

// `kind` is left out for a file (the contract default), so file requests stay as before.
export const modelDownloadCreateSchema = z.union([
  z
    .object({
      modelId: modelIdSchema,
      kind: z.literal('file').optional(),
      fileName: z.string().min(1).max(300),
      machineId: z.string().uuid().nullable().optional(),
    })
    .strict(),
  z
    .object({
      modelId: modelIdSchema,
      kind: z.literal('folder'),
      machineId: z.string().uuid().nullable().optional(),
    })
    .strict(),
]);

export const modelDownloadReadSchema = z.object({
  id: z.string().uuid(),
  modelId: z.string(),
  fileName: z.string(),
  kind: modelDownloadKindSchema,
  sizeBytes: z.number().int().min(0).nullable(),
  sha256: z
    .string()
    .regex(/^[0-9a-f]{64}$/)
    .nullable(),
  status: z.enum(['queued', 'running', 'succeeded', 'failed', 'cancelled']),
});

export const modelDownloadListSchema = z.object({
  items: z.array(modelDownloadReadSchema),
  total: z.number().int().min(0),
});

export type ModelDownloadKind = z.infer<typeof modelDownloadKindSchema>;
export type ModelDownloadCreate = z.infer<typeof modelDownloadCreateSchema>;
export type ModelDownloadRead = z.infer<typeof modelDownloadReadSchema>;
export type ModelDownloadList = z.infer<typeof modelDownloadListSchema>;

/** `modelFile` of P01.15: `org/name` for a folder, `org/name/file` for a file. */
export function buildModelFilePath(
  download: Pick<ModelDownloadRead, 'modelId' | 'fileName' | 'kind'>,
): string {
  return download.kind === 'folder' ? download.modelId : `${download.modelId}/${download.fileName}`;
}
