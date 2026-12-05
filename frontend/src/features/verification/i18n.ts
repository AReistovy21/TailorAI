import { ApiError } from '@/lib/http';
import type { Language } from '@/lib/i18n';

export const VERIFICATION_NAV_LABEL: Record<Language, string> = {
  it: 'Verifica',
  en: 'Verification',
};

export interface VerificationCopy {
  heading: string;
  subtitle: string;
  tabListLabel: string;
  verifyTabLabel: string;
  generateTabLabel: string;
  machineLabel: string;
  localMachineOption: string;
  sandbox: {
    loading: string;
    errorTitle: string;
    unavailableTitle: string;
    unavailableFallback: string;
    notRootlessTitle: string;
    notRootlessDescription: string;
    disabledGatesNote: string;
    readyLabel: string;
    runtimeLabel: string;
    rootlessLabel: string;
    imageLabel: string;
    yes: string;
    no: string;
    unknownRuntime: string;
  };
  gates: {
    legend: string;
    syntaxLabel: string;
    syntaxDescription: string;
    lintLabel: string;
    lintDescription: string;
    executeLabel: string;
    executeDescription: string;
    sandboxDisabledHint: string;
    jsonDisabledHint: string;
  };
  verifyForm: {
    heading: string;
    subtitle: string;
    languageLabel: string;
    pythonOption: string;
    jsonOption: string;
    timeoutLabel: string;
    timeoutHint: string;
    timeoutPlaceholder: string;
    codeLabel: string;
    codePlaceholder: string;
    charCountSuffix: string;
    submitButton: string;
    submittingButton: string;
    errorCodeLabel: string;
    submitErrorFallback: string;
  };
  verifyResults: {
    emptyHeading: string;
    emptyDescription: string;
    gatesHeading: string;
    waitingLogs: string;
    passedPill: string;
    failedPill: string;
    allPassedBanner: string;
    failedAtGateBanner: string;
    noOutput: string;
    cancelButton: string;
    cancellingButton: string;
  };
  generateForm: {
    heading: string;
    subtitle: string;
    loadingSetup: string;
    loadSetupError: string;
    noEnginesTitle: string;
    noEnginesDescription: string;
    goToMachines: string;
    noDownloadsTitle: string;
    noDownloadsDescription: string;
    goToSetup: string;
    engineLabel: string;
    modelFileLabel: string;
    modelNameLabel: string;
    modelNamePlaceholder: string;
    managedNotice: string;
    promptLabel: string;
    promptPlaceholder: string;
    promptFormatLabel: string;
    promptFormatChat: string;
    promptFormatRaw: string;
    maxTokensLabel: string;
    contextLabel: string;
    maxAttemptsLabel: string;
    temperatureStartLabel: string;
    temperatureStepLabel: string;
    submitButton: string;
    submittingButton: string;
    submitErrorFallback: string;
  };
  generateResults: {
    emptyHeading: string;
    emptyDescription: string;
    attemptsHeading: string;
    waitingAttempts: string;
    attemptPrefix: string;
    temperatureLabel: string;
    passedPill: string;
    failedPill: string;
    finalCodeHeading: string;
    codeTruncatedBadge: string;
    copyCodeButton: string;
    copiedCodeButton: string;
    summaryPassed: string;
    summaryFailed: string;
  };
  validation: {
    codeRequired: string;
    codeMax: string;
    gatesMin: string;
    gatesJsonUnsupported: string;
    timeoutInt: string;
    timeoutRange: string;
    engineRequired: string;
    modelFileRequired: string;
    modelNameRequired: string;
    modelNameMax: string;
    promptRequired: string;
    promptMax: string;
    maxTokensInt: string;
    maxTokensRange: string;
    contextInt: string;
    contextRange: string;
    maxAttemptsInt: string;
    maxAttemptsRange: string;
    temperatureStartNumber: string;
    temperatureStartRange: string;
    temperatureStepNumber: string;
    temperatureStepRange: string;
  };
  errors: Record<string, string>;
}

