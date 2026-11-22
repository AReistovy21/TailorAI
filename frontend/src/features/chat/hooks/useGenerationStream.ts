import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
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
import { ApiError, type ValidationErrorItem } from '@/lib/http';
import { useT } from '@/lib/i18n';
import { startGeneration } from '../api';
import { mapChatErrorMessage, mapStreamErrorMessage } from '../format';
import {
  type GenerationCreateInput,
  type GenerationMeasurement,
  generationDoneLineSchema,
  generationTokenLineSchema,
} from '../schemas';

export type GenerationPhase =
  | 'idle'
  | 'starting'
  | 'streaming'
  | 'succeeded'
  | 'cancelled'
  | 'error';

type GenerationErrorSource =
  | { kind: 'none' }
  | { kind: 'invalid_done' }
  | { kind: 'stream_connection_lost' }
  | { kind: 'stream_code'; code: string | null }
  | { kind: 'start_api'; error: unknown }
  | { kind: 'cancel_api'; error: unknown };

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
  const t = useT();

  const [phase, setPhase] = useState<GenerationPhase>('idle');
  const [jobId, setJobId] = useState<string | null>(null);
  const [jobStatus, setJobStatus] = useState<JobStatus | null>(null);
  const [progress, setProgress] = useState<number>(0);
  const [statusMessageKind, setStatusMessageKind] = useState<
    'none' | 'starting' | 'cancelling' | 'server'
  >('none');
  const [serverStatusMessage, setServerStatusMessage] = useState<string | null>(null);
  const [replyText, setReplyText] = useState<string>('');
  const [measurement, setMeasurement] = useState<GenerationMeasurement | null>(null);
  const [errorSource, setErrorSource] = useState<GenerationErrorSource>({ kind: 'none' });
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
      const payload = parseJobEventPayload(raw, jobStatusEventSchema);
      if (!payload) {
        return;
      }
      setJobStatus(payload.status);
      setProgress(payload.progress);
      setStatusMessageKind('server');
      setServerStatusMessage(payload.message);
    };

    const handleLog = (event: Event) => {
      const raw = extractEventData(event);
      if (closedByTerminalEvent || raw === null) {
        return;
      }
      const payload = parseJobEventPayload(raw, jobLogEventSchema);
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
      const payload = parseJobEventPayload(raw, jobDoneEventSchema);
      closeStream();

      if (!payload) {
        setPhase('error');
        setJobStatus('failed');
        setErrorSource({ kind: 'invalid_done' });
        return;
      }

      setPhase('succeeded');
      setJobStatus('succeeded');
      setProgress(100);
      setStatusMessageKind('server');
      setServerStatusMessage(payload.message);
    };

    const handleError = (event: Event) => {
      if (closedByTerminalEvent) {
        return;
      }
      const raw = extractEventData(event);
      closeStream();

      if (raw !== null && raw.length > 0) {
        const payload = parseJobEventPayload(raw, jobErrorEventSchema);
        const code = payload?.code ?? null;
        if (code === 'job_cancelled') {
          setPhase('cancelled');
          setJobStatus('cancelled');
          setErrorSource({ kind: 'stream_code', code: 'job_cancelled' });
          return;
        }
        setPhase('error');
        setJobStatus('failed');
        setErrorSource({ kind: 'stream_code', code });
        return;
      }

      setPhase('error');
      setJobStatus('failed');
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
  }, [jobId, closeActiveSource]);

  const start = useCallback(
    async (input: GenerationCreateInput) => {
      closeActiveSource();
      setPhase('starting');
      setJobId(null);
      setJobStatus('queued');
      setProgress(0);
      setStatusMessageKind('starting');
      setServerStatusMessage(null);
      setReplyText('');
      setMeasurement(null);
      setErrorSource({ kind: 'none' });
      setValidationErrors([]);
      setIsCancelling(false);

      try {
        const job = await startGeneration(input);
        setJobId(job.id);
        setJobStatus(job.status);
        setProgress(job.progress);
        setStatusMessageKind('server');
        setServerStatusMessage(job.message);
        setPhase('streaming');
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) {
          navigate('/login', { replace: true });
          return;
        }
        setPhase('error');
        setJobStatus('failed');
        if (
          error instanceof ApiError &&
          error.validationErrors &&
          error.validationErrors.length > 0
        ) {
          setValidationErrors(error.validationErrors);
          setErrorSource({ kind: 'none' });
          return;
        }
        setErrorSource({ kind: 'start_api', error });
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
      setStatusMessageKind('cancelling');
      setServerStatusMessage(null);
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

  const reset = useCallback(() => {
    closeActiveSource();
    setPhase('idle');
    setJobId(null);
    setJobStatus(null);
    setProgress(0);
    setStatusMessageKind('none');
    setServerStatusMessage(null);
    setReplyText('');
    setMeasurement(null);
    setErrorSource({ kind: 'none' });
    setValidationErrors([]);
    setIsCancelling(false);
  }, [closeActiveSource]);

  const statusMessage =
    statusMessageKind === 'starting'
      ? t.chat.startingGenerationStatus
      : statusMessageKind === 'cancelling'
        ? t.chat.cancellingGenerationStatus
        : statusMessageKind === 'server'
          ? serverStatusMessage
          : null;

  let errorMessage: string | null = null;
  switch (errorSource.kind) {
    case 'invalid_done':
      errorMessage = t.chat.invalidDoneEvent;
      break;
    case 'stream_connection_lost':
      errorMessage = t.chat.streamConnectionLost;
      break;
    case 'stream_code':
      if (errorSource.code === 'job_cancelled') {
        errorMessage = t.chat.streamCancelledMessage;
      } else {
        errorMessage = mapStreamErrorMessage(errorSource.code, t);
      }
      break;
    case 'start_api':
      errorMessage = mapChatErrorMessage(errorSource.error, t.chat.startGenerationError, t);
      break;
    case 'cancel_api':
      errorMessage = mapChatErrorMessage(errorSource.error, t.chat.cancelGenerationError, t);
      break;
    case 'none':
      errorMessage = null;
      break;
  }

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
