import { type JobLogEvent, type JobRead, jobReadSchema } from '@/features/jobs/api';
import { apiRequest } from '@/lib/http';
import {
  type GateOutcome,
  gateOutcomeSchema,
  type SandboxStatus,
  sandboxStatusSchema,
  type VerificationCreate,
  verificationCreateSchema,
  type VerificationDone,
  verificationDoneLogSchema,
  type VerifiedGenerationAttempt,
  verifiedGenerationAttemptLogSchema,
  type VerifiedGenerationCreate,
  verifiedGenerationCreateSchema,
  type VerifiedGenerationDone,
  verifiedGenerationDoneLogSchema,
} from './schemas';

export async function getSandboxStatus(machineId?: string): Promise<SandboxStatus> {
  const query = machineId ? `?${new URLSearchParams({ machineId }).toString()}` : '';
  return apiRequest(`/api/lab/sandbox${query}`, sandboxStatusSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}

export async function startVerification(input: VerificationCreate): Promise<JobRead> {
  const payload = verificationCreateSchema.parse(input);
  return apiRequest('/api/lab/verifications', jobReadSchema, {
    method: 'POST',
    headers: {
      Accept: 'application/json',
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(payload),
  });
}

export async function startVerifiedGeneration(input: VerifiedGenerationCreate): Promise<JobRead> {
  const payload = verifiedGenerationCreateSchema.parse(input);
  return apiRequest('/api/lab/verified-generations', jobReadSchema, {
    method: 'POST',
    headers: {
      Accept: 'application/json',
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(payload),
  });
}

function tryParseJson(line: string): unknown {
  try {
    return JSON.parse(line);
  } catch {
    return null;
  }
}

export interface ParsedVerificationLogs {
  gates: GateOutcome[];
  done: VerificationDone | null;
}

export function parseVerificationLogs(logs: readonly JobLogEvent[]): ParsedVerificationLogs {
  const gates: GateOutcome[] = [];
  let done: VerificationDone | null = null;

  for (const entry of logs) {
    const parsed = tryParseJson(entry.line);
    if (parsed === null) {
      continue;
    }
    const gateMatch = gateOutcomeSchema.safeParse(parsed);
    if (gateMatch.success) {
      gates.push(gateMatch.data);
      continue;
    }
    const doneMatch = verificationDoneLogSchema.safeParse(parsed);
    if (doneMatch.success) {
      done = doneMatch.data.done;
    }
  }

  return { gates, done };
}

export interface ParsedVerifiedGenerationLogs {
  attempts: VerifiedGenerationAttempt[];
  done: VerifiedGenerationDone | null;
}

export function parseVerifiedGenerationLogs(
  logs: readonly JobLogEvent[],
): ParsedVerifiedGenerationLogs {
  const attempts: VerifiedGenerationAttempt[] = [];
  let done: VerifiedGenerationDone | null = null;

  for (const entry of logs) {
    const parsed = tryParseJson(entry.line);
    if (parsed === null) {
      continue;
    }
    const attemptMatch = verifiedGenerationAttemptLogSchema.safeParse(parsed);
    if (attemptMatch.success) {
      attempts.push(attemptMatch.data);
      continue;
    }
    const doneMatch = verifiedGenerationDoneLogSchema.safeParse(parsed);
    if (doneMatch.success) {
      done = doneMatch.data.done;
    }
  }

  return { attempts, done };
}
