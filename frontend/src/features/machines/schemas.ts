import { z } from 'zod';

export const SUPPORTED_ENGINE_FORMATS = ['gguf', 'safetensors', 'awq', 'gptq'] as const;
export type SupportedEngineFormat = (typeof SUPPORTED_ENGINE_FORMATS)[number];

export const ENGINE_PRESETS = ['llama_cpp', 'openai', 'custom'] as const;
export type EnginePreset = (typeof ENGINE_PRESETS)[number];

export const CUSTOM_ARG_PLACEHOLDERS = [
  '{model_path}',
  '{port}',
  '{gpu_layers}',
  '{ctx_size}',
] as const;

export const installedEngineSchema = z.object({
  id: z.string(),
  name: z.string(),
  provider: z.enum(['github', 'uv', 'docker', 'local']),
  version: z.string(),
  supportedFormats: z.array(z.string()),
  apiStyle: z.enum(['llama_cpp', 'openai', 'custom']),
});

export const installedEngineListSchema = z.object({
  items: z.array(installedEngineSchema),
  total: z.number().int(),
});

export type InstalledEngine = z.infer<typeof installedEngineSchema>;
export type InstalledEngineList = z.infer<typeof installedEngineListSchema>;

export function parseCustomArgs(raw: string): string[] {
  return raw
    .trim()
    .split(/\s+/)
    .filter((token) => token.length > 0);
}

export const importEngineFormSchema = z
  .object({
    name: z
      .string()
      .trim()
      .min(1, 'Inserisci il nome del motore.')
      .max(100, 'Il nome non può superare 100 caratteri.'),
    supportedFormats: z
      .array(z.enum(SUPPORTED_ENGINE_FORMATS))
      .min(1, 'Seleziona almeno un formato supportato.')
      .max(10, 'Puoi selezionare al massimo 10 formati.'),
    presetType: z.enum(ENGINE_PRESETS),
    customArgsText: z.string(),
    files: z
      .array(z.custom<File>((val) => val instanceof File, 'File non valido.'))
      .min(1, 'Seleziona almeno un file.'),
    executable: z
      .string()
      .min(1, 'Seleziona il file eseguibile.')
      .max(255, 'Il nome del file non può superare 255 caratteri.'),
  })
  .superRefine((data, ctx) => {
    if (data.files.length > 0 && data.executable.length > 0) {
      const hasExecutable = data.files.some((file) => file.name === data.executable);
      if (!hasExecutable) {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          path: ['executable'],
          message: "L'eseguibile selezionato deve far parte dei file caricati.",
        });
      }
    }

    if (data.presetType === 'custom') {
      const args = parseCustomArgs(data.customArgsText);
      if (args.length === 0) {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          path: ['customArgsText'],
          message: 'Inserisci gli argomenti di avvio per il preset custom.',
        });
        return;
      }
      if (args.length > 50) {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          path: ['customArgsText'],
          message: 'Puoi inserire al massimo 50 argomenti.',
        });
      }
      if (args.some((arg) => arg.length > 200)) {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          path: ['customArgsText'],
          message: 'Ogni argomento non può superare 200 caratteri.',
        });
      }
    }
  });

export type ImportEngineFormValues = z.infer<typeof importEngineFormSchema>;

export interface LocalEngineUploadInput {
  name: string;
  supportedFormats: SupportedEngineFormat[];
  presetType: EnginePreset;
  executable: string;
  customArgs: string[];
  files: File[];
}

export const bandwidthSourceSchema = z.enum(['measured', 'benchmark', 'lookup']);
export type BandwidthSource = z.infer<typeof bandwidthSourceSchema>;

export const gpuSchema = z.object({
  name: z.string(),
  vramTotalMb: z.number().int().min(0),
  vramFreeMb: z.number().int().min(0),
  memoryBandwidthGbs: z.number().min(0).nullable().optional(),
  bandwidthSource: bandwidthSourceSchema.nullable().optional(),
});

export type Gpu = z.infer<typeof gpuSchema>;

export const hardwareSchema = z.object({
  os: z.string(),
  osVersion: z.string(),
  cpuCount: z.number().int().min(1),
  ramTotalBytes: z.number().int().min(0),
  diskFreeBytes: z.number().int().min(0),
  gpus: z.array(gpuSchema),
});

export type Hardware = z.infer<typeof hardwareSchema>;

export const machineSchema = z.object({
  id: z.string().uuid(),
  name: z.string(),
  isLocal: z.boolean(),
  status: z.enum(['online']),
  hardware: hardwareSchema,
});

export const machineListSchema = z.object({
  items: z.array(machineSchema),
  total: z.number().int().min(0),
});

export type Machine = z.infer<typeof machineSchema>;
export type MachineList = z.infer<typeof machineListSchema>;

export const registeredEngineSchema = z.object({
  name: z.string(),
  version: z.string(),
  installed: z.boolean(),
  memoryOverheadBytes: z.number().int().min(0),
  weightFormats: z.array(z.string()),
  kvCacheTypes: z.array(z.string()),
  minGpuArch: z.record(z.string(), z.string()),
  maxTokenProbabilities: z.number().int().min(0),
  supportsToolCalls: z.boolean(),
});

export const registeredEngineListSchema = z.object({
  items: z.array(registeredEngineSchema),
  total: z.number().int().min(0),
});

export type RegisteredEngine = z.infer<typeof registeredEngineSchema>;
export type RegisteredEngineList = z.infer<typeof registeredEngineListSchema>;

export const compatibilitySchema = z.object({
  enabled: z.boolean(),
  blockedReason: z.string().nullable(),
  weightFormat: z.string().nullable(),
});

export type Compatibility = z.infer<typeof compatibilitySchema>;

export const compatibilityCheckFormSchema = z.object({
  weightFile: z
    .string()
    .trim()
    .min(1, 'Inserisci il nome del file pesi per verificare la compatibilità.')
    .max(300, 'Il nome del file non può superare 300 caratteri.'),
  gpuArch: z
    .string()
    .trim()
    .refine(
      (value) => value.length === 0 || /^[0-9]+\.[0-9]+$/.test(value),
      'Inserisci una compute capability valida (es. 8.6).',
    ),
});

export type CompatibilityCheckFormValues = z.infer<typeof compatibilityCheckFormSchema>;

export const downloadJobStatusSchema = z.enum([
  'queued',
  'running',
  'succeeded',
  'failed',
  'cancelled',
]);

export const modelDownloadReadSchema = z.object({
  id: z.string().uuid(),
  modelId: z.string(),
  fileName: z.string(),
  sizeBytes: z.number().int().min(0).nullable(),
  sha256: z
    .string()
    .regex(/^[0-9a-f]{64}$/)
    .nullable(),
  status: downloadJobStatusSchema,
});

export const modelDownloadListSchema = z.object({
  items: z.array(modelDownloadReadSchema),
  total: z.number().int().min(0),
});

export type DownloadJobStatus = z.infer<typeof downloadJobStatusSchema>;
export type ModelDownloadRead = z.infer<typeof modelDownloadReadSchema>;
export type ModelDownloadList = z.infer<typeof modelDownloadListSchema>;
