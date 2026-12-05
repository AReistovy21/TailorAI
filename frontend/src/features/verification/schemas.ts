import { z } from 'zod';
import type { VerificationCopy } from './i18n';

export const VERIFICATION_LANGUAGES = ['python', 'json'] as const;
export const VERIFICATION_GATES = ['syntax', 'lint', 'execute'] as const;
export const PROMPT_FORMATS = ['chat', 'raw'] as const;

export const verificationLanguageSchema = z.enum(VERIFICATION_LANGUAGES);
export const verificationGateSchema = z.enum(VERIFICATION_GATES);
export const promptFormatSchema = z.enum(PROMPT_FORMATS);

export type VerificationLanguage = z.infer<typeof verificationLanguageSchema>;
export type VerificationGate = z.infer<typeof verificationGateSchema>;
export type PromptFormat = z.infer<typeof promptFormatSchema>;

export const sandboxStatusSchema = z.object({
  available: z.boolean(),
  runtime: z.enum(['docker', 'podman']).nullable(),
  imagePresent: z.boolean(),
  rootless: z.boolean(),
  reason: z.string().nullable(),
});

export type SandboxStatus = z.infer<typeof sandboxStatusSchema>;

function hasUniqueItems(values: VerificationGate[]): boolean {
  return new Set(values).size === values.length;
}

function supportsGatesForLanguage(
  language: VerificationLanguage,
  gates: VerificationGate[],
): boolean {
  if (language === 'json') {
    return gates.every((gate) => gate === 'syntax');
  }
  return true;
}

export const verificationCreateSchema = z
  .object({
    language: verificationLanguageSchema,
    code: z.string().min(1).max(20000),
    gates: z
      .array(verificationGateSchema)
      .min(1)
      .max(3)
      .refine(hasUniqueItems, { message: 'Gates must be unique' }),
    timeoutSeconds: z.number().int().min(1).max(900).optional(),
    machineId: z.string().uuid().optional(),
  })
  .strict()
  .refine((val) => supportsGatesForLanguage(val.language, val.gates), {
    message: 'Only syntax gate is supported for json',
    path: ['gates'],
  });

export type VerificationCreate = z.infer<typeof verificationCreateSchema>;

export const verifiedGenerationCreateSchema = z
  .object({
    engine: z.string().min(1).max(100),
    modelFile: z.string().min(1).max(400).optional(),
    modelName: z.string().min(1).max(200).optional(),
    prompt: z.string().min(1).max(8000),
    maxTokens: z.number().int().min(1).max(2048).optional(),
    context: z.number().int().min(256).max(131072).optional(),
    machineId: z.string().uuid().optional(),
    promptFormat: promptFormatSchema.optional(),
    language: verificationLanguageSchema,
    gates: z
      .array(verificationGateSchema)
      .min(1)
      .max(3)
      .refine(hasUniqueItems, { message: 'Gates must be unique' }),
    timeoutSeconds: z.number().int().min(1).max(900).optional(),
    maxAttempts: z.number().int().min(1).max(5).optional(),
    temperatureStart: z.number().min(0).max(1).optional(),
    temperatureStep: z.number().min(0.05).max(0.5).optional(),
  })
  .strict()
  .refine((val) => !(val.modelFile !== undefined && val.modelName !== undefined), {
    message: 'Specify at most one of modelFile and modelName',
  })
  .refine((val) => supportsGatesForLanguage(val.language, val.gates), {
    message: 'Only syntax gate is supported for json',
    path: ['gates'],
  });

export type VerifiedGenerationCreate = z.infer<typeof verifiedGenerationCreateSchema>;

export const gateOutcomeSchema = z.object({
  gate: verificationGateSchema,
  passed: z.boolean(),
  message: z.string(),
});

export const verificationDoneLogSchema = z.object({
  done: z.object({
    passed: z.boolean(),
    failedGate: verificationGateSchema.nullable(),
  }),
});

export const verifiedGenerationAttemptLogSchema = z.object({
  attempt: z.number().int().min(1),
  temperature: z.number().min(0).max(1),
  gates: z.array(gateOutcomeSchema),
});

