import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { getHfTokenStatus } from '@/features/auth/api';
import { getModelDownload, startModelDownload } from '@/features/downloads/api';
import type { ModelDownloadCreate, ModelDownloadRead } from '@/features/downloads/schemas';
import {
  cancelJob,
  jobDoneEventSchema,
  jobErrorEventSchema,
  jobLogEventSchema,
  jobStatusEventSchema,
  type JobStatus,
  openJobStream,
  parseJobEventPayload,
} from '@/features/jobs/api';
import { ApiError } from '@/lib/http';
import { mapErrorCodeMessage, useT } from '@/lib/i18n';
import { mapSetupErrorMessage } from '../format';

export type DownloadPhase =
  | 'idle'
  | 'starting'
  | 'streaming'
  | 'succeeded'
  | 'cancelled'
  | 'error';

export interface DownloadLogEntry {
  seq: number;
  line: string;
}

type DownloadErrorSource =
  | { kind: 'none' }
  | { kind: 'invalid_done' }
  | { kind: 'stream_connection_lost' }
  | { kind: 'stream_code'; code: string | null }
  | { kind: 'missing_folder' }
  | { kind: 'gated_check_error' }
  | { kind: 'start_api'; error: unknown }
  | { kind: 'cancel_api'; error: unknown };

export interface StartDownloadOptions {
  isGated?: boolean;
}

export interface UseModelDownloadResult {
  phase: DownloadPhase;
  jobId: string | null;
  status: JobStatus | null;
  progress: number;
  bytesPerSecond: number | null;
  etaSeconds: number | null;
  message: string | null;
  logs: DownloadLogEntry[];
  errorMessage: string | null;
  errorCode: string | null;
  gatedTokenMissing: boolean;
  downloadResult: ModelDownloadRead | null;
  isCancelling: boolean;
  startDownload: (request: ModelDownloadCreate, options?: StartDownloadOptions) => Promise<void>;
  cancelDownload: () => Promise<void>;
  resetDownload: () => void;
}

function extractEventData(event: Event): string | null {
  if ('data' in event) {
    const candidate: unknown = Reflect.get(event, 'data');
    return typeof candidate === 'string' ? candidate : null;
  }
  return null;
}

