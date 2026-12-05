import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { ApiError } from '@/lib/http';
import { useLanguage } from '@/lib/i18n';
import { getSandboxStatus } from '../api';
import { getVerificationCopy, mapVerificationErrorMessage } from '../i18n';
import type { SandboxStatus } from '../schemas';

export type SandboxLoadStatus = 'loading' | 'ready' | 'error';

export interface VerificationDomainError {
  code: string | null;
  message: string;
  serverMessage: string | null;
}

export interface UseSandboxStatusResult {
  status: SandboxLoadStatus;
  sandbox: SandboxStatus | null;
  error: VerificationDomainError | null;
  sandboxGatesAllowed: boolean;
  refresh: () => Promise<void>;
}

export function useSandboxStatus(
  machineId: string | undefined,
  enabled = true,
): UseSandboxStatusResult {
  const navigate = useNavigate();
  const location = useLocation();
  const { language } = useLanguage();

  const [status, setStatus] = useState<SandboxLoadStatus>('loading');
  const [sandbox, setSandbox] = useState<SandboxStatus | null>(null);
  const [rawError, setRawError] = useState<{
    hasError: boolean;
    error: unknown;
  }>({ hasError: false, error: null });

  const reqIdRef = useRef(0);

  const refresh = useCallback(async () => {
    if (!enabled) {
      return;
    }
    const requestId = ++reqIdRef.current;
    setStatus('loading');
    setRawError({ hasError: false, error: null });

    try {
      const normalizedMachineId =
        machineId && machineId.trim().length > 0 ? machineId.trim() : undefined;
      const result = await getSandboxStatus(normalizedMachineId);
      if (reqIdRef.current !== requestId) {
        return;
      }
      setSandbox(result);
      setStatus('ready');
    } catch (error) {
      if (reqIdRef.current !== requestId) {
        return;
      }
      if (error instanceof ApiError && error.status === 401) {
        navigate('/login', { replace: true, state: { from: location } });
        return;
      }
      setSandbox(null);
      setRawError({ hasError: true, error });
      setStatus('error');
    }
  }, [enabled, machineId, navigate, location]);

  useEffect(() => {
    if (!enabled) {
      return;
    }
    void refresh();
  }, [enabled, refresh]);

  const error = useMemo<VerificationDomainError | null>(() => {
    if (!rawError.hasError) {
      return null;
    }
    const copy = getVerificationCopy(language);
    const err = rawError.error;
    if (err instanceof ApiError) {
      return {
        code: err.code,
        message: mapVerificationErrorMessage(err, language, copy.sandbox.errorTitle),
        serverMessage: err.code === 'http_error' ? null : err.message,
      };
    }
    return {
      code: null,
      message: copy.sandbox.errorTitle,
      serverMessage: null,
    };
  }, [rawError, language]);

  const sandboxGatesAllowed =
    status === 'ready' && sandbox !== null && sandbox.available && sandbox.rootless;

  return {
    status,
    sandbox,
    error,
    sandboxGatesAllowed,
    refresh,
  };
}
