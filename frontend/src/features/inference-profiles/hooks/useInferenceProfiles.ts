import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { listEngines } from '@/features/engines/api';
import type { RegisteredEngine } from '@/features/engines/schemas';
import { ApiError, type ValidationErrorItem } from '@/lib/http';
import { mapDomainErrorMessage, useT } from '@/lib/i18n';
import {
  createInferenceProfile,
  deleteInferenceProfile,
  listInferenceProfiles,
  updateInferenceProfile,
} from '../api';
import type {
  InferenceProfile,
  InferenceProfileCreate,
  InferenceProfileUpdate,
} from '../schemas';

export const PROFILES_PAGE_SIZE = 20;

export type ProfilesLoadStatus = 'loading' | 'ready' | 'error';

export interface ProfilesErrorState {
  code: string | null;
  message: string;
}

export interface ProfileFormErrorState {
  code: string | null;
  message: string;
  serverMessage: string | null;
}

export interface UseInferenceProfilesResult {
  profiles: InferenceProfile[];
  total: number;
  offset: number;
  pageSize: number;
  setOffset: (nextOffset: number) => void;
  engines: RegisteredEngine[];
  status: ProfilesLoadStatus;
  isRefreshing: boolean;
  error: ProfilesErrorState | null;
  actionError: string | null;
  clearActionError: () => void;
  isSaving: boolean;
  isDeleting: boolean;
  formBannerError: ProfileFormErrorState | null;
  nameTakenError: string | null;
  serverValidationErrors: ValidationErrorItem[];
  clearFormErrors: () => void;
  refresh: () => Promise<void>;
  createProfile: (payload: InferenceProfileCreate) => Promise<boolean>;
  patchProfile: (profileId: string, payload: InferenceProfileUpdate) => Promise<boolean>;
  removeProfile: (profileId: string) => Promise<boolean>;
}

const FORM_BANNER_CODES = new Set(['profile_invalid', 'engine_not_found']);

