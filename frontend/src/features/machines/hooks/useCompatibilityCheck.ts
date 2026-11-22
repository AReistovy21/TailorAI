import { useCallback, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import type { RegisteredEngine } from '@/features/engines/schemas';
import { ApiError } from '@/lib/http';
import { mapDomainErrorMessage, useT } from '@/lib/i18n';
import { checkCompatibility } from '../api';
import type { Compatibility } from '../schemas';

export type EngineCompatibilityEntry =
  | { status: 'ok'; data: Compatibility }
  | { status: 'error'; message: string };

type RawEngineCompatibilityEntry =
  | { status: 'ok'; data: Compatibility }
  | { status: 'error'; error: unknown; forbidden: boolean };

export interface CompatibilityQueryState {
  weightFile: string;
  gpuArch?: string;
}

export interface UseCompatibilityCheckResult {
  resultsByEngine: Record<string, EngineCompatibilityEntry>;
  isChecking: boolean;
  globalError: string | null;
  lastQuery: CompatibilityQueryState | null;
  checkEngines: (
    engines: RegisteredEngine[],
    query: CompatibilityQueryState,
  ) => Promise<void>;
  clearResults: () => void;
}

export function useCompatibilityCheck(): UseCompatibilityCheckResult {
  const navigate = useNavigate();
  const t = useT();
  const [rawResultsByEngine, setRawResultsByEngine] = useState<
    Record<string, RawEngineCompatibilityEntry>
  >({});
  const [isChecking, setIsChecking] = useState(false);
  const [globalErrorKind, setGlobalErrorKind] = useState<'none' | 'no_engines' | 'check_error'>(
    'none',
  );
  const [lastQuery, setLastQuery] = useState<CompatibilityQueryState | null>(null);

  const clearResults = useCallback(() => {
    setRawResultsByEngine({});
    setGlobalErrorKind('none');
    setLastQuery(null);
  }, []);

  const checkEngines = useCallback(
    async (engines: RegisteredEngine[], query: CompatibilityQueryState) => {
      if (engines.length === 0) {
        setGlobalErrorKind('no_engines');
        setRawResultsByEngine({});
        return;
      }

      setIsChecking(true);
      setGlobalErrorKind('none');

      try {
        const entries = await Promise.all(
          engines.map(async (engine): Promise<[string, RawEngineCompatibilityEntry]> => {
            try {
              const data = await checkCompatibility({
                engine: engine.name,
                weightFile: query.weightFile,
                gpuArch: query.gpuArch,
              });
              return [engine.name, { status: 'ok', data }];
            } catch (error) {
              if (error instanceof ApiError) {
                if (error.status === 401) {
                  throw error;
                }
                if (error.status === 403) {
                  return [engine.name, { status: 'error', error, forbidden: true }];
                }
                return [engine.name, { status: 'error', error, forbidden: false }];
              }
              return [engine.name, { status: 'error', error, forbidden: false }];
            }
          }),
        );

        const nextResults: Record<string, RawEngineCompatibilityEntry> = {};
        for (const [name, entry] of entries) {
          nextResults[name] = entry;
        }
        setRawResultsByEngine(nextResults);
        setLastQuery(query);
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) {
          navigate('/login', { replace: true });
          return;
        }
        setGlobalErrorKind('check_error');
      } finally {
        setIsChecking(false);
      }
    },
    [navigate],
  );

  const resultsByEngine = useMemo(() => {
    const mapped: Record<string, EngineCompatibilityEntry> = {};
    for (const [name, entry] of Object.entries(rawResultsByEngine)) {
      if (entry.status === 'ok') {
        mapped[name] = entry;
      } else {
        mapped[name] = {
          status: 'error',
          message: entry.forbidden
            ? t.machines.compatCheckForbidden
            : mapDomainErrorMessage(entry.error, t, t.machines.compatCheckEngineError),
        };
      }
    }
    return mapped;
  }, [rawResultsByEngine, t]);

  const globalError =
    globalErrorKind === 'no_engines'
      ? t.machines.compatNoEnginesError
      : globalErrorKind === 'check_error'
        ? t.machines.compatCheckGlobalError
        : null;

  return {
    resultsByEngine,
    isChecking,
    globalError,
    lastQuery,
    checkEngines,
    clearResults,
  };
}
