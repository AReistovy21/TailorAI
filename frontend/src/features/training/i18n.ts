import { ApiError } from '@/lib/http';
import { mapDomainErrorMessage, useLanguage, type Language } from '@/lib/i18n';
import type { TranslationDictionary } from '@/lib/i18n/it';

export interface TrainingTranslations {
  page: {
    heading: string;
    subtitle: string;
    loadingSetup: string;
    loadSetupError: string;
    emptyModelsTitle: string;
    emptyModelsDescription: string;
    goToModels: string;
  };
  gate: {
    heading: string;
    subtitle: string;
    machineLabel: string;
    localMachineOption: string;
    colabMachineOption: string;
    colabGateSkipped: string;
    loading: string;
    errorFallback: string;
    allowedPill: string;
    blockedPill: string;
    qloraTitle: string;
    qloraSpec: string;
    lora16Title: string;
    lora16Spec: string;
    freeVramLabel: string;
    requiredVramLabel: string;
    noGpuReported: string;
  };
  datasets: {
    heading: string;
    subtitle: string;
    fileLabel: string;
    fileHint: string;
    nameLabel: string;
    namePlaceholder: string;
    importButton: string;
    importingButton: string;
    importErrorFallback: string;
    loadErrorFallback: string;
    loading: string;
    emptyTitle: string;
    emptyDescription: string;
    colName: string;
    colFormat: string;
    colRows: string;
    colSize: string;
    colHash: string;
    colCreated: string;
    formatInstruction: string;
    formatChat: string;
    rowsUnit: string;
    rangeOf: string;
    validation: {
      fileRequired: string;
      fileTooLarge: string;
      nameMax: string;
    };
  };
  form: {
    heading: string;
    subtitle: string;
    baseModelLabel: string;
    colabBaseModelLabel: string;
    colabBaseModelPlaceholder: string;
    colabBaseModelHint: string;
    localFoldersDisabledLabel: string;
    datasetLabel: string;
    noDatasetOption: string;
    machineLabel: string;
    localMachineOption: string;
    colabMachineOption: string;
    connectColabLink: string;
    methodLabel: string;
    methodQlora: string;
    methodLora16: string;
    methodBlockedHint: string;
    rankLabel: string;
    alphaLabel: string;
    learningRateLabel: string;
    epochsLabel: string;
    batchSizeLabel: string;
    maxSeqLengthLabel: string;
    maxStepsLabel: string;
    maxStepsPlaceholder: string;
    maxStepsHint: string;
    seedLabel: string;
    submitButton: string;
    submittingButton: string;
    submitErrorFallback: string;
    errorCodeLabel: string;
    validation: {
      baseModelRequired: string;
      baseModelColabRepo: string;
      datasetRequired: string;
      methodRequired: string;
      rankInt: string;
      rankRange: string;
      alphaInt: string;
      alphaRange: string;
      alphaExceedsRank: string;
      learningRateNumber: string;
      learningRateRange: string;
      epochsInt: string;
      epochsRange: string;
      batchSizeInt: string;
      batchSizeRange: string;
      maxSeqLengthInt: string;
      maxSeqLengthRange: string;
      maxStepsInt: string;
      maxStepsRange: string;
      seedInt: string;
      seedRange: string;
    };
  };
  job: {
    heading: string;
    lastHeading: string;
    idleHeading: string;
    emptyDescription: string;
    cancelButton: string;
    cancellingButton: string;
    cancelErrorFallback: string;
    cancelledTitle: string;
    cancelledDescription: string;
    logsHeading: string;
    logsWaiting: string;
    logsEmpty: string;
    stepLabel: string;
    lossLabel: string;
    lrLabel: string;
    doneStepsLabel: string;
    finalLossLabel: string;
    errorCodeLabel: string;
    elapsedLabel: string;
    colabSessionNote: string;
    colabWarning2h: string;
    colabWarning4h: string;
  };
  runs: {
    heading: string;
    subtitle: string;
    hideButton: string;
    showButton: string;
    loading: string;
    loadErrorFallback: string;
    emptyTitle: string;
    emptyDescription: string;
    inspectButton: string;
    loadingDetail: string;
    detailErrorFallback: string;
    detailHeading: string;
    closeDetailButton: string;
    rangeOf: string;
    localMachineShort: string;
    paramMethodLabel: string;
    paramRankAlphaLabel: string;
    paramLrLabel: string;
    paramEpochsBatchLabel: string;
    paramSeqStepsLabel: string;
    paramSeedLabel: string;
    epochsDecisionLabel: string;
    durationLabel: string;
    finalLossLabel: string;
    startedLabel: string;
    logsHeading: string;
    logsLoading: string;
    logsEmpty: string;
    artifactHeading: string;
    artifactIdLabel: string;
    artifactFormatLabel: string;
    artifactSizeLabel: string;
    artifactShaLabel: string;
    artifactFolderBadge: string;
    copyHashButton: string;
    copiedHashButton: string;
    copyHashAria: string;
    evaluateLink: string;
    noArtifactNotice: string;
  };
  errors: {
    dataset_too_large: string;
    dataset_invalid: string;
    training_dataset_not_found: string;
    training_run_not_found: string;
    hardware_insufficient: string;
    training_running: string;
    training_dependency_missing: string;
    alpha_rank_invalid: string;
    training_failed: string;
    interrupted: string;
    colab_not_connected: string;
    colab_unavailable: string;
    colab_quota_error: string;
    colab_auth_error: string;
    colab_not_found: string;
    machine_offline: string;
    base_model_not_supported_on_colab: string;
    job_type_not_supported_on_machine: string;
  };
}