export function useModelDownload(): UseModelDownloadResult {
  const navigate = useNavigate();
  const t = useT();

  const [phase, setPhase] = useState<DownloadPhase>('idle');
  const [jobId, setJobId] = useState<string | null>(null);
  const [status, setStatus] = useState<JobStatus | null>(null);
  const [progress, setProgress] = useState<number>(0);
  const [bytesPerSecond, setBytesPerSecond] = useState<number | null>(null);
  const [etaSeconds, setEtaSeconds] = useState<number | null>(null);
  const [messageKind, setMessageKind] = useState<'none' | 'starting' | 'cancelling' | 'server'>('none');
  const [serverMessage, setServerMessage] = useState<string | null>(null);
  const [logs, setLogs] = useState<DownloadLogEntry[]>([]);
  const [errorSource, setErrorSource] = useState<DownloadErrorSource>({ kind: 'none' });
  const [errorCode, setErrorCode] = useState<string | null>(null);
  const [gatedTokenMissing, setGatedTokenMissing] = useState<boolean>(false);
  const [downloadResult, setDownloadResult] = useState<ModelDownloadRead | null>(null);
  const [isCancelling, setIsCancelling] = useState<boolean>(false);

  const activeSourceRef = useRef<EventSource | null>(null);

  const closeActiveSource = useCallback(() => {
    if (activeSourceRef.current) {
      activeSourceRef.current.close();
      activeSourceRef.current = null;
    }
  }, []);

  useEffect(() => {
    return () => {
      closeActiveSource();
    };
  }, [closeActiveSource]);

  useEffect(() => {
    if (!jobId) {
      closeActiveSource();
      return;
    }

    let closedByTerminalEvent = false;
    const source = openJobStream(jobId);
    activeSourceRef.current = source;

    const closeStream = () => {
      closedByTerminalEvent = true;
      source.close();
      if (activeSourceRef.current === source) {
        activeSourceRef.current = null;
      }
    };

    const handleStatus = (event: Event) => {
      const raw = extractEventData(event);
      if (closedByTerminalEvent || raw === null) {
        return;
      }
      const payload = parseJobEventPayload(raw, jobStatusEventSchema);
      if (!payload) {
        return;
      }
      setStatus(payload.status);
      setProgress(payload.progress);
      setBytesPerSecond(payload.bytesPerSecond ?? null);
      setEtaSeconds(payload.etaSeconds ?? null);
      setMessageKind('server');
      setServerMessage(payload.message);
    };

    const handleLog = (event: Event) => {
      const raw = extractEventData(event);
      if (closedByTerminalEvent || raw === null) {
        return;
      }
      const payload = parseJobEventPayload(raw, jobLogEventSchema);
      if (!payload) {
        return;
      }
      setLogs((prev) => {
        if (prev.some((entry) => entry.seq === payload.seq)) {
          return prev;
        }
        return [...prev, payload];
      });
    };

    const handleDone = (event: Event) => {
      const raw = extractEventData(event);
      if (closedByTerminalEvent || raw === null) {
        return;
      }
      const payload = parseJobEventPayload(raw, jobDoneEventSchema);
      closeStream();

      if (!payload) {
        setPhase('error');
        setStatus('failed');
        setErrorSource({ kind: 'invalid_done' });
        return;
      }

      setStatus('succeeded');
      setProgress(100);
      setBytesPerSecond(null);
      setEtaSeconds(null);
      setMessageKind('server');
      setServerMessage(payload.message);
      setPhase('succeeded');

      void getModelDownload(jobId)
        .then((record) => {
          setDownloadResult(record);
        })
        .catch((error: unknown) => {
          if (error instanceof ApiError && error.status === 401) {
            navigate('/login', { replace: true });
          }
        });
    };

    const handleError = (event: Event) => {
      if (closedByTerminalEvent) {
        return;
      }
      const raw = extractEventData(event);
      closeStream();
      setBytesPerSecond(null);
      setEtaSeconds(null);

      if (raw !== null && raw.length > 0) {
        const payload = parseJobEventPayload(raw, jobErrorEventSchema);
        if (payload?.code === 'job_cancelled') {
          setPhase('cancelled');
          setStatus('cancelled');
          setErrorCode('job_cancelled');
          setErrorSource({ kind: 'stream_code', code: 'job_cancelled' });
          return;
        }

        setPhase('error');
        setStatus('failed');
        setErrorCode(payload?.code ?? null);
        setErrorSource({ kind: 'stream_code', code: payload?.code ?? null });
        return;
      }

      setPhase('error');
      setStatus('failed');
      setErrorCode(null);
      setErrorSource({ kind: 'stream_connection_lost' });
    };

    source.addEventListener('status', handleStatus);
    source.addEventListener('log', handleLog);
    source.addEventListener('done', handleDone);
    source.addEventListener('error', handleError);

    return () => {
      closedByTerminalEvent = true;
      source.removeEventListener('status', handleStatus);
      source.removeEventListener('log', handleLog);
      source.removeEventListener('done', handleDone);
      source.removeEventListener('error', handleError);
      source.close();
      if (activeSourceRef.current === source) {
        activeSourceRef.current = null;
      }
    };
  }, [jobId, closeActiveSource, navigate]);

  const startDownload = useCallback(
    async (request: ModelDownloadCreate, options?: StartDownloadOptions) => {
      closeActiveSource();
      setPhase('starting');
      setJobId(null);
      setStatus('queued');
      setProgress(0);
      setBytesPerSecond(null);
      setEtaSeconds(null);
      setMessageKind('starting');
      setServerMessage(null);
      setLogs([]);
      setErrorSource({ kind: 'none' });
      setErrorCode(null);
      setGatedTokenMissing(false);
      setDownloadResult(null);
      setIsCancelling(false);

      if (options?.isGated) {
        try {
          const tokenStatus = await getHfTokenStatus();
          if (!tokenStatus.isSet) {
            setPhase('idle');
            setStatus(null);
            setMessageKind('none');
            setGatedTokenMissing(true);
            return;
          }
        } catch (error) {
          if (error instanceof ApiError && error.status === 401) {
            navigate('/login', { replace: true });
            return;
          }
          setPhase('error');
          setStatus('failed');
          setErrorSource({ kind: 'gated_check_error' });
          return;
        }
      }

      try {
        const job = await startModelDownload(request);
        setJobId(job.id);
        setStatus(job.status);
        setProgress(job.progress);
        setMessageKind('server');
        setServerMessage(job.message);
        setPhase('streaming');
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) {
          navigate('/login', { replace: true });
          return;
        }
        setPhase('error');
        setStatus('failed');
        setErrorCode(error instanceof ApiError ? error.code : null);
        const isMissingFolder =
          request.kind === 'folder' &&
          error instanceof ApiError &&
          error.code === 'weight_file_not_found';
        setErrorSource(isMissingFolder ? { kind: 'missing_folder' } : { kind: 'start_api', error });
      }
    },
    [closeActiveSource, navigate],
  );

  const cancelDownload = useCallback(async () => {
    if (!jobId) {
      return;
    }
    setIsCancelling(true);
    try {
      const updated = await cancelJob(jobId);
      setStatus(updated.status);
      setMessageKind('cancelling');
      setServerMessage(null);
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        navigate('/login', { replace: true });
        return;
      }
      setErrorSource({ kind: 'cancel_api', error });
    } finally {
      setIsCancelling(false);
    }
  }, [jobId, navigate]);

  const resetDownload = useCallback(() => {
    closeActiveSource();
    setPhase('idle');
    setJobId(null);
    setStatus(null);
    setProgress(0);
    setBytesPerSecond(null);
    setEtaSeconds(null);
    setMessageKind('none');
    setServerMessage(null);
    setLogs([]);
    setErrorSource({ kind: 'none' });
    setErrorCode(null);
    setGatedTokenMissing(false);
    setDownloadResult(null);
    setIsCancelling(false);
  }, [closeActiveSource]);

  const message =
    messageKind === 'starting'
      ? t.setup.download.startingMessage
      : messageKind === 'cancelling'
        ? t.setup.download.cancellingMessage
        : messageKind === 'server'
          ? serverMessage
          : null;

  let errorMessage: string | null = null;
  switch (errorSource.kind) {
    case 'invalid_done':
      errorMessage = t.setup.download.invalidDoneEvent;
      break;
    case 'stream_connection_lost':
      errorMessage = t.setup.download.streamConnectionLost;
      break;
    case 'stream_code':
      errorMessage = mapErrorCodeMessage(
        errorSource.code,
        t,
        t.setup.download.streamFailedFallback,
      );
      break;
    case 'missing_folder':
      errorMessage = t.setup.download.folderNotFoundError;
      break;
    case 'gated_check_error':
      errorMessage = t.setup.download.gatedTokenCheckError;
      break;
    case 'start_api':
      errorMessage = mapSetupErrorMessage(
        errorSource.error,
        t.setup.download.startFailedFallback,
        t,
      );
      break;
    case 'cancel_api':
      errorMessage = mapSetupErrorMessage(
        errorSource.error,
        t.setup.download.cancelFailedFallback,
        t,
      );
      break;
    case 'none':
      errorMessage = null;
      break;
  }

  return {
    phase,
    jobId,
    status,
    progress,
    bytesPerSecond,
    etaSeconds,
    message,
    logs,
    errorMessage,
    errorCode,
    gatedTokenMissing,
    downloadResult,
    isCancelling,
    startDownload,
    cancelDownload,
    resetDownload,
  };
}
