import { useCallback, useEffect, useRef, useState } from 'react';
import { useT } from '@/lib/i18n';

export const COLAB_TOAST_ERROR_CODES = new Set([
  'colab_unavailable',
  'colab_quota_error',
  'colab_auth_error',
  'colab_not_found',
]);

export interface ColabErrorNotification {
  code: string;
  message: string;
}

export interface UseColabErrorNotificationInput {
  submitErrorCode?: string | null;
  submitAttempt?: number;
  streamErrorCode?: string | null;
  runErrorCode?: string | null;
  jobId?: string | null;
  runId?: string | null;
}

export interface UseColabErrorNotificationResult {
  notification: ColabErrorNotification | null;
  dismiss: () => void;
}

export function useColabErrorNotification({
  submitErrorCode = null,
  submitAttempt = 0,
  streamErrorCode = null,
  runErrorCode = null,
  jobId = null,
  runId = null,
}: UseColabErrorNotificationInput): UseColabErrorNotificationResult {
  const t = useT();
  const [active, setActive] = useState<{ key: string; code: string } | null>(null);
  const seenKeysRef = useRef<Set<string>>(new Set());

  useEffect(() => {
    if (submitErrorCode && COLAB_TOAST_ERROR_CODES.has(submitErrorCode)) {
      const key = `submit:${submitAttempt}:${submitErrorCode}`;
      if (!seenKeysRef.current.has(key)) {
        seenKeysRef.current.add(key);
        setActive({ key, code: submitErrorCode });
      }
    }
  }, [submitErrorCode, submitAttempt]);

  useEffect(() => {
    const code =
      streamErrorCode && COLAB_TOAST_ERROR_CODES.has(streamErrorCode)
        ? streamErrorCode
        : runErrorCode && COLAB_TOAST_ERROR_CODES.has(runErrorCode)
          ? runErrorCode
          : null;
    if (!code) {
      return;
    }
    const targetId = jobId ?? runId ?? 'active';
    const key = `run:${targetId}:${code}`;
    if (!seenKeysRef.current.has(key)) {
      seenKeysRef.current.add(key);
      setActive({ key, code });
    }
  }, [streamErrorCode, runErrorCode, jobId, runId]);

  const dismiss = useCallback(() => {
    setActive(null);
  }, []);

  if (!active) {
    return { notification: null, dismiss };
  }

  const codesMap: Record<string, string> = t.errors.codes;
  const message = Object.prototype.hasOwnProperty.call(codesMap, active.code)
    ? (codesMap[active.code] ?? active.code)
    : active.code;

  return {
    notification: { code: active.code, message },
    dismiss,
  };
}
