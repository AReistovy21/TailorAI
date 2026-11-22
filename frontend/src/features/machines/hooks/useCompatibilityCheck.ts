import { useCallback, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import type { RegisteredEngine } from '@/features/engines/schemas';
import { ApiError } from '@/lib/http';
import { checkCompatibility } from '../api';
import type { Compatibility } from '../schemas';

export type EngineCompatibilityEntry =
  | { status: 'ok'; data: Compatibility }
  | { status: 'error'; message: string };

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
  const [resultsByEngine, setResultsByEngine] = useState<
    Record<string, EngineCompatibilityEntry>
  >({});
  const [isChecking, setIsChecking] = useState(false);
  const [globalError, setGlobalError] = useState<string | null>(null);
  const [lastQuery, setLastQuery] = useState<CompatibilityQueryState | null>(null);

  const clearResults = useCallback(() => {
    setResultsByEngine({});
    setGlobalError(null);
    setLastQuery(null);
  }, []);

  const checkEngines = useCallback(
    async (engines: RegisteredEngine[], query: CompatibilityQueryState) => {
      if (engines.length === 0) {
        setGlobalError('Nessun motore registrato da verificare.');
        setResultsByEngine({});
        return;
      }

      setIsChecking(true);
      setGlobalError(null);

      try {
        const entries = await Promise.all(
          engines.map(async (engine): Promise<[string, EngineCompatibilityEntry]> => {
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
                  return [
                    engine.name,
                    {
                      status: 'error',
                      message: 'Non hai i permessi per verificare la compatibilità.',
                    },
                  ];
                }
                return [engine.name, { status: 'error', message: error.message }];
              }
              return [
                engine.name,
                {
                  status: 'error',
                  message: 'Impossibile verificare la compatibilità per questo motore.',
                },
              ];
            }
          }),
        );

        const nextResults: Record<string, EngineCompatibilityEntry> = {};
        for (const [name, entry] of entries) {
          nextResults[name] = entry;
        }
        setResultsByEngine(nextResults);
        setLastQuery(query);
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) {
          navigate('/login', { replace: true });
          return;
        }
        setGlobalError('Errore durante la verifica della compatibilità.');
      } finally {
        setIsChecking(false);
      }
    },
    [navigate],
  );

  return {
    resultsByEngine,
    isChecking,
    globalError,
    lastQuery,
    checkEngines,
    clearResults,
  };
}