export const verifiedGenerationDoneLogSchema = z.object({
  done: z.object({
    passed: z.boolean(),
    attempts: z.number().int().min(0),
    code: z.string(),
    codeTruncated: z.boolean(),
  }),
});

export type GateOutcome = z.infer<typeof gateOutcomeSchema>;
export type VerificationDone = z.infer<typeof verificationDoneLogSchema>['done'];
export type VerifiedGenerationAttempt = z.infer<typeof verifiedGenerationAttemptLogSchema>;
export type VerifiedGenerationDone = z.infer<typeof verifiedGenerationDoneLogSchema>['done'];

export function createVerificationFormSchema(copy: VerificationCopy) {
  return z
    .object({
      machineId: z.string(),
      language: verificationLanguageSchema,
      gates: z.array(verificationGateSchema).min(1, copy.validation.gatesMin),
      timeoutSeconds: z.coerce
        .number({ invalid_type_error: copy.validation.timeoutInt })
        .int(copy.validation.timeoutInt)
        .min(1, copy.validation.timeoutRange)
        .max(900, copy.validation.timeoutRange),
      code: z
        .string()
        .refine((val) => val.trim().length > 0, copy.validation.codeRequired)
        .refine((val) => val.length <= 20000, copy.validation.codeMax),
    })
    .refine((val) => supportsGatesForLanguage(val.language, val.gates), {
      message: copy.validation.gatesJsonUnsupported,
      path: ['gates'],
    });
}

export type VerificationFormValues = z.infer<ReturnType<typeof createVerificationFormSchema>>;

export function createVerifiedGenerationFormSchema(copy: VerificationCopy) {
  return z
    .object({
      machineId: z.string(),
      engine: z.string().trim().min(1, copy.validation.engineRequired),
      modelFile: z.string(),
      modelName: z.string().max(200, copy.validation.modelNameMax),
      prompt: z
        .string()
        .refine((val) => val.trim().length > 0, copy.validation.promptRequired)
        .refine((val) => val.length <= 8000, copy.validation.promptMax),
      promptFormat: promptFormatSchema,
      maxTokens: z.coerce
        .number({ invalid_type_error: copy.validation.maxTokensInt })
        .int(copy.validation.maxTokensInt)
        .min(1, copy.validation.maxTokensRange)
        .max(2048, copy.validation.maxTokensRange),
      context: z.coerce
        .number({ invalid_type_error: copy.validation.contextInt })
        .int(copy.validation.contextInt)
        .min(256, copy.validation.contextRange)
        .max(131072, copy.validation.contextRange),
      language: verificationLanguageSchema,
      gates: z.array(verificationGateSchema).min(1, copy.validation.gatesMin),
      timeoutSeconds: z.coerce
        .number({ invalid_type_error: copy.validation.timeoutInt })
        .int(copy.validation.timeoutInt)
        .min(1, copy.validation.timeoutRange)
        .max(900, copy.validation.timeoutRange),
      maxAttempts: z.coerce
        .number({ invalid_type_error: copy.validation.maxAttemptsInt })
        .int(copy.validation.maxAttemptsInt)
        .min(1, copy.validation.maxAttemptsRange)
        .max(5, copy.validation.maxAttemptsRange),
      temperatureStart: z.coerce
        .number({ invalid_type_error: copy.validation.temperatureStartNumber })
        .min(0, copy.validation.temperatureStartRange)
        .max(1, copy.validation.temperatureStartRange),
      temperatureStep: z.coerce
        .number({ invalid_type_error: copy.validation.temperatureStepNumber })
        .min(0.05, copy.validation.temperatureStepRange)
        .max(0.5, copy.validation.temperatureStepRange),
    })
    .refine((val) => supportsGatesForLanguage(val.language, val.gates), {
      message: copy.validation.gatesJsonUnsupported,
      path: ['gates'],
    });
}

export type VerifiedGenerationFormValues = z.infer<
  ReturnType<typeof createVerifiedGenerationFormSchema>
>;

export function orderGates(gates: readonly VerificationGate[]): VerificationGate[] {
  return VERIFICATION_GATES.filter((gate) => gates.includes(gate));
}