const itTraining: TrainingTranslations = {
  page: {
    heading: 'Addestramento LoRA e QLoRA',
    subtitle:
      'Verifica i requisiti hardware, importa dataset JSONL locali e avvia esecuzioni di fine-tuning su modelli scaricati.',
    loadingSetup: 'Caricamento modelli, macchine e verifica hardware…',
    loadSetupError: 'Impossibile caricare la configurazione di addestramento.',
    emptyModelsTitle: 'Nessun modello base scaricato',
    emptyModelsDescription:
      'Scarica prima una cartella modello dal catalogo per avviare un addestramento LoRA o QLoRA.',
    goToModels: 'Vai ai Modelli',
  },
  gate: {
    heading: 'Verifica hardware per addestramento',
    subtitle: 'Controllo locale dei requisiti minimi di memoria per QLoRA (4-bit) e LoRA 16-bit.',
    machineLabel: 'Macchina',
    localMachineOption: 'Macchina locale',
    colabMachineOption: 'Google Colab',
    colabGateSkipped: 'Il gate hardware locale non si applica a Google Colab.',
    loading: 'Verifica dei requisiti hardware in corso…',
    errorFallback: 'Impossibile verificare i requisiti hardware per questa macchina.',
    allowedPill: 'Consentito',
    blockedPill: 'Bloccato',
    qloraTitle: 'QLoRA (4-bit)',
    qloraSpec: 'Minimo 6 GB VRAM libera o 16 GB memoria unificata Apple Silicon',
    lora16Title: 'LoRA 16-bit',
    lora16Spec: 'Minimo 12 GB VRAM libera o 16 GB memoria unificata Apple Silicon',
    freeVramLabel: 'VRAM libera',
    requiredVramLabel: 'Richiesta',
    noGpuReported: 'Nessuna GPU rilevata',
  },
  datasets: {
    heading: 'Dataset di addestramento',
    subtitle:
      'Importa file JSONL UTF-8 (max 50 MB) in formato instruction (prompt/completion) o chat (messages). I dati restano locali.',
    fileLabel: 'File JSONL',
    fileHint: 'Formato .jsonl UTF-8, massimo 50 MB',
    nameLabel: 'Nome dataset (opzionale)',
    namePlaceholder: 'es. supporto-it-v1…',
    importButton: 'Importa dataset',
    importingButton: 'Importazione…',
    importErrorFallback: 'Impossibile importare il dataset.',
    loadErrorFallback: 'Impossibile caricare la lista dei dataset.',
    loading: 'Caricamento dataset…',
    emptyTitle: 'Nessun dataset importato',
    emptyDescription: 'Importa un file JSONL qui sopra per usarlo in una nuova esecuzione.',
    colName: 'Nome',
    colFormat: 'Formato',
    colRows: 'Righe',
    colSize: 'Dimensione',
    colHash: 'SHA-256',
    colCreated: 'Importato',
    formatInstruction: 'instruction',
    formatChat: 'chat',
    rowsUnit: 'righe',
    rangeOf: 'di',
    validation: {
      fileRequired: 'Seleziona un file JSONL da importare.',
      fileTooLarge: 'Il file supera il limite massimo di 50 MB.',
      nameMax: 'Il nome non può superare 100 caratteri.',
    },
  },
  form: {
    heading: 'Nuovo addestramento',
    subtitle: 'Configura il modello base, il dataset e gli iperparametri LoRA o QLoRA.',
    baseModelLabel: 'Modello base (cartella)',
    colabBaseModelLabel: 'Modello base (ID repository Hugging Face)',
    colabBaseModelPlaceholder: 'es. Qwen/Qwen2.5-1.5B…',
    colabBaseModelHint:
      'Su Colab il modello base deve essere un repository pubblico Hugging Face (org/name). I modelli in cartella locale sono disabilitati.',
    localFoldersDisabledLabel: 'Modelli locali (disabilitati su Colab)',
    datasetLabel: 'Dataset',
    noDatasetOption: 'Nessun dataset disponibile',
    machineLabel: 'Macchina di destinazione',
    localMachineOption: 'Macchina locale',
    colabMachineOption: 'Google Colab',
    connectColabLink: 'Collega Google Colab',
    methodLabel: 'Metodo',
    methodQlora: 'QLoRA (4-bit)',
    methodLora16: 'LoRA 16-bit',
    methodBlockedHint: 'Il controllo hardware segnala risorse insufficienti per questo metodo.',
    rankLabel: 'Rank (r)',
    alphaLabel: 'Alpha',
    learningRateLabel: 'Learning rate',
    epochsLabel: 'Epoche',
    batchSizeLabel: 'Batch size',
    maxSeqLengthLabel: 'Max seq length',
    maxStepsLabel: 'Max steps (opzionale)',
    maxStepsPlaceholder: 'vuoto = usa le epoche…',
    maxStepsHint: '1 - 100000',
    seedLabel: 'Seed',
    submitButton: 'Avvia addestramento',
    submittingButton: 'Avvio in corso…',
    submitErrorFallback: 'Impossibile avviare il lavoro di addestramento.',
    errorCodeLabel: 'Codice errore',
    validation: {
      baseModelRequired: 'Seleziona un modello base.',
      baseModelColabRepo: 'Inserisci un ID repository Hugging Face pubblico valido (org/name).',
      datasetRequired: 'Seleziona o importa un dataset.',
      methodRequired: 'Seleziona un metodo di addestramento.',
      rankInt: 'Il rank deve essere un numero intero.',
      rankRange: 'Il rank deve essere compreso tra 4 e 128.',
      alphaInt: 'Alpha deve essere un numero intero.',
      alphaRange: 'Alpha deve essere compreso tra 1 e 512.',
      alphaExceedsRank: 'Alpha non può superare 8 volte il rank.',
      learningRateNumber: 'Inserisci un learning rate numerico valido.',
      learningRateRange: 'Il learning rate deve essere maggiore di 0 e al massimo 1.',
      epochsInt: 'Le epoche devono essere un numero intero.',
      epochsRange: 'Le epoche devono essere comprese tra 1 e 10.',
      batchSizeInt: 'La batch size deve essere un numero intero.',
      batchSizeRange: 'La batch size deve essere compresa tra 1 e 64.',
      maxSeqLengthInt: 'La lunghezza massima deve essere un numero intero.',
      maxSeqLengthRange: 'La lunghezza massima deve essere compresa tra 128 e 8192.',
      maxStepsInt: 'Max steps deve essere un numero intero.',
      maxStepsRange: 'Max steps deve essere compreso tra 1 e 100000.',
      seedInt: 'Il seed deve essere un numero intero.',
      seedRange: 'Il seed deve essere compreso tra 0 e 2147483647.',
    },
  },
  job: {
    heading: 'Esecuzione in corso',
    lastHeading: 'Ultima esecuzione avviata',
    idleHeading: 'Avanzamento addestramento',
    emptyDescription:
      'Avvia un addestramento LoRA o QLoRA dal modulo a sinistra oppure ispeziona una esecuzione dalla cronologia.',
    cancelButton: 'Annulla esecuzione',
    cancellingButton: 'Annullamento…',
    cancelErrorFallback: 'Impossibile annullare il lavoro di addestramento.',
    cancelledTitle: 'Addestramento annullato',
    cancelledDescription: 'Nessun adapter salvato; la cartella temporanea è stata ripulita.',
    logsHeading: 'Log di addestramento',
    logsWaiting: 'In attesa dei primi step dell’ottimizzatore…',
    logsEmpty: 'Nessuna riga di log disponibile.',
    stepLabel: 'Step',
    lossLabel: 'Loss',
    lrLabel: 'LR',
    doneStepsLabel: 'Completato in',
    finalLossLabel: 'Loss finale',
    errorCodeLabel: 'Codice errore',
    elapsedLabel: 'Tempo trascorso',
    colabSessionNote:
      'I runtime Colab si disconnettono dopo alcune ore e si applica un costo di calcolo (le unità esatte non sono esposte da Colab).',
    colabWarning2h:
      'Avviso durata (2+ ore): il runtime Colab potrebbe disconnettersi presto.',
    colabWarning4h:
      'Avviso critico (4+ ore): rischio elevato di disconnessione imminente del runtime Colab e costi aggiuntivi.',
  },
  runs: {
    heading: 'Cronologia esecuzioni',
    subtitle: 'Tutte le esecuzioni di addestramento avviate, dalla più recente.',
    hideButton: 'Nascondi',
    showButton: 'Mostra',
    loading: 'Caricamento cronologia esecuzioni…',
    loadErrorFallback: 'Impossibile caricare la cronologia delle esecuzioni.',
    emptyTitle: 'Nessuna esecuzione di addestramento',
    emptyDescription: 'Le esecuzioni avviate compariranno qui con stato, loss finale e adapter.',
    inspectButton: 'Dettagli',
    loadingDetail: 'Caricamento dettagli esecuzione…',
    detailErrorFallback: 'Impossibile leggere i dettagli dell’esecuzione.',
    detailHeading: 'Dettagli esecuzione',
    closeDetailButton: 'Chiudi dettagli',
    rangeOf: 'di',
    localMachineShort: 'Locale',
    paramMethodLabel: 'Metodo',
    paramRankAlphaLabel: 'Rank / Alpha',
    paramLrLabel: 'Learning rate',
    paramEpochsBatchLabel: 'Epoche / Batch',
    paramSeqStepsLabel: 'Seq len / Max steps',
    paramSeedLabel: 'Seed',
    epochsDecisionLabel: 'Epoche',
    durationLabel: 'Durata',
    finalLossLabel: 'Loss finale',
    startedLabel: 'Avviato',
    logsHeading: 'Log esecuzione',
    logsLoading: 'Recupero log dal flusso lavoro…',
    logsEmpty: 'Nessun log registrato per questa esecuzione.',
    artifactHeading: 'Adapter risultante',
    artifactIdLabel: 'ID artefatto',
    artifactFormatLabel: 'Formato',
    artifactSizeLabel: 'Dimensione',
    artifactShaLabel: 'Manifest SHA-256',
    artifactFolderBadge: 'Cartella',
    copyHashButton: 'Copia hash',
    copiedHashButton: 'Copiato',
    copyHashAria: 'Copia hash SHA-256 dell’adapter',
    evaluateLink: 'Valuta in Valutazione',
    noArtifactNotice: 'Nessun adapter prodotto per questa esecuzione.',
  },
  errors: {
    dataset_too_large: 'Il file dataset supera il limite di 50 MB.',
    dataset_invalid: 'Il dataset JSONL non è valido.',
    training_dataset_not_found: 'Dataset di addestramento non trovato.',
    training_run_not_found: 'Esecuzione di addestramento non trovata.',
    hardware_insufficient: 'Risorse hardware insufficienti per il metodo scelto.',
    training_running: 'È già attiva un’altra esecuzione di addestramento.',
    training_dependency_missing:
      'Dipendenze opzionali mancanti sul server (peft, trl o bitsandbytes).',
    alpha_rank_invalid: 'Alpha non può superare 8 volte il rank.',
    training_failed: 'L’addestramento è fallito durante l’esecuzione.',
    interrupted: 'L’esecuzione è stata interrotta prima del completamento.',
    colab_not_connected: 'Google Colab non è collegato.',
    colab_unavailable:
      'Google Colab non ha GPU libere al momento, oppure hai già un runtime aperto (chiudilo in Colab e riprova).',
    colab_quota_error:
      'Google Colab non ha GPU libere al momento, oppure hai già un runtime aperto (chiudilo in Colab e riprova).',
    colab_auth_error: 'Ricollega il tuo account Google in Provider.',
    colab_not_found: 'Runtime Google Colab non trovato: riprova ad avviare il lavoro.',
    machine_offline: 'La macchina selezionata non è in linea.',
    base_model_not_supported_on_colab:
      'Su Colab è supportato solo un repository pubblico Hugging Face (org/name).',
    job_type_not_supported_on_machine:
      'Questo tipo di lavoro non è supportato sulla macchina selezionata.',
  },
};

