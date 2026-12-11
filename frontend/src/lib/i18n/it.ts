export interface TranslationDictionary {
  common: {
    appName: string;
    documentTitle: string;
    retry: string;
    cancel: string;
    cancelling: string;
    refresh: string;
    previous: string;
    next: string;
    unavailable: string;
    unknownDate: string;
    loading: string;
    tryAgain: string;
    notAvailableShort: string;
    orSeparator: string;
  };
  languageSwitch: {
    groupLabel: string;
    itLabel: string;
    enLabel: string;
  };
  approvals: {
    heading: string;
    subtitle: string;
    listLabel: string;
    empty: string;
    loading: string;
    askedAgo: string;
    approve: string;
    approving: string;
    notAllowed: string;
    loadError: string;
    actionError: string;
  };
  nav: {
    approvals: string;
    workspaceLabel: string;
    mainNavLabel: string;
    models: string;
    machines: string;
    quantization: string;
    evaluation: string;
    harness: string;
    settings: string;
    notes: string;
    noteImport: string;
    tutor: string;
    exams: string;
    flashcards: string;
    podcast: string;
    graph: string;
    files: string;
    drive: string;
    activeSession: string;
    signOut: string;
    signingOut: string;
    checkingSession: string;
    sessionVerifyError: string;
    openSidebar: string;
    closeSidebar: string;
    home: string;
    sessions: string;
    searchPlaceholder: string;
    searchSessions: string;
    newChat: string;
    noSessions: string;
    noSessionMatch: string;
  };
  settings: {
    heading: string;
    subtitle: string;
    tabListLabel: string;
    accountTabLabel: string;
    inferenceProfilesTabLabel: string;
    generalTitle: string;
    pageTransition: { label: string; description: string };
    drive: {
      title: string;
      description: string;
      loading: string;
      loadError: string;
      notConfigured: string;
      notConnected: string;
      connect: string;
      connecting: string;
      connectedAs: string;
      disconnect: string;
      disconnectConfirm: string;
      disconnectConfirmButton: string;
      cancel: string;
      disconnecting: string;
      folderTitle: string;
      folderNone: string;
      folderRoot: string;
      folderEmpty: string;
      folderLoading: string;
      folderLoadMore: string;
      folderShowMore: string;
      folderSearchPlaceholder: string;
      folderSearchLabel: string;
      folderSearchEmpty: string;
      folderSearchMinChars: string;
      folderSearching: string;
      folderChange: string;
      folderUse: string;
      folderUsing: string;
      folderOpenInFiles: string;
      syncNow: string;
      syncing: string;
      lastSync: string;
      neverSynced: string;
      editAllowed: string;
      editNotAllowed: string;
      allowEdit: string;
      allowEditHint: string;
      noticeConnected: string;
      noticeError: string;
      connectBadUrl: string;
    };
    calendar: {
      title: string;
      description: string;
      loading: string;
      loadError: string;
      notConnected: string;
      connect: string;
      connecting: string;
      connectedAs: string;
      syncAll: string;
      syncing: string;
      syncResult: string;
      disconnect: string;
      disconnecting: string;
      noticeConnected: string;
      noticeError: string;
      connectBadUrl: string;
    };
    ai: {
      keysGroup: string;
      title: string;
      description: string;
      loading: string;
      loadError: string;
      providers: {
        anthropic: string;
        gemini: string;
        claude_code: string;
        agy_gemini: string;
        bedrock: string;
      };
      claudeCodeNote: string;
      agyGeminiNote: string;
      bedrockNote: string;
      cliConnected: string;
      cliNotConnected: string;
      cliNotInstalled: string;
      cliConnect: string;
      cliDisconnect: string;
      cliDisconnectConfirm: string;
      cliDisconnectYes: string;
      cliOpenSignIn: string;
      cliUrlRefused: string;
      cliStepNote: string;
      cliAgyStepNote: string;
      cliCodeLabel: string;
      cliSubmitCode: string;
      cliCodeInvalid: string;
      cliLoginFailed: string;
      cliExpiryHint: string;
      configuredBadge: string;
      notConfiguredBadge: string;
      keyLabel: string;
      keyPlaceholder: string;
      keyHint: string;
      saveKey: string;
      savingKey: string;
      removeKey: string;
      removingKey: string;
      keyValidationError: string;
      providerLabel: string;
      modelLabel: string;
      modelPlaceholder: string;
      modelChoose: string;
      modelOther: string;
      savePreference: string;
      savingPreference: string;
      preferenceSaved: string;
      modelValidationError: string;
      ocrTitle: string;
      ocrDescription: string;
      ocrSameAsTutor: string;
      ocrSameAsTutorHint: string;
      ocrProviderLabel: string;
      ocrModelLabel: string;
      ocrSave: string;
      ocrSaving: string;
      ocrSaved: string;
      ocrRequiresTutorPref: string;
    };
    loadingStatus: string;
    loadErrorFallback: string;
  };
  auth: {
    signInTitle: string;
    signUpTitle: string;
    signInSubtitle: string;
    signUpSubtitle: string;
    verifySubtitle: string;
    modeNavLabel: string;
    emailLabel: string;
    emailPlaceholder: string;
    passwordLabel: string;
    passwordLoginPlaceholder: string;
    passwordSignupPlaceholder: string;
    submitSignIn: string;
    submitSignUp: string;
    submitting: string;
    forgotPasswordLink: string;
    showPassword: string;
    hidePassword: string;
    rememberMeLabel: string;
    continueWithGithub: string;
    continueWithGoogle: string;
    alreadyHaveAccount: string;
    signInLink: string;
    noAccount: string;
    createAccountLink: string;
    footerSecurity: string;
    hintMinLength: string;
    hintUppercase: string;
    hintSpecialChar: string;
    forgot: {
      subtitle: string;
      heading: string;
      description: string;
      submitEmailButton: string;
      sendingCodeButton: string;
      backToSignIn: string;
      codeHeading: string;
      neutralSentLead: string;
      neutralSentTrail: string;
      newPasswordLabel: string;
      newPasswordPlaceholder: string;
      resetButton: string;
      resettingButton: string;
    };
    validation: {
      emailRequired: string;
      emailMax: string;
      emailInvalid: string;
      passwordRequired: string;
      passwordMin: string;
      passwordMax: string;
      passwordUppercase: string;
      passwordSpecial: string;
      codeRequired: string;
    };
    verify: {
      heading: string;
      noEmailDescription: string;
      backToSignUp: string;
      sentLead: string;
      sentTrail: string;
      digitAriaPrefix: string;
      digitAriaOf: string;
      expiryFootnote: string;
      submitButton: string;
      submittingButton: string;
      didntGetCode: string;
      resend: string;
      resendInPrefix: string;
      sending: string;
      useDifferentEmail: string;
      sendNewCodeAction: string;
      wrongCodeGeneric: string;
      attemptsRemainingOne: string;
      attemptsRemainingPrefix: string;
      attemptsRemainingSuffix: string;
    };
    retryPrefix: string;
    notices: {
      invalidCredentialsTitle: string;
      invalidCredentialsDesc: string;
      emailTakenTitle: string;
      emailTakenDesc: string;
      codeExpiredTitle: string;
      codeExpiredDesc: string;
      tooManyWrongCodesTitle: string;
      tooManyWrongCodesDesc: string;
      tooManyAttemptsTitle: string;
      tooManyAttemptsDesc: string;
      emailNotVerifiedTitle: string;
      emailNotVerifiedDesc: string;
      enterCodeAction: string;
      oauthEmailUnverifiedGoogleTitle: string;
      oauthEmailUnverifiedGithubTitle: string;
      oauthEmailUnverifiedGenericTitle: string;
      oauthEmailUnverifiedDesc: string;
      oauthFailedGoogleTitle: string;
      oauthFailedGithubTitle: string;
      oauthFailedGenericTitle: string;
      oauthFailedDesc: string;
      pendingApprovalTitle: string;
      pendingApprovalDesc: string;
      signupClosedTitle: string;
      signupClosedDesc: string;
      mailUnavailableTitle: string;
      mailUnavailableDesc: string;
      csrfInvalidTitle: string;
      csrfInvalidDesc: string;
      invalidCodeTitle: string;
      invalidCodeDesc: string;
      passwordResetSuccessTitle: string;
      passwordResetSuccessDesc: string;
      unknownTitle: string;
      unknownDesc: string;
    };
  };
  setup: {
    heading: string;
    subtitleDefault: string;
    modelsCountSuffix: string;
    searchLabel: string;
    searchPlaceholder: string;
    searchButton: string;
    familyGroupLabel: string;
    familyHeading: string;
    catalogModeLabel: string;
    inferenceAvailable: string;
    fullCatalog: string;
    contextTokensLabel: string;
    contextRangeError: string;
    kvCacheLabel: string;
    bitUnit: string;
    updateEstimates: string;
    accessFilterLabel: string;
    allModels: string;
    openOnly: string;
    gatedOnly: string;
    scannedSuffix: string;
    compatibleSuffix: string;
    skippedSuffix: string;
    familiesErrorFallback: string;
    modelsErrorFallback: string;
    modelsLoading: string;
    emptyRunnable: string;
    emptyCatalog: string;
    modelsListRunnableHeading: string;
    modelsListCatalogHeading: string;
    updatedPrefix: string;
    gatedBadge: string;
    gatedRepoHint: string;
    openRepoHint: string;
    inspectAndDownload: string;
    offsetPrefix: string;
    contextShort: string;
    kvShort: string;
    ramVramLabel: string;
    gpuLayersShort: string;
    estimatedTag: string;
    estimatedParen: string;
    verdicts: {
      allGpuLabel: string;
      allGpuSummary: string;
      hybridLabel: string;
      hybridSummaryOf: string;
      hybridSummaryTail: string;
      tooBigLabel: string;
      tooBigSummary: string;
      unknownLabel: string;
      unknownSummary: string;
    };
    families: {
      llm: string;
      bert: string;
      embedding: string;
      mdl: string;
    };
    detail: {
      modelMissing: string;
      backToModels: string;
      paramsSuffix: string;
      hubSource: string;
      licensePrefix: string;
      maxContextPrefix: string;
      readingRequirements: string;
      requirementsErrorFallback: string;
      fitErrorFallback: string;
      hwCompatHeading: string;
      layersUnit: string;
      kvHeadsUnit: string;
      headDimPrefix: string;
      archUnavailable: string;
      fitUnknownNotice: string;
      contextLabel: string;
      kvBitsLabel: string;
      recalculate: string;
      calculatingFit: string;
      totalRequiredEstimated: string;
      gpuLayersEstimated: string;
      weightsEstimated: string;
      kvCacheEstimated: string;
      availableHardware: string;
      cpuCoresLabel: string;
    };
    quantization: {
      heading: string;
      subtitle: string;
      p3Badge: string;
      p3Preview: string;
      kldTitle: string;
      top1Title: string;
      colFile: string;
      colSize: string;
      colMeanKld: string;
      colTop1: string;
      p3Cell: string;
      noWeightFiles: string;
    };
    download: {
      gatedSubtitle: string;
      gatedNoticeDescription: string;
      gatedSettingsLink: string;
      gatedTokenCheckError: string;
      downloadButton: string;
      gatedDialogTitle: string;
      gatedUnavailableBadge: string;
      gatedDescription: string;
      accessTokenLabel: string;
      saveAndDownloadButton: string;
      openLicensePageButton: string;
      downloadingPrefix: string;
      etaLeftSuffix: string;
      etaSecondsUnit: string;
      etaMinutesUnit: string;
      etaHoursUnit: string;
      progressLabel: string;
      downloadedVerifiedPrefix: string;
      tryOnMachineButton: string;
      showInMachinesButton: string;
      manifestSha256: string;
      sha256Label: string;
      readyToDownload: string;
      downloadFolderButton: string;
      startingMessage: string;
      cancellingMessage: string;
      invalidDoneEvent: string;
      streamFailedFallback: string;
      streamConnectionLost: string;
      startFailedFallback: string;
      cancelFailedFallback: string;
      folderNotFoundError: string;
    };
    tryCard: {
      heading: string;
      subtitle: string;
      loadErrorFallback: string;
      engineLabel: string;
      noEnginesOption: string;
      engineInstalled: string;
      engineDeclared: string;
      servedModelLabel: string;
      servedModelPlaceholder: string;
      servedModelRequired: string;
      downloadedFileLabel: string;
      downloadFirstOption: string;
      promptLabel: string;
      promptPlaceholder: string;
      estimatedPrefix: string;
      runningButton: string;
      runButton: string;
      measuredPrefix: string;
      savedOnCardPrefix: string;
    };
  };
  jobs: {
    ariaLabel: string;
    heading: string;
    emptyDescription: string;
    connectingBadge: string;
    waitingBadge: string;
    queuedBadge: string;
    runningBadge: string;
    succeededBadge: string;
    failedBadge: string;
    cancelledBadge: string;
    connectingStream: string;
    streamErrorHeading: string;
    completionLabel: string;
    progressLabel: string;
    connectionError: string;
    invalidEventError: string;
    genericError: string;
  };
  errors: {
    generic: string;
    forbidden: string;
    networkFallback: string;
    codes: {
      plan_not_editable: string;
      attachments_too_large: string;
      unsupported_attachment_kind: string;
      drive_not_configured: string;
      drive_state_invalid: string;
      drive_consent_denied: string;
      drive_token_exchange_failed: string;
      drive_not_connected: string;
      drive_token_revoked: string;
      cli_not_connected: string;
      drive_scope_missing: string;
      drive_api_error: string;
      calendar_state_invalid: string;
      calendar_consent_denied: string;
      calendar_token_exchange_failed: string;
      calendar_not_connected: string;
      calendar_token_revoked: string;
      calendar_scope_missing: string;
      calendar_api_error: string;
      drive_sync_running: string;
      drive_no_folder: string;
      drive_unsupported_type: string;
      drive_file_too_large: string;
      drive_not_editable: string;
      drive_edit_not_allowed: string;
      drive_file_changed: string;
      drive_file_not_found: string;
      hub_access_denied: string;
      hub_unavailable: string;
      model_not_found: string;
      weight_file_not_found: string;
      machine_not_found: string;
      invalid_model_config: string;
      download_already_running: string;
      hash_unavailable: string;
      hash_mismatch: string;
      disk_full: string;
      model_download_not_found: string;
      inference_profile_not_found: string;
      project_name_taken: string;
      job_not_found: string;
      job_already_finished: string;
      job_cancelled: string;
      job_failed: string;
      engine_not_found: string;
      engine_already_installed: string;
      invalid_upload: string;
      invalid_local_engine: string;
      model_file_not_found: string;
      engine_not_installed: string;
      engine_start_failed: string;
      generation_running: string;
      generation_failed: string;
      invalid_model_file: string;
      invalid_model_kind: string;
      session_not_found: string;
      quantizer_not_found: string;
      source_not_downloaded: string;
      recipe_invalid: string;
      lab_database_unavailable: string;
      quantization_failed: string;
      dataset_not_found: string;
      profile_name_taken: string;
      profile_invalid: string;
      profile_not_found: string;
      artifact_not_found: string;
      no_records: string;
      dataset_mismatch: string;
      catalog_mismatch: string;
      unit_mismatch: string;
      evaluation_unsupported: string;
      evaluation_failed: string;
      csrf_invalid: string;
      invalid_csrf_payload: string;
      forbidden: string;
      colab_not_connected: string;
      colab_oauth_not_configured: string;
      recipe_not_supported_on_colab: string;
      colab_quota_error: string;
      colab_unavailable: string;
      colab_auth_error: string;
      colab_not_found: string;
      ai_provider_not_configured: string;
      ai_provider_not_found: string;
      ai_provider_has_no_key: string;
      ai_key_not_found: string;
      credentials_unavailable: string;
      note_not_found: string;
      no_files: string;
      too_many_files: string;
      invalid_source_kind: string;
      file_too_large: string;
      file_not_pdf: string;
      ocr_unavailable: string;
      ocr_not_configured: string;
      chat_not_found: string;
      ai_not_configured: string;
      web_not_available: string;
      agy_tool_blocked: string;
      research_running: string;
      plan_not_approved: string;
      no_report: string;
      already_appended: string;
      report_too_large: string;
      research_interrupted: string;
      research_failed: string;
      report_failed: string;
      mode_not_available: string;
      question_not_open: string;
      too_many_steps: string;
      model_failed: string;
      exam_not_found: string;
      exam_already_submitted: string;
      exam_generation_failed: string;
      suggestion_failed: string;
      exam_grading_failed: string;
      no_notes: string;
      node_not_found: string;
    };
  };
  notes: {
    heading: string;
    subtitle: string;
    newNote: string;
    importNotes: string;
    loading: string;
    loadError: string;
    emptyTitle: string;
    emptyDescription: string;
    updatedLabel: string;
    totalLabel: string;
    listLabel: string;
    originLocal: string;
    originDrive: string;
    searchPlaceholder: string;
    searchLabel: string;
    searchMinChars: string;
    searchLoading: string;
    searchError: string;
    searchEmptyTitle: string;
    searchEmptyDescription: string;
    searchGroupLocal: string;
    searchGroupDrive: string;
    searchDriveNotConnected: string;
    searchOpenSettings: string;
    searchUseSyncFolder: string;
    searchUsingSyncFolder: string;
    searchSyncFolderSaved: string;
    searchOpenInDrive: string;
    sourceKinds: {
      manual: string;
      upload: string;
      samsung: string;
      drive: string;
    };
    editor: {
      newHeading: string;
      editHeading: string;
      backToList: string;
      titleLabel: string;
      titlePlaceholder: string;
      bodyLabel: string;
      bodyPlaceholder: string;
      previewHeading: string;
      previewEmpty: string;
      saveButton: string;
      savingButton: string;
      savedBanner: string;
      deleteButton: string;
      deletingButton: string;
      confirmDeleteTitle: string;
      confirmDeleteBody: string;
      confirmDeleteAction: string;
      notFoundTitle: string;
      notFoundDescription: string;
      titleRequiredError: string;
      saveError: string;
      deleteError: string;
      sourceRefLabel: string;
    };
  };
  tutor: {
    heading: string;
    subtitle: string;
    newChat: string;
    creatingChat: string;
    chatsListLabel: string;
    loadingChats: string;
    loadChatsError: string;
    emptyChats: string;
    deleteChat: string;
    confirmDeleteChat: string;
    selectChatPrompt: string;
    loadingChat: string;
    loadChatError: string;
    notFoundChat: string;
    emptyMessages: string;
    youLabel: string;
    assistantLabel: string;
    searchingNotes: string;
    citationsLabel: string;
    artifactRun: string;
    artifactStop: string;
    artifactShowCode: string;
    artifactEnlarge: string;
    artifactShrink: string;
    artifactTitle: string;
    artifactTooLarge: string;
    inputLabel: string;
    inputPlaceholder: string;
    sendButton: string;
    sendingButton: string;
    aiNotConfiguredPrefix: string;
    aiNotConfiguredLink: string;
    streamError: string;
    searchChatsPlaceholder: string;
    noMatchingChats: string;
    collapseSidebar: string;
    expandSidebar: string;
    stopStreaming: string;
    questionLabel: string;
    dontKnowOption: string;
    confidenceLabel: string;
    thinkingLabel: string;
    thinkingPlaceholder: string;
    submitAnswer: string;
    submittingAnswer: string;
    enterSubmitsHint: string;
    answeredBadge: string;
    modelProviderLabel: string;
    modelNameLabel: string;
    modelNamePlaceholder: string;
    tokensSuffix: string;
    voiceStart: string;
    voiceStop: string;
    voiceUnsupported: string;
    voiceRecording: string;
    justNow: string;
    minutesAgo: string;
    hoursAgo: string;
    daysAgo: string;
    copyCode: string;
    copyTable: string;
    copyEquation: string;
    confidenceAria: string;
    answeredDontKnow: string;
    waitingForAnswer: string;
    deleteDialogHeading: string;
    deleteDialogBody: string;
    deleteConfirm: string;
    deleting: string;
    deleteFailed: string;
    dictate: string;
    modelPickerLabel: string;
    effortLabel: string;
    effortLow: string;
    effortMedium: string;
    effortHigh: string;
    modeLabel: string;
    modeTutor: string;
    modeTutorHint: string;
    modeExplainHint: string;
    explainHint: string;
    explainNoWeb: string;
    modeExplain: string;
    modeResearch: string;
    modeSoon: string;
    modeUnavailable: string;
    placeholderTutor: string;
    placeholderExplain: string;
    placeholderResearch: string;
    modeResearchHint: string;
    researchHint: string;
    researchNoWeb: string;
    planLabel: string;
    planOpen: string;
    planClose: string;
    panelResize: string;
    researchConsulting: string;
    attTitle: string;
    attNone: string;
    attWebOnly: string;
    attAdd: string;
    attRemove: string;
    attMissing: string;
    attFiles: string;
    attSaved: string;
    attSaving: string;
    attError: string;
    attPickerTitle: string;
    attFilter: string;
    attUp: string;
    attOpenFolder: string;
    attSelect: string;
    attEmptyFolder: string;
    attSelected: string;
    attMax: string;
    attUpload: string;
    attUploading: string;
    attUploadError: string;
    attConfirm: string;
    attCancel: string;
    attLoading: string;
    attLoadError: string;
    attRoot: string;
    planDraft: string;
    planApproved: string;
    planGoal: string;
    planSteps: string;
    planEdit: string;
    planApprove: string;
    planSave: string;
    planCancel: string;
    planTitleField: string;
    planGoalField: string;
    planStepField: string;
    planAddStep: string;
    planRemoveStep: string;
    planMoveUp: string;
    planMoveDown: string;
    planStatus: Record<'draft' | 'approved' | 'running' | 'done' | 'failed' | 'cancelled', string>;
    researchStart: string;
    researchRetry: string;
    researchRunning: string;
    researchElapsed: string;
    researchSearching: string;
    researchReading: string;
    researchStepState: Record<'pending' | 'running' | 'done' | 'failed', string>;
    researchCancel: string;
    researchCancelConfirm: string;
    researchCancelYes: string;
    researchCancelNo: string;
    researchCancelled: string;
    researchFailed: string;
    reportOpen: string;
    reportBadge: string;
    reportLabel: string;
    reportOpenInFiles: string;
    reportCopy: string;
    reportCopied: string;
    reportLoading: string;
    reportLoadError: string;
    reportRetry: string;
    placeholderFollowUp: string;
    followUpChipsLabel: string;
    followUpVerify: string;
    followUpMissing: string;
    followUpDeepen: string;
    appendToReport: string;
    appending: string;
    appendedToReport: string;
    appendOpenReport: string;
    planErrTitle: string;
    planErrGoal: string;
    planErrSteps: string;
    planErrQuestion: string;
    planActionError: string;
    newSessionTitle: string;
    newSessionHint: string;
  };
  exams: {
    heading: string;
    subtitle: string;
    listLabel: string;
    loading: string;
    loadError: string;
    emptyTitle: string;
    emptyDescription: string;
    createHeading: string;
    notesLabel: string;
    notesHint: string;
    notesEmpty: string;
    notesLoadError: string;
    selectNoteError: string;
    questionCountLabel: string;
    kindsLabel: string;
    kindMultipleChoice: string;
    kindOpen: string;
    selectKindError: string;
    createButton: string;
    creatingButton: string;
    generatingStatus: string;
    aiNotConfiguredPrefix: string;
    aiNotConfiguredLink: string;
    createError: string;
    statusSubmitted: string;
    statusPending: string;
    scoreLabel: string;
    createdLabel: string;
    openExam: string;
    reviewExam: string;
    deleteExam: string;
    confirmDelete: string;
    cancelDelete: string;
    deleteError: string;
    detail: {
      backToList: string;
      loading: string;
      notFoundTitle: string;
      notFoundDescription: string;
      loadError: string;
      questionPrefix: string;
      multipleChoiceLabel: string;
      openLabel: string;
      openPlaceholder: string;
      submitButton: string;
      submittingButton: string;
      submitError: string;
      reviewHeading: string;
      totalScoreLabel: string;
      yourAnswerLabel: string;
      noAnswerLabel: string;
      correctAnswerLabel: string;
      referenceAnswerLabel: string;
      feedbackLabel: string;
      questionScoreLabel: string;
    };
  };
  podcasts: {
    heading: string;
    subtitle: string;
    generate: string;
    generateButton: string;
    generating: string;
    busyHint: string;
    sources: string;
    selectError: string;
    noSources: string;
    generateError: string;
    loadError: string;
    retry: string;
    empty: string;
    emptyHint: string;
    styleLabel: string;
    lesson: string;
    dialogue: string;
    lengthLabel: string;
    short: string;
    medium: string;
    long: string;
    play: string;
    delete: string;
    deleteTitle: string;
    cancel: string;
    back: string;
    pause: string;
    resume: string;
    prev: string;
    next: string;
    speed: string;
    voice: string;
    voiceA: string;
    voiceB: string;
    default: string;
    progress: string;
    noSpeech: string;
    cloudVoices: string;
    cloudNotice: string;
    cloudError: string;
    transcript: string;
    minutes: string;
    area: string;
    noArea: string;
    created: string;
  };
  flashcards: {
    heading: string;
    subtitle: string;
    generate: string;
    generateButton: string;
    generating: string;
    addByHand: string;
    noArea: string;
    area: string;
    sources: string;
    count: string;
    selectError: string;
    countError: string;
    noSources: string;
    generateError: string;
    created: string;
    loadError: string;
    retry: string;
    empty: string;
    emptyHint: string;
    totalCount: string;
    dueCount: string;
    study: string;
    all: string;
    manage: string;
    nothingToStudy: string;
    front: string;
    back: string;
    flipHint: string;
    showFront: string;
    showBack: string;
    again: string;
    hard: string;
    good: string;
    easy: string;
    reviewError: string;
    finished: string;
    reviewed: string;
    backToDecks: string;
    exit: string;
    sessionLabel: string;
    add: string;
    edit: string;
    delete: string;
    save: string;
    cancel: string;
    deleteTitle: string;
    deleteDeck: string;
    deleteDeckTitle: string;
    deleteDeckBody: string;
    saveError: string;
    deckEmpty: string;
    deckEmptyHint: string;
  };
  study: {
    heading: string;
    subtitle: string;
    generateHeading: string;
    examType: string;
    typeChoice: string;
    typeOpen: string;
    typeMixed: string;
    typeSimulation: string;
    materialLabel: string;
    mouldLabel: string;
    useSuggested: string;
    sourceSearch: string;
    showAll: string;
    sourcesEmpty: string;
    allFolders: string;
    filterByFolder: string;
    simulationHint: string;
    generateExamButton: string;
    areaExams: string;
    areasHeading: string;
    addArea: string;
    pickFolderTitle: string;
    pickFolderEmpty: string;
    pickProgramTitle: string;
    programFile: string;
    chooseProgramFile: string;
    uploadProgramFile: string;
    pickProgramEmpty: string;
    pickLoading: string;
    noAreasTitle: string;
    noAreasDescription: string;
    loadError: string;
    actionError: string;
    addProgram: string;
    programDone: string;
    topics: string;
    nextExam: string;
    lastStudied: string;
    neverStudied: string;
    sessions7d: string;
    areaMenu: string;
    changeProgram: string;
    extractChecklist: string;
    extracting: string;
    removeArea: string;
    removeAreaBody: string;
    confirmRemove: string;
    openArea: string;
    close: string;
    checklist: string;
    checklistEmpty: string;
    needsExtraction: string;
    toggleError: string;
    studyWithTutor: string;
    generateExam: string;
    openFolder: string;
    areaHistory: string;
    historyHeading: string;
    historyEmpty: string;
    kindTutor: string;
    kindExam: string;
    kindManual: string;
    tutorPrefill: string;
    calendarHeading: string;
    prevMonth: string;
    nextMonth: string;
    today: string;
    addEvent: string;
    addEventOn: string;
    newEvent: string;
    editEvent: string;
    eventTitle: string;
    eventDate: string;
    eventTime: string;
    eventTimePicker: string;
    eventHour: string;
    eventMinute: string;
    eventTimeDone: string;
    eventTimeInvalid: string;
    eventArea: string;
    eventNoArea: string;
    eventNote: string;
    eventSave: string;
    eventDelete: string;
    eventSaveError: string;
    upcomingHeading: string;
    upcomingEmpty: string;
    errors: {
      ai_not_configured: string;
      ai_failed: string;
      no_text: string;
      name_taken: string;
      study_area_exists: string;
      program_not_supported: string;
    };
  };
  driveBrowser: {
    heading: string;
    rootLabel: string;
    breadcrumbLabel: string;
    listLabel: string;
    loading: string;
    loadError: string;
    emptyTitle: string;
    emptyDescription: string;
    showMore: string;
    notConnected: string;
    notConfigured: string;
    goToSettings: string;
    importVault: string;
    openFiles: string;
    openInDrive: string;
    openInDocs: string;
    otherHint: string;
    readOnly: string;
    docHint: string;
    changed: string;
    reload: string;
    noImagePaste: string;
    backToList: string;
  };
  tags: {
    heading: string;
    all: string;
    filterLabel: string;
    editorLabel: string;
    inputLabel: string;
    inputPlaceholder: string;
    remove: string;
    folderTag: string;
    suggest: string;
    suggesting: string;
    saveError: string;
    suggestError: string;
    loadError: string;
    aiNotConfiguredPrefix: string;
    aiNotConfiguredLink: string;
    more: string;
  };
  files: {
    heading: string;
    refresh: string;
    menuButton: string;
    menuLabel: string;
    moveTo: string;
    visibility: { hide: string; show: string; inherited: string; hint: string; count: string };
    sync: { running: string; done: string; failed: string };
    dnd: { self: string; descendant: string; same: string; skipped: string };
    subtitle: string;
    rootLabel: string;
    breadcrumbLabel: string;
    loading: string;
    loadError: string;
    emptyTitle: string;
    emptyDescription: string;
    listLabel: string;
    totalLabel: string;
    newFolder: string;
    newDocument: string;
    uploadPdf: string;
    uploadInputLabel: string;
    nameLabel: string;
    create: string;
    creating: string;
    uploading: string;
    kindFolder: string;
    kindMd: string;
    kindPdf: string;
    kindImage: string;
    unsaved: string;
    leaveConfirm: string;
    imageUploadError: string;
    mermaidError: string;
    sizeLabel: string;
    updatedLabel: string;
    open: string;
    rename: string;
    move: string;
    delete: string;
    download: string;
    backToList: string;
    save: string;
    saving: string;
    saved: string;
    saveError: string;
    editorLabel: string;
    modeEdit: string;
    modeRead: string;
    hideImages: string;
    listImagesHide: string;
    listImagesShow: string;
    showImages: string;
    pdfLabel: string;
    slash: {
      h1: string;
      h2: string;
      h3: string;
      bullet: string;
      numbered: string;
      todo: string;
      table: string;
      quote: string;
      code: string;
      divider: string;
      math: string;
      inlineMath: string;
      mermaid: string;
      link: string;
    };
    back: string;
    textHeading: string;
    viewOriginal: string;
    textEmpty: string;
    viewerError: string;
    moveTitle: string;
    moveHere: string;
    share: {
      action: string; title: string; emailLabel: string; permLabel: string; permR: string; permW: string; permRW: string;
      invite: string; invited: string; pending: string; revoke: string; listLabel: string; noShares: string;
      emailInvalid: string; loadError: string; inviteError: string; revokeError: string; close: string;
      addedBy: string; on: string; modified: string; by: string; sharedWithMe: string; sharedLoadError: string;
      sharedEmptyTitle: string; sharedEmptyBody: string; sharedListLabel: string; owner: string;
      backToFiles: string; backToShared: string; readOnly: string; mdOnly: string; save: string;
    };
    moveUp: string;
    moveNoFolders: string;
    deleteTitle: string;
    deleteBody: string;
    actionError: string;
    uploadTooLarge: string;
    uploadWrongType: string;
    vault: {
      button: string;
      busy: string;
      summary: string;
      skippedTitle: string;
      empty: string;
      progress: string;
      ink: { ocr_done: string; no_ink: string; ocr_unavailable: string; ink_failed: string; ocr_failed: string };
      reasons: { hidden_folder: string; hidden_file: string; unsupported_kind: string; name_taken: string; file_not_text: string; orphan_ink: string };
    };
    errors: {
      file_not_found: string;
      name_taken: string;
      invalid_name: string;
      unsupported_extension: string;
      invalid_pdf: string;
      file_too_large: string;
      payload_too_large: string;
      parent_not_folder: string;
      missing_file: string;
      not_a_folder: string;
      invalid_path: string;
      no_files: string;
      too_many_files: string;
      paths_mismatch: string;
    };
  };
  graph: {
    heading: string;
    subtitle: string;
    buildButton: string;
    buildingButton: string;
    selectNotesToggle: string;
    allNotesHint: string;
    selectedNotesCount: string;
    deleteButton: string;
    deleteTagButton: string;
    confirmDeleteTitle: string;
    confirmDeleteBody: string;
    confirmDeleteTagTitle: string;
    confirmDeleteTagBody: string;
    confirmDeleteAction: string;
    cancelDelete: string;
    deletingButton: string;
    deleteError: string;
    loading: string;
    loadError: string;
    emptyTitle: string;
    emptyDescription: string;
    emptyHint: string;
    aiNotConfiguredPrefix: string;
    aiNotConfiguredLink: string;
    buildError: string;
    ocrButton: string;
    ocrRunning: string;
    ocrError: string;
    logsHeading: string;
    graphAriaLabel: string;
    fitView: string;
    noChains: string;
    chainJustificationLabel: string;
    countNodes: string;
    countChains: string;
    chainsOpen: string;
    chainsTitle: string;
    chainsClose: string;
    searchPlaceholder: string;
    noMatch: string;
    propositionsHeading: string;
    buildingPill: string;
    stopBuild: string;
    buildCancelled: string;
    noPremises: string;
    implies: string;
    panel: {
      heading: string;
      closeAria: string;
      loading: string;
      loadError: string;
      quoteLabel: string;
      sourcesLabel: string;
      chainsLabel: string;
      openNote: string;
      noSources: string;
    };
  };
  stats: {
    tab: string;
    readiness: string;
    accuracy: string;
    reviews: string;
    cardsLabel: string;
    newCards: string;
    learning: string;
    mature: string;
    examScores: string;
    nextExam: string;
    topics: string;
    attention: string;
    hardCards: string;
    againTimes: string;
    lowData: string;
    noReviews: string;
    noData: string;
    loadError: string;
    focusHeading: string;
    focusEmpty: string;
    lowConfidence: string;
    mapHeading: string;
    mapHint: string;
    levelWeak: string;
    levelMid: string;
    levelStrong: string;
    levelNew: string;
    topicLine: string;
    overdueN: string;
    examsDone: string;
    noExamsYet: string;
    trendUp: string;
    trendDown: string;
    trendFlat: string;
    readinessLabel: string;
    moreTopics: string;
    mapEmpty: string;
    studyThese: string;
    streak: string;
    streakDays: string;
    reviewsPerDay: string;
    dueNext7: string;
    dueNow: string;
    lowAccuracy: string;
    overdueOne: string;
    overdueMany: string;
    weakExam: string;
    examSoonOne: string;
    examSoonMany: string;
    neverReviewedOne: string;
    neverReviewedMany: string;
    fromExam: string;
    fromExamCreated: string;
    fromExamNone: string;
    fromExamError: string;
    fromExamNotSubmitted: string;
    openFlashcards: string;
  };
}

