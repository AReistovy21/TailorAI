import type { Language } from '@/lib/i18n';
import type { CalibrationProfile } from './schemas';

export const LAYERS_NAV_LABEL: Record<Language, string> = {
  it: 'Analisi layer',
  en: 'Layer analysis',
};

export interface LayersDictionary {
  heading: string;
  subtitle: string;
  errorCodeLabel: string;
  forbiddenError: string;
  genericError: string;
  paginationRangeOf: string;
  previousPage: string;
  nextPage: string;
  retry: string;
  refresh: string;
  cancel: string;
  cancelling: string;
  notAvailable: string;
  unknownDate: string;
  calibration: {
    heading: string;
    subtitle: string;
    createHeading: string;
    profileLabel: string;
    profiles: Record<CalibrationProfile, string>;
    domainShareLabel: string;
    domainSharePlaceholder: string;
    domainSharePreview: string;
    createButton: string;
    creatingButton: string;
    loadingList: string;
    emptyTitle: string;
    emptyDescription: string;
    loadErrorFallback: string;
    createErrorFallback: string;
    colName: string;
    colProfile: string;
    colDomainShare: string;
    colSha256: string;
    colCreated: string;
    validation: {
      profileRequired: string;
      domainShareInvalid: string;
      domainShareRange: string;
    };
  };
  analysis: {
    heading: string;
    subtitle: string;
    artifactLabel: string;
    artifactFolderTag: string;
    artifactFileTag: string;
    calibrationSetLabel: string;
    maxTokensLabel: string;
    maxTokensPlaceholder: string;
    maxTokensHint: string;
    startButton: string;
    startingButton: string;
    cancelJobButton: string;
    loadingArtifacts: string;
    emptyArtifactsTitle: string;
    emptyArtifactsDescription: string;
    goToQuantization: string;
    missingCalibrationHint: string;
    loadErrorFallback: string;
    submitErrorFallback: string;
    analysesListLabel: string;
    loadingAnalyses: string;
    loadingSelectedAnalysis: string;
    emptyAnalysesTitle: string;
    emptyAnalysesDescription: string;
    tokensSummaryLabel: string;
    layersSummaryLabel: string;
    configHashLabel: string;
    chartHeading: string;
    chartAriaLabel: string;
    chartLegendDefault: string;
    chartLegendSelected: string;
    chartLegendLowPlan: string;
    chartTooltipLayer: string;
    chartTooltipContribution: string;
    chartTooltipMoE: string;
    tableAriaLabel: string;
    colLayer: string;
    colContribution: string;
    colShareBar: string;
    colExperts: string;
    denseLayerLabel: string;
    expertPrefix: string;
    validation: {
      artifactRequired: string;
      calibrationSetRequired: string;
      maxTokensInteger: string;
      maxTokensRange: string;
    };
  };
  mixed: {
    heading: string;
    subtitle: string;
    noAnalysisHint: string;
    analysisLabel: string;
    baseBitsLabel: string;
    lowBitsLabel: string;
    lowSharePercentLabel: string;
    lowSharePlaceholder: string;
    sensitiveBitsLabel: string;
    previewButton: string;
    previewingButton: string;
    previewErrorFallback: string;
    summaryLayersLabel: string;
    summaryBaseBitsLabel: string;
    summaryEstimatedBpwLabel: string;
    summaryEstimatedBpwNote: string;
    summaryOverridesCountLabel: string;
    rulesHeading: string;
    rulesSubtitle: string;
    ruleToggleAriaPrefix: string;
    ruleBitsAriaPrefix: string;
    colInclude: string;
    colPattern: string;
    colLayer: string;
    colReason: string;
    colBits: string;
    reasonSensitive: string;
    reasonLowContribution: string;
    globalLayerLabel: string;
    bitsUnit: string;
    quantizeHeading: string;
    quantizeSubtitle: string;
    sourceModelLabel: string;
    engineLabel: string;
    formatLabel: string;
    calibrationDatasetLabel: string;
    calibrationDatasetNone: string;
    machineLabel: string;
    localMachineShort: string;
    loadingQuantizeSetup: string;
    noFolderDownloads: string;
    noGgufOptions: string;
    startQuantizeButton: string;
    startingQuantizeButton: string;
    quantizeErrorFallback: string;
    cancelQuantizeButton: string;
    quantizeSucceededHint: string;
    goToQuantizationArtifacts: string;
    validation: {
      analysisRequired: string;
      lowBitsBelowBase: string;
      lowShareRange: string;
      sourceModelRequired: string;
      engineRequired: string;
      formatRequired: string;
    };
  };
  errorCodes: Record<string, string>;
}