const enTraining: TrainingTranslations = {
  page: {
    heading: 'LoRA and QLoRA Training',
    subtitle:
      'Check hardware eligibility, import local JSONL datasets, and launch fine-tuning runs on downloaded base models.',
    loadingSetup: 'Loading models, machines, and hardware gate…',
    loadSetupError: 'Unable to load training setup.',
    emptyModelsTitle: 'No downloaded base models',
    emptyModelsDescription:
      'Download a model folder from the catalog first before starting a LoRA or QLoRA run.',
    goToModels: 'Go to Models',
  },
  gate: {
    heading: 'Training Hardware Check',
    subtitle: 'Local check of minimum memory requirements for QLoRA (4-bit) and 16-bit LoRA.',
    machineLabel: 'Machine',
    localMachineOption: 'Local machine',
    colabMachineOption: 'Google Colab',
    colabGateSkipped: 'The local hardware gate does not apply to Google Colab.',
    loading: 'Checking hardware eligibility…',
    errorFallback: 'Unable to check hardware eligibility for this machine.',
    allowedPill: 'Allowed',
    blockedPill: 'Blocked',
    qloraTitle: 'QLoRA (4-bit)',
    qloraSpec: 'Minimum 6 GB free VRAM or 16 GB Apple Silicon unified memory',
    lora16Title: 'LoRA 16-bit',
    lora16Spec: 'Minimum 12 GB free VRAM or 16 GB Apple Silicon unified memory',
    freeVramLabel: 'Free VRAM',
    requiredVramLabel: 'Required',
    noGpuReported: 'No GPU detected',
  },
  datasets: {
    heading: 'Training Datasets',
    subtitle:
      'Import UTF-8 JSONL files (max 50 MB) in instruction (prompt/completion) or chat (messages) format. Data never leaves this machine.',
    fileLabel: 'JSONL file',
    fileHint: 'UTF-8 .jsonl file, up to 50 MB',
    nameLabel: 'Dataset name (optional)',
    namePlaceholder: 'e.g. support-en-v1…',
    importButton: 'Import dataset',
    importingButton: 'Importing…',
    importErrorFallback: 'Unable to import dataset.',
    loadErrorFallback: 'Unable to load dataset list.',
    loading: 'Loading datasets…',
    emptyTitle: 'No datasets imported',
    emptyDescription: 'Import a JSONL file above to use it in a training run.',
    colName: 'Name',
    colFormat: 'Format',
    colRows: 'Rows',
    colSize: 'Size',
    colHash: 'SHA-256',
    colCreated: 'Imported',
    formatInstruction: 'instruction',
    formatChat: 'chat',
    rowsUnit: 'rows',
    rangeOf: 'of',
    validation: {
      fileRequired: 'Select a JSONL file to import.',
      fileTooLarge: 'File exceeds the 50 MB maximum limit.',
      nameMax: 'Name must be 100 characters or fewer.',
    },
  },
  form: {
    heading: 'Start Training Run',
    subtitle: 'Configure the base model, dataset, and LoRA or QLoRA hyperparameters.',
    baseModelLabel: 'Base model (folder)',
    colabBaseModelLabel: 'Base model (Hugging Face repo id)',
    colabBaseModelPlaceholder: 'e.g. Qwen/Qwen2.5-1.5B…',
    colabBaseModelHint:
      'On Colab the base model must be a public Hugging Face repo id (org/name). Local-folder models are disabled.',
    localFoldersDisabledLabel: 'Local-folder models (disabled on Colab)',
    datasetLabel: 'Dataset',
    noDatasetOption: 'No dataset available',
    machineLabel: 'Target machine',
    localMachineOption: 'Local machine',
    colabMachineOption: 'Google Colab',
    connectColabLink: 'Connect Google Colab',
    methodLabel: 'Method',
    methodQlora: 'QLoRA (4-bit)',
    methodLora16: 'LoRA 16-bit',
    methodBlockedHint: 'Hardware gate reports insufficient memory for this method.',
    rankLabel: 'Rank (r)',
    alphaLabel: 'Alpha',
    learningRateLabel: 'Learning rate',
    epochsLabel: 'Epochs',
    batchSizeLabel: 'Batch size',
    maxSeqLengthLabel: 'Max seq length',
    maxStepsLabel: 'Max steps (optional)',
    maxStepsPlaceholder: 'empty = epochs decide…',
    maxStepsHint: '1 - 100000',
    seedLabel: 'Seed',
    submitButton: 'Start training',
    submittingButton: 'Starting…',
    submitErrorFallback: 'Unable to start training job.',
    errorCodeLabel: 'Error code',
    validation: {
      baseModelRequired: 'Select a base model.',
      baseModelColabRepo: 'Enter a valid public Hugging Face repo id (org/name).',
      datasetRequired: 'Select or import a dataset.',
      methodRequired: 'Select a training method.',
      rankInt: 'Rank must be an integer.',
      rankRange: 'Rank must be between 4 and 128.',
      alphaInt: 'Alpha must be an integer.',
      alphaRange: 'Alpha must be between 1 and 512.',
      alphaExceedsRank: 'Alpha cannot exceed 8 times rank.',
      learningRateNumber: 'Enter a valid numeric learning rate.',
      learningRateRange: 'Learning rate must be greater than 0 and at most 1.',
      epochsInt: 'Epochs must be an integer.',
      epochsRange: 'Epochs must be between 1 and 10.',
      batchSizeInt: 'Batch size must be an integer.',
      batchSizeRange: 'Batch size must be between 1 and 64.',
      maxSeqLengthInt: 'Max sequence length must be an integer.',
      maxSeqLengthRange: 'Max sequence length must be between 128 and 8192.',
      maxStepsInt: 'Max steps must be an integer.',
      maxStepsRange: 'Max steps must be between 1 and 100000.',
      seedInt: 'Seed must be an integer.',
      seedRange: 'Seed must be between 0 and 2147483647.',
    },
  },
  job: {
    heading: 'Active Training Run',
    lastHeading: 'Latest Training Run',
    idleHeading: 'Training Progress',
    emptyDescription:
      'Start a LoRA or QLoRA run from the form on the left or inspect a run from history.',
    cancelButton: 'Cancel run',
    cancellingButton: 'Cancelling…',
    cancelErrorFallback: 'Unable to cancel the training job.',
    cancelledTitle: 'Training cancelled',
    cancelledDescription: 'No adapter was saved; output directory was cleaned up.',
    logsHeading: 'Training Logs',
    logsWaiting: 'Waiting for first optimizer step…',
    logsEmpty: 'No log lines available.',
    stepLabel: 'Step',
    lossLabel: 'Loss',
    lrLabel: 'LR',
    doneStepsLabel: 'Completed in',
    finalLossLabel: 'Final loss',
    errorCodeLabel: 'Error code',
    elapsedLabel: 'Elapsed time',
    colabSessionNote:
      'Colab runtimes disconnect after some hours and a compute cost applies (exact compute units are not exposed by Colab).',
    colabWarning2h: 'Long-run warning (2+ hours): the runtime may disconnect soon.',
    colabWarning4h:
      'Critical warning (4+ hours): high risk that the Colab runtime disconnects imminently and additional cost applies.',
  },
  runs: {
    heading: 'Training Runs History',
    subtitle: 'All training runs you started, newest first.',
    hideButton: 'Hide',
    showButton: 'Show',
    loading: 'Loading training runs…',
    loadErrorFallback: 'Unable to load training runs history.',
    emptyTitle: 'No training runs yet',
    emptyDescription: 'Submitted training runs will appear here with status, final loss, and adapter.',
    inspectButton: 'Details',
    loadingDetail: 'Loading run details…',
    detailErrorFallback: 'Unable to load training run details.',
    detailHeading: 'Run Details',
    closeDetailButton: 'Close details',
    rangeOf: 'of',
    localMachineShort: 'Local',
    paramMethodLabel: 'Method',
    paramRankAlphaLabel: 'Rank / Alpha',
    paramLrLabel: 'Learning rate',
    paramEpochsBatchLabel: 'Epochs / Batch',
    paramSeqStepsLabel: 'Seq len / Max steps',
    paramSeedLabel: 'Seed',
    epochsDecisionLabel: 'Epochs',
    durationLabel: 'Duration',
    finalLossLabel: 'Final loss',
    startedLabel: 'Started',
    logsHeading: 'Run Logs',
    logsLoading: 'Fetching logs from job stream…',
    logsEmpty: 'No logs recorded for this run.',
    artifactHeading: 'Resulting Adapter',
    artifactIdLabel: 'Artifact ID',
    artifactFormatLabel: 'Format',
    artifactSizeLabel: 'Size',
    artifactShaLabel: 'Manifest SHA-256',
    artifactFolderBadge: 'Folder',
    copyHashButton: 'Copy hash',
    copiedHashButton: 'Copied',
    copyHashAria: 'Copy adapter SHA-256 hash',
    evaluateLink: 'Open in Evaluation',
    noArtifactNotice: 'No adapter was produced for this run.',
  },
  errors: {
    dataset_too_large: 'The dataset file exceeds the 50 MB limit.',
    dataset_invalid: 'The JSONL dataset is invalid.',
    training_dataset_not_found: 'Training dataset not found.',
    training_run_not_found: 'Training run not found.',
    hardware_insufficient: 'Hardware is below the minimum requirement for this method.',
    training_running: 'Another training run is already queued or running.',
    training_dependency_missing:
      'Optional training packages (peft, trl, or bitsandbytes) are not installed.',
    alpha_rank_invalid: 'Alpha cannot exceed 8 times the rank.',
    training_failed: 'Training failed during execution.',
    interrupted: 'Training was interrupted before completion.',
    colab_not_connected: 'Google Colab is not connected.',
    colab_unavailable:
      'Google Colab has no free GPU right now, or you already have a runtime open (close it in Colab and retry).',
    colab_quota_error:
      'Google Colab has no free GPU right now, or you already have a runtime open (close it in Colab and retry).',
    colab_auth_error: 'Reconnect your Google account in Providers.',
    colab_not_found: 'Google Colab runtime was not found: retry starting the job.',
    machine_offline: 'The selected machine is offline.',
    base_model_not_supported_on_colab:
      'Only a public Hugging Face repo id (org/name) is supported on Colab.',
    job_type_not_supported_on_machine:
      'This job type is not supported on the selected machine.',
  },
};