export const it: TranslationDictionary = {
  common: {
    appName: 'TailorAI',
    documentTitle: 'TailorAI · Laboratorio locale',
    retry: 'Riprova',
    cancel: 'Annulla',
    cancelling: 'Annullamento…',
    refresh: 'Aggiorna',
    previous: 'Precedente',
    next: 'Successivo',
    unavailable: 'Non disponibile',
    unknownDate: 'Data sconosciuta',
    loading: 'Caricamento…',
    tryAgain: 'Riprova',
    notAvailableShort: 'N/D',
    orSeparator: 'oppure continua con',
  },
  languageSwitch: {
    groupLabel: 'Lingua',
    itLabel: 'IT',
    enLabel: 'EN',
  },
  approvals: {
    heading: 'Approvazioni',
    subtitle: 'Account in attesa della tua approvazione.',
    listLabel: 'Account in attesa',
    empty: 'Nessuno è in attesa',
    loading: 'Caricamento…',
    askedAgo: 'Richiesto',
    approve: 'Approva',
    approving: 'Approvazione…',
    notAllowed: 'Solo i proprietari possono vedere questa pagina.',
    loadError: 'Impossibile caricare gli account in attesa.',
    actionError: 'Impossibile approvare questo account.',
  },
  nav: {
    approvals: 'Approvazioni',
    workspaceLabel: 'Laboratorio locale',
    mainNavLabel: 'Navigazione principale',
    models: 'Modelli',
    machines: 'Macchine',
    quantization: 'Quantizzazione',
    evaluation: 'Valutazione',
    harness: 'Harness',
    settings: 'Impostazioni',
    notes: 'Note',
    noteImport: 'Importa note',
    tutor: 'Chat',
    exams: 'Esami',
    flashcards: 'Flashcard',
    podcast: 'Podcast',
    graph: 'Grafo',
    files: 'File',
    drive: 'Drive',
    activeSession: 'Sessione attiva',
    signOut: 'Esci',
    signingOut: 'Uscita…',
    checkingSession: 'Verifica della sessione…',
    sessionVerifyError: 'Impossibile verificare la sessione.',
    openSidebar: 'Apri la barra laterale',
    closeSidebar: 'Chiudi la barra laterale',
    home: 'Home',
    sessions: 'Sessioni',
    searchPlaceholder: 'Cerca…',
    searchSessions: 'Cerca nelle sessioni',
    newChat: 'Nuova chat',
    noSessions: 'Ancora nessuna sessione.',
    noSessionMatch: 'Nessuna sessione corrisponde.',
  },
  settings: {
    heading: 'Impostazioni',
    subtitle: "Gestisci le preferenze dell'account e i token per i servizi esterni.",
    tabListLabel: 'Sezioni Impostazioni',
    accountTabLabel: 'Account e token',
    inferenceProfilesTabLabel: 'Profili di inferenza',
    generalTitle: 'Generale',
    pageTransition: {
      label: 'Animazione al cambio pagina',
      description: 'Mostra il logo disegnato a schermo intero quando cambi pagina. Si disattiva da sola se il sistema chiede meno movimento.',
    },
    drive: {
      title: 'Google Drive',
      description: 'Collega il tuo Google Drive (sola lettura) e sincronizza una cartella nei tuoi File.',
      loading: 'Caricamento di Google Drive…',
      loadError: 'Impossibile leggere lo stato di Google Drive.',
      notConfigured: 'Google Drive non è configurato sul server. Imposta GOOGLE_DRIVE_CLIENT_ID e GOOGLE_DRIVE_CLIENT_SECRET e riavvia.',
      notConnected: 'Non collegato.',
      connect: 'Collega Google Drive',
      connecting: 'Apertura di Google…',
      connectedAs: 'Collegato come {email}',
      disconnect: 'Scollega',
      disconnectConfirm: 'Scollegare Google Drive? I file già scaricati restano nell\'app.',
      disconnectConfirmButton: 'Conferma',
      cancel: 'Annulla',
      disconnecting: 'Scollegamento…',
      folderTitle: 'Cartella di Drive',
      folderNone: 'Nessuna cartella scelta.',
      folderRoot: 'Il mio Drive',
      folderEmpty: 'Nessuna cartella qui.',
      folderLoading: 'Caricamento cartelle…',
      folderLoadMore: 'Carica altre',
      folderShowMore: 'Mostra altre',
      folderSearchPlaceholder: 'Cerca cartelle…',
      folderSearchLabel: 'Cerca cartelle di Drive',
      folderSearchEmpty: 'Nessuna cartella trovata.',
      folderSearchMinChars: 'Scrivi almeno 2 caratteri per cercare.',
      folderSearching: 'Ricerca cartelle…',
      folderChange: 'Cambia cartella',
      folderUse: 'Usa questa cartella',
      folderUsing: 'Salvataggio…',
      folderOpenInFiles: 'Apri in File: {name}',
      syncNow: 'Sincronizza ora',
      syncing: 'Avvio…',
      lastSync: 'Ultima sincronizzazione: {date}',
      neverSynced: 'Mai sincronizzato.',
      editAllowed: 'La modifica dei file di Drive è consentita.',
      editNotAllowed: 'I file di Drive sono in sola lettura.',
      allowEdit: 'Consenti la modifica',
      allowEditHint: "L'app chiede l'accesso completo a Drive solo per salvare le tue modifiche. Non elimina e non sposta mai file.",
      noticeConnected: 'Google Drive collegato.',
      noticeError: 'Collegamento a Google Drive non riuscito.',
      connectBadUrl: 'Indirizzo di accesso non valido.',
    },
    calendar: {
      title: 'Google Calendar',
      description: 'Invia i tuoi eventi di studio al calendario principale di Google (solo invio, il calendario non viene mai letto).',
      loading: 'Caricamento di Google Calendar…',
      loadError: 'Impossibile leggere lo stato di Google Calendar.',
      notConnected: 'Google Calendar non è collegato.',
      connect: 'Collega',
      connecting: 'Collegamento…',
      connectedAs: 'Collegato come {email}',
      syncAll: 'Invia tutti gli eventi',
      syncing: 'Invio…',
      syncResult: 'Inviati: {pushed}. Non riusciti: {failed}.',
      disconnect: 'Scollega',
      disconnecting: 'Scollegamento…',
      noticeConnected: 'Google Calendar collegato.',
      noticeError: 'Collegamento a Google Calendar non riuscito.',
      connectBadUrl: 'Indirizzo di accesso non valido.',
    },
    ai: {
      keysGroup: 'Chiavi API dei modelli',
      title: 'Provider',
      description:
        'Salva la chiave API del tuo provider e scegli il modello predefinito per la Chat.',
      loading: 'Caricamento impostazioni AI…',
      loadError: 'Impossibile caricare le impostazioni AI.',
      providers: {
        anthropic: 'Anthropic',
        gemini: 'Google Gemini',
        claude_code: 'Claude Code',
        agy_gemini: 'Gemini (agy)',
        bedrock: 'Qwen (Amazon Bedrock)',
      },
      claudeCodeNote: 'Usa il login di Claude Code su questo PC (nessuna chiave API necessaria).',
      agyGeminiNote: 'Usa il login di agy su questo PC (nessuna chiave API necessaria).',
      bedrockNote: 'Usa Amazon Bedrock dal server: nessuna chiave, i costi vanno sul conto AWS del server.',
      cliConnected: 'Connesso',
      cliNotConnected: 'Non connesso',
      cliNotInstalled: 'Non installato su questo server',
      cliConnect: 'Connetti',
      cliDisconnect: 'Disconnetti',
      cliDisconnectConfirm: 'Disconnettere questo account?',
      cliDisconnectYes: 'Sì, disconnetti',
      cliOpenSignIn: 'Apri la pagina di accesso',
      cliUrlRefused: 'Indirizzo di accesso non consentito: riprova più tardi.',
      cliStepNote: 'Dopo l’accesso la pagina mostra un codice: copialo e incollalo qui sotto.',
      cliAgyStepNote:
        'Dopo l’accesso la pagina può reindirizzare: incolla il codice o l’indirizzo completo mostrato nella barra del browser.',
      cliCodeLabel: 'Incolla il codice',
      cliSubmitCode: 'Invia',
      cliCodeInvalid: 'Inserisci il codice (una sola riga, massimo 2048 caratteri).',
      cliLoginFailed: 'Codice non valido o scaduto. Premi Connetti per riprovare.',
      cliExpiryHint: 'L’accesso in corso scade dopo 5 minuti.',
      configuredBadge: 'Configurato',
      notConfiguredBadge: 'Non configurato',
      keyLabel: 'Chiave API',
      keyPlaceholder: 'Incolla la chiave API…',
      keyHint: 'La chiave viene salvata cifrata sul server e non viene più mostrata.',
      saveKey: 'Salva chiave',
      savingKey: 'Salvataggio…',
      removeKey: 'Rimuovi chiave',
      removingKey: 'Rimozione…',
      keyValidationError: 'La chiave API deve contenere almeno 8 caratteri.',
      providerLabel: 'Provider',
      modelLabel: 'Modello',
      modelPlaceholder: 'Es. claude-sonnet-5-5 o gemini-2.5-flash…',
      modelChoose: 'Scegli un modello',
      modelOther: 'Altro…',
      savePreference: 'Salva preferenza',
      savingPreference: 'Salvataggio…',
      preferenceSaved: 'Preferenza AI salvata.',
      modelValidationError: 'Inserisci un identificativo modello valido (lettere, numeri, . : / -).',
      ocrTitle: 'Modello OCR',
      ocrDescription: 'Scegli il modello usato per leggere file scansionati e immagini.',
      ocrSameAsTutor: 'Stesso della Chat',
      ocrSameAsTutorHint: 'Usa automaticamente il provider e il modello predefiniti della Chat.',
      ocrProviderLabel: 'Provider OCR',
      ocrModelLabel: 'Modello OCR',
      ocrSave: 'Salva modello OCR',
      ocrSaving: 'Salvataggio…',
      ocrSaved: 'Preferenza OCR salvata.',
      ocrRequiresTutorPref: 'Configura prima un provider e un modello predefiniti per la Chat.',
    },
    loadingStatus: 'Verifica dello stato del token…',
    loadErrorFallback: 'Impossibile leggere lo stato del token Hugging Face.',
  },
  auth: {
    signInTitle: 'Accedi',
    signUpTitle: 'Registrati',
    signInSubtitle: 'Laboratorio locale · Accedi al tuo spazio di lavoro',
    signUpSubtitle: 'Laboratorio locale · Crea il tuo spazio di lavoro',
    verifySubtitle: 'Laboratorio locale · Verifica la tua email',
    modeNavLabel: 'Modalità di autenticazione',
    emailLabel: 'Indirizzo email',
    emailPlaceholder: 'alvise@tailorai.dev…',
    passwordLabel: 'Password',
    passwordLoginPlaceholder: 'Inserisci la password…',
    passwordSignupPlaceholder: 'Almeno 8 caratteri…',
    submitSignIn: 'Accedi',
    submitSignUp: 'Crea account',
    submitting: 'Attendere…',
    forgotPasswordLink: 'Password dimenticata?',
    showPassword: 'Mostra password',
    hidePassword: 'Nascondi password',
    rememberMeLabel: 'Resta connesso su questo dispositivo',
    continueWithGithub: 'Continua con GitHub',
    continueWithGoogle: 'Continua con Google',
    alreadyHaveAccount: 'Hai già un account?',
    signInLink: 'Accedi',
    noAccount: 'Non hai un account?',
    createAccountLink: 'Crea un account',
    footerSecurity: 'Sessione lato server · protetta da CSRF',
    hintMinLength: 'Almeno 8 caratteri',
    hintUppercase: 'Una lettera maiuscola',
    hintSpecialChar: 'Un carattere speciale (es. ! ? # $)',
    forgot: {
      subtitle: 'Laboratorio locale · Ripristina password',
      heading: 'Password dimenticata',
      description:
        'Inserisci il tuo indirizzo email per ricevere un codice a 6 cifre e impostare una nuova password.',
      submitEmailButton: 'Invia codice di ripristino',
      sendingCodeButton: 'Invio…',
      backToSignIn: 'Torna al login',
      codeHeading: 'Inserisci il codice e la nuova password',
      neutralSentLead: 'Se esiste un account per ',
      neutralSentTrail:
        ', abbiamo inviato un codice a 6 cifre. Inseriscilo qui sotto con la nuova password.',
      newPasswordLabel: 'Nuova password',
      newPasswordPlaceholder: 'Almeno 8 caratteri…',
      resetButton: 'Ripristina password',
      resettingButton: 'Ripristino…',
    },
    validation: {
      emailRequired: 'Inserisci il tuo indirizzo email.',
      emailMax: "L'email deve avere al massimo 254 caratteri.",
      emailInvalid: 'Inserisci un indirizzo email valido.',
      passwordRequired: 'Inserisci la password.',
      passwordMin: 'La password deve avere almeno 8 caratteri.',
      passwordMax: 'La password deve avere al massimo 128 caratteri.',
      passwordUppercase: 'La password deve contenere una lettera maiuscola.',
      passwordSpecial: 'La password deve contenere un carattere speciale.',
      codeRequired: 'Inserisci tutte le 6 cifre.',
    },
    verify: {
      heading: 'Controlla la tua email',
      noEmailDescription:
        'Parti dalla registrazione o dal login così sappiamo quale indirizzo email verificare.',
      backToSignUp: 'Torna alla registrazione',
      sentLead: 'Abbiamo inviato un codice a 6 cifre a ',
      sentTrail: '. Inseriscilo qui sotto per completare la creazione del tuo account.',
      digitAriaPrefix: 'Cifra',
      digitAriaOf: 'di',
      expiryFootnote: 'Il codice scade tra 10 minuti · 5 tentativi',
      submitButton: 'Verifica e continua',
      submittingButton: 'Verifica in corso…',
      didntGetCode: 'Non hai ricevuto il codice?',
      resend: 'Invia di nuovo',
      resendInPrefix: 'Invia di nuovo tra',
      sending: 'Invio…',
      useDifferentEmail: "Usa un'altra email",
      sendNewCodeAction: 'Invia un nuovo codice',
      wrongCodeGeneric: 'Codice errato o scaduto. Controlla le cifre o richiedine uno nuovo.',
      attemptsRemainingOne: 'Codice errato. 1 tentativo rimasto.',
      attemptsRemainingPrefix: 'Codice errato.',
      attemptsRemainingSuffix: 'tentativi rimasti.',
    },
    retryPrefix: 'Riprova disponibile tra',
    notices: {
      invalidCredentialsTitle: 'Email o password non validi',
      invalidCredentialsDesc: 'Controlla i tuoi dati e riprova.',
      emailTakenTitle: 'Email già registrata',
      emailTakenDesc: 'Esiste già un account con questa email. Accedi invece.',
      codeExpiredTitle: 'Questo codice è scaduto',
      codeExpiredDesc: 'I codice durano 10 minuti. Richiedine uno nuovo e riprova.',
      tooManyWrongCodesTitle: 'Troppi codici errati',
      tooManyWrongCodesDesc: 'Questo codice non è più valido. Richiedi un nuovo codice per continuare.',
      tooManyAttemptsTitle: 'Troppi tentativi',
      tooManyAttemptsDesc: 'Attendi qualche minuto prima di riprovare.',
      emailNotVerifiedTitle: 'Email non ancora verificata',
      emailNotVerifiedDesc: 'Inserisci il codice a 6 cifre che ti abbiamo inviato per accedere.',
      enterCodeAction: 'Inserisci codice',
      oauthEmailUnverifiedGoogleTitle: 'Google non ha potuto confermare la tua email',
      oauthEmailUnverifiedGithubTitle: 'GitHub non ha potuto confermare la tua email',
      oauthEmailUnverifiedGenericTitle: 'Il provider non ha potuto confermare la tua email',
      oauthEmailUnverifiedDesc:
        'Non possiamo collegare questo account in sicurezza. Accedi con la tua password.',
      oauthFailedGoogleTitle: 'Accesso con Google non completato',
      oauthFailedGithubTitle: 'Accesso con GitHub non completato',
      oauthFailedGenericTitle: 'Accesso non completato',
      oauthFailedDesc: 'La richiesta è stata annullata o è scaduta. Riprova o usa un altro metodo.',
      pendingApprovalTitle: 'In attesa di approvazione',
      pendingApprovalDesc: "Il proprietario deve approvare il tuo account prima che tu possa accedere. Potrai accedere appena sarà fatto.",
      signupClosedTitle: 'Registrazione chiusa',
      signupClosedDesc: 'Questo server accetta solo persone invitate.',
      mailUnavailableTitle: "Impossibile inviare l'email di verifica",
      mailUnavailableDesc: 'Il servizio email è temporaneamente non disponibile. Riprova tra poco.',
      csrfInvalidTitle: 'Verifica della sessione fallita',
      csrfInvalidDesc: 'Ricarica la pagina e riprova.',
      invalidCodeTitle: 'Codice errato o scaduto',
      invalidCodeDesc: 'Controlla le 6 cifre o richiedi un nuovo codice.',
      passwordResetSuccessTitle: 'Password aggiornata',
      passwordResetSuccessDesc: 'La tua password è stata modificata. Accedi con la nuova password.',
      unknownTitle: 'Impossibile completare la richiesta',
      unknownDesc: 'Riprova tra un momento.',
    },
  },
  setup: {
    heading: 'Modelli',
    subtitleDefault: 'Esplora il catalogo locale e su Hub con stima di adattamento hardware.',
    modelsCountSuffix: 'modelli disponibili nel filtro corrente',
    searchLabel: 'Cerca modelli',
    searchPlaceholder: 'Cerca modelli, quantizzazioni…',
    searchButton: 'Cerca',
    familyGroupLabel: 'Famiglia',
    familyHeading: 'Famiglia',
    catalogModeLabel: 'Modalità catalogo',
    inferenceAvailable: 'Inferenza disponibile',
    fullCatalog: 'Catalogo completo',
    contextTokensLabel: 'Contesto (token)',
    contextRangeError: 'Inserisci un valore compreso tra 1 e 10.000.000 token.',
    kvCacheLabel: 'Cache KV',
    bitUnit: 'bit',
    updateEstimates: 'Aggiorna stime',
    accessFilterLabel: 'Filtro accesso',
    allModels: 'Tutti i modelli',
    openOnly: 'Solo aperti',
    gatedOnly: 'Solo riservati',
    scannedSuffix: 'analizzati',
    compatibleSuffix: 'compatibili',
    skippedSuffix: 'saltati',
    familiesErrorFallback: 'Impossibile caricare le famiglie di modelli.',
    modelsErrorFallback: 'Impossibile caricare il catalogo dei modelli.',
    modelsLoading: 'Ricerca e stima di adattamento dei modelli…',
    emptyRunnable:
      'Nessun modello compatibile trovato in questa pagina. Passa a Catalogo completo o riduci il contesto.',
    emptyCatalog: 'Nessun modello corrisponde ai filtri selezionati.',
    modelsListRunnableHeading: 'Modelli compatibili stimati',
    modelsListCatalogHeading: 'Modelli del catalogo',
    updatedPrefix: 'Aggiornato',
    gatedBadge: 'Riservato',
    gatedRepoHint: 'Repository ad accesso riservato (richiede HF_TOKEN sul server)',
    openRepoHint: 'Repository aperto · ispeziona i pesi e la stima di adattamento',
    inspectAndDownload: 'Ispeziona e scarica',
    offsetPrefix: 'Offset',
    contextShort: 'Contesto',
    kvShort: 'KV',
    ramVramLabel: 'RAM/VRAM',
    gpuLayersShort: 'layer GPU',
    estimatedTag: 'stimato',
    estimatedParen: '(stimato)',
    verdicts: {
      allGpuLabel: 'Tutto su GPU',
      allGpuSummary: 'Tutto su GPU · stimato',
      hybridLabel: 'Ibrido GPU + RAM',
      hybridSummaryOf: 'di',
      hybridSummaryTail: 'layer su GPU · stimato',
      tooBigLabel: 'Troppo grande',
      tooBigSummary: 'Troppo grande · stimato',
      unknownLabel: 'Sconosciuto',
      unknownSummary: 'Sconosciuto · stimato',
    },
    families: {
      llm: 'Generazione testo, codice e ragionamento',
      bert: 'Classificazione, tagging ed estrazione',
      embedding: 'Ricerca semantica e vettori di testo',
      mdl: 'Modelli decisionali non autoregressivi',
    },
    detail: {
      modelMissing: 'Identificativo del modello mancante.',
      backToModels: 'Torna ai Modelli',
      paramsSuffix: 'parametri',
      hubSource: 'Hugging Face Hub',
      licensePrefix: 'Licenza:',
      maxContextPrefix: 'Contesto max',
      readingRequirements: 'Lettura dei requisiti e dei file pesi dal repository…',
      requirementsErrorFallback: 'Impossibile leggere i requisiti del modello.',
      fitErrorFallback: 'Impossibile calcolare la stima delle risorse.',
      hwCompatHeading: 'Compatibilità hardware',
      layersUnit: 'layer',
      kvHeadsUnit: 'KV head',
      headDimPrefix: 'head_dim',
      archUnavailable: 'Metadati architetturali non disponibili',
      fitUnknownNotice:
        'Stima non disponibile: il repository non ha config.json. Puoi comunque scaricare il file pesi.',
      contextLabel: 'Contesto',
      kvBitsLabel: 'Bit KV',
      recalculate: 'Ricalcola',
      calculatingFit: 'Calcolo stima in corso…',
      totalRequiredEstimated: 'Totale richiesto (stimato)',
      gpuLayersEstimated: 'Layer GPU (stimato)',
      weightsEstimated: 'Pesi (stimato)',
      kvCacheEstimated: 'Cache KV (stimato)',
      availableHardware: 'Hardware disponibile',
      cpuCoresLabel: 'core CPU',
    },
    quantization: {
      heading: 'Analisi quantizzazione',
      subtitle: 'Seleziona un file pesi qui sotto per aggiornare la stima hardware.',
      p3Badge: 'I risultati di valutazione arrivano con la fase P3',
      p3Preview: 'Anteprima P3',
      kldTitle: 'Benchmark KLD (più basso è meglio)',
      top1Title: 'Accuratezza Top-1 % (più alta è meglio)',
      colFile: 'Quant / File',
      colSize: 'Dimensione',
      colMeanKld: 'KLD medio',
      colTop1: 'Top-1',
      p3Cell: 'P3',
      noWeightFiles: 'Nessun file pesi rilevato in questo repository.',
    },
    download: {
      gatedSubtitle: 'Modello riservato · accetta la licenza su Hugging Face, poi aggiungi il token',
      gatedNoticeDescription:
        'Aggiungi un token Hugging Face nelle Impostazioni per scaricare i modelli ad accesso riservato.',
      gatedSettingsLink: 'Aggiungi token HF',
      gatedTokenCheckError:
        'Impossibile verificare lo stato del token Hugging Face in questo momento.',
      downloadButton: 'Scarica',
      gatedDialogTitle: 'Accesso Hugging Face richiesto',
      gatedUnavailableBadge: "L'inserimento del token non è ancora disponibile",
      gatedDescription:
        'Questo modello è ad accesso riservato. Accetta la sua licenza su Hugging Face, poi incolla un token di accesso abilitato.',
      accessTokenLabel: 'Token di accesso',
      saveAndDownloadButton: 'Salva e scarica',
      openLicensePageButton: 'Apri pagina licenza',
      downloadingPrefix: 'Download in corso',
      etaLeftSuffix: 'rimasti',
      etaSecondsUnit: 's',
      etaMinutesUnit: 'min',
      etaHoursUnit: 'h',
      progressLabel: 'Avanzamento download pesi modello',
      downloadedVerifiedPrefix: 'Scaricato · SHA-256 verificato',
      tryOnMachineButton: 'Prova su questa macchina',
      showInMachinesButton: 'Mostra in Macchine',
      manifestSha256: 'SHA-256 del manifest:',
      sha256Label: 'SHA-256:',
      readyToDownload: 'Pronto per il download',
      downloadFolderButton: 'Scarica cartella',
      startingMessage: 'Avvio del download…',
      cancellingMessage: 'Annullamento richiesto…',
      invalidDoneEvent: 'Ricevuto un evento di completamento non valido.',
      streamFailedFallback: 'Si è verificato un errore durante il download del modello.',
      streamConnectionLost: 'Connessione allo stream di download interrotta.',
      startFailedFallback: 'Impossibile avviare il download del modello.',
      cancelFailedFallback: 'Impossibile annullare il download.',
      folderNotFoundError:
        'Il repository non contiene una cartella modello scaricabile: servono config.json e almeno un file .safetensors.',
    },
    tryCard: {
      heading: 'Prova su questa macchina',
      subtitle: 'Esegue il file scaricato una volta tramite generazione in streaming.',
      loadErrorFallback: 'Impossibile caricare motori o download.',
      engineLabel: 'Motore',
      noEnginesOption: 'Nessun motore registrato',
      engineInstalled: 'installato',
      engineDeclared: 'dichiarato',
      servedModelLabel: 'Modello servito',
      servedModelPlaceholder: 'es. llama3.2:latest…',
      servedModelRequired: 'Inserisci il nome del modello servito.',
      downloadedFileLabel: 'File scaricato',
      downloadFirstOption: 'Scarica prima un file pesi',
      promptLabel: 'Prompt',
      promptPlaceholder: 'Spiega in due frasi cosa fa la quantizzazione a un modello linguistico…',
      estimatedPrefix: 'Stimato',
      runningButton: 'In esecuzione…',
      runButton: 'Esegui su questa macchina',
      measuredPrefix: 'Misurato',
      savedOnCardPrefix: 'Salvato su questa scheda',
    },
  },
  jobs: {
    ariaLabel: 'Avanzamento job',
    heading: 'Avanzamento job',
    emptyDescription:
      'Nessun job selezionato. Avvia o seleziona un job per seguirne lo stato in tempo reale.',
    connectingBadge: 'Connessione…',
    waitingBadge: 'In attesa',
    queuedBadge: 'In coda',
    runningBadge: 'In esecuzione',
    succeededBadge: 'Completato',
    failedBadge: 'Non riuscito',
    cancelledBadge: 'Annullato',
    connectingStream: 'Connessione allo stream del job…',
    streamErrorHeading: 'Errore durante lo streaming',
    completionLabel: 'Completamento',
    progressLabel: 'Avanzamento del job',
    connectionError:
      'Impossibile collegarsi allo stream del job. Verifica i permessi o riprova più tardi.',
    invalidEventError: 'Ricevuto un aggiornamento non valido dallo stream del job.',
    genericError: "Si è verificato un errore durante l'esecuzione del job.",
  },
  errors: {
    generic: 'Si è verificato un errore imprevisto.',
    forbidden: 'Non hai i permessi per eseguire questa operazione.',
    networkFallback: 'Errore di rete.',
    codes: {
      attachments_too_large: 'Troppi file negli allegati (massimo 50 dopo aver aperto le cartelle).',
      unsupported_attachment_kind: 'Si possono allegare solo file md, pdf e cartelle.',
      plan_not_editable: 'Questo piano è già approvato e non si può più modificare.',
      drive_not_configured: 'Google Drive non è configurato sul server.',
      drive_state_invalid: 'Richiesta di collegamento scaduta o non valida. Riprova.',
      drive_consent_denied: 'Hai negato l\'accesso a Google Drive.',
      drive_token_exchange_failed: 'Google non ha accettato il collegamento. Riprova.',
      drive_not_connected: 'Google Drive non è collegato.',
      drive_token_revoked: "L'accesso a Google Drive è stato revocato. Collegalo di nuovo.",
      cli_not_connected: 'Questo provider non è connesso: collega prima il tuo account.',
      drive_scope_missing: 'Google non ha concesso la lettura di Drive. Riprova e spunta il permesso di Drive.',
      drive_api_error: 'Google Drive non ha risposto correttamente. Riprova più tardi.',
      calendar_state_invalid: 'Richiesta di collegamento scaduta o non valida. Riprova.',
      calendar_consent_denied: 'Hai negato l\'accesso a Google Calendar.',
      calendar_token_exchange_failed: 'Google non ha accettato il collegamento. Riprova.',
      calendar_not_connected: 'Google Calendar non è collegato.',
      calendar_token_revoked: 'L\'accesso a Google Calendar è stato revocato. Collegalo di nuovo.',
      calendar_scope_missing: 'Google non ha concesso il permesso sul calendario. Riprova e spunta il permesso.',
      calendar_api_error: 'Google Calendar non ha risposto correttamente. Riprova più tardi.',
      drive_sync_running: 'Una sincronizzazione è già in corso.',
      drive_no_folder: 'Scegli prima una cartella di Drive.',
      drive_unsupported_type: 'Questo tipo di file non si può aprire qui.',
      drive_file_too_large: 'Il file è troppo grande per essere aperto qui.',
      drive_not_editable: 'Questo file non si può modificare.',
      drive_edit_not_allowed: 'La modifica non è consentita: consentila nelle Impostazioni.',
      drive_file_changed: 'Il file è cambiato su Drive. Ricaricalo prima di salvare.',
      drive_file_not_found: 'Il file non esiste più su Drive.',
      hub_access_denied:
        'Accesso negato da Hugging Face Hub. Per i modelli riservati verifica che HF_TOKEN sia configurato sul server e che la licenza sia stata accettata.',
      hub_unavailable:
        'Hugging Face Hub non è raggiungibile al momento o ha restituito un errore imprevisto. Riprova tra poco.',
      model_not_found: 'Modello non trovato su Hugging Face Hub.',
      weight_file_not_found: 'Il file pesi selezionato non è stato trovato nel repository.',
      machine_not_found: 'Macchina assente.',
      invalid_model_config: 'Configurazione del modello non valida per il calcolo della stima.',
      download_already_running:
        'Un download per questo modello (stesso file o cartella) è già in corso.',
      hash_unavailable:
        'Impossibile verificare l’integrità: Hugging Face Hub non fornisce un hash SHA-256 per questo file.',
      hash_mismatch: 'Verifica SHA-256 fallita: il file scaricato è stato eliminato.',
      disk_full: 'Spazio su disco insufficiente per completare il download.',
      model_download_not_found: 'Il modello scaricato non esiste più.',
      inference_profile_not_found: 'Il profilo di inferenza non esiste più.',
      project_name_taken: 'Esiste già un progetto con questo nome.',
      job_not_found: 'Il job non esiste più o non è accessibile.',
      job_already_finished: 'Il job è già terminato e non può essere annullato.',
      job_cancelled: 'Il job è stato annullato.',
      job_failed: "Si è verificato un errore durante l'esecuzione del job.",
      engine_not_found: 'Motore non trovato.',
      engine_already_installed: 'Un motore con questo nome è già installato.',
      invalid_upload: 'Nessun file valido caricato o eseguibile mancante.',
      invalid_local_engine: 'Eseguibile non avviabile o --host non loopback.',
      model_file_not_found:
        'Il file del modello selezionato non è stato trovato nella cartella locale.',
      engine_not_installed:
        'Il motore selezionato non è installato o non ha una sessione attiva su questa macchina.',
      engine_start_failed: 'Impossibile avviare il motore selezionato.',
      generation_running:
        'È già in corso una generazione per questo utente. Attendi la fine o annullala.',
      generation_failed: 'Errore del motore durante la generazione della risposta.',
      invalid_model_file: 'Il percorso del file modello non è valido.',
      invalid_model_kind:
        'Il motore scelto non accetta questo tipo di modello (file locale vs modello servito).',
      session_not_found: 'La sessione motore selezionata non è più attiva.',
      quantizer_not_found: 'Plugin di quantizzazione non trovato per questo metodo e formato.',
      source_not_downloaded: 'La cartella del modello sorgente non risulta scaricata sul disco.',
      recipe_invalid: 'La ricetta di quantizzazione non è valida.',
      lab_database_unavailable: 'Il database locale del laboratorio non è al momento disponibile.',
      quantization_failed: 'La quantizzazione non è riuscita durante l’esecuzione.',
      dataset_not_found: 'Dataset di calibrazione non trovato.',
      profile_name_taken: 'Esiste già un profilo con questo nome.',
      profile_invalid: 'Le opzioni del profilo non sono valide per il motore selezionato.',
      profile_not_found: 'Il profilo non esiste più o non è accessibile.',
      artifact_not_found: 'Artefatto non trovato.',
      no_records: 'Uno dei due artefatti non ha misure registrate per questo dataset.',
      dataset_mismatch: 'I due artefatti usano dataset diversi.',
      catalog_mismatch: 'I KPI sono stati misurati con cataloghi diversi.',
      unit_mismatch: 'Lo stesso KPI ha unità di misura diverse.',
      evaluation_unsupported: 'Questo tipo di artefatto non è supportato per la valutazione.',
      evaluation_failed: 'La valutazione non è riuscita durante l’esecuzione.',
      csrf_invalid: 'Sessione non valida, ricarica la pagina.',
      invalid_csrf_payload: 'Sessione non valida, ricarica la pagina.',
      forbidden: 'Non hai i permessi per eseguire questa operazione.',
      colab_not_connected: 'Google Colab non è collegato.',
      colab_oauth_not_configured: 'Colab non è configurato su questo server.',
      recipe_not_supported_on_colab:
        'Questa ricetta non è supportata su Colab: usa GGUF standard (Q4_K_M, Q5_K_M, Q6_K, Q8_0) senza calibrazione né override dei tensori.',
      colab_quota_error:
        'Google Colab non ha GPU libere al momento, oppure hai già un runtime aperto (chiudilo in Colab e riprova).',
      colab_unavailable:
        'Google Colab non ha GPU libere al momento, oppure hai già un runtime aperto (chiudilo in Colab e riprova).',
      colab_auth_error: 'Ricollega il tuo account Google in Provider.',
      colab_not_found: 'Runtime Google Colab non trovato: riprova ad avviare il lavoro.',
      ai_provider_not_configured: 'Salva prima una chiave API per questo provider.',
      ai_provider_not_found: 'Provider AI non trovato.',
      ai_provider_has_no_key: 'Questo provider non usa una chiave API.',
      ai_key_not_found: 'Nessuna chiave salvata per questo provider.',
      credentials_unavailable: 'Il server non ha una chiave di cifratura configurata.',
      note_not_found: 'Nota non trovata.',
      no_files: 'Seleziona almeno un file da importare.',
      too_many_files: 'Puoi importare al massimo 20 file alla volta.',
      invalid_source_kind: 'Origine selezionata non valida.',
      file_too_large: 'Il file supera il limite di 10 MB.',
      file_not_pdf: 'Il file non è un PDF valido.',
      ocr_unavailable:
        'Questo file è un’immagine o un PDF scansionato senza testo selezionabile e il servizio OCR non è attivo sul server.',
      ocr_not_configured: 'Nessun modello OCR scelto: sceglilo nelle impostazioni AI.',
      chat_not_found: 'Chat non trovata.',
      ai_not_configured:
        'Configura un provider, un modello e una chiave API nelle Impostazioni AI prima di usare la Chat.',
      question_not_open: 'Questa domanda non è più aperta per una risposta.',
      web_not_available: 'Questo provider non ha accesso al web: scegli Claude Code, Gemini (agy), Google Gemini o Anthropic per usare Spiegazione.',
      agy_tool_blocked: 'Gemini (agy) ha provato a usare uno strumento non consentito: la risposta è stata interrotta.',
      research_running: 'Una ricerca è già in corso per questo piano.',
      plan_not_approved: 'Approva il piano prima di avviare la ricerca.',
      no_report: "Questa chat non ha un report a cui aggiungere.",
      already_appended: "Questa risposta è già nel report.",
      report_too_large: "Il report diventerebbe troppo grande: non posso aggiungere altro.",
      research_interrupted: 'La ricerca è stata interrotta (il server si è riavviato). Puoi riprovare.',
      research_failed: 'La ricerca non è riuscita. Riprova.',
      report_failed: 'Non è stato possibile salvare il report. Riprova.',
      mode_not_available: 'Questa modalità non è ancora disponibile.',
      too_many_steps: 'La Chat ha raggiunto il limite massimo di passaggi per questa risposta.',
      model_failed: 'Il modello AI non ha risposto correttamente. Riprova.',
      exam_not_found: 'Esame non trovato.',
      exam_already_submitted: 'Questo esame è già stato consegnato.',
      exam_generation_failed: 'Impossibile generare l’esame. Riprova.',
      suggestion_failed: 'Il modello AI non ha restituito tag utilizzabili. Riprova o cambia modello nelle impostazioni AI.',
      exam_grading_failed: 'Impossibile valutare le risposte. Riprova.',
      no_notes: 'Nessun file selezionato contiene testo leggibile (i PDF scansionati vanno letti con l’OCR: scegli il modello nelle impostazioni AI).',
      node_not_found: 'Proposizione non trovata.',
    },
  },
  notes: {
    heading: 'Note',
    subtitle: 'I tuoi appunti in Markdown, ordinati dal più recente.',
    newNote: 'Nuova nota',
    importNotes: 'Importa note',
    loading: 'Caricamento note…',
    loadError: 'Impossibile caricare le note.',
    emptyTitle: 'Nessuna nota presente',
    emptyDescription: 'Crea una nuova nota o importa file e appunti per iniziare.',
    updatedLabel: 'Aggiornata',
    totalLabel: 'Note totali',
    listLabel: 'Elenco note',
    originLocal: 'Su questo computer',
    originDrive: 'Su Google Drive',
    searchPlaceholder: 'Cerca note e su Drive…',
    searchLabel: 'Cerca note e cartelle',
    searchMinChars: 'Scrivi almeno 2 caratteri per cercare.',
    searchLoading: 'Ricerca in corso…',
    searchError: 'Impossibile completare la ricerca.',
    searchEmptyTitle: 'Nessun risultato',
    searchEmptyDescription: 'Prova con un altro termine di ricerca.',
    searchGroupLocal: 'Su questo computer',
    searchGroupDrive: 'Su Google Drive',
    searchDriveNotConnected: 'Google Drive non è collegato.',
    searchOpenSettings: 'Collega nelle Impostazioni',
    searchUseSyncFolder: 'Usa come cartella di sincronizzazione',
    searchUsingSyncFolder: 'Salvataggio…',
    searchSyncFolderSaved: 'Cartella di sincronizzazione aggiornata',
    searchOpenInDrive: 'Apri in Drive',
    sourceKinds: {
      manual: 'Manuale',
      upload: 'Upload',
      samsung: 'Samsung Notes',
      drive: 'Google Drive',
    },
    editor: {
      newHeading: 'Nuova nota',
      editHeading: 'Modifica nota',
      backToList: 'Torna alle note',
      titleLabel: 'Titolo',
      titlePlaceholder: 'Titolo della nota…',
      bodyLabel: 'Contenuto Markdown',
      bodyPlaceholder: 'Scrivi i tuoi appunti in Markdown…',
      previewHeading: 'Anteprima',
      previewEmpty: 'Nessun contenuto da visualizzare.',
      saveButton: 'Salva',
      savingButton: 'Salvataggio…',
      savedBanner: 'Nota salvata.',
      deleteButton: 'Elimina',
      deletingButton: 'Eliminazione…',
      confirmDeleteTitle: 'Eliminare questa nota?',
      confirmDeleteBody: 'L’operazione è definitiva e non può essere annullata.',
      confirmDeleteAction: 'Conferma eliminazione',
      notFoundTitle: 'Nota non trovata',
      notFoundDescription: 'La nota richiesta non esiste o è stata eliminata.',
      titleRequiredError: 'Inserisci un titolo per la nota.',
      saveError: 'Impossibile salvare la nota.',
      deleteError: 'Impossibile eliminare la nota.',
      sourceRefLabel: 'Origine',
    },
  },
  tutor: {
    heading: 'Chat AI',
    subtitle: 'Fai domande sui tuoi appunti con risposte basate sulle tue note.',
    newChat: 'Nuova chat',
    creatingChat: 'Creazione…',
    chatsListLabel: 'Conversazioni della Chat',
    loadingChats: 'Caricamento conversazioni…',
    loadChatsError: 'Impossibile caricare le conversazioni.',
    emptyChats: 'Nessuna conversazione ancora.',
    deleteChat: 'Elimina chat',
    confirmDeleteChat: 'Conferma eliminazione',
    selectChatPrompt: 'Seleziona una chat o creane una nuova per iniziare.',
    loadingChat: 'Caricamento conversazione…',
    loadChatError: 'Impossibile caricare la conversazione.',
    notFoundChat: 'Conversazione non trovata.',
    emptyMessages: 'Scrivi un messaggio per chiedere aiuto all’assistente sui tuoi appunti.',
    youLabel: 'Tu',
    assistantLabel: 'Chat',
    searchingNotes: 'Sto cercando nelle tue note…',
    citationsLabel: 'Fonti dalle note',
    artifactRun: 'Esegui',
    artifactStop: 'Ferma',
    artifactShowCode: 'Vedi codice',
    artifactEnlarge: 'Ingrandisci',
    artifactShrink: 'Riduci',
    artifactTitle: 'Pagina interattiva generata dalla Chat',
    artifactTooLarge: 'La pagina interattiva è troppo grande (oltre 40000 caratteri): non viene eseguita.',
    inputLabel: 'Messaggio per la Chat',
    inputPlaceholder: 'Fai una domanda sui tuoi appunti…',
    sendButton: 'Invia',
    sendingButton: 'Invio…',
    aiNotConfiguredPrefix: 'La Chat AI non è ancora configurato.',
    aiNotConfiguredLink: 'Vai alle Impostazioni AI',
    streamError: 'Si è verificato un errore durante la risposta della Chat.',
    searchChatsPlaceholder: 'Cerca conversazioni…',
    noMatchingChats: 'Nessuna chat trovata.',
    collapseSidebar: 'Comprimi barra laterale',
    expandSidebar: 'Espandi barra laterale',
    stopStreaming: 'Ferma',
    questionLabel: 'DOMANDA',
    dontKnowOption: 'Non lo so',
    confidenceLabel: 'CONFIDENZA',
    thinkingLabel: 'IL TUO RAGIONAMENTO',
    thinkingPlaceholder: 'Perché questa risposta? Scrivi ciò che ti viene in mente…',
    submitAnswer: 'Invia risposta',
    submittingAnswer: 'Invio…',
    enterSubmitsHint: 'Invio per spedire · Shift+Invio a capo',
    answeredBadge: 'Risposto',
    modelProviderLabel: 'Provider',
    modelNameLabel: 'Modello',
    modelNamePlaceholder: 'Modello…',
    tokensSuffix: 'token',
    voiceStart: 'Dettatura vocale',
    voiceStop: 'Ferma dettatura',
    voiceUnsupported: 'Dettatura vocale non supportata da questo browser.',
    voiceRecording: 'Ascolto in corso…',
    justNow: 'adesso',
    minutesAgo: 'm fa',
    hoursAgo: 'h fa',
    daysAgo: 'g fa',
    copyCode: 'Copia il codice',
    copyTable: 'Copia la tabella',
    copyEquation: "Copia il sorgente dell'equazione",
    confidenceAria: 'Confidenza: la probabilità che la risposta scelta sia corretta',
    answeredDontKnow: 'Hai risposto «Non lo so».',
    waitingForAnswer: 'In attesa della tua risposta',
    deleteDialogHeading: 'Eliminare la sessione?',
    deleteDialogBody: "Elimina definitivamente la sessione e tutti i suoi messaggi. L'operazione non si può annullare.",
    deleteConfirm: 'Elimina',
    deleting: 'Eliminazione…',
    deleteFailed: 'Eliminazione non riuscita. Riprova.',
    dictate: 'Detta',
    modelPickerLabel: 'Scegli il modello',
    effortLabel: 'Livello di ragionamento',
    effortLow: 'Basso',
    effortMedium: 'Medio',
    effortHigh: 'Alto',
    modeLabel: 'Modalità',
    modeTutor: 'Tutor',
    modeTutorHint: 'Te lo faccio imparare con domande',
    modeExplainHint: 'Ti spiego direttamente',
    explainHint: 'Risponde dai tuoi appunti, dalla sua conoscenza e dal web.',
    explainNoWeb: 'Questo provider non ha accesso al web: scegli Claude Code, Gemini (agy), Google Gemini o Anthropic per usare Spiegazione.',
    modeExplain: 'Spiegazione',
    modeResearch: 'Deep Research',
    modeSoon: 'Presto',
    modeUnavailable: 'Non ancora disponibile',
    placeholderTutor: 'Scrivi un argomento da studiare…',
    placeholderExplain: 'Chiedi una spiegazione…',
    placeholderResearch: 'Su cosa vuoi una ricerca approfondita?',
    modeResearchHint: 'Preparo un piano di ricerca da approvare',
    researchHint: 'Prepara un piano di ricerca che puoi modificare prima di avviarla. Cerca sul web, non nei tuoi appunti.',
    researchNoWeb: 'Questo provider non ha accesso al web: scegli Claude Code, Gemini (agy), Google Gemini o Anthropic per usare Deep Research.',
    planLabel: 'Piano di ricerca',
    planOpen: 'Apri il piano di ricerca',
    planClose: 'Chiudi pannello',
    researchConsulting: 'Consulto:',
    attTitle: 'Fonti dai tuoi file',
    attNone: 'Nessun allegato.',
    attWebOnly: 'Senza allegati la ricerca usa solo il web.',
    attAdd: 'Aggiungi appunti',
    attRemove: 'Rimuovi {name}',
    attMissing: 'non più disponibile',
    attFiles: '{n} file',
    attSaved: 'Allegati salvati.',
    attSaving: 'Salvataggio…',
    attError: 'Non riesco a salvare gli allegati.',
    attPickerTitle: 'Scegli appunti da allegare',
    attFilter: 'Filtra per nome',
    attUp: 'Cartella superiore',
    attOpenFolder: 'Apri cartella {name}',
    attSelect: 'Seleziona {name}',
    attEmptyFolder: 'Nessun file md o pdf qui.',
    attSelected: '{n} di {max} selezionati',
    attMax: 'Massimo {max} allegati.',
    attUpload: 'Carica un file',
    attUploading: 'Caricamento…',
    attUploadError: 'Caricamento non riuscito: usa un file md o pdf.',
    attConfirm: 'Allega',
    attCancel: 'Annulla',
    attLoading: 'Carico…',
    attLoadError: 'Non riesco a caricare i tuoi file.',
    attRoot: 'I miei file',
    panelResize: 'Ridimensiona pannello',
    planDraft: 'Bozza',
    planApproved: 'Approvato',
    planGoal: 'Obiettivo',
    planSteps: 'Domande da ricercare',
    planEdit: 'Modifica',
    planApprove: 'Approva piano',
    planSave: 'Salva',
    planCancel: 'Annulla',
    planTitleField: 'Titolo',
    planGoalField: 'Obiettivo',
    planStepField: 'Domanda {n}',
    planAddStep: 'Aggiungi domanda',
    planRemoveStep: 'Rimuovi domanda {n}',
    planMoveUp: 'Sposta su la domanda {n}',
    planMoveDown: 'Sposta giù la domanda {n}',
    planStatus: { draft: 'Bozza', approved: 'Approvato', running: 'In corso', done: 'Completata', failed: 'Non riuscita', cancelled: 'Annullata' },
    researchStart: 'Avvia ricerca',
    researchRetry: 'Riprova',
    researchRunning: 'Ricerca in corso',
    researchElapsed: 'Tempo trascorso',
    researchSearching: 'Cerco:',
    researchReading: 'Leggo:',
    researchStepState: { pending: 'In attesa', running: 'In corso', done: 'Completato', failed: 'Non riuscito' },
    researchCancel: 'Annulla ricerca',
    researchCancelConfirm: 'Annullare la ricerca?',
    researchCancelYes: 'Sì, annulla',
    researchCancelNo: 'No, continua',
    researchCancelled: 'Ricerca annullata.',
    researchFailed: 'La ricerca non è riuscita. Riprova.',
    reportOpen: 'Apri il report',
    reportBadge: 'Report',
    reportLabel: 'Report di ricerca',
    reportOpenInFiles: 'Apri nei file',
    reportCopy: 'Copia come Markdown',
    reportCopied: 'Copiato',
    reportLoading: 'Carico il report…',
    reportLoadError: 'Non riesco a caricare il report.',
    reportRetry: 'Riprova',
    placeholderFollowUp: "Fai una domanda sul report o chiedi di verificare un punto…",
    followUpChipsLabel: "Domande di approfondimento sul report",
    followUpVerify: "Verifica le affermazioni principali",
    followUpMissing: "Cosa manca in questo report?",
    followUpDeepen: "Approfondisci il punto più incerto",
    appendToReport: "Aggiungi al report",
    appending: "Aggiungo al report…",
    appendedToReport: "Aggiunto al report",
    appendOpenReport: "Apri il report",
    planErrTitle: 'Titolo: da 1 a 120 caratteri.',
    planErrGoal: 'Obiettivo: da 1 a 500 caratteri.',
    planErrSteps: 'Il piano richiede da 1 a 8 domande.',
    planErrQuestion: 'Ogni domanda: da 3 a 300 caratteri.',
    planActionError: 'Impossibile aggiornare il piano: riprova.',
    newSessionTitle: 'Nuova sessione',
    newSessionHint: 'Scrivi il primo messaggio qui sotto: la sessione viene creata quando lo invii.',
  },
  exams: {
    heading: 'Esami',
    subtitle: 'Genera prove dalle tue note, rispondi alle domande e rivedi le correzioni.',
    listLabel: 'Elenco esami',
    loading: 'Caricamento esami…',
    loadError: 'Impossibile caricare gli esami.',
    emptyTitle: 'Nessun esame presente',
    emptyDescription: 'Seleziona da 1 a 10 note qui sopra per generare il tuo primo esame.',
    createHeading: 'Nuovo esame',
    notesLabel: 'Note da includere (1-10)',
    notesHint: 'Seleziona tra 1 e 10 note.',
    notesEmpty: 'Non hai ancora note. Crea o importa almeno una nota prima di generare un esame.',
    notesLoadError: 'Impossibile caricare le note.',
    selectNoteError: 'Seleziona da 1 a 10 note.',
    questionCountLabel: 'Numero di domande (1-20)',
    kindsLabel: 'Tipi di domanda',
    kindMultipleChoice: 'Scelta multipla',
    kindOpen: 'Risposta aperta',
    selectKindError: 'Seleziona almeno un tipo di domanda.',
    createButton: 'Genera esame',
    creatingButton: 'Generazione in corso…',
    generatingStatus: 'Generazione delle domande dalle note selezionate…',
    aiNotConfiguredPrefix: 'Il provider AI non è configurato.',
    aiNotConfiguredLink: 'Vai alle Impostazioni AI',
    createError: 'Impossibile generare l’esame.',
    statusSubmitted: 'Consegnato',
    statusPending: 'Da completare',
    scoreLabel: 'Punteggio',
    createdLabel: 'Creato',
    openExam: 'Svolgi esame',
    reviewExam: 'Rivedi risultati',
    deleteExam: 'Elimina',
    confirmDelete: 'Conferma eliminazione',
    cancelDelete: 'Annulla',
    deleteError: 'Impossibile eliminare l’esame.',
    detail: {
      backToList: 'Torna agli esami',
      loading: 'Caricamento esame…',
      notFoundTitle: 'Esame non trovato',
      notFoundDescription: 'L’esame richiesto non esiste o è stato eliminato.',
      loadError: 'Impossibile caricare l’esame.',
      questionPrefix: 'Domanda',
      multipleChoiceLabel: 'Scelta multipla',
      openLabel: 'Risposta aperta',
      openPlaceholder: 'Scrivi la tua risposta…',
      submitButton: 'Consegna esame',
      submittingButton: 'Valutazione in corso…',
      submitError: 'Impossibile consegnare l’esame.',
      reviewHeading: 'Risultato esame',
      totalScoreLabel: 'Punteggio totale',
      yourAnswerLabel: 'La tua risposta',
      noAnswerLabel: 'Nessuna risposta',
      correctAnswerLabel: 'Risposta corretta',
      referenceAnswerLabel: 'Risposta di riferimento',
      feedbackLabel: 'Feedback',
      questionScoreLabel: 'Punteggio domanda',
    },
  },
  podcasts: {
    heading: 'Podcast',
    subtitle: 'Ascolta i tuoi appunti come un podcast.',
    generate: 'Genera podcast',
    generateButton: 'Genera',
    generating: 'Generazione in corso…',
    busyHint: 'Può richiedere qualche minuto.',
    sources: 'File e cartelle',
    selectError: 'Scegli almeno un file o una cartella.',
    noSources: 'Nei file scelti non c’è testo da usare.',
    generateError: 'Impossibile generare il podcast. Riprova.',
    loadError: 'Impossibile caricare i podcast.',
    retry: 'Riprova',
    empty: 'Nessun podcast',
    emptyHint: 'Generane uno dai tuoi file.',
    styleLabel: 'Stile',
    lesson: 'Lezione',
    dialogue: 'Dialogo a due voci',
    lengthLabel: 'Durata',
    short: 'Breve ~4 min',
    medium: 'Medio ~10 min',
    long: 'Lungo ~20 min',
    play: 'Ascolta',
    delete: 'Elimina',
    deleteTitle: 'Eliminare il podcast?',
    cancel: 'Annulla',
    back: 'Torna ai podcast',
    pause: 'Pausa',
    resume: 'Riproduci',
    prev: 'Segmento precedente',
    next: 'Segmento successivo',
    speed: 'Velocità',
    voice: 'Voce',
    voiceA: 'Voce A',
    voiceB: 'Voce B',
    default: 'Predefinita',
    progress: '{n} / {m}',
    noSpeech: 'Il tuo browser non supporta la lettura vocale: puoi leggere la trascrizione.',
    cloudVoices: 'Voci AWS (Amazon Polly)',
    cloudNotice: 'Le voci AWS sono piu naturali ma costano: ogni segmento si genera una volta sola, al primo ascolto (circa 4 $ per milione di caratteri).',
    cloudError: 'Audio AWS non disponibile: riprova o usa le voci del browser.',
    transcript: 'Trascrizione',
    minutes: '~{n} min',
    area: 'Materia',
    noArea: 'Senza materia',
    created: 'Podcast creato.',
  },
  flashcards: {
    heading: 'Flashcard',
    subtitle: 'Ripassa con la ripetizione dilazionata.',
    generate: 'Genera flashcard',
    generateButton: 'Genera',
    generating: 'Generazione in corso…',
    addByHand: 'Aggiungi a mano',
    noArea: 'Senza materia',
    area: 'Materia',
    sources: 'File e cartelle',
    count: 'Numero di carte (1-30)',
    selectError: 'Scegli almeno un file o una cartella.',
    countError: 'Il numero deve essere tra 1 e 30.',
    noSources: 'Nei file scelti non c’è testo da usare.',
    generateError: 'Impossibile generare le flashcard. Riprova.',
    created: '{n} flashcard create.',
    loadError: 'Impossibile caricare le flashcard.',
    retry: 'Riprova',
    empty: 'Nessuna flashcard',
    emptyHint: 'Generale dai tuoi file o aggiungile a mano.',
    totalCount: '{n} carte',
    dueCount: '{n} da ripassare',
    study: 'Studia',
    all: 'Tutte',
    manage: 'Gestisci',
    nothingToStudy: 'Nessuna carta da studiare.',
    front: 'Fronte',
    back: 'Retro',
    flipHint: 'Clicca o premi Spazio per girare',
    showFront: 'Mostra il fronte',
    showBack: 'Mostra il retro',
    again: 'Di nuovo',
    hard: 'Difficile',
    good: 'Bene',
    easy: 'Facile',
    reviewError: 'Impossibile salvare la risposta. Riprova.',
    finished: 'Sessione finita',
    reviewed: '{n} carte ripassate.',
    backToDecks: 'Torna ai mazzi',
    exit: 'Esci',
    sessionLabel: 'Flashcard',
    add: 'Aggiungi',
    edit: 'Modifica',
    delete: 'Elimina',
    save: 'Salva',
    cancel: 'Annulla',
    deleteTitle: 'Eliminare la carta?',
    deleteDeck: 'Elimina mazzo',
    deleteDeckTitle: 'Eliminare il mazzo?',
    deleteDeckBody: 'Verranno eliminate {n} carte del mazzo «{name}». Le statistiche dei ripassi restano.',
    saveError: 'Operazione non riuscita. Riprova.',
    deckEmpty: 'Nessuna carta in questo mazzo',
    deckEmptyHint: 'Aggiungine una qui sopra.',
  },
  study: {
    heading: 'Esami',
    subtitle: 'Le tue materie, il programma studiato, il calendario degli esami e la cronologia.',
    generateHeading: 'Esami generati',
    examType: 'Tipo di esame',
    typeChoice: 'Scelta multipla',
    typeOpen: 'Domande aperte',
    typeMixed: 'Misto',
    typeSimulation: 'Simulazione d’esame',
    materialLabel: 'Materiale per le domande',
    mouldLabel: 'Prove d’esame (stampo)',
    useSuggested: 'Usa «{name}»',
    sourceSearch: 'Cerca file o cartelle',
    showAll: 'Mostra tutto',
    sourcesEmpty: 'Nessun file o cartella.',
    allFolders: 'Tutte le cartelle',
    filterByFolder: 'Mostra i file di questa cartella',
    simulationHint: 'La simulazione richiede almeno una prova d’esame passata come stampo.',
    generateExamButton: 'Genera esame',
    areaExams: 'Esami dell’area',
    areasHeading: 'Materie',
    addArea: 'Aggiungi area',
    pickFolderTitle: 'Scegli la cartella dell’area',
    pickFolderEmpty: 'Nessuna cartella disponibile.',
    pickProgramTitle: 'Scegli il file del programma',
    programFile: 'Programma',
    chooseProgramFile: 'Scegli il file del programma',
    uploadProgramFile: 'Carica un PDF',
    pickProgramEmpty: 'Nessun file md o pdf.',
    pickLoading: 'Caricamento…',
    noAreasTitle: 'Nessuna area',
    noAreasDescription: 'Un’area è una cartella di una materia. Aggiungine una per vedere il programma studiato.',
    loadError: 'Impossibile caricare la dashboard.',
    actionError: 'Operazione non riuscita.',
    addProgram: 'Aggiungi il programma',
    programDone: 'del programma studiato',
    topics: 'argomenti',
    nextExam: 'Prossimo esame',
    lastStudied: 'Ultimo studio',
    neverStudied: 'mai',
    sessions7d: 'sessioni negli ultimi 7 giorni',
    areaMenu: 'Azioni area',
    changeProgram: 'Cambia programma',
    extractChecklist: 'Estrai checklist',
    extracting: 'Estrazione in corso…',
    removeArea: 'Rimuovi area',
    removeAreaBody: 'La cartella e i file restano, sparisce solo l’area dalla dashboard.',
    confirmRemove: 'Rimuovi',
    openArea: 'Apri area',
    close: 'Chiudi',
    checklist: 'Programma',
    checklistEmpty: 'Nessun argomento: scegli un programma o estrai la checklist.',
    needsExtraction: 'Il file non ha una checklist. Estraila con la tua AI.',
    toggleError: 'Impossibile salvare l’argomento, riprova.',
    studyWithTutor: 'Studia con il Tutor',
    generateExam: 'Genera esame',
    openFolder: 'Apri cartella',
    areaHistory: 'Cronologia dell’area',
    historyHeading: 'Cronologia',
    historyEmpty: 'Ancora nessuna sessione di studio.',
    kindTutor: 'Tutor',
    kindExam: 'Esame',
    kindManual: 'Manuale',
    tutorPrefill: 'Ripassiamo {name}: ',
    calendarHeading: 'Calendario',
    prevMonth: 'Mese precedente',
    nextMonth: 'Mese successivo',
    today: 'Oggi',
    addEvent: 'Aggiungi evento',
    addEventOn: 'Aggiungi evento il',
    newEvent: 'Nuovo evento',
    editEvent: 'Modifica evento',
    eventTitle: 'Titolo',
    eventDate: 'Data',
    eventTime: 'Ora (facoltativa)',
    eventTimePicker: 'Selettore ora',
    eventHour: 'Ore',
    eventMinute: 'Minuti',
    eventTimeDone: 'Fatto',
    eventTimeInvalid: 'Ora non valida: usa il formato HH:MM (00:00–23:59).',
    eventArea: 'Area',
    eventNoArea: 'Nessuna area',
    eventNote: 'Nota',
    eventSave: 'Salva',
    eventDelete: 'Elimina',
    eventSaveError: 'Controlla titolo, data e ora.',
    upcomingHeading: 'Prossimi esami',
    upcomingEmpty: 'Nessun esame in programma.',
    errors: {
      ai_not_configured: 'Configura prima un provider AI nelle impostazioni.',
      ai_failed: 'L’AI non ha risposto: riprova.',
      no_text: 'Non trovo testo nel programma.',
      name_taken: 'Esiste già un file Programma.md: rinominalo e riprova.',
      study_area_exists: 'Questa cartella è già un’area.',
      program_not_supported: 'Il programma deve essere un file md o pdf.',
    },
  },
  driveBrowser: {
    heading: 'Drive',
    rootLabel: 'Il mio Drive',
    breadcrumbLabel: 'Percorso della cartella',
    listLabel: 'Elenco dei file di Drive',
    loading: 'Caricamento da Drive…',
    loadError: 'Impossibile leggere Google Drive.',
    emptyTitle: 'Questa cartella è vuota',
    emptyDescription: 'Non ci sono file in questa cartella di Drive.',
    showMore: 'Mostra altri',
    notConnected: 'Google Drive non è collegato.',
    notConfigured: 'Google Drive non è configurato sul server.',
    goToSettings: 'Vai alle Impostazioni',
    importVault: 'Importa come vault Obsidian',
    openFiles: 'Apri File',
    openInDrive: 'Apri in Drive',
    openInDocs: 'Apri in Google Docs',
    otherHint: 'Questo tipo di file non si può aprire qui.',
    readOnly: 'Sola lettura: non puoi modificare questo file.',
    docHint: 'Documento Google: qui è in sola lettura.',
    changed: 'Il file è cambiato su Drive dopo che lo hai aperto. Il salvataggio è stato bloccato per non sovrascrivere.',
    reload: 'Ricarica',
    noImagePaste: 'Le immagini incollate non sono supportate nei documenti di Drive.',
    backToList: 'Torna alla cartella',
  },
  tags: {
    heading: 'Tag',
    all: 'Tutti',
    filterLabel: 'Filtra per tag',
    editorLabel: 'Tag del file',
    inputLabel: 'Nuovo tag',
    inputPlaceholder: 'Aggiungi tag e premi Invio',
    remove: 'Rimuovi tag',
    folderTag: 'Tag dalla cartella (non modificabile)',
    suggest: 'Suggerisci tag',
    suggesting: 'Suggerimento in corso...',
    saveError: 'Impossibile salvare i tag.',
    suggestError: 'Impossibile suggerire i tag.',
    loadError: 'Impossibile caricare i tag.',
    aiNotConfiguredPrefix: 'Nessun modello AI configurato.',
    aiNotConfiguredLink: 'Vai alle impostazioni AI',
    more: 'altri',
  },
  files: {
    heading: 'File',
    refresh: 'Aggiorna',
    menuButton: 'Azioni',
    menuLabel: 'Azioni sui file',
    visibility: { hide: 'Nascondi', show: 'Mostra', inherited: 'nascosta dalla cartella', hint: 'Gli elementi nascosti non sono visti da tutor, grafo, esami, flashcard e ricerca.', count: 'nascosti' },
    moveTo: 'Sposta in...',
    sync: { running: 'Sincronizzazione con Drive…', done: 'Sincronizzazione completata.', failed: 'Sincronizzazione non riuscita.' },
    dnd: {
      self: 'Non puoi spostare una cartella dentro se stessa.',
      descendant: 'Non puoi spostare una cartella in una sua sottocartella.',
      same: 'Il file è già in questa cartella.',
      skipped: 'Alcuni file non sono stati caricati: sono accettati solo .pdf, .md e immagini.',
    },
    subtitle: 'Cartelle, documenti Markdown e file PDF.',
    rootLabel: 'Tutti i file',
    breadcrumbLabel: 'Percorso della cartella',
    loading: 'Caricamento dei file…',
    loadError: 'Impossibile caricare i file.',
    emptyTitle: 'Questa cartella è vuota',
    emptyDescription: 'Crea una cartella o un documento, oppure carica un file .pdf.',
    listLabel: 'Elenco dei file',
    totalLabel: 'Elementi totali',
    newFolder: 'Nuova cartella',
    newDocument: 'Nuovo .md',
    uploadPdf: 'Carica file (.md, .pdf)',
    uploadInputLabel: 'File .md o .pdf',
    nameLabel: 'Nome',
    create: 'Crea',
    creating: 'Creazione…',
    uploading: 'Caricamento…',
    kindFolder: 'Cartella',
    kindMd: 'Markdown',
    kindPdf: 'PDF',
    kindImage: 'Immagine',
    unsaved: 'Modifiche non salvate',
    leaveConfirm: 'Ci sono modifiche non salvate. Uscire senza salvare?',
    imageUploadError: 'Impossibile caricare l’immagine.',
    mermaidError: 'Diagramma non valido',
    sizeLabel: 'Dimensione',
    updatedLabel: 'Aggiornato',
    open: 'Apri',
    rename: 'Rinomina',
    move: 'Sposta',
    delete: 'Elimina',
    download: 'Scarica',
    backToList: "Torna all'elenco",
    save: 'Salva',
    saving: 'Salvataggio…',
    saved: 'Salvato',
    saveError: 'Impossibile salvare il documento.',
    editorLabel: 'Contenuto del documento',
    modeEdit: 'Modifica',
    modeRead: 'Lettura',
    hideImages: 'Nascondi le immagini',
    listImagesHide: 'Nascondi i file immagine dall\'elenco',
    listImagesShow: 'Mostra i file immagine nell\'elenco',
    showImages: 'Mostra le immagini',
    pdfLabel: 'Anteprima PDF',
    slash: {
      h1: 'Titolo 1',
      h2: 'Titolo 2',
      h3: 'Titolo 3',
      bullet: 'Elenco puntato',
      numbered: 'Elenco numerato',
      todo: 'Da fare',
      table: 'Tabella',
      quote: 'Citazione',
      code: 'Blocco di codice',
      divider: 'Divisore',
      math: 'Blocco matematico',
      inlineMath: 'Formula in linea',
      mermaid: 'Diagramma Mermaid',
      link: 'Link',
    },
    back: "Torna all'elenco",
    textHeading: 'Testo estratto',
    viewOriginal: 'File originale',
    textEmpty: 'Nessun testo trovato in questo file.',
    viewerError: 'Impossibile aprire questo file.',
    moveTitle: 'Sposta in una cartella',
    moveHere: 'Sposta qui',
    share: {
      action: 'Condividi', title: 'Condividi', emailLabel: 'Email', permLabel: 'Permesso', permR: 'Lettura', permW: 'Scrittura', permRW: 'Lettura e scrittura',
      invite: 'Invita', invited: 'Invito inviato', pending: 'Invito in attesa', revoke: 'Revoca', listLabel: 'Condivisioni', noShares: 'Non condiviso con nessuno.',
      emailInvalid: 'Inserisci un indirizzo email valido.', loadError: 'Impossibile leggere le condivisioni.', inviteError: 'Impossibile inviare l\'invito.',
      revokeError: 'Impossibile revocare la condivisione.', close: 'Chiudi',
      addedBy: 'Aggiunto da', on: 'il', modified: 'Modificato il', by: 'da', sharedWithMe: 'Condivisi con me', sharedLoadError: 'Impossibile leggere i file condivisi.',
      sharedEmptyTitle: 'Nessun file condiviso', sharedEmptyBody: 'Qui compaiono i file che altri condividono con te.', sharedListLabel: 'File condivisi con me', owner: 'Di',
      backToFiles: 'Torna ai file', backToShared: 'Torna ai condivisi', readOnly: 'Sola lettura.', mdOnly: 'Per ora si possono aprire solo i documenti Markdown condivisi.', save: 'Salva',
    },
    moveUp: 'Su di un livello',
    moveNoFolders: 'Nessuna sottocartella qui.',
    deleteTitle: 'Eliminare questo elemento?',
    deleteBody: "L'operazione non si può annullare. Una cartella viene eliminata con tutto il suo contenuto.",
    actionError: 'Azione non riuscita. Riprova.',
    uploadTooLarge: 'Il file supera i 50 MiB.',
    uploadWrongType: 'Scegli un file .pdf.',
    vault: {
      button: 'Importa vault Obsidian',
      busy: 'Importazione in corso. Leggere la scrittura a mano può richiedere circa 30 secondi a pagina: non chiudere la pagina.',
      summary: 'Importate {notes} note e {folders} cartelle.',
      skippedTitle: 'Elementi saltati',
      empty: 'Nessun file da importare nella cartella scelta.',
      progress: 'Gruppo {n} di {total}.',
      ink: {
        ocr_done: 'scrittura a mano letta',
        no_ink: 'nessuna scrittura a mano',
        ocr_unavailable: "nessuna IA scelta per leggere i file: sceglila nelle Impostazioni",
        ink_failed: 'scrittura a mano non leggibile',
        ocr_failed: 'lettura della scrittura a mano non riuscita',
      },
      reasons: {
        hidden_folder: 'cartella nascosta',
        hidden_file: 'file nascosto',
        unsupported_kind: 'tipo di file non supportato',
        name_taken: 'nome già in uso',
        file_not_text: 'il file non è un testo valido',
        orphan_ink: 'scrittura a mano senza nota collegata',
      },
    },
    errors: {
      file_not_found: 'Elemento non trovato.',
      name_taken: 'Esiste già un elemento con questo nome.',
      invalid_name: 'Questo nome non è valido.',
      unsupported_extension: 'Sono supportati solo file .md e .pdf.',
      invalid_pdf: 'Questo non è un file .pdf valido.',
      file_too_large: 'Il file supera i 50 MiB.',
      payload_too_large: 'Il file supera i 50 MiB.',
      parent_not_folder: 'La destinazione non è una cartella.',
      missing_file: 'Nessun file inviato.',
      not_a_folder: 'La voce scelta non è una cartella.',
      invalid_path: 'Percorso non valido nel vault.',
      no_files: 'Nessun file inviato.',
      too_many_files: 'Troppi file: massimo 200.',
      paths_mismatch: 'I percorsi non corrispondono ai file inviati.',
    },
  },
  graph: {
    heading: 'Grafo della conoscenza',
    subtitle: 'Estrai proposizioni e catene logiche dalle tue note.',
    buildButton: 'Costruisci grafo',
    buildingButton: 'Costruzione in corso…',
    selectNotesToggle: 'Scegli note specifiche (opzionale)',
    allNotesHint: 'Se non selezioni alcuna nota, il grafo viene costruito su tutte le note.',
    selectedNotesCount: 'note selezionate',
    deleteButton: 'Elimina tutti i grafi',
    deleteTagButton: 'Elimina il grafo «{tag}»',
    confirmDeleteTitle: 'Eliminare tutti i grafi?',
    confirmDeleteBody: 'Elimina per sempre ogni proposizione e catena di tutti i grafi. Le note restano. Non si può annullare.',
    confirmDeleteTagTitle: 'Eliminare il grafo «{tag}»?',
    confirmDeleteTagBody: 'Elimina le proposizioni e le catene ricavate dalle note con questo tag. Gli altri grafi e le note restano. Non si può annullare.',
    confirmDeleteAction: 'Elimina',
    cancelDelete: 'Annulla',
    deletingButton: 'Eliminazione…',
    deleteError: 'Impossibile eliminare il grafo.',
    loading: 'Caricamento del grafo…',
    loadError: 'Impossibile caricare il grafo.',
    emptyTitle: 'Grafo della conoscenza',
    emptyDescription: 'Costruisci il grafo per estrarre proposizioni e catene logiche dalle tue note.',
    emptyHint: 'Scegli le note qui sotto oppure usa tutte.',
    aiNotConfiguredPrefix: 'Il provider AI non è ancora configurato.',
    aiNotConfiguredLink: 'Vai alle impostazioni AI',
    buildError: 'Impossibile avviare la costruzione del grafo.',
    ocrButton: 'Leggi i PDF con l’OCR',
    ocrRunning: 'Lettura dei PDF con l’OCR…',
    ocrError: 'Impossibile leggere i PDF con l’OCR.',
    logsHeading: 'Log di avanzamento',
    graphAriaLabel: 'Grafo di proposizioni e catene logiche',
    fitView: 'Adatta',
    noChains: 'Nessuna catena logica nel grafo.',
    chainJustificationLabel: 'Giustificazione',
    countNodes: 'proposizioni',
    countChains: 'catene',
    chainsOpen: 'Catene',
    chainsTitle: 'Catene logiche',
    chainsClose: 'Chiudi catene',
    searchPlaceholder: 'Cerca proposizioni',
    noMatch: 'Nessuna proposizione trovata.',
    propositionsHeading: 'Proposizioni',
    buildingPill: 'Estrazione',
    stopBuild: 'Interrompi',
    buildCancelled: 'Estrazione interrotta. Puoi riavviarla.',
    noPremises: '(senza premesse)',
    implies: 'implica',
    panel: {
      heading: 'Dettagli della proposizione',
      closeAria: 'Chiudi il pannello',
      loading: 'Caricamento dettagli…',
      loadError: 'Impossibile caricare i dettagli.',
      quoteLabel: 'Citazione',
      sourcesLabel: 'Note di origine',
      chainsLabel: 'Catene',
      openNote: 'Apri la nota',
      noSources: 'Nessuna nota di origine.',
    },
  },
  stats: {
    tab: 'Statistiche',
    readiness: 'Preparazione',
    accuracy: 'Risposte giuste',
    reviews: 'ripassi',
    cardsLabel: 'carte',
    newCards: 'Nuove',
    learning: 'In apprendimento',
    mature: 'Consolidate',
    examScores: 'Voti delle ultime simulazioni (%)',
    nextExam: 'Prossimo esame',
    topics: 'Argomenti, dal più urgente',
    attention: 'attenzione',
    hardCards: 'Carte da rivedere',
    againTimes: 'errori',
    lowData: 'Pochi dati: servono almeno 20 ripassi',
    noReviews: 'Le statistiche partono dai ripassi fatti da ora',
    noData: 'Nessun dato',
    loadError: 'Non riesco a caricare le statistiche.',
    focusHeading: 'Dove studiare adesso',
    focusEmpty: 'Niente da segnalare: ripassa qualche carta o fai una simulazione per avere consigli.',
    lowConfidence: 'pochi dati',
    mapHeading: 'Mappa degli argomenti',
    mapHint: 'Dal più carente al più solido, in base ai ripassi delle flashcard.',
    levelWeak: 'Carente',
    levelMid: 'Da rinforzare',
    levelStrong: 'Solido',
    levelNew: 'Non ancora studiato',
    topicLine: '{r} ripassi · {c} carte',
    overdueN: '{n} in ritardo',
    examsDone: 'Prove fatte',
    noExamsYet: 'Nessuna simulazione ancora.',
    trendUp: '↑ in crescita',
    trendDown: '↓ in calo',
    trendFlat: '→ stabile',
    readinessLabel: 'Preparazione',
    moreTopics: '+{n} altri argomenti nel pannello',
    mapEmpty: 'Nessun argomento ancora: crea o genera delle flashcard collegate ai tuoi file.',
    studyThese: 'Studia queste carte',
    streak: 'Giorni di fila',
    streakDays: '{n} giorni',
    reviewsPerDay: 'Ripassi al giorno (30 giorni)',
    dueNext7: 'Carte in scadenza nei prossimi 7 giorni',
    dueNow: 'Da ripassare ora',
    lowAccuracy: 'rispondi bene solo al {n}%',
    overdueOne: '{n} carta in ritardo',
    overdueMany: '{n} carte in ritardo',
    weakExam: 'media esami {n}%',
    examSoonOne: 'esame tra {n} giorno',
    examSoonMany: 'esame tra {n} giorni',
    neverReviewedOne: '{n} carta mai ripassata',
    neverReviewedMany: '{n} carte mai ripassate',
    fromExam: 'Crea flashcard dalle domande sbagliate',
    fromExamCreated: 'Flashcard create: {n}',
    fromExamNone: 'Nessuna domanda sbagliata: niente da creare.',
    fromExamError: 'Non riesco a creare le flashcard.',
    fromExamNotSubmitted: 'Consegna prima l\'esame.',
    openFlashcards: 'Apri le flashcard',
  },
};
