import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { getModelDownload, startModelDownload } from '@/features/downloads/api';
import type { ModelDownloadCreate, ModelDownloadRead } from '@/features/downloads/schemas';
import { cancelJob, openJobStream, parseJobEventPayload } from '@/features/jobs/api';
import { ApiError } from '@/lib/http';
import { mapSetupErrorMessage } from '../format';
import {
  type DownloadJobStatus,
  jobStreamDoneEventSchema,
  jobStreamErrorEventSchema,
  jobStreamLogEventSchema,
  jobStreamStatusEventSchema,
} from '../schemas';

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

export interface UseModelDownloadResult {
  phase: DownloadPhase;
  jobId: string | null;
  status: DownloadJobStatus | null;
  progress: number;
  message: string | null;
  logs: DownloadLogEntry[];
  errorMessage: string | null;
  errorCode: string | null;
  downloadResult: ModelDownloadRead | null;
  isCancelling: boolean;
  startDownload: (request: ModelDownloadCreate) => Promise<void>;
  cancelDownload: () => Promise<void>;
  resetDownload: () => void;
}

const STREAM_ERROR_MESSAGES_IT: Partial<Record<string, string>> = {
  job_cancelled: 'Download annullato: nessun file parziale è stato conservato.',
  job_failed: 'Il download non è riuscito.',
  hash_mismatch: 'Verifica SHA-256 fallita: il file scaricato è stato eliminato.',
  hub_access_denied:
    'Accesso negato da Hugging Face Hub. Verifica che HF_TOKEN sia configurato sul server.',
  hub_unavailable: 'Connessione a Hugging Face Hub interrotta durante il download.',
  disk_full: 'Spazio su disco insufficiente per completare il download.',
};

const FOLDER_NOT_FOUND_MESSAGE =
  'Il repository non contiene una cartella modello scaricabile: servono config.json e almeno un file .safetensors.';

function extractEventData(event: Event): string | null {
  if ('data' in event) {
    const candidate: unknown = Reflect.get(event, 'data');
    return typeof candidate === 'string' ? candidate : null;
  }
  return null;
}

export function useModelDownload(): UseModelDownloadResult {
  const navigate = useNavigate();

  const [phase, setPhase] = useState<DownloadPhase>('idle');
  const [jobId, setJobId] = useState<string | null>(null);
  const [status, setStatus] = useState<DownloadJobStatus | null>(null);
  const [progress, setProgress] = useState<number>(0);
  const [message, setMessage] = useState<string | null>(null);
  const [logs, setLogs] = useState<DownloadLogEntry[]>([]);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [errorCode, setErrorCode] = useState<string | null>(null);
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
      const payload = parseJobEventPayload(raw, jobStreamStatusEventSchema);
      if (!payload) {
        return;
      }
      setStatus(payload.status);
      setProgress(payload.progress);
      setMessage(payload.message);
    };

    const handleLog = (event: Event) => {
      const raw = extractEventData(event);
      if (closedByTerminalEvent || raw === null) {
        return;
      }
      const payload = parseJobEventPayload(raw, jobStreamLogEventSchema);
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
      const payload = parseJobEventPayload(raw, jobStreamDoneEventSchema);
      closeStream();

      if (!payload) {
        setPhase('error');
        setStatus('failed');
        setErrorMessage('Ricevuto un evento di completamento non valido.');
        return;
      }

      setStatus('succeeded');
      setProgress(100);
      setMessage(payload.message);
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

      if (raw !== null && raw.length > 0) {
        const payload = parseJobEventPayload(raw, jobStreamErrorEventSchema);
        if (payload?.code === 'job_cancelled') {
          setPhase('cancelled');
          setStatus('cancelled');
          setErrorCode('job_cancelled');
          setErrorMessage(STREAM_ERROR_MESSAGES_IT.job_cancelled ?? 'Download annullato.');
          return;
        }

        const mappedMessage =
          (payload && STREAM_ERROR_MESSAGES_IT[payload.code]) ??
          'Si è verificato un errore durante il download del modello.';
        setPhase('error');
        setStatus('failed');
        setErrorCode(payload?.code ?? null);
        setErrorMessage(mappedMessage);
        return;
      }

      setPhase('error');
      setStatus('failed');
      setErrorCode(null);
      setErrorMessage('Connessione allo stream di download interrotta.');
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
    async (request: ModelDownloadCreate) => {
      closeActiveSource();
      setPhase('starting');
      setJobId(null);
      setStatus('queued');
      setProgress(0);
      setMessage('Avvio del download…');
      setLogs([]);
      setErrorMessage(null);
      setErrorCode(null);
      setDownloadResult(null);
      setIsCancelling(false);

      try {
        const job = await startModelDownload(request);
        setJobId(job.id);
        setStatus(job.status);
        setProgress(job.progress);
        setMessage(job.message);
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
        setErrorMessage(
          isMissingFolder
            ? FOLDER_NOT_FOUND_MESSAGE
            : mapSetupErrorMessage(error, 'Impossibile avviare il download del modello.'),
        );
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
      setMessage('Annullamento richiesto…');
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        navigate('/login', { replace: true });
        return;
      }
      setErrorMessage(
        mapSetupErrorMessage(error, 'Impossibile annullare il download.'),
      );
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
    setMessage(null);
    setLogs([]);
    setErrorMessage(null);
    setErrorCode(null);
    setDownloadResult(null);
    setIsCancelling(false);
  }, [closeActiveSource]);

  return {
    phase,
    jobId,
    status,
    progress,
    message,
    logs,
    errorMessage,
    errorCode,
    downloadResult,
    isCancelling,
    startDownload,
    cancelDownload,
    resetDownload,
  };
}