const IT_COPY: VerificationCopy = {
  heading: 'Verifica e generazione controllata',
  subtitle:
    'Controlla codice e JSON con gate deterministici o genera codice con tentativi automatici in sandbox.',
  tabListLabel: 'Modalità di verifica',
  verifyTabLabel: 'Verifica snippet',
  generateTabLabel: 'Generazione verificata',
  machineLabel: 'Macchina',
  localMachineOption: 'Macchina locale',
  sandbox: {
    loading: 'Controllo stato sandbox in corso…',
    errorTitle: 'Impossibile verificare lo stato della sandbox.',
    unavailableTitle: 'Sandbox D3 non disponibile',
    unavailableFallback:
      'Runtime container (Docker o Podman) o immagine sandbox assente su questa macchina.',
    notRootlessTitle: 'Sandbox non in modalità rootless',
    notRootlessDescription:
      'Il runtime container gira con privilegi root: un eventuale escape raggiungerebbe il daemon root.',
    disabledGatesNote:
      'I gate rischiosi (Linter ed Esecuzione in sandbox) sono disattivati; resta disponibile solo Sintassi.',
    readyLabel: 'Sandbox D3 attiva e isolata',
    runtimeLabel: 'Runtime',
    rootlessLabel: 'Rootless',
    imageLabel: 'Immagine',
    yes: 'Sì',
    no: 'No',
    unknownRuntime: 'non rilevato',
  },
  gates: {
    legend: 'Gate di verifica (ordine fisso)',
    syntaxLabel: 'Sintassi',
    syntaxDescription: 'Parsing locale su host (ast.parse / json.loads), nessuna esecuzione.',
    lintLabel: 'Linter',
    lintDescription: 'Analisi statica ruff in sandbox D3 (solo Python).',
    executeLabel: 'Esecuzione',
    executeDescription: 'Esecuzione isolata in sandbox D3 senza rete (solo Python).',
    sandboxDisabledHint: 'Richiede sandbox disponibile in modalità rootless.',
    jsonDisabledHint: 'Disponibile solo per Python.',
  },
  verifyForm: {
    heading: 'Verifica codice o JSON',
    subtitle: 'Esegui i gate selezionati in sequenza; la verifica si ferma al primo gate fallito.',
    languageLabel: 'Linguaggio',
    pythonOption: 'Python',
    jsonOption: 'JSON',
    timeoutLabel: 'Timeout esecuzione (secondi)',
    timeoutHint: '1–900 s (default 60)',
    timeoutPlaceholder: '60',
    codeLabel: 'Codice da verificare',
    codePlaceholder: 'def somma(a: int, b: int) -> int:\n    return a + b…',
    charCountSuffix: 'caratteri',
    submitButton: 'Avvia verifica',
    submittingButton: 'Avvio verifica…',
    errorCodeLabel: 'Codice',
    submitErrorFallback: 'Impossibile avviare il job di verifica.',
  },
  verifyResults: {
    emptyHeading: 'Nessuna verifica avviata',
    emptyDescription:
      'Inserisci uno snippet e seleziona almeno un gate per vedere l’esito di ogni controllo.',
    gatesHeading: 'Esito per gate',
    waitingLogs: 'In attesa dei risultati dei gate…',
    passedPill: 'Superato',
    failedPill: 'Fallito',
    allPassedBanner: 'Tutti i gate selezionati sono stati superati.',
    failedAtGateBanner: 'Verifica fallita al gate: {gate}.',
    noOutput: 'Nessun output aggiuntivo.',
    cancelButton: 'Annulla job',
    cancellingButton: 'Annullamento…',
  },
  generateForm: {
    heading: 'Generazione verificata',
    subtitle:
      'Il modello genera una risposta, i gate la controllano e in caso di errore riprova aumentando la temperatura.',
    loadingSetup: 'Caricamento motori e modelli…',
    loadSetupError: 'Impossibile caricare motori e modelli scaricati.',
    noEnginesTitle: 'Nessun motore configurato',
    noEnginesDescription: 'Installa o registra un motore nella pagina Macchine per avviare la generazione.',
    goToMachines: 'Vai a Macchine',
    noDownloadsTitle: 'Nessun modello compatibile scaricato',
    noDownloadsDescription:
      'Scarica un modello compatibile con questo motore oppure seleziona un motore server.',
    goToSetup: 'Vai a Modelli',
    engineLabel: 'Motore',
    modelFileLabel: 'File modello',
    modelNameLabel: 'Nome modello servito',
    modelNamePlaceholder: 'es. qwen2.5-coder…',
    managedNotice: 'Il motore managed usa automaticamente il modello della sessione attiva.',
    promptLabel: 'Prompt',
    promptPlaceholder: 'Scrivi una funzione Python che calcola il fattoriale…',
    promptFormatLabel: 'Formato prompt',
    promptFormatChat: 'Chat (template modello)',
    promptFormatRaw: 'Raw (testo diretto)',
    maxTokensLabel: 'Max token',
    contextLabel: 'Contesto',
    maxAttemptsLabel: 'Tentativi massimi',
    temperatureStartLabel: 'Temperatura iniziale',
    temperatureStepLabel: 'Incremento temperatura',
    submitButton: 'Genera e verifica',
    submittingButton: 'Avvio generazione…',
    submitErrorFallback: 'Impossibile avviare la generazione verificata.',
  },
  generateResults: {
    emptyHeading: 'Nessuna generazione verificata avviata',
    emptyDescription:
      'Configura prompt, gate e numero massimo di tentativi per osservare temperatura ed esito di ogni passaggio.',
    attemptsHeading: 'Tentativi eseguiti',
    waitingAttempts: 'Generazione del primo tentativo in corso…',
    attemptPrefix: 'Tentativo',
    temperatureLabel: 'Temperatura',
    passedPill: 'Superato',
    failedPill: 'Fallito',
    finalCodeHeading: 'Codice estratto finale',
    codeTruncatedBadge: 'Output troncato a 12.000 caratteri',
    copyCodeButton: 'Copia codice',
    copiedCodeButton: 'Copiato',
    summaryPassed: 'Verifica superata al tentativo {attempts}.',
    summaryFailed: 'Nessun tentativo ha superato tutti i gate ({attempts} eseguiti).',
  },
  validation: {
    codeRequired: 'Inserisci il codice da verificare.',
    codeMax: 'Il codice non può superare 20.000 caratteri.',
    gatesMin: 'Seleziona almeno un gate.',
    gatesJsonUnsupported: 'Per JSON è supportato solo il gate Sintassi.',
    timeoutInt: 'Inserisci un numero intero valido.',
    timeoutRange: 'Il timeout deve essere compreso tra 1 e 900 secondi.',
    engineRequired: 'Seleziona un motore.',
    modelFileRequired: 'Seleziona un file modello.',
    modelNameRequired: 'Inserisci il nome del modello servito.',
    modelNameMax: 'Il nome modello può avere al massimo 200 caratteri.',
    promptRequired: 'Inserisci un prompt.',
    promptMax: 'Il prompt non può superare 8.000 caratteri.',
    maxTokensInt: 'Inserisci un numero intero.',
    maxTokensRange: 'Max token deve essere tra 1 e 2048.',
    contextInt: 'Inserisci un numero intero.',
    contextRange: 'Il contesto deve essere tra 256 e 131.072.',
    maxAttemptsInt: 'Inserisci un numero intero.',
    maxAttemptsRange: 'I tentativi massimi devono essere tra 1 e 5.',
    temperatureStartNumber: 'Inserisci un numero valido.',
    temperatureStartRange: 'La temperatura iniziale deve essere tra 0 e 1.',
    temperatureStepNumber: 'Inserisci un numero valido.',
    temperatureStepRange: 'L’incremento temperatura deve essere tra 0.05 e 0.5.',
  },
  errors: {
    sandbox_unavailable: 'La sandbox D3 non è disponibile su questa macchina.',
    sandbox_busy: 'Tutti gli slot sandbox sono occupati (massimo 4 job globali). Attendi e riprova.',
    verification_running: 'Hai già due job di verifica attivi. Attendi il completamento o annullane uno.',
    generation_running: 'Hai già due generazioni attive. Attendi il completamento o annullane una.',
    gate_not_supported: 'Uno dei gate selezionati non è supportato per questo linguaggio.',
    machine_not_found: 'La macchina selezionata non è stata trovata.',
    engine_not_found: 'Motore non trovato.',
    engine_not_installed: 'Il motore selezionato non è installato o attivo su questa macchina.',
    model_file_not_found: 'Il file o la cartella del modello non risulta presente su disco.',
    invalid_model_file: 'Il percorso del modello non è valido.',
    invalid_model_kind: 'Il motore selezionato non accetta questo tipo di modello.',
    job_cancelled: 'Il job è stato annullato.',
    job_failed: 'Il job è terminato con un errore.',
    generation_failed: 'Errore del motore durante la generazione.',
    forbidden: 'Non hai i permessi per eseguire questa operazione.',
    csrf_invalid: 'Sessione non valida, ricarica la pagina.',
  },
};

