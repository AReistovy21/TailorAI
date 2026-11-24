import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  deleteHfToken,
  getHfTokenStatus,
  putHfToken,
} from '@/features/auth/api';
import { ApiError } from '@/lib/http';

export type HfTokenLoadStatus = 'loading' | 'ready' | 'error';

export type HfTokenErrorCode =
  | 'invalid_hf_token'
  | 'hf_token_unavailable'
  | 'hub_unavailable'
  | 'forbidden'
  | 'rate_limited'
  | 'unknown'
  | null;

export interface UseHfTokenResult {
  loadStatus: HfTokenLoadStatus;
  isSet: boolean;
  isReplacing: boolean;
  isSaving: boolean;
  isRemoving: boolean;
  errorCode: HfTokenErrorCode;
  validationMessage: string | null;
  startReplacing: () => void;
  cancelReplacing: () => void;
  reloadStatus: () => Promise<void>;
  saveToken: (token: string) => Promise<boolean>;
  removeToken: () => Promise<void>;
  clearError: () => void;
}

function mapTokenMutationErrorCode(error: unknown): Exclude<HfTokenErrorCode, null> {
  if (error instanceof ApiError) {
    if (
      error.code === 'invalid_hf_token' ||
      error.code === 'hf_token_unavailable' ||
      error.code === 'hub_unavailable'
    ) {
      return error.code;
    }
    if (error.status === 429) {
      return 'rate_limited';
    }
    if (error.status === 403) {
      return 'forbidden';
    }
  }
  return 'unknown';
}

export function useHfToken(): UseHfTokenResult {
  const navigate = useNavigate();
  const [loadStatus, setLoadStatus] = useState<HfTokenLoadStatus>('loading');
  const [isSet, setIsSet] = useState(false);
  const [isReplacing, setIsReplacing] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [isRemoving, setIsRemoving] = useState(false);
  const [errorCode, setErrorCode] = useState<HfTokenErrorCode>(null);
  const [validationMessage, setValidationMessage] = useState<string | null>(null);

  const reloadStatus = useCallback(async () => {
    setLoadStatus('loading');
    setErrorCode(null);
    try {
      const result = await getHfTokenStatus();
      setIsSet(result.isSet);
      setIsReplacing(false);
      setLoadStatus('ready');
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        navigate('/login', { replace: true });
        return;
      }
      setLoadStatus('error');
      setErrorCode(mapTokenMutationErrorCode(error));
    }
  }, [navigate]);

  useEffect(() => {
    void reloadStatus();
  }, [reloadStatus]);

  const startReplacing = useCallback(() => {
    setIsReplacing(true);
    setErrorCode(null);
    setValidationMessage(null);
  }, []);

  const cancelReplacing = useCallback(() => {
    setIsReplacing(false);
    setErrorCode(null);
    setValidationMessage(null);
  }, []);

  const clearError = useCallback(() => {
    setErrorCode(null);
    setValidationMessage(null);
  }, []);

  const saveToken = useCallback(
    async (token: string): Promise<boolean> => {
      setIsSaving(true);
      setErrorCode(null);
      setValidationMessage(null);
      try {
        const result = await putHfToken({ token });
        setIsSet(result.isSet);
        setIsReplacing(false);
        return true;
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) {
          navigate('/login', { replace: true });
          return false;
        }
        if (
          error instanceof ApiError &&
          error.status === 422 &&
          error.validationErrors &&
          error.validationErrors.length > 0
        ) {
          setValidationMessage(error.validationErrors[0]?.msg ?? null);
          return false;
        }
        setErrorCode(mapTokenMutationErrorCode(error));
        return false;
      } finally {
        setIsSaving(false);
      }
    },
    [navigate],
  );

  const removeToken = useCallback(async (): Promise<void> => {
    setIsRemoving(true);
    setErrorCode(null);
    setValidationMessage(null);
    try {
      await deleteHfToken();
      setIsSet(false);
      setIsReplacing(false);
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        navigate('/login', { replace: true });
        return;
      }
      setErrorCode(mapTokenMutationErrorCode(error));
    } finally {
      setIsRemoving(false);
    }
  }, [navigate]);

  return {
    loadStatus,
    isSet,
    isReplacing,
    isSaving,
    isRemoving,
    errorCode,
    validationMessage,
    startReplacing,
    cancelReplacing,
    reloadStatus,
    saveToken,
    removeToken,
    clearError,
  };
}
