import type { BadgeVariant } from '@/components/ui/badge';
import { ApiError } from '@/lib/http';
import type { FamilyId, FitVerdict } from './schemas';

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

const dateFormatter = new Intl.DateTimeFormat('it-IT', {
  dateStyle: 'medium',
});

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

export function formatParameters(params: number | null | undefined): string {
  if (params === null || params === undefined) {
    return 'Non disponibile';
  }
  if (params >= 1_000_000_000) {
    return `${decimalFormatter.format(params / 1_000_000_000)} B`;
  }
  if (params >= 1_000_000) {
    return `${decimalFormatter.format(params / 1_000_000)} M`;
  }
  return integerFormatter.format(params);
}

export function formatTokensPerSecond(tps: number | null | undefined): string {
  if (tps === null || tps === undefined) {
    return 'Non disponibile';
  }
  return `${decimalFormatter.format(tps)} tok/s`;
}

export function formatDate(iso: string | null | undefined): string {
  if (!iso) {
    return 'Data non disponibile';
  }
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) {
    return 'Data non disponibile';
  }
  return dateFormatter.format(date);
}

export interface VerdictMeta {
  label: string;
  variant: BadgeVariant;
}

export function describeVerdict(verdict: FitVerdict): VerdictMeta {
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

const FAMILY_DESCRIPTIONS: Record<FamilyId, string> = {
  llm: 'Generazione testo, codice e ragionamento',
  bert: 'Classificazione, tagging ed estrazione',
  embedding: 'Ricerca semantica e vettori di testo',
  mdl: 'Modelli decisionali non autoregressivi (scelta o punteggio)',
};

export function describeFamily(id: FamilyId): string {
  return FAMILY_DESCRIPTIONS[id];
}

const DOMAIN_ERROR_MESSAGES_IT: Partial<Record<string, string>> = {
  hub_access_denied:
    'Accesso negato da Hugging Face Hub. Per i modelli ad accesso riservato verifica che HF_TOKEN sia configurato sul server e che i termini siano stati accettati.',
  hub_unavailable:
    'Hugging Face Hub non è raggiungibile al momento o ha risposto in modo anomalo. Riprova tra poco.',
  model_not_found: 'Modello non trovato su Hugging Face Hub.',
  weight_file_not_found: 'Il file pesi selezionato non è presente nel repository.',
  machine_not_found: 'La macchina selezionata non è disponibile.',
  invalid_model_config:
    'Il file config.json del modello è mancante o non contiene i parametri richiesti per la stima.',
  download_already_running: 'È già in corso un download per questo modello (stesso file o stessa cartella).',
  hash_unavailable:
    'Impossibile verificare l’integrità: Hugging Face Hub non fornisce un hash SHA-256 per questo file.',
  job_not_found: 'Il job di download non è più disponibile.',
  job_already_finished: 'Il download è già terminato e non può essere annullato.',
};

export function mapSetupErrorMessage(error: unknown, fallback: string): string {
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