const DICTIONARIES: Record<Language, TrainingTranslations> = {
  it: itTraining,
  en: enTraining,
};

export function getTrainingTranslations(language: Language): TrainingTranslations {
  return DICTIONARIES[language];
}

export function useTrainingT(): {
  language: Language;
  t: TranslationDictionary;
  tt: TrainingTranslations;
} {
  const { language, t } = useLanguage();
  return {
    language,
    t,
    tt: getTrainingTranslations(language),
  };
}

export function resolveTrainingErrorCodeMessage(
  code: string | null | undefined,
  t: TranslationDictionary,
  tt: TrainingTranslations,
  fallback: string | null = null,
): string | null {
  if (code) {
    const trainingCodes: Record<string, string> = tt.errors;
    if (Object.prototype.hasOwnProperty.call(trainingCodes, code)) {
      return trainingCodes[code] ?? fallback;
    }
    const globalCodes: Record<string, string> = t.errors.codes;
    if (Object.prototype.hasOwnProperty.call(globalCodes, code)) {
      return globalCodes[code] ?? fallback;
    }
  }
  return fallback;
}

export function mapTrainingErrorMessage(
  error: unknown,
  t: TranslationDictionary,
  tt: TrainingTranslations,
  fallback: string,
): string {
  if (error instanceof ApiError) {
    if (error.status === 403 && error.code !== 'csrf_invalid') {
      return t.errors.forbidden;
    }
    const trainingCodes: Record<string, string> = tt.errors;
    if (Object.prototype.hasOwnProperty.call(trainingCodes, error.code)) {
      return trainingCodes[error.code] ?? fallback;
    }
    return mapDomainErrorMessage(error, t, fallback);
  }
  return fallback;
}
