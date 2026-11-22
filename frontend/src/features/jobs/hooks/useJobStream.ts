import { useEffect, useState } from 'react';
import {
  jobDoneEventSchema,
  jobErrorEventSchema,
  jobStatusEventSchema,
  openJobStream,
  parseJobEventPayload,
  type JobStatus,
} from '@/features/jobs/api';

export interface JobStreamError {
  code: string | null;
  message: string;
}

export interface UseJobStreamResult {
  status: JobStatus | null;
  progress: number;
  message: string | null;
  error: JobStreamError | null;
  isLoading: boolean;
  isComplete: boolean;
  isError: boolean;
  isEmpty: boolean;
}

const GENERIC_CONNECTION_ERROR_IT =
  'Impossibile collegarsi allo stream del job. Verifica i permessi o riprova più tardi.';
const INVALID_EVENT_ERROR_IT = 'Ricevuto un aggiornamento non valido dallo stream del job.';
const GENERIC_JOB_ERROR_IT = "Si è verificato un errore durante l'esecuzione del job.";
// The backend's messages are English: show the Italian text for its code instead.
const JOB_ERROR_MESSAGES_IT: Partial<Record<string, string>> = {
  job_failed: GENERIC_JOB_ERROR_IT,
  job_not_found: 'Il job non esiste più o non è accessibile.',
  job_cancelled: 'Il job è stato annullato.',
};

interface InternalStreamState {
  activeJobId: string | null;
  status: JobStatus | null;
  progress: number;
  message: string | null;
  error: JobStreamError | null;
  isLoading: boolean;
  isComplete: boolean;
}

function createInitialState(jobId: string | null): InternalStreamState {
  return {
    activeJobId: jobId,
    status: null,
    progress: 0,
    message: null,
    error: null,
    isLoading: jobId !== null,
    isComplete: false,
  };
}

function extractEventData(event: Event): string | null {
  if ('data' in event) {
    const candidate: unknown = Reflect.get(event, 'data');
    return typeof candidate === 'string' ? candidate : null;
  }
  return null;
}

export function useJobStream(jobId: string | null | undefined): UseJobStreamResult {
  const normalizedJobId = jobId && jobId.trim().length > 0 ? jobId.trim() : null;
  const [state, setState] = useState<InternalStreamState>(() =>
    createInitialState(normalizedJobId),
  );

  useEffect(() => {
    if (!normalizedJobId) {
      setState(createInitialState(null));
      return;
    }

    setState(createInitialState(normalizedJobId));

    let closedByTerminalEvent = false;
    const source = openJobStream(normalizedJobId);

    const closeStream = () => {
      closedByTerminalEvent = true;
      source.close();
    };

    const handleStatus = (event: Event) => {
      const rawData = extractEventData(event);
      if (closedByTerminalEvent || rawData === null) {
        return;
      }

      const payload = parseJobEventPayload(rawData, jobStatusEventSchema);
      if (!payload) {
        closeStream();
        setState({
          activeJobId: normalizedJobId,
          status: 'failed',
          progress: 0,
          message: null,
          error: { code: null, message: INVALID_EVENT_ERROR_IT },
          isLoading: false,
          isComplete: false,
        });
        return;
      }

      setState({
        activeJobId: normalizedJobId,
        status: payload.status,
        progress: payload.progress,
        message: payload.message,
        error: null,
        isLoading: false,
        isComplete: false,
      });
    };

    const handleDone = (event: Event) => {
      const rawData = extractEventData(event);
      if (closedByTerminalEvent || rawData === null) {
        return;
      }

      const payload = parseJobEventPayload(rawData, jobDoneEventSchema);
      closeStream();

      if (!payload) {
        setState({
          activeJobId: normalizedJobId,
          status: 'failed',
          progress: 0,
          message: null,
          error: { code: null, message: INVALID_EVENT_ERROR_IT },
          isLoading: false,
          isComplete: false,
        });
        return;
      }

      setState({
        activeJobId: normalizedJobId,
        status: payload.status,
        progress: payload.progress,
        message: payload.message,
        error: null,
        isLoading: false,
        isComplete: true,
      });
    };

    const handleError = (event: Event) => {
      if (closedByTerminalEvent) {
        return;
      }

      const rawData = extractEventData(event);
      // Server-sent 'error' SSE event carries JSON data; connection failures (401/403/404) do not.
      if (rawData !== null && rawData.length > 0) {
        const payload = parseJobEventPayload(rawData, jobErrorEventSchema);
        closeStream();

        setState((prev) => ({
          activeJobId: normalizedJobId,
          status: payload?.code === 'job_cancelled' ? 'cancelled' : 'failed',
          progress: prev.activeJobId === normalizedJobId ? prev.progress : 0,
          message: null,
          error: {
            code: payload ? payload.code : null,
            message: (payload && JOB_ERROR_MESSAGES_IT[payload.code]) ?? GENERIC_JOB_ERROR_IT,
          },
          isLoading: false,
          isComplete: false,
        }));
        return;
      }

      // Close immediately to prevent EventSource from auto-reconnecting forever on 401/403/404.
      closeStream();
      setState((prev) => ({
        activeJobId: normalizedJobId,
        status: 'failed',
        progress: prev.activeJobId === normalizedJobId ? prev.progress : 0,
        message: null,
        error: {
          code: null,
          message: GENERIC_CONNECTION_ERROR_IT,
        },
        isLoading: false,
        isComplete: false,
      }));
    };

    source.addEventListener('status', handleStatus);
    source.addEventListener('done', handleDone);
    source.addEventListener('error', handleError);

    return () => {
      closedByTerminalEvent = true;
      source.removeEventListener('status', handleStatus);
      source.removeEventListener('done', handleDone);
      source.removeEventListener('error', handleError);
      source.close();
    };
  }, [normalizedJobId]);

  if (!normalizedJobId) {
    return {
      status: null,
      progress: 0,
      message: null,
      error: null,
      isLoading: false,
      isComplete: false,
      isError: false,
      isEmpty: true,
    };
  }

  // Derive loading if jobId changed before effect flushed.
  const isStale = state.activeJobId !== normalizedJobId;
  if (isStale) {
    return {
      status: null,
      progress: 0,
      message: null,
      error: null,
      isLoading: true,
      isComplete: false,
      isError: false,
      isEmpty: false,
    };
  }

  return {
    status: state.status,
    progress: state.progress,
    message: state.message,
    error: state.error,
    isLoading: state.isLoading,
    isComplete: state.isComplete,
    isError: state.error !== null,
    isEmpty: false,
  };
}
