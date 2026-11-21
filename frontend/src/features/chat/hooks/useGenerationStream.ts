import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { cancelJob, openJobStream, parseJobEventPayload } from '@/features/jobs/api';
import { ApiError, type ValidationErrorItem } from '@/lib/http';
import { startGeneration } from '../api';
import { mapChatErrorMessage, mapStreamErrorMessage } from '../format';
import {
  type GenerationCreateInput,
  type GenerationMeasurement,
  type JobStatus,
  generationDoneLineSchema,
  generationTokenLineSchema,
  jobStreamDoneEventSchema,
  jobStreamErrorEventSchema,
  jobStreamLogEventSchema,
  jobStreamStatusEventSchema,
} from '../schemas';

export type GenerationPhase =
  | 'idle'
  | 'starting'
  | 'streaming'
  | 'succeeded'
  | 'cancelled'
  | 'error';

export interface UseGenerationStreamResult {
  phase: GenerationPhase;
  jobId: string | null;
  jobStatus: JobStatus | null;
  progress: number;
  statusMessage: string | null;
  replyText: string;
  measurement: GenerationMeasurement | null;
  errorMessage: string | null;
  validationErrors: ValidationErrorItem[];
  isCancelling: boolean;
  start: (input: GenerationCreateInput) => Promise<void>;
  cancel: () => Promise<void>;
  reset: () => void;
}

function extractEventData(event: Event): string | null {
  if ('data' in event) {
    const candidate: unknown = Reflect.get(event, 'data');
    return typeof candidate === 'string' ? candidate : null;
  }
  return null;
}

export function useGenerationStream(): UseGenerationStreamResult {
  const navigate = useNavigate();

  const [phase, setPhase] = useState<GenerationPhase>('idle');
  const [jobId, setJobId] = useState<string | null>(null);
  const [jobStatus, setJobStatus] = useState<JobStatus | null>(null);
  const [progress, setProgress] = useState<number>(0);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [replyText, setReplyText] = useState<string>('');
  const [measurement, setMeasurement] = useState<GenerationMeasurement | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [validationErrors, setValidationErrors] = useState<ValidationErrorItem[]>([]);
  const [isCancelling, setIsCancelling] = useState<boolean>(false);

  const activeSourceRef = useRef<EventSource | null>(null);
  const seenSeqsRef = useRef<Set<number>>(new Set());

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

    seenSeqsRef.current = new Set();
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
      setJobStatus(payload.status);
      setProgress(payload.progress);
      setStatusMessage(payload.message);
    };

    const handleLog = (event: Event) => {
      const raw = extractEventData(event);
      if (closedByTerminalEvent || raw === null) {
        return;
      }
      const payload = parseJobEventPayload(raw, jobStreamLogEventSchema);
      if (!payload || seenSeqsRef.current.has(payload.seq)) {
        return;
      }
      seenSeqsRef.current.add(payload.seq);

      const tokenLine = parseJobEventPayload(payload.line, generationTokenLineSchema);
      if (tokenLine) {
        setReplyText((prev) => prev + tokenLine.text);
        return;
      }

      const doneLine = parseJobEventPayload(payload.line, generationDoneLineSchema);
      if (doneLine) {
        setMeasurement(doneLine.done);
      }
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
        setJobStatus('failed');
        setErrorMessage('Ricevuto un evento di completamento non valido.');
        return;
      }

      setPhase('succeeded');
      setJobStatus('succeeded');
      setProgress(100);
      setStatusMessage(payload.message);
    };

    const handleError = (event: Event) => {
      if (closedByTerminalEvent) {
        return;
      }
      const raw = extractEventData(event);
      closeStream();

      if (raw !== null && raw.length > 0) {
        const payload = parseJobEventPayload(raw, jobStreamErrorEventSchema);
        const code = payload?.code ?? null;
        if (code === 'job_cancelled') {
          setPhase('cancelled');
          setJobStatus('cancelled');
          setErrorMessage(mapStreamErrorMessage('job_cancelled'));
          return;
        }
        setPhase('error');
        setJobStatus('failed');
        setErrorMessage(mapStreamErrorMessage(code));
        return;
      }

      setPhase('error');
      setJobStatus('failed');
      setErrorMessage('Connessione allo stream di generazione interrotta.');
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
  }, [jobId, closeActiveSource]);

  const start = useCallback(
    async (input: GenerationCreateInput) => {
      closeActiveSource();
      setPhase('starting');
      setJobId(null);
      setJobStatus('queued');
      setProgress(0);
      setStatusMessage('Avvio generazione…');
      setReplyText('');
      setMeasurement(null);
      setErrorMessage(null);
      setValidationErrors([]);
      setIsCancelling(false);

      try {
        const job = await startGeneration(input);
        setJobId(job.id);
        setJobStatus(job.status);
        setProgress(job.progress);
        setStatusMessage(job.message);
        setPhase('streaming');
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) {
          navigate('/login', { replace: true });
          return;
        }
        setPhase('error');
        setJobStatus('failed');
        if (error instanceof ApiError && error.validationErrors && error.validationErrors.length > 0) {
          setValidationErrors(error.validationErrors);
          setErrorMessage(null);
          return;
        }
        setErrorMessage(
          mapChatErrorMessage(error, 'Impossibile avviare la generazione della risposta.'),
        );
      }
    },
    [closeActiveSource, navigate],
  );

  const cancel = useCallback(async () => {
    if (!jobId) {
      return;
    }
    setIsCancelling(true);
    try {
      const updated = await cancelJob(jobId);
      setJobStatus(updated.status);
      setStatusMessage('Annullamento richiesto…');
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        navigate('/login', { replace: true });
        return;
      }
      setErrorMessage(mapChatErrorMessage(error, 'Impossibile annullare la generazione.'));
    } finally {
      setIsCancelling(false);
    }
  }, [jobId, navigate]);

  const reset = useCallback(() => {
    closeActiveSource();
    setPhase('idle');
    setJobId(null);
    setJobStatus(null);
    setProgress(0);
    setStatusMessage(null);
    setReplyText('');
    setMeasurement(null);
    setErrorMessage(null);
    setValidationErrors([]);
    setIsCancelling(false);
  }, [closeActiveSource]);

  return {
    phase,
    jobId,
    jobStatus,
    progress,
    statusMessage,
    replyText,
    measurement,
    errorMessage,
    validationErrors,
    isCancelling,
    start,
    cancel,
    reset,
  };
}
