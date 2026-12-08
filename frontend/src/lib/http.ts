import { z } from 'zod';

export const CSRF_SESSION_ERROR_MESSAGE = 'Sessione non valida, ricarica la pagina';

const CSRF_ENDPOINT = '/api/auth/csrf';
const MUTATING_METHODS = new Set(['POST', 'PUT', 'PATCH', 'DELETE']);

const csrfTokenReadSchema = z.object({
  csrfToken: z.string().min(1),
});

export const domainErrorSchema = z.object({
  detail: z.object({
    code: z.string(),
    message: z.string(),
    attemptsRemaining: z.number().int().min(0).optional(),
  }),
});

export const validationErrorItemSchema = z.object({
  loc: z.array(z.union([z.string(), z.number()])),
  msg: z.string(),
});

export const validationErrorSchema = z.object({
  detail: z.array(validationErrorItemSchema),
});

export type ValidationErrorItem = z.infer<typeof validationErrorItemSchema>;

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly validationErrors?: ValidationErrorItem[];
  readonly retryAfterSeconds?: number;
  readonly attemptsRemaining?: number;

  constructor(params: {
    status: number;
    code: string;
    message: string;
    validationErrors?: ValidationErrorItem[];
    retryAfterSeconds?: number;
    attemptsRemaining?: number;
  }) {
    super(params.message);
    this.name = 'ApiError';
    this.status = params.status;
    this.code = params.code;
    this.validationErrors = params.validationErrors;
    this.retryAfterSeconds = params.retryAfterSeconds;
    this.attemptsRemaining = params.attemptsRemaining;
  }
}

// Kept strictly in memory; never persisted to localStorage or sessionStorage.
let csrfToken: string | null = null;
let inFlightCsrfPromise: Promise<string> | null = null;

export function getCsrfToken(): string | null {
  return csrfToken;
}

export function clearCsrfToken(): void {
  csrfToken = null;
}

async function safeReadJson(response: Response): Promise<unknown> {
  try {
    return await response.clone().json();
  } catch {
    // Non-JSON responses (e.g. proxy 502 HTML) fall back to generic status handling.
    return null;
  }
}

async function isCsrfInvalidResponse(response: Response): Promise<boolean> {
  if (response.status !== 403) {
    return false;
  }
  const body = await safeReadJson(response);
  const parsed = domainErrorSchema.safeParse(body);
  return parsed.success && parsed.data.detail.code === 'csrf_invalid';
}

function parseRetryAfterSeconds(response: Response): number | undefined {
  const raw = response.headers.get('Retry-After');
  if (raw === null) {
    return undefined;
  }
  const parsed = Number.parseInt(raw, 10);
  return Number.isFinite(parsed) && parsed > 0 ? parsed : undefined;
}

export async function parseErrorResponse(response: Response): Promise<ApiError> {
  const body = await safeReadJson(response);
  const retryAfterSeconds = parseRetryAfterSeconds(response);

  const domainParsed = domainErrorSchema.safeParse(body);
  if (domainParsed.success) {
    return new ApiError({
      status: response.status,
      code: domainParsed.data.detail.code,
      message: domainParsed.data.detail.message,
      retryAfterSeconds,
      attemptsRemaining: domainParsed.data.detail.attemptsRemaining,
    });
  }

  const validationParsed = validationErrorSchema.safeParse(body);
  if (validationParsed.success) {
    return new ApiError({
      status: response.status,
      code: 'validation_error',
      message: 'Controlla i campi inseriti e riprova.',
      validationErrors: validationParsed.data.detail,
    });
  }

  return new ApiError({
    status: response.status,
    code: 'http_error',
    message: `Errore di rete (${response.status}).`,
  });
}

/**
 * Fetches a fresh CSRF token from GET /api/auth/csrf with credentials included
 * and stores it in memory. Concurrent callers share the same in-flight request.
 */
export async function refreshCsrfToken(): Promise<string> {
  if (inFlightCsrfPromise) {
    return inFlightCsrfPromise;
  }

  inFlightCsrfPromise = (async () => {
    const response = await fetch(CSRF_ENDPOINT, {
      method: 'GET',
      credentials: 'include',
      headers: { Accept: 'application/json' },
    });

    if (!response.ok) {
      csrfToken = null;
      throw await parseErrorResponse(response);
    }

    const body = await safeReadJson(response);
    const parsed = csrfTokenReadSchema.safeParse(body);
    if (!parsed.success) {
      csrfToken = null;
      throw new ApiError({
        status: response.status,
        code: 'invalid_csrf_payload',
        message: CSRF_SESSION_ERROR_MESSAGE,
      });
    }

    csrfToken = parsed.data.csrfToken;
    return csrfToken;
  })();

  try {
    return await inFlightCsrfPromise;
  } finally {
    inFlightCsrfPromise = null;
  }
}

function buildRequestInit(init: RequestInit | undefined, token: string | null): RequestInit {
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

/**
 * Shared HTTP client.
 * Sends credentials on every request and X-CSRF-Token on POST/PUT/PATCH/DELETE.
 * Retries once on 403 csrf_invalid after refreshing the CSRF token.
 */
export async function apiFetch(input: string, init?: RequestInit): Promise<Response> {
  const method = (init?.method ?? 'GET').toUpperCase();
  const isMutating = MUTATING_METHODS.has(method);

  let token = csrfToken;
  if (isMutating && token === null) {
    try {
      token = await refreshCsrfToken();
    } catch {
      throw new ApiError({
        status: 403,
        code: 'csrf_invalid',
        message: CSRF_SESSION_ERROR_MESSAGE,
      });
    }
  }

  const firstResponse = await fetch(input, buildRequestInit(init, token));

  if (!(await isCsrfInvalidResponse(firstResponse))) {
    return firstResponse;
  }

  let freshToken: string;
  try {
    freshToken = await refreshCsrfToken();
  } catch {
    throw new ApiError({
      status: 403,
      code: 'csrf_invalid',
      message: CSRF_SESSION_ERROR_MESSAGE,
    });
  }

  const retryResponse = await fetch(input, buildRequestInit(init, freshToken));

  if (await isCsrfInvalidResponse(retryResponse)) {
    throw new ApiError({
      status: 403,
      code: 'csrf_invalid',
      message: CSRF_SESSION_ERROR_MESSAGE,
    });
  }

  return retryResponse;
}

export async function apiRequest<T>(
  input: string,
  schema: z.ZodType<T, z.ZodTypeDef, unknown>,
  init?: RequestInit,
): Promise<T> {
  const response = await apiFetch(input, init);
  if (!response.ok) {
    throw await parseErrorResponse(response);
  }
  const body = await safeReadJson(response);
  return schema.parse(body);
}

export async function apiRequestVoid(input: string, init?: RequestInit): Promise<void> {
  const response = await apiFetch(input, init);
  if (!response.ok) {
    throw await parseErrorResponse(response);
  }
}