export function useInferenceProfiles(): UseInferenceProfilesResult {
  const navigate = useNavigate();
  const location = useLocation();
  const t = useT();

  const [profiles, setProfiles] = useState<InferenceProfile[]>([]);
  const [total, setTotal] = useState(0);
  const [offset, setOffset] = useState(0);
  const [engines, setEngines] = useState<RegisteredEngine[]>([]);
  const [status, setStatus] = useState<ProfilesLoadStatus>('loading');
  const [isRefreshing, setIsRefreshing] = useState(false);

  const [rawLoadError, setRawLoadError] = useState<{
    hasError: boolean;
    error: unknown;
    forbidden: boolean;
  }>({ hasError: false, error: null, forbidden: false });

  const [rawActionError, setRawActionError] = useState<{
    hasError: boolean;
    error: unknown;
    forbidden: boolean;
    fallbackKind: 'delete' | 'load';
  }>({ hasError: false, error: null, forbidden: false, fallbackKind: 'delete' });

  const [rawFormError, setRawFormError] = useState<{
    hasError: boolean;
    error: unknown;
    forbidden: boolean;
  }>({ hasError: false, error: null, forbidden: false });

  const [hasNameTakenError, setHasNameTakenError] = useState(false);
  const [serverValidationErrors, setServerValidationErrors] = useState<ValidationErrorItem[]>([]);
  const [isSaving, setIsSaving] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);

  const reqIdRef = useRef(0);
  const hasLoadedRef = useRef(false);

  const loadData = useCallback(
    async (targetOffset: number) => {
      const requestId = ++reqIdRef.current;
      if (hasLoadedRef.current) {
        setIsRefreshing(true);
      } else {
        setStatus('loading');
      }
      setRawLoadError({ hasError: false, error: null, forbidden: false });

      try {
        const [profilesRes, enginesRes] = await Promise.all([
          listInferenceProfiles(PROFILES_PAGE_SIZE, targetOffset),
          listEngines(),
        ]);
        if (reqIdRef.current !== requestId) {
          return;
        }
        hasLoadedRef.current = true;
        setProfiles(profilesRes.items);
        setTotal(profilesRes.total);
        setEngines(enginesRes.items);
        setStatus('ready');
        setIsRefreshing(false);
      } catch (error) {
        if (reqIdRef.current !== requestId) {
          return;
        }
        if (error instanceof ApiError && error.status === 401) {
          navigate('/login', { replace: true, state: { from: location } });
          return;
        }
        hasLoadedRef.current = false;
        setIsRefreshing(false);
        setStatus('error');
        setRawLoadError({
          hasError: true,
          error,
          forbidden: error instanceof ApiError && error.status === 403,
        });
      }
    },
    [navigate, location],
  );

  useEffect(() => {
    void loadData(offset);
  }, [offset, loadData]);

  const refresh = useCallback(() => loadData(offset), [loadData, offset]);

  const clearFormErrors = useCallback(() => {
    setRawFormError({ hasError: false, error: null, forbidden: false });
    setHasNameTakenError(false);
    setServerValidationErrors([]);
  }, []);

  const clearActionError = useCallback(() => {
    setRawActionError({ hasError: false, error: null, forbidden: false, fallbackKind: 'delete' });
  }, []);

  const handleSaveError = useCallback(
    (err: unknown) => {
      if (err instanceof ApiError && err.status === 401) {
        navigate('/login', { replace: true, state: { from: location } });
        return;
      }
      if (err instanceof ApiError && err.status === 409 && err.code === 'profile_name_taken') {
        setHasNameTakenError(true);
        return;
      }
      if (
        err instanceof ApiError &&
        err.validationErrors &&
        err.validationErrors.length > 0
      ) {
        setServerValidationErrors(err.validationErrors);
        return;
      }
      if (
        err instanceof ApiError &&
        (FORM_BANNER_CODES.has(err.code) ||
          (err.status === 403 && err.code !== 'csrf_invalid'))
      ) {
        setRawFormError({
          hasError: true,
          error: err,
          forbidden: err.status === 403 && err.code !== 'csrf_invalid',
        });
        return;
      }
      if (err instanceof ApiError && err.status === 404 && err.code === 'profile_not_found') {
        setRawActionError({
          hasError: true,
          error: err,
          forbidden: false,
          fallbackKind: 'load',
        });
        void loadData(offset);
        return;
      }
      hasLoadedRef.current = false;
      setStatus('error');
      setRawLoadError({
        hasError: true,
        error: err,
        forbidden: false,
      });
    },
    [navigate, location, loadData, offset],
  );

  const createProfile = useCallback(
    async (payload: InferenceProfileCreate): Promise<boolean> => {
      setIsSaving(true);
      clearFormErrors();
      clearActionError();
      try {
        await createInferenceProfile(payload);
        if (offset === 0) {
          await loadData(0);
        } else {
          setOffset(0);
        }
        return true;
      } catch (err) {
        handleSaveError(err);
        return false;
      } finally {
        setIsSaving(false);
      }
    },
    [clearFormErrors, clearActionError, offset, loadData, handleSaveError],
  );

  const patchProfile = useCallback(
    async (profileId: string, payload: InferenceProfileUpdate): Promise<boolean> => {
      setIsSaving(true);
      clearFormErrors();
      clearActionError();
      try {
        await updateInferenceProfile(profileId, payload);
        await loadData(offset);
        return true;
      } catch (err) {
        handleSaveError(err);
        return false;
      } finally {
        setIsSaving(false);
      }
    },
    [clearFormErrors, clearActionError, loadData, offset, handleSaveError],
  );

  const removeProfile = useCallback(
    async (profileId: string): Promise<boolean> => {
      setIsDeleting(true);
      clearActionError();
      try {
        await deleteInferenceProfile(profileId);
        const nextOffset = profiles.length <= 1 && offset > 0 ? Math.max(0, offset - PROFILES_PAGE_SIZE) : offset;
        if (nextOffset !== offset) {
          setOffset(nextOffset);
        } else {
          await loadData(offset);
        }
        return true;
      } catch (err) {
        if (err instanceof ApiError && err.status === 401) {
          navigate('/login', { replace: true, state: { from: location } });
          return false;
        }
        if (err instanceof ApiError && err.status === 404 && err.code === 'profile_not_found') {
          setRawActionError({
            hasError: true,
            error: err,
            forbidden: false,
            fallbackKind: 'delete',
          });
          await loadData(offset);
          return false;
        }
        if (err instanceof ApiError && err.status === 403 && err.code !== 'csrf_invalid') {
          setRawActionError({
            hasError: true,
            error: err,
            forbidden: true,
            fallbackKind: 'delete',
          });
          return false;
        }
        hasLoadedRef.current = false;
        setStatus('error');
        setRawLoadError({
          hasError: true,
          error: err,
          forbidden: false,
        });
        return false;
      } finally {
        setIsDeleting(false);
      }
    },
    [clearActionError, profiles.length, offset, loadData, navigate, location],
  );

  const error = useMemo<ProfilesErrorState | null>(() => {
    if (!rawLoadError.hasError) {
      return null;
    }
    if (rawLoadError.forbidden) {
      return { code: 'forbidden', message: t.errors.forbidden };
    }
    const err = rawLoadError.error;
    return {
      code: err instanceof ApiError ? err.code : null,
      message: mapDomainErrorMessage(err, t, t.inferenceProfiles.loadErrorFallback),
    };
  }, [rawLoadError, t]);

  const actionError = useMemo<string | null>(() => {
    if (!rawActionError.hasError) {
      return null;
    }
    if (rawActionError.forbidden) {
      return t.errors.forbidden;
    }
    const fallback =
      rawActionError.fallbackKind === 'delete'
        ? t.inferenceProfiles.deleteErrorFallback
        : t.inferenceProfiles.loadErrorFallback;
    return mapDomainErrorMessage(rawActionError.error, t, fallback);
  }, [rawActionError, t]);

  const formBannerError = useMemo<ProfileFormErrorState | null>(() => {
    if (!rawFormError.hasError) {
      return null;
    }
    if (rawFormError.forbidden) {
      return {
        code: 'forbidden',
        message: t.errors.forbidden,
        serverMessage: null,
      };
    }
    const err = rawFormError.error;
    if (err instanceof ApiError) {
      return {
        code: err.code,
        message: mapDomainErrorMessage(err, t, t.inferenceProfiles.submitErrorFallback),
        serverMessage: err.message,
      };
    }
    return {
      code: null,
      message: t.inferenceProfiles.submitErrorFallback,
      serverMessage: null,
    };
  }, [rawFormError, t]);

  const nameTakenError = useMemo<string | null>(() => {
    return hasNameTakenError ? t.errors.codes.profile_name_taken : null;
  }, [hasNameTakenError, t]);

  return {
    profiles,
    total,
    offset,
    pageSize: PROFILES_PAGE_SIZE,
    setOffset,
    engines,
    status,
    isRefreshing,
    error,
    actionError,
    clearActionError,
    isSaving,
    isDeleting,
    formBannerError,
    nameTakenError,
    serverValidationErrors,
    clearFormErrors,
    refresh,
    createProfile,
    patchProfile,
    removeProfile,
  };
}
