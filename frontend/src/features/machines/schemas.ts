import { z } from 'zod';
import { it as defaultDict, type TranslationDictionary } from '@/lib/i18n/it';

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

export function parseCustomArgs(raw: string): string[] {
  return raw
    .trim()
    .split(/\s+/)
    .filter((token) => token.length > 0);
}

export function createImportEngineFormSchema(t: TranslationDictionary) {
  return z
    .object({
      name: z
        .string()
        .trim()
        .min(1, t.machines.validation.engineNameRequired)
        .max(100, t.machines.validation.engineNameMax),
      supportedFormats: z
        .array(z.enum(SUPPORTED_ENGINE_FORMATS))
        .min(1, t.machines.validation.formatsMin)
        .max(10, t.machines.validation.formatsMax),
      presetType: z.enum(ENGINE_PRESETS),
      customArgsText: z.string(),
      files: z
        .array(z.custom<File>((val) => val instanceof File, t.machines.validation.invalidFile))
        .min(1, t.machines.validation.filesMin),
      executable: z
        .string()
        .min(1, t.machines.validation.executableRequired)
        .max(255, t.machines.validation.executableMax),
    })
    .superRefine((data, ctx) => {
      if (data.files.length > 0 && data.executable.length > 0) {
        const hasExecutable = data.files.some((file) => file.name === data.executable);
        if (!hasExecutable) {
          ctx.addIssue({
            code: z.ZodIssueCode.custom,
            path: ['executable'],
            message: t.machines.validation.executableMustBeInFiles,
          });
        }
      }

      if (data.presetType === 'custom') {
        const args = parseCustomArgs(data.customArgsText);
        if (args.length === 0) {
          ctx.addIssue({
            code: z.ZodIssueCode.custom,
            path: ['customArgsText'],
            message: t.machines.validation.customArgsRequired,
          });
          return;
        }
        if (args.length > 50) {
          ctx.addIssue({
            code: z.ZodIssueCode.custom,
            path: ['customArgsText'],
            message: t.machines.validation.customArgsMaxCount,
          });
        }
        if (args.some((arg) => arg.length > 200)) {
          ctx.addIssue({
            code: z.ZodIssueCode.custom,
            path: ['customArgsText'],
            message: t.machines.validation.customArgsMaxLen,
          });
        }
      }
    });
}

export const importEngineFormSchema = createImportEngineFormSchema(defaultDict);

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

export const compatibilitySchema = z.object({
  enabled: z.boolean(),
  blockedReason: z.string().nullable(),
  weightFormat: z.string().nullable(),
});

export type Compatibility = z.infer<typeof compatibilitySchema>;

export function createCompatibilityCheckFormSchema(t: TranslationDictionary) {
  return z.object({
    weightFile: z
      .string()
      .trim()
      .min(1, t.machines.validation.weightFileRequired)
      .max(300, t.machines.validation.weightFileMax),
    gpuArch: z
      .string()
      .trim()
      .refine(
        (value) => value.length === 0 || /^[0-9]+\.[0-9]+$/.test(value),
        t.machines.validation.gpuArchInvalid,
      ),
  });
}

export const compatibilityCheckFormSchema = createCompatibilityCheckFormSchema(defaultDict);

export type CompatibilityCheckFormValues = z.infer<typeof compatibilityCheckFormSchema>;

export const colabOAuthStatusSchema = z.object({
  connected: z.boolean(),
});

export type ColabOAuthStatus = z.infer<typeof colabOAuthStatusSchema>;

export const colabOAuthStartSchema = z.object({
  authorizationUrl: z.string().url(),
});

export type ColabOAuthStart = z.infer<typeof colabOAuthStartSchema>;

export const COLAB_GPU_ACCELERATORS = ['T4', 'L4', 'A100', 'G4'] as const;
export type ColabGpuAccelerator = (typeof COLAB_GPU_ACCELERATORS)[number];
export type ColabGpuChoice = ColabGpuAccelerator | 'CPU';

export const colabSpecVariantSchema = z.enum(['VARIANT_CPU', 'VARIANT_GPU', 'VARIANT_TPU']);
export const colabSpecShapeSchema = z.enum(['SHAPE_STANDARD', 'SHAPE_HIGHMEM']);

export const colabSpecSchema = z.object({
  variant: colabSpecVariantSchema,
  accelerator: z.string(),
  shape: colabSpecShapeSchema,
  eligible: z.boolean(),
});

export const colabSpecsSchema = z.object({
  reachable: z.boolean(),
  checkedAt: z.string().optional(),
  specs: z.array(colabSpecSchema),
});

export type ColabSpec = z.infer<typeof colabSpecSchema>;
export type ColabSpecs = z.infer<typeof colabSpecsSchema>;

export const machineTargetJobTypeSchema = z.enum([
  'download',
  'quantization',
  'evaluation',
  'lora',
  'analysis',
  'harness_run',
]);
export type MachineTargetJobType = z.infer<typeof machineTargetJobTypeSchema>;

export const machineTargetKindSchema = z.enum(['local', 'agent', 'runpod', 'colab']);
export const machineTargetStatusSchema = z.enum(['pending', 'online', 'busy', 'offline']);
export const machineTargetBlockedReasonSchema = z.enum([
  'machine_offline',
  'machine_busy',
  'job_type_not_supported',
  'no_gpu',
  'insufficient_vram',
  'not_connected',
  'colab_not_authorized',
]);

export const machineTargetSchema = z.object({
  machineId: z.string().uuid(),
  name: z.string(),
  kind: machineTargetKindSchema,
  status: machineTargetStatusSchema,
  canRun: z.boolean(),
  blockedReason: machineTargetBlockedReasonSchema.nullable().optional(),
  costNotice: z.boolean().optional(),
  hardware: z.record(z.unknown()).nullable().optional(),
});

export const machineTargetListSchema = z.object({
  items: z.array(machineTargetSchema),
  total: z.number().int().min(0),
});

export type MachineTarget = z.infer<typeof machineTargetSchema>;
export type MachineTargetList = z.infer<typeof machineTargetListSchema>;