const itLayers: LayersDictionary = {
  heading: 'Analisi layer & Precisione mista',
  subtitle:
    'Crea set di calibrazione, misura il contributo di ogni layer e avvia una quantizzazione GGUF a precisione mista.',
  errorCodeLabel: 'Codice errore',
  forbiddenError: 'Non hai i permessi per eseguire questa operazione.',
  genericError: 'Si è verificato un errore inatteso. Riprova tra poco.',
  paginationRangeOf: 'di',
  previousPage: 'Precedente',
  nextPage: 'Successiva',
  retry: 'Riprova',
  refresh: 'Aggiorna',
  cancel: 'Annulla',
  cancelling: 'Annullamento…',
  notAvailable: 'N/D',
  unknownDate: 'Data sconosciuta',
  calibration: {
    heading: '1. Set di calibrazione',
    subtitle:
      'Genera un testo di calibrazione bilanciando dominio specifico e testo generale per analisi e imatrix.',
    createHeading: 'Nuovo set di calibrazione',
    profileLabel: 'Profilo',
    profiles: {
      programmer: 'Programmatore',
      finance: 'Finanza',
      hr: 'Risorse umane (HR)',
    },
    domainShareLabel: 'Quota dominio (0–1)',
    domainSharePlaceholder: '0.7',
    domainSharePreview: 'Composizione',
    createButton: 'Crea set di calibrazione',
    creatingButton: 'Creazione…',
    loadingList: 'Caricamento set di calibrazione…',
    emptyTitle: 'Nessun set di calibrazione',
    emptyDescription:
      'Crea il primo set scegliendo un profilo e la quota di dominio per usarlo nelle analisi e in GGUF.',
    loadErrorFallback: 'Impossibile caricare i set di calibrazione.',
    createErrorFallback: 'Impossibile creare il set di calibrazione.',
    colName: 'Nome dataset',
    colProfile: 'Profilo',
    colDomainShare: 'Quota dominio',
    colSha256: 'SHA-256',
    colCreated: 'Creato',
    validation: {
      profileRequired: 'Seleziona un profilo valido.',
      domainShareInvalid: 'Inserisci un numero decimale valido.',
      domainShareRange: 'La quota dominio deve essere compresa tra 0 e 1.',
    },
  },
  analysis: {
    heading: '2. Analisi contributo layer',
    subtitle:
      'Esegue il set di calibrazione su una cartella modello e misura 1 meno la similarità coseno per blocco.',
    artifactLabel: 'Artifact modello (cartella)',
    artifactFolderTag: 'Cartella',
    artifactFileTag: 'File',
    calibrationSetLabel: 'Set di calibrazione',
    maxTokensLabel: 'Token massimi (opzionale)',
    maxTokensPlaceholder: '2048',
    maxTokensHint: 'Da 1 a 8192 token. Se vuoto, il backend usa 2048.',
    startButton: 'Avvia analisi layer',
    startingButton: 'Avvio analisi…',
    cancelJobButton: 'Annulla job',
    loadingArtifacts: 'Caricamento artifact e analisi…',
    emptyArtifactsTitle: 'Nessun artifact disponibile',
    emptyArtifactsDescription:
      'Serve almeno un artifact cartella (transformers) prima di poter avviare l’analisi dei layer.',
    goToQuantization: 'Vai a Quantizzazione',
    missingCalibrationHint: 'Crea almeno un set di calibrazione nella sezione 1 per avviare un’analisi.',
    loadErrorFallback: 'Impossibile caricare artifact e analisi.',
    submitErrorFallback: 'Impossibile avviare l’analisi dei layer.',
    analysesListLabel: 'Analisi salvate',
    loadingAnalyses: 'Caricamento elenco analisi…',
    loadingSelectedAnalysis: 'Caricamento dettagli analisi…',
    emptyAnalysesTitle: 'Nessuna analisi dei layer disponibile',
    emptyAnalysesDescription:
      'Avvia un’analisi sopra per vedere il grafico per layer e generare un piano a precisione mista.',
    tokensSummaryLabel: 'Token analizzati',
    layersSummaryLabel: 'Blocchi decoder',
    configHashLabel: 'Hash configurazione',
    chartHeading: 'Contributo per layer',
    chartAriaLabel: 'Grafico contributo per layer',
    chartLegendDefault: 'Blocco standard',
    chartLegendSelected: 'Blocco selezionato',
    chartLegendLowPlan: 'Bassa contribuzione nel piano',
    chartTooltipLayer: 'Layer',
    chartTooltipContribution: 'Contributo',
    chartTooltipMoE: 'Routing esperti MoE',
    tableAriaLabel: 'Tabella contributo per layer',
    colLayer: 'Layer',
    colContribution: 'Contributo',
    colShareBar: 'Intensità relativa',
    colExperts: 'Frequenza esperti (MoE)',
    denseLayerLabel: 'Denso (nessun router)',
    expertPrefix: 'E',
    validation: {
      artifactRequired: 'Seleziona un artifact.',
      calibrationSetRequired: 'Seleziona un set di calibrazione.',
      maxTokensInteger: 'Inserisci un numero intero valido.',
      maxTokensRange: 'Il numero di token deve essere compreso tra 1 e 8192.',
    },
  },
  mixed: {
    heading: '3. Piano a precisione mista & Quantizzazione',
    subtitle:
      'Genera override GGUF dai contributi per layer, regola i bit per tensore e avvia la quantizzazione.',
    noAnalysisHint: 'Seleziona o completa un’analisi dei layer per calcolare un piano a precisione mista.',
    analysisLabel: 'Analisi di riferimento',
    baseBitsLabel: 'Bit base',
    lowBitsLabel: 'Bit blocchi a basso contributo',
    lowSharePercentLabel: 'Quota blocchi bassi (%)',
    lowSharePlaceholder: '25',
    sensitiveBitsLabel: 'Bit tensori sensibili',
    previewButton: 'Genera anteprima piano',
    previewingButton: 'Calcolo piano…',
    previewErrorFallback: 'Impossibile calcolare il piano a precisione mista.',
    summaryLayersLabel: 'Blocchi totali',
    summaryBaseBitsLabel: 'Bit base',
    summaryEstimatedBpwLabel: 'Media stimata (bit/peso)',
    summaryEstimatedBpwNote: 'Stima approssimata, non una misurazione.',
    summaryOverridesCountLabel: 'Override attivi',
    rulesHeading: 'Regole per tensore proposte',
    rulesSubtitle:
      'Attiva o modifica i bit per ogni pattern regex prima di inviare tensorOverrides a GGUF.',
    ruleToggleAriaPrefix: 'Includi regola',
    ruleBitsAriaPrefix: 'Bit per',
    colInclude: 'Usa',
    colPattern: 'Pattern regex GGUF',
    colLayer: 'Blocco',
    colReason: 'Motivo',
    colBits: 'Bit',
    reasonSensitive: 'Sensibile',
    reasonLowContribution: 'Basso contributo',
    globalLayerLabel: 'Globale',
    bitsUnit: 'bit',
    quantizeHeading: 'Avvia quantizzazione GGUF con questo piano',
    quantizeSubtitle:
      'Usa solo il metodo gguf con le regole selezionate. Valuta poi l’artifact nella sezione Valutazione.',
    sourceModelLabel: 'Modello sorgente (cartella scaricata)',
    engineLabel: 'Engine target',
    formatLabel: 'Formato base GGUF',
    calibrationDatasetLabel: 'Dataset di calibrazione (opzionale)',
    calibrationDatasetNone: 'Nessun dataset',
    machineLabel: 'Macchina',
    localMachineShort: 'Locale',
    loadingQuantizeSetup: 'Caricamento modelli scaricati e opzioni GGUF…',
    noFolderDownloads:
      'Nessuna cartella modello scaricata trovata. Scarica prima un modello in Modelli.',
    noGgufOptions: 'Nessun formato GGUF abilitato per l’engine selezionato.',
    startQuantizeButton: 'Avvia quantizzazione mista',
    startingQuantizeButton: 'Avvio quantizzazione…',
    quantizeErrorFallback: 'Impossibile avviare la quantizzazione mista.',
    cancelQuantizeButton: 'Annulla quantizzazione',
    quantizeSucceededHint: 'Quantizzazione completata. Puoi confrontare il nuovo artifact in Valutazione.',
    goToQuantizationArtifacts: 'Apri Quantizzazione',
    validation: {
      analysisRequired: 'Seleziona un’analisi.',
      lowBitsBelowBase: 'I bit per i blocchi bassi devono essere inferiori ai bit base.',
      lowShareRange: 'La percentuale deve essere un intero tra 5 e 50.',
      sourceModelRequired: 'Seleziona un modello sorgente.',
      engineRequired: 'Seleziona un engine.',
      formatRequired: 'Seleziona un formato GGUF abilitato.',
    },
  },
  errorCodes: {
    artifact_not_found: 'L’artifact selezionato non esiste o non è accessibile.',
    calibration_set_not_found: 'Il set di calibrazione selezionato non è stato trovato.',
    analysis_not_found: 'L’analisi richiesta non esiste o non è accessibile.',
    analysis_unsupported:
      'Artifact non supportato: serve una cartella modello transformers con blocchi decoder.',
    analysis_out_of_memory: 'Memoria libera insufficiente sul dispositivo per eseguire l’analisi.',
    analysis_too_small:
      'Servono almeno 4 blocchi decoder per separare primo/ultimo blocco e fascia bassa.',
    invalid_low_bits: 'I bit per i blocchi a basso contributo devono essere inferiori ai bit base.',
    overrides_not_supported: 'Gli override per tensore sono supportati solo dal metodo gguf.',
    override_bits_unsupported: 'Valore bit non supportato (ammessi: 2, 3, 4, 5, 6, 8, 16).',
    override_pattern_invalid: 'Pattern regex non valido o più lungo di 200 caratteri.',
    recipe_invalid: 'La ricetta di quantizzazione non è valida.',
    unsafe_model_id: 'Identificativo modello non valido.',
    source_not_downloaded: 'Il modello sorgente non risulta scaricato come cartella.',
    dataset_not_found: 'Dataset di calibrazione non trovato nella cartella datasets.',
    engine_not_found: 'Engine selezionato non trovato.',
    machine_not_found: 'Macchina selezionata non trovata.',
    quantizer_not_found: 'Quantizer gguf non disponibile.',
    lab_database_unavailable: 'Database del lab non disponibile al momento.',
    csrf_invalid: 'Sessione non valida, ricarica la pagina o riprova.',
  },
};

