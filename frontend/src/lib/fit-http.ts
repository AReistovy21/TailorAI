import { z } from 'zod';
import {
  domainErrorSchema,
  parseSuiteErrorResponse,
  SuiteApiError,
} from '@/lib/suite-http';

const FIT_CSRF_ENDPOINT = '/api/fit/auth/csrf';
const MUTATING_METHODS = new Set(['POST', 'PUT', 'PATCH', 'DELETE']);

const csrfTokenReadSchema = z.object({
  csrfToken: z.string().min(1),
});

// Kept strictly in memory; never persisted to localStorage or sessionStorage.
let fitCsrfToken: string | null = null;
let inFlightFitCsrf: Promise<string> | null = null;

export function clearFitCsrfToken(): void {
  fitCsrfToken = null;
}

export async function refreshFitCsrfToken(): Promise<string> {
  if (inFlightFitCsrf) {
    return inFlightFitCsrf;
  }

  inFlightFitCsrf = (async () => {
    const response = await fetch(FIT_CSRF_ENDPOINT, {
      method: 'GET',
      credentials: 'include',
      headers: { Accept: 'application/json' },
    });

    if (!response.ok) {
      fitCsrfToken = null;
      throw await parseSuiteErrorResponse(response);
    }

    const body: unknown = await response.json();
    const parsed = csrfTokenReadSchema.safeParse(body);
    if (!parsed.success) {
      fitCsrfToken = null;
      throw new SuiteApiError({
        status: response.status,
        code: 'invalid_csrf_payload',
        message: 'Sessione non valida, ricarica la pagina',
      });
    }

    fitCsrfToken = parsed.data.csrfToken;
    return fitCsrfToken;
  })();

  try {
    return await inFlightFitCsrf;
  } finally {
    inFlightFitCsrf = null;
  }
}

async function isCsrfInvalid(response: Response): Promise<boolean> {
  if (response.status !== 403) {
    return false;
  }
  try {
    const body: unknown = await response.clone().json();
    const parsed = domainErrorSchema.safeParse(body);
    return parsed.success && parsed.data.detail.code === 'csrf_invalid';
  } catch {
    return false;
  }
}

function buildInit(init: RequestInit | undefined, token: string | null): RequestInit {
  const method = (init?.method ?? 'GET').toUpperCase();
  const headers = new Headers(init?.headers);
  if (MUTATING_METHODS.has(method) && token !== null) {
    headers.set('X-CSRF-Token', token);
  }
  return {
    ...init,
    method,
    credentials: 'include',
    headers,
  };
}

export async function fitFetch(input: string, init?: RequestInit): Promise<Response> {
  const method = (init?.method ?? 'GET').toUpperCase();
  let token = fitCsrfToken;
  if (MUTATING_METHODS.has(method) && token === null) {
    token = await refreshFitCsrfToken();
  }

  const first = await fetch(input, buildInit(init, token));
  if (!(await isCsrfInvalid(first))) {
    return first;
  }

  const fresh = await refreshFitCsrfToken();
  return fetch(input, buildInit(init, fresh));
}

export async function fitRequest<T>(
  input: string,
  schema: z.ZodType<T>,
  init?: RequestInit,
): Promise<T> {
  const response = await fitFetch(input, init);
  if (!response.ok) {
    throw await parseSuiteErrorResponse(response);
  }
  const body: unknown = await response.json();
  return schema.parse(body);
}

export async function fitRequestVoid(input: string, init?: RequestInit): Promise<void> {
  const response = await fitFetch(input, init);
  if (!response.ok) {
    throw await parseSuiteErrorResponse(response);
  }
}
