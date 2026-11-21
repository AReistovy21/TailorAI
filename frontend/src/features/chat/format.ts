import type { BadgeVariant } from '@/components/ui/badge';
import type { RegisteredEngine } from '@/features/engines/schemas';
import { ApiError } from '@/lib/http';
import type { FitVerdict, ModelDownloadRead } from './schemas';

const BYTES_PER_GIB = 1024 ** 3;
const BYTES_PER_MIB = 1024 ** 2;
const BYTES_PER_KIB = 1024;

const decimalFormatter = new Intl.NumberFormat('it-IT', {
  minimumFractionDigits: 1,
  maximumFractionDigits: 1,
});

const integerFormatter = new Intl.NumberFormat('it-IT', {
  maximumFractionDigits: 0,
});

export function isServerDefinedEngine(engine: RegisteredEngine | null | undefined): boolean {
  return Boolean(engine?.weightFormats.includes('server-defined'));
}

export function buildModelFilePath(download: Pick<ModelDownloadRead, 'modelId' | 'fileName'>): string {
  return `${download.modelId}/${download.fileName}`;
}

export function formatBytes(bytes: number | null | undefined): string {
  if (bytes === null || bytes === undefined) {
    return 'Non disponibile';
  }
  if (bytes >= BYTES_PER_GIB) {
    return `${decimalFormatter.format(bytes / BYTES_PER_GIB)} GiB`;
  }
  if (bytes >= BYTES_PER_MIB) {
    return `${decimalFormatter.format(bytes / BYTES_PER_MIB)} MiB`;
  }
  if (bytes >= BYTES_PER_KIB) {
    return `${integerFormatter.format(Math.round(bytes / BYTES_PER_KIB))} KiB`;
  }
  return `${integerFormatter.format(bytes)} B`;
}

export function formatCount(value: number): string {
  return integerFormatter.format(value);
}

export function formatTokensPerSecond(tps: number | null | undefined): string {
  if (tps === null || tps === undefined) {
    return 'Non disponibile';
  }
  return `${decimalFormatter.format(tps)} tok/s`;
}

export function describeFitVerdict(verdict: FitVerdict): {
  label: string;
  variant: BadgeVariant;
} {
  switch (verdict) {
    case 'all_gpu':
      return { label: 'Tutto su GPU', variant: 'success' };
    case 'hybrid':
      return { label: 'Ibrido GPU + RAM', variant: 'info' };
    case 'too_big':
      return { label: 'Troppo grande', variant: 'danger' };
    case 'unknown':
      return { label: 'Non determinabile', variant: 'warning' };
  }
}

const DOMAIN_ERROR_MESSAGES_IT: Partial<Record<string, string>> = {
  engine_not_found: 'Il motore selezionato non è registrato su questa macchina.',
  machine_not_found: 'La macchina selezionata non è disponibile.',
  model_file_not_found: 'Il file del modello selezionato non è stato trovato nella cartella locale.',
  engine_not_installed:
    'Il motore selezionato non è installato o non ha una sessione attiva su questa macchina.',
  generation_running:
    'È già in corso una generazione per questo utente. Attendi la fine o annullala.',
  invalid_model_file: 'Il percorso del file modello non è valido.',
  invalid_model_kind:
    'Il motore scelto non accetta questo tipo di modello (file locale vs modello servito).',
  job_not_found: 'Il job richiesto non è più disponibile.',
  job_already_finished: 'La generazione è già terminata e non può essere annullata.',
  session_not_found: 'La sessione motore selezionata non è più attiva.',
  model_not_found: 'Modello non trovato su Hugging Face Hub per la stima.',
  weight_file_not_found: 'File pesi non trovato per la stima.',
  invalid_model_config: 'Configurazione del modello non valida per il calcolo della stima.',
  hub_unavailable: 'Hugging Face Hub non raggiungibile per calcolare la stima.',
  hub_access_denied: 'Accesso negato su Hugging Face Hub per la stima del modello.',
};

export function mapChatErrorMessage(error: unknown, fallback: string): string {
  if (error instanceof ApiError) {
    if (error.status === 403) {
      return 'Non hai i permessi per eseguire questa operazione.';
    }
    const mapped = DOMAIN_ERROR_MESSAGES_IT[error.code];
    if (mapped) {
      return mapped;
    }
    return error.message || fallback;
  }
  return fallback;
}

const STREAM_ERROR_MESSAGES_IT: Partial<Record<string, string>> = {
  job_cancelled: 'Generazione annullata: il testo già ricevuto è stato mantenuto.',
  engine_not_installed:
    'Il motore selezionato non è installato o non ha una sessione attiva su questa macchina.',
  engine_start_failed: 'Impossibile avviare il motore selezionato.',
  generation_failed: 'Errore del motore durante la generazione della risposta.',
  job_failed: 'Il job di generazione si è interrotto in modo imprevisto.',
};

export function mapStreamErrorMessage(code: string | null): string {
  if (code && STREAM_ERROR_MESSAGES_IT[code]) {
    return STREAM_ERROR_MESSAGES_IT[code]!;
  }
  return 'Errore del motore durante lo streaming della risposta.';
}
