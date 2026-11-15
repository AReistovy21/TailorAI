import { type UserRead, userReadSchema } from '@/features/auth/schemas';
import { suiteRequest } from '@/lib/suite-http';
import {
  type SecurityPolicy,
  securityPolicySchema,
  type TotpSetup,
  totpSetupSchema,
  type TotpStatus,
  totpStatusSchema,
} from './schemas';

export async function getSecurityPolicy(): Promise<SecurityPolicy> {
  return suiteRequest('/api/suite/auth/security/policy', securityPolicySchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}

export async function getTotpStatus(): Promise<TotpStatus> {
  return suiteRequest('/api/suite/auth/2fa/status', totpStatusSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}

export async function setupTotp(): Promise<TotpSetup> {
  return suiteRequest('/api/suite/auth/2fa/setup', totpSetupSchema, {
    method: 'POST',
    headers: { Accept: 'application/json' },
  });
}

export async function verifyTotp(code: string): Promise<TotpStatus> {
  return suiteRequest('/api/suite/auth/2fa/verify', totpStatusSchema, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify({ code }),
  });
}

export async function disableTotp(code: string): Promise<TotpStatus> {
  return suiteRequest('/api/suite/auth/2fa/disable', totpStatusSchema, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify({ code }),
  });
}

export async function loginWithGitHubOAuth(code: string): Promise<UserRead> {
  return suiteRequest('/api/suite/auth/oauth/github', userReadSchema, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify({ code }),
  });
}

export async function loginWithSso(assertionToken: string): Promise<UserRead> {
  return suiteRequest('/api/suite/auth/sso/login', userReadSchema, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify({ assertionToken }),
  });
}