const EN_COPY: VerificationCopy = {
  heading: 'Verification & Verified Generation',
  subtitle:
    'Check code or JSON with deterministic gates, or generate code with automatic sandboxed retries.',
  tabListLabel: 'Verification modes',
  verifyTabLabel: 'Verify snippet',
  generateTabLabel: 'Verified generation',
  machineLabel: 'Machine',
  localMachineOption: 'Local machine',
  sandbox: {
    loading: 'Checking sandbox status…',
    errorTitle: 'Unable to check sandbox status.',
    unavailableTitle: 'D3 sandbox unavailable',
    unavailableFallback:
      'Container runtime (Docker or Podman) or sandbox image is missing on this machine.',
    notRootlessTitle: 'Sandbox is not running in rootless mode',
    notRootlessDescription:
      'The container runtime runs with root privileges: a container escape could reach the root daemon.',
    disabledGatesNote:
      'Dangerous gates (Linter and Sandboxed Execution) are disabled; only Syntax remains available.',
    readyLabel: 'D3 sandbox active and isolated',
    runtimeLabel: 'Runtime',
    rootlessLabel: 'Rootless',
    imageLabel: 'Image',
    yes: 'Yes',
    no: 'No',
    unknownRuntime: 'unavailable',
  },
  gates: {
    legend: 'Verification gates (fixed order)',
    syntaxLabel: 'Syntax',
    syntaxDescription: 'Local host parse (ast.parse / json.loads), nothing is executed.',
    lintLabel: 'Linter',
    lintDescription: 'Static ruff check inside the D3 sandbox (Python only).',
    executeLabel: 'Execution',
    executeDescription: 'Isolated run inside the D3 sandbox with no network (Python only).',
    sandboxDisabledHint: 'Requires an available rootless sandbox.',
    jsonDisabledHint: 'Available for Python only.',
  },
  verifyForm: {
    heading: 'Verify code or JSON',
    subtitle: 'Runs selected gates in sequence and stops at the first failure.',
    languageLabel: 'Language',
    pythonOption: 'Python',
    jsonOption: 'JSON',
    timeoutLabel: 'Execution timeout (seconds)',
    timeoutHint: '1–900 s (default 60)',
    timeoutPlaceholder: '60',
    codeLabel: 'Code to verify',
    codePlaceholder: 'def add(a: int, b: int) -> int:\n    return a + b…',
    charCountSuffix: 'chars',
    submitButton: 'Run verification',
    submittingButton: 'Starting verification…',
    errorCodeLabel: 'Code',
    submitErrorFallback: 'Unable to start verification job.',
  },
  verifyResults: {
    emptyHeading: 'No verification started yet',
    emptyDescription:
      'Enter a snippet and pick at least one gate to inspect per-gate outcomes.',
    gatesHeading: 'Per-gate results',
    waitingLogs: 'Waiting for gate results…',
    passedPill: 'Passed',
    failedPill: 'Failed',
    allPassedBanner: 'All selected gates passed.',
    failedAtGateBanner: 'Verification failed at gate: {gate}.',
    noOutput: 'No additional output.',
    cancelButton: 'Cancel job',
    cancellingButton: 'Cancelling…',
  },
  generateForm: {
    heading: 'Verified generation',
    subtitle:
      'Generates an answer, runs the gates, and retries at a higher temperature when a check fails.',
    loadingSetup: 'Loading engines and models…',
    loadSetupError: 'Unable to load engines and downloaded models.',
    noEnginesTitle: 'No engines configured',
    noEnginesDescription: 'Install or register an engine on the Machines page to run generation.',
    goToMachines: 'Go to Machines',
    noDownloadsTitle: 'No compatible downloaded models',
    noDownloadsDescription:
      'Download a model compatible with this engine or pick a server-defined engine.',
    goToSetup: 'Go to Models',
    engineLabel: 'Engine',
    modelFileLabel: 'Model file',
    modelNameLabel: 'Served model name',
    modelNamePlaceholder: 'e.g. qwen2.5-coder…',
    managedNotice: 'The managed engine automatically uses the active session model.',
    promptLabel: 'Prompt',
    promptPlaceholder: 'Write a Python function that computes factorial…',
    promptFormatLabel: 'Prompt format',
    promptFormatChat: 'Chat (model template)',
    promptFormatRaw: 'Raw (direct text)',
    maxTokensLabel: 'Max tokens',
    contextLabel: 'Context',
    maxAttemptsLabel: 'Max attempts',
    temperatureStartLabel: 'Start temperature',
    temperatureStepLabel: 'Temperature step',
    submitButton: 'Generate & verify',
    submittingButton: 'Starting generation…',
    submitErrorFallback: 'Unable to start verified generation.',
  },
  generateResults: {
    emptyHeading: 'No verified generation started yet',
    emptyDescription:
      'Configure your prompt, gates, and retry budget to inspect each attempt temperature and gate outcome.',
    attemptsHeading: 'Attempts',
    waitingAttempts: 'Generating first attempt…',
    attemptPrefix: 'Attempt',
    temperatureLabel: 'Temperature',
    passedPill: 'Passed',
    failedPill: 'Failed',
    finalCodeHeading: 'Final extracted code',
    codeTruncatedBadge: 'Output truncated at 12,000 characters',
    copyCodeButton: 'Copy code',
    copiedCodeButton: 'Copied',
    summaryPassed: 'Verification passed on attempt {attempts}.',
    summaryFailed: 'No attempt passed all gates ({attempts} attempts run).',
  },
  validation: {
    codeRequired: 'Enter the code to verify.',
    codeMax: 'Code cannot exceed 20,000 characters.',
    gatesMin: 'Select at least one gate.',
    gatesJsonUnsupported: 'Only the Syntax gate is supported for JSON.',
    timeoutInt: 'Enter a valid integer.',
    timeoutRange: 'Timeout must be between 1 and 900 seconds.',
    engineRequired: 'Select an engine.',
    modelFileRequired: 'Select a model file.',
    modelNameRequired: 'Enter the served model name.',
    modelNameMax: 'Model name cannot exceed 200 characters.',
    promptRequired: 'Enter a prompt.',
    promptMax: 'Prompt cannot exceed 8,000 characters.',
    maxTokensInt: 'Enter a valid integer.',
    maxTokensRange: 'Max tokens must be between 1 and 2048.',
    contextInt: 'Enter a valid integer.',
    contextRange: 'Context must be between 256 and 131,072.',
    maxAttemptsInt: 'Enter a valid integer.',
    maxAttemptsRange: 'Max attempts must be between 1 and 5.',
    temperatureStartNumber: 'Enter a valid number.',
    temperatureStartRange: 'Start temperature must be between 0 and 1.',
    temperatureStepNumber: 'Enter a valid number.',
    temperatureStepRange: 'Temperature step must be between 0.05 and 0.5.',
  },
  errors: {
    sandbox_unavailable: 'The D3 sandbox is not available on this machine.',
    sandbox_busy: 'All sandbox slots are busy (max 4 global jobs). Wait and retry.',
    verification_running: 'Two verification jobs are already active. Wait or cancel one first.',
    generation_running: 'Two generations are already active. Wait or cancel one first.',
    gate_not_supported: 'One of the selected gates is not supported for this language.',
    machine_not_found: 'The selected machine was not found.',
    engine_not_found: 'Engine not found.',
    engine_not_installed: 'The selected engine is not installed or active on this machine.',
    model_file_not_found: 'The selected model file or folder was not found on disk.',
    invalid_model_file: 'The model path is invalid.',
    invalid_model_kind: 'The selected engine does not accept this model kind.',
    job_cancelled: 'The job was cancelled.',
    job_failed: 'The job failed during execution.',
    generation_failed: 'Engine error while generating the answer.',
    forbidden: 'You do not have permission to perform this action.',
    csrf_invalid: 'Invalid session, please reload the page.',
  },
};

export function getVerificationCopy(language: Language): VerificationCopy {
  return language === 'it' ? IT_COPY : EN_COPY;
}

export function mapVerificationErrorMessage(
  error: unknown,
  language: Language,
  fallback: string,
): string {
  const copy = getVerificationCopy(language);
  if (error instanceof ApiError) {
    if (error.status === 403 && error.code !== 'csrf_invalid') {
      return copy.errors.forbidden ?? fallback;
    }
    if (Object.prototype.hasOwnProperty.call(copy.errors, error.code)) {
      return copy.errors[error.code] ?? fallback;
    }
    return fallback;
  }
  return fallback;
}