const enLayers: LayersDictionary = {
  heading: 'Layer Analysis & Mixed Precision',
  subtitle:
    'Create calibration sets, measure per-layer contribution, and start a mixed-precision GGUF quantization.',
  errorCodeLabel: 'Error code',
  forbiddenError: 'You do not have permission to perform this action.',
  genericError: 'An unexpected error occurred. Please try again shortly.',
  paginationRangeOf: 'of',
  previousPage: 'Previous',
  nextPage: 'Next',
  retry: 'Retry',
  refresh: 'Refresh',
  cancel: 'Cancel',
  cancelling: 'Cancelling…',
  notAvailable: 'N/A',
  unknownDate: 'Unknown date',
  calibration: {
    heading: '1. Calibration Sets',
    subtitle:
      'Build a calibration text mixing domain data and general text for layer analysis and imatrix.',
    createHeading: 'New calibration set',
    profileLabel: 'Profile',
    profiles: {
      programmer: 'Programmer',
      finance: 'Finance',
      hr: 'Human Resources (HR)',
    },
    domainShareLabel: 'Domain share (0 to 1)',
    domainSharePlaceholder: '0.7',
    domainSharePreview: 'Mix',
    createButton: 'Create Calibration Set',
    creatingButton: 'Creating…',
    loadingList: 'Loading calibration sets…',
    emptyTitle: 'No calibration sets yet',
    emptyDescription:
      'Create your first set by picking a profile and domain share to use in layer analyses and GGUF.',
    loadErrorFallback: 'Unable to load calibration sets.',
    createErrorFallback: 'Unable to create calibration set.',
    colName: 'Dataset name',
    colProfile: 'Profile',
    colDomainShare: 'Domain share',
    colSha256: 'SHA-256',
    colCreated: 'Created',
    validation: {
      profileRequired: 'Select a valid profile.',
      domainShareInvalid: 'Enter a valid decimal number.',
      domainShareRange: 'Domain share must be between 0 and 1.',
    },
  },
  analysis: {
    heading: '2. Layer Contribution Analysis',
    subtitle:
      'Runs a calibration set through a model folder artifact and measures 1 minus cosine similarity per block.',
    artifactLabel: 'Model artifact (folder)',
    artifactFolderTag: 'Folder',
    artifactFileTag: 'File',
    calibrationSetLabel: 'Calibration set',
    maxTokensLabel: 'Max tokens (optional)',
    maxTokensPlaceholder: '2048',
    maxTokensHint: 'Integer between 1 and 8192. Defaults to 2048 when empty.',
    startButton: 'Start Layer Analysis',
    startingButton: 'Starting…',
    cancelJobButton: 'Cancel job',
    loadingArtifacts: 'Loading artifacts and analyses…',
    emptyArtifactsTitle: 'No artifacts available',
    emptyArtifactsDescription:
      'You need a transformers model folder artifact before running layer contribution analysis.',
    goToQuantization: 'Go to Quantization',
    missingCalibrationHint: 'Create at least one calibration set in section 1 to start an analysis.',
    loadErrorFallback: 'Unable to load artifacts and analyses.',
    submitErrorFallback: 'Unable to start layer analysis.',
    analysesListLabel: 'Saved analyses',
    loadingAnalyses: 'Loading analyses…',
    loadingSelectedAnalysis: 'Loading analysis details…',
    emptyAnalysesTitle: 'No layer analysis available',
    emptyAnalysesDescription:
      'Start an analysis above to inspect the per-layer chart and build a mixed-precision plan.',
    tokensSummaryLabel: 'Analyzed tokens',
    layersSummaryLabel: 'Decoder blocks',
    configHashLabel: 'Config hash',
    chartHeading: 'Layer contribution chart',
    chartAriaLabel: 'Layer contribution chart',
    chartLegendDefault: 'Standard block',
    chartLegendSelected: 'Selected block',
    chartLegendLowPlan: 'Low contribution in plan',
    chartTooltipLayer: 'Layer',
    chartTooltipContribution: 'Contribution',
    chartTooltipMoE: 'MoE expert routing',
    tableAriaLabel: 'Per-layer contribution table',
    colLayer: 'Layer',
    colContribution: 'Contribution',
    colShareBar: 'Relative level',
    colExperts: 'Expert routing frequency (MoE)',
    denseLayerLabel: 'Dense (no router)',
    expertPrefix: 'E',
    validation: {
      artifactRequired: 'Select an artifact.',
      calibrationSetRequired: 'Select a calibration set.',
      maxTokensInteger: 'Enter a valid whole number.',
      maxTokensRange: 'Max tokens must be between 1 and 8192.',
    },
  },
  mixed: {
    heading: '3. Mixed Precision Plan & Quantization',
    subtitle:
      'Propose GGUF overrides from a layer analysis, pick per-tensor bits, and start quantization.',
    noAnalysisHint: 'Select or complete a layer analysis to compute a mixed-precision plan.',
    analysisLabel: 'Source analysis',
    baseBitsLabel: 'Base bits',
    lowBitsLabel: 'Low-contribution bits',
    lowSharePercentLabel: 'Low-contribution share (%)',
    lowSharePlaceholder: '25',
    sensitiveBitsLabel: 'Sensitive tensor bits',
    previewButton: 'Preview Mixed Plan',
    previewingButton: 'Computing plan…',
    previewErrorFallback: 'Unable to compute mixed-precision plan.',
    summaryLayersLabel: 'Total blocks',
    summaryBaseBitsLabel: 'Base bits',
    summaryEstimatedBpwLabel: 'Estimated avg (bits/weight)',
    summaryEstimatedBpwNote: 'Rough estimate, not a measurement.',
    summaryOverridesCountLabel: 'Active overrides',
    rulesHeading: 'Proposed tensor rules',
    rulesSubtitle:
      'Toggle or adjust bit widths for each regex pattern before passing tensorOverrides to GGUF.',
    ruleToggleAriaPrefix: 'Include rule',
    ruleBitsAriaPrefix: 'Bits for',
    colInclude: 'Use',
    colPattern: 'GGUF regex pattern',
    colLayer: 'Block',
    colReason: 'Reason',
    colBits: 'Bits',
    reasonSensitive: 'Sensitive',
    reasonLowContribution: 'Low contribution',
    globalLayerLabel: 'Global',
    bitsUnit: 'bit',
    quantizeHeading: 'Start GGUF quantization with this plan',
    quantizeSubtitle:
      'Uses method gguf with your selected overrides. Evaluate the resulting artifact in Evaluation.',
    sourceModelLabel: 'Source model (downloaded folder)',
    engineLabel: 'Target engine',
    formatLabel: 'Base GGUF format',
    calibrationDatasetLabel: 'Calibration dataset (optional)',
    calibrationDatasetNone: 'No dataset',
    machineLabel: 'Machine',
    localMachineShort: 'Local',
    loadingQuantizeSetup: 'Loading downloaded models and GGUF options…',
    noFolderDownloads: 'No downloaded folder models found. Download a model folder in Models first.',
    noGgufOptions: 'No enabled GGUF format found for the selected engine.',
    startQuantizeButton: 'Start Mixed Quantization',
    startingQuantizeButton: 'Starting quantization…',
    quantizeErrorFallback: 'Unable to start mixed quantization.',
    cancelQuantizeButton: 'Cancel quantization',
    quantizeSucceededHint:
      'Quantization succeeded. Compare the new artifact in Evaluation.',
    goToQuantizationArtifacts: 'Open Quantization',
    validation: {
      analysisRequired: 'Select an analysis.',
      lowBitsBelowBase: 'Low bits must be strictly lower than base bits.',
      lowShareRange: 'Share must be an integer between 5 and 50.',
      sourceModelRequired: 'Select a source model.',
      engineRequired: 'Select an engine.',
      formatRequired: 'Select an enabled GGUF format.',
    },
  },
  errorCodes: {
    artifact_not_found: 'The selected artifact does not exist or is not accessible.',
    calibration_set_not_found: 'The selected calibration set was not found.',
    analysis_not_found: 'The requested layer analysis was not found.',
    analysis_unsupported:
      'Unsupported artifact: layer analysis requires a transformers folder artifact with decoder blocks.',
    analysis_out_of_memory: 'Not enough free device memory to run layer analysis.',
    analysis_too_small:
      'At least 4 decoder blocks are required so first, last, and low groups do not overlap.',
    invalid_low_bits: 'Low-contribution bits must be strictly lower than base bits.',
    overrides_not_supported: 'Tensor overrides are only supported for method gguf.',
    override_bits_unsupported: 'Unsupported override bit width (allowed: 2, 3, 4, 5, 6, 8, 16).',
    override_pattern_invalid: 'Invalid regex pattern or longer than 200 characters.',
    recipe_invalid: 'The quantization recipe is invalid.',
    unsafe_model_id: 'Unsafe model identifier.',
    source_not_downloaded: 'The source model is not downloaded as a folder.',
    dataset_not_found: 'Calibration dataset not found in datasets folder.',
    engine_not_found: 'Selected engine not found.',
    machine_not_found: 'Selected machine not found.',
    quantizer_not_found: 'GGUF quantizer plugin not found.',
    lab_database_unavailable: 'Lab database is currently unavailable.',
    csrf_invalid: 'Invalid session token, refresh the page or retry.',
  },
};

export function getLayersCopy(language: Language): LayersDictionary {
  return language === 'it' ? itLayers : enLayers;
}
