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
    hfToken: {
      title: string;
      description: string;
      notSetPill: string;
      savedPill: string;
      savedTitle: string;
      accessTokenLabel: string;
      accessTokenPlaceholder: string;
      encryptionNote: string;
      saveButton: string;
      savingButton: string;
      replaceButton: string;
      removeButton: string;
      removingButton: string;
      createTokenPrefix: string;
      manageTokenPrefix: string;
      tokenLinkText: string;
      rejectedTitle: string;
      rejectedHelper: string;
      unavailableTitle: string;
      unavailableHelper: string;
      hubUnavailableTitle: string;
      hubUnavailableHelper: string;
      forbiddenTitle: string;
      forbiddenHelper: string;
      rateLimitedTitle: string;
      rateLimitedHelper: string;
      genericErrorTitle: string;
      genericErrorHelper: string;
      validationRequired: string;
      validationMax: string;
      validationNoSpaces: string;
    };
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
      addHfTokenButton: string;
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
  machines: {
    heading: string;
    subtitle: string;
    hardwareHeading: string;
    hardwareSubtitle: string;
    hardwareLoading: string;
    hardwareLoadError: string;
    hardwareEmpty: string;
    hardwareForbidden: string;
    onlineBadge: string;
    localMachineBadge: string;
    remoteMachineBadge: string;
    telemetryLabel: string;
    osLabel: string;
    cpuCoresSuffix: string;
    totalRamLabel: string;
    freeDiskLabel: string;
    resourceUtilizationHeading: string;
    gpuAcceleratorsLabel: string;
    nodeStatusLabel: string;
    nodeStatusOnline: string;
    vramInUseLabel: string;
    telemetryFootnote: string;
    gpusAndBandwidthHeading: string;
    cpuOnlyEmpty: string;
    vramFreePrefix: string;
    vramFreeOf: string;
    vramUsageAriaPrefix: string;
    bandwidthMeasured: string;
    bandwidthBenchmark: string;
    bandwidthLookup: string;
    downloadedHeading: string;
    downloadedSubtitle: string;
    goToFirstAnswer: string;
    downloadedLoading: string;
    downloadedLoadError: string;
    downloadedForbidden: string;
    downloadedEmpty: string;
    goToSetup: string;
    folderBadge: string;
    fileBadge: string;
    folderDescription: string;
    sha256Verified: string;
    verificationUnavailable: string;
    sizeLabel: string;
    manifestSha256Label: string;
    sha256Label: string;
    rangeOf: string;
    registeredHeading: string;
    registeredSubtitle: string;
    registeredLoading: string;
    registeredLoadError: string;
    registeredForbidden: string;
    registeredEmpty: string;
    weightFileLabel: string;
    weightFilePlaceholder: string;
    cudaArchLabel: string;
    cudaArchPlaceholder: string;
    checkingCompat: string;
    checkCompatButton: string;
    compatResultFor: string;
    onCudaGpu: string;
    compatCompatible: string;
    compatBlocked: string;
    compatCheckForbidden: string;
    compatCheckEngineError: string;
    compatCheckGlobalError: string;
    compatNoEnginesError: string;
    installedBadge: string;
    declaredOnlyBadge: string;
    supportedWeightFormats: string;
    noneLabel: string;
    kvCacheTypes: string;
    minGpuArch: string;
    anyGpuOrCpu: string;
    overheadLabel: string;
    logprobsLabel: string;
    toolCallLabel: string;
    yesLabel: string;
    noLabel: string;
    installedEnginesHeading: string;
    installedEnginesSubtitle: string;
    importEngineButton: string;
    installedEnginesLoading: string;
    installedEnginesLoadError: string;
    installedEnginesForbidden: string;
    installedEnginesEmpty: string;
    importDialog: {
      title: string;
      closeAria: string;
      engineNameLabel: string;
      engineNamePlaceholder: string;
      supportedFormatsLegend: string;
      presetLabel: string;
      customArgsLabel: string;
      customArgsHelp: string;
      filesLabel: string;
      oneFileSelected: string;
      manyFilesSelected: string;
      executableLabel: string;
      loadFilesFirstOption: string;
      selectExecutableOption: string;
      importingButton: string;
      importButton: string;
      forbiddenError: string;
      payloadTooLargeError: string;
      unexpectedError: string;
    };
    validation: {
      weightFileRequired: string;
      weightFileMax: string;
      gpuArchInvalid: string;
      engineNameRequired: string;
      engineNameMax: string;
      formatsMin: string;
      formatsMax: string;
      invalidFile: string;
      filesMin: string;
      executableRequired: string;
      executableMax: string;
      executableMustBeInFiles: string;
      customArgsRequired: string;
      customArgsMaxCount: string;
      customArgsMaxLen: string;
    };
    colab: {
      title: string;
      subtitle: string;
      statusConnected: string;
      statusNotConnected: string;
      statusNotConfigured: string;
      loadingStatus: string;
      connectButton: string;
      connectingButton: string;
      disconnectButton: string;
      disconnectingButton: string;
      notConfiguredMessage: string;
      scopeHelp: string;
      toastConnected: string;
      toastError: string;
      dismissToastAria: string;
      loadError: string;
      actionError: string;
      forbiddenError: string;
      disconnectDialogTitle: string;
      disconnectDialogText: string;
      gpuHeading: string;
      checkingSpecs: string;
      unreachableMessage: string;
      specsLoadError: string;
      cpuOption: string;
      gpuDisclaimer: string;
      connectColabLink: string;
      tileStatusCheckingOAuth: string;
      tileStatusChecking: string;
      tileStatusWorkingGpu: string;
      tileStatusWorkingCpu: string;
      tileStatusUnreachable: string;
      tileStatusError: string;
      panelWorkingGpu: string;
      panelWorkingCpu: string;
      panelChecking: string;
    };
  };
  providers: {
    title: string;
    subtitle: string;
    loadingProviders: string;
    loadProvidersError: string;
    providersForbidden: string;
    moreProvidersSoon: string;
    statusConnected: string;
    statusNotConnected: string;
    instanceSingular: string;
    instancePlural: string;
    sandboxSingular: string;
    sandboxPlural: string;
    summaryStopStartSupported: string;
    summaryEphemeral: string;
    refreshButton: string;
    replaceKeysButton: string;
    disconnectButton: string;
    disconnectingButton: string;
    connectTitlePrefix: string;
    replaceKeysTitlePrefix: string;
    connectGenericHint: string;
    runpodFormHint: string;
    vastaiFormHint: string;
    modalFormHint: string;
    runpodKeyLinkPrefix: string;
    modalKeyLinkPrefix: string;
    encryptionNote: string;
    saveButton: string;
    savingButton: string;
    authFields: {
      api_key: string;
      token_id: string;
      token_secret: string;
    };
    validation: {
      required: string;
      max: string;
      noSpaces: string;
    };
    errors: {
      invalidCredentialsTitle: string;
      invalidCredentialsHelper: string;
      connectAgainButton: string;
      invalidCredentialFields: string;
      tooManyAttemptsPrefix: string;
      retryAfterPrefix: string;
      retrySecondsSuffix: string;
      credentialsUnavailable: string;
      providerUnavailable: string;
      providerNotFound: string;
      providerNotConnected: string;
      instanceNotFound: string;
      operationNotSupported: string;
      forbidden: string;
      genericError: string;
    };
    costNoticeTitle: string;
    costNoticeText: string;
    modalNoticeTitle: string;
    modalNoticeText: string;
    loadingInstances: string;
    loadingSandboxes: string;
    emptyInstances: string;
    emptySandboxes: string;
    table: {
      colInstance: string;
      colSandbox: string;
      colGpu: string;
      colDisk: string;
      colStatus: string;
      colCost: string;
      colActions: string;
      noSshHost: string;
      soFarSuffix: string;
      perHourSuffix: string;
      vramUnit: string;
      diskUsedSuffix: string;
      copySshHostAria: string;
      copySshCmdButton: string;
      copiedButton: string;
      detailsToggleAria: string;
      status: {
        running: string;
        stopped: string;
        starting: string;
        error: string;
      };
      startButton: string;
      startingButton: string;
      stopButton: string;
      stoppingButton: string;
      endSandboxButton: string;
      endingSandboxButton: string;
    };
    detail: {
      systemLabel: string;
      regionNetworkLabel: string;
      sshLabel: string;
      ramUnit: string;
      vcpuUnit: string;
      cudaPrefix: string;
      downSuffix: string;
      noExtraDetails: string;
    };
    dialogs: {
      disconnectTitle: string;
      disconnectText: string;
      endSandboxTitle: string;
      endSandboxText: string;
      closeAria: string;
    };
  };
  harness: {
    heading: string;
    subtitle: string;
    tabListLabel: string;
    provaTabLabel: string;
    verificaTabLabel: string;
  };
  studio: {
    linkLabel: string;
    remoteEngine: {
      title: string;
      subtitle: string;
      podId: string;
      port: string;
      model: string;
      apiKey: string;
      apiKeySaved: string;
      save: string;
      saving: string;
      remove: string;
      notConfigured: string;
      connected: string;
      loadError: string;
      keyRejected: string;
      modelNotFound: string;
      unreachable: string;
    };
    confirm: { title: string; keepEditing: string; discard: string };
    hub: {
      heading: string;
      subtitle: string;
      newProject: string;
      searchLabel: string;
      searchPlaceholder: string;
      filtersLabel: string;
      filterAll: string;
      filterRunning: string;
      loading: string;
      loadError: string;
      empty: string;
      noMatch: string;
      createCard: string;
      statusRunning: string;
      statusIdle: string;
      noProfile: string;
      noPlugins: string;
      updatedPrefix: string;
    };
    wizard: {
      title: string;
      description: string;
      searchLabel: string;
      searchPlaceholder: string;
      savedHeading: string;
      savedEmpty: string;
      savedNoMatch: string;
      newSetup: string;
      nameLabel: string;
      nameHelp: string;
      nameRequired: string;
      engineLabel: string;
      enginePlaceholder: string;
      engineRequired: string;
      engineInstalled: string;
      enginesError: string;
      noEngines: string;
      modelLabel: string;
      modelPlaceholder: string;
      modelHint: string;
      modelsError: string;
      noModels: string;
      noOptions: string;
      checking: string;
      locationLabel: string;
      sourceKinds: { local: string; github: string; bitbucket: string; other: string };
      localHelp: string;
      repositoryLabel: string;
      repositoryRequired: string;
      urlLabel: string;
      urlRequired: string;
      branchLabel: string;
      pluginsHeading: string;
      pluginsHelp: string;
      pluginsEmpty: string;
      pluginsError: string;
      profilesError: string;
      cancel: string;
      create: string;
      creating: string;
      createError: string;
      close: string;
    };
    workspace: {
      back: string;
      loading: string;
      loadError: string;
      notFound: string;
      tabsLabel: string;
      tabCanvas: string;
      tabLive: string;
      tabFiles: string;
      tabSettings: string;
      paletteTitle: string;
      searchLabel: string;
      searchPlaceholder: string;
      coreHeading: string;
      pluginsHeading: string;
      pluginsEmpty: string;
      noMatch: string;
      addPrefix: string;
      canvasLabel: string;
      save: string;
      saving: string;
      saved: string;
      unsaved: string;
      saveError: string;
      fixNodeErrors: string;
      removeSelected: string;
      run: string;
      starting: string;
      stop: string;
      runError: string;
      iterationPrefix: string;
      runStatus: {
        queued: string;
        running: string;
        waiting_input: string;
        succeeded: string;
        failed: string;
        cancelled: string;
      };
      nodeStatus: {
        pending: string;
        running: string;
        waiting_input: string;
        succeeded: string;
        failed: string;
        skipped: string;
        cancelled: string;
      };
      nodes: Record<
        'trigger' | 'agent' | 'tool' | 'plugin' | 'router' | 'merge' | 'loop' | 'human',
        { title: string; subtitle: string }
      >;
    };
    live: {
      tabsLabel: string;
      tabTerminal: string;
      tabFiles: string;
      tabDiff: string;
      terminalEmpty: string;
      status: { running: string; completed: string; failed: string };
      loadError: string;
      notText: string;
      cut: string;
      pick: string;
      noChanges: string;
      noRun: string;
      changeStatus: { added: string; modified: string; removed: string };
    };
    run: {
      title: string;
      empty: string;
      runStarted: string;
      nodeStarted: string;
      nodeCompleted: string;
      output: string;
      copy: string;
      runFinished: string;
      approvalTitle: string;
      humanText: string;
      toolText: string;
      approve: string;
      reject: string;
      resumeError: string;
    };
    inspector: {
      title: string;
      back: string;
      tabsLabel: string;
      tabState: string;
      tabIo: string;
      tabTools: string;
      tabLogs: string;
      tabFiles: string;
      iterationLabel: string;
      of: string;
      duration: string;
      error: string;
      loopTimeline: string;
      iteration: string;
      stepSucceeded: string;
      stepRunning: string;
      stepFailed: string;
      stepPending: string;
      noEvents: string;
      jsonIn: string;
      jsonOut: string;
      noInput: string;
      noOutput: string;
      copy: string;
      copied: string;
      showAll: string;
      configured: string;
      toolsEmpty: string;
      approval: string;
      decisionPending: string;
      decisionApproved: string;
      decisionRejected: string;
      logsEmpty: string;
      filesEmpty: string;
      openFiles: string;
      noError: string;
    };
    files: {
      heading: string;
      description: string;
      loading: string;
      error: string;
      empty: string;
      truncated: string;
    };
    control: {
      heading: string;
      listHeading: string;
      loading: string;
      loadError: string;
      emptyTitle: string;
      emptyBody: string;
      createAgents: string;
      newFile: string;
      newFileLabel: string;
      newFileHelp: string;
      create: string;
      cancel: string;
      limitNote: string;
      selectFile: string;
      opening: string;
      openError: string;
      editorLabel: string;
      hint: string;
      unsaved: string;
      saved: string;
      save: string;
      saving: string;
      revert: string;
      delete: string;
      deleteConfirmText: string;
      deleteConfirm: string;
      sizeLabel: string;
      sizeOf: string;
      hashLabel: string;
      invalidFile: string;
      tooLargeTitle: string;
      tooLarge: string;
      notMdTitle: string;
      discardConfirm: string;
      existsTitle: string;
      exists: string;
      notMd: string;
      saveErrorTitle: string;
      saveError: string;
      networkTitle: string;
      network: string;
      retry: string;
      helpLines: readonly string[];
    };
    nodeSettings: {
      heading: string;
      back: string;
      titleLabel: string;
      onErrorLabel: string;
      onErrorFail: string;
      onErrorContinue: string;
      humanHint: string;
      roleLabel: string;
      rolePlaceholder: string;
      roleHint: string;
      roleInvalid: string;
      taskLabel: string;
      taskPlaceholder: string;
      taskHint: string;
      taskRequired: string;
      taskNoAt: string;
      otherNodesLabel: string;
      maxMinutesLabel: string;
      maxMinutesHint: string;
      maxMinutesInvalid: string;
      expressionLabel: string;
      expressionPlaceholder: string;
      expressionHint: string;
      expressionRequired: string;
      maxIterationsLabel: string;
      maxIterationsInvalid: string;
      exitLabel: string;
      exitRequired: string;
      argsLabel: string;
      argsErrors: { invalidJson: string; notObject: string; tooLarge: string };
      noExtraFields: string;
      composedFiles: string;
      openInstructions: string;
      unsafeNodeIdHint: string;
    };
    settings: {
      heading: string;
      loading: string;
      loadError: string;
      nameLabel: string;
      nameRequired: string;
      locationLabel: string;
      locationLocal: string;
      locationHelp: string;
      inferenceHeading: string;
      profileLabel: string;
      profileNone: string;
      modelLabel: string;
      modelNone: string;
      save: string;
      saving: string;
      discard: string;
      unsaved: string;
      saved: string;
      saveError: string;
      pluginsHeading: string;
      pluginsHelp: string;
      pluginsEmpty: string;
      toggleLabel: string;
      secretsHeading: string;
      secretIsSet: string;
      secretIsMissing: string;
      secretSet: string;
      secretReplace: string;
      secretRemove: string;
      secretValueLabel: string;
      secretSave: string;
      secretCancel: string;
      secretsNote: string;
      secretErrorTitle: string;
      secretError: string;
      hooksHeading: string;
      hooksHelp: string;
      hooksEmpty: string;
      hooksError: string;
      hooksEditorLabel: string;
      hooksCount: string;
      hooksInvalidJson: string;
      hooksInvalidSchema: string;
      hooksInvalidSize: string;
      hooksCommandWarning: string;
      hooksSecretsWarning: string;
      hooksExampleDesc: string;
      hooksInsertExample: string;
      hooksSave: string;
      hooksSaved: string;
      hooksSaveError: string;
      dangerHeading: string;
      deleteTitle: string;
      deleteBody: string;
      deleteButton: string;
      deleteConfirmText: string;
      deleteConfirm: string;
      deleteCancel: string;
      deleteError: string;
      permissions: {
        button: string;
        title: string;
        description: string;
        groupRead: string;
        groupReadHint: string;
        groupWrite: string;
        groupWriteHint: string;
        groupDestructive: string;
        groupDestructiveHint: string;
        allow: string;
        ask: string;
        deny: string;
        defaultHint: string;
        presetReadOnly: string;
        presetReadWrite: string;
        presetCustom: string;
        counter: string;
        noteTitle: string;
        noteBody: string;
        cancel: string;
        save: string;
        saving: string;
        saveError: string;
        discardConfirm: string;
      };
      addPlugin: {
        button: string;
        title: string;
        description: string;
        close: string;
        tabPresets: string;
        tabCustom: string;
        loading: string;
        loadError: string;
        groupCodeHost: string;
        groupCloud: string;
        groupData: string;
        groupTools: string;
        hostsLabel: string;
        toolsLabel: string;
        toolWrites: string;
        toolDestructive: string;
        install: string;
        installed: string;
        installedShort: string;
        installShort: string;
        formTitle: string;
        idLabel: string;
        idHint: string;
        idInvalid: string;
        nameLabel: string;
        nameRequired: string;
        versionLabel: string;
        versionRequired: string;
        commandLabel: string;
        commandHelp: string;
        commandArgument: string;
        removeArgument: string;
        addArgument: string;
        commandInvalid: string;
        capabilitiesLabel: string;
        secretsLabel: string;
        secretsHelp: string;
        secretsNote: string;
        newSecret: string;
        addSecret: string;
        secretInvalid: string;
        hostsHeading: string;
        hostsHelp: string;
        newHost: string;
        addHost: string;
        hostInvalid: string;
        remove: string;
        permissionsLabel: string;
        permissionsHelp: string;
        writesData: string;
        destructiveActions: string;
        toolsHeading: string;
        toolsHelp: string;
        toolId: string;
        toolTitle: string;
        toolCategory: string;
        toolWritesLabel: string;
        toolDestructiveLabel: string;
        removeTool: string;
        addTool: string;
        toolInvalid: string;
        toolExceeds: string;
        sandboxTitle: string;
        sandboxBody: string;
        cancel: string;
        submit: string;
        submitting: string;
        genericError: string;
        errors: {
          plugin_exists: string;
          manifest_invalid: string;
          command_invalid: string;
          preset_not_found: string;
        };
        tabRemote: string;
        remote: {
          formTitle: string;
          nameLabel: string;
          nameHint: string;
          urlLabel: string;
          urlHint: string;
          urlHttps: string;
          authLabel: string;
          authHint: string;
          headerInvalid: string;
          nameRequired: string;
          tokenLabel: string;
          tokenHint: string;
          showToken: string;
          hideToken: string;
          noOauthTitle: string;
          noOauthBody: string;
          connect: string;
          connecting: string;
          serversHeading: string;
          loading: string;
          loadError: string;
          connected: string;
          serverInfo: string;
          refresh: string;
          refreshing: string;
          delete: string;
          deleteTitle: string;
          deleteMessage: string;
          toolsHeading: string;
          toolsHint: string;
          noTools: string;
          noteTitle: string;
          noteBody: string;
          counter: string;
          save: string;
          saving: string;
          saved: string;
          genericError: string;
          errors: Record<string, string>;
        };
      };
    };
  };
  chat: {
    heading: string;
    subtitle: string;
    loadingConfig: string;
    loadConfigError: string;
    noEnginesHeading: string;
    noEnginesDescription: string;
    goToMachines: string;
    servedModelRequired: string;
    loadSetupFallback: string;
    fitUnavailableFallback: string;
    stopSessionError: string;
    startSessionError: string;
    invalidDoneEvent: string;
    streamConnectionLost: string;
    startGenerationError: string;
    cancelGenerationError: string;
    startingGenerationStatus: string;
    cancellingGenerationStatus: string;
    streamCancelledMessage: string;
    config: {
      heading: string;
      installedBadge: string;
      notInstalledBadge: string;
      engineLabel: string;
      notInstalledSuffix: string;
      declaredOnlyWarning: string;
      verifyOnMachines: string;
      managedHintPrefix: string;
      managedHintSuffix: string;
      servedModelLabel: string;
      servedModelPlaceholder: string;
      servedModelHelp: string;
      emptyNoModelsTitle: string;
      emptyNoFolderTitle: string;
      emptyNoFileTitle: string;
      emptyNoModelsHint: string;
      emptyFolderHint: string;
      emptyFileHint: string;
      goToSetup: string;
      downloadedModelLabel: string;
      folderTag: string;
      shownPrefix: string;
      shownMiddle: string;
      shownSuffix: string;
      seeFullList: string;
      preRunEstimate: string;
      calculatingEstimate: string;
      fitUnknownNotice: string;
      estimatedSpeed: string;
      gpuLayers: string;
      requiredMemory: string;
      contextLabel: string;
      tokensUnit: string;
      estimateUnavailable: string;
      activeSessionsHeading: string;
      stopSessionButton: string;
      noSessionsText: string;
      installedEngineLabel: string;
      sessionModelLabel: string;
      noMatchingFilesPrefix: string;
      formatsPrefix: string;
      startingSession: string;
      startSessionButton: string;
    };
    stream: {
      metricsAriaLabel: string;
      speedLabel: string;
      estimatedBadge: string;
      measuredBadge: string;
      serverEstimateHint: string;
      localEstimateHint: string;
      tokensSuffix: string;
      vramCalibrated: string;
      vramNotCalibrated: string;
      availableAfterDecode: string;
      measuredUnavailableLt2: string;
      measuring: string;
      waiting: string;
      replyHeading: string;
      progressAriaLabel: string;
      statusCancelled: string;
      statusError: string;
      statusEmptyAnswer: string;
      statusCompleted: string;
      statusRunning: string;
      statusQueued: string;
      emptyAnswerTitle: string;
      emptyAnswerHint: string;
      coldLoadStatus: string;
      waitingFirstTokens: string;
      noTokensGenerated: string;
      emptyPromptHint: string;
      promptLabel: string;
      promptPlaceholder: string;
      maxTokensLabel: string;
      contextWindowLabel: string;
      promptFormatLegend: string;
      formatChatLabel: string;
      formatRawLabel: string;
      formatHelp: string;
      cancellingButton: string;
      cancelButton: string;
      generatingButton: string;
      submitButton: string;
    };
    verdicts: {
      allGpu: string;
      hybrid: string;
      tooBig: string;
      unknown: string;
    };
    validation: {
      promptRequired: string;
      promptMax: string;
      maxTokensInvalid: string;
      maxTokensInt: string;
      maxTokensMin: string;
      maxTokensMax: string;
      contextInvalid: string;
      contextInt: string;
      contextMin: string;
      contextMax: string;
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
  quantization: {
    heading: string;
    subtitle: string;
    tabsAriaLabel: string;
    tabQuantization: string;
    tabLayers: string;
    loadingSetup: string;
    loadSetupError: string;
    emptyFoldersTitle: string;
    emptyFoldersDescription: string;
    goToModels: string;
    recipeHeading: string;
    recipeSubtitle: string;
    sourceModelLabel: string;
    machineLabel: string;
    whereLabel: string;
    localMachineOption: string;
    localMachineShort: string;
    colabTargetOption: string;
    costNoticeText: string;
    targetBlockedReasons: Record<string, string>;
    colabModelPlaceholder: string;
    colabModelHint: string;
    colabRecipeNote: string;
    connectColabLink: string;
    willRunOnColabGpu: string;
    willRunOnColabCpu: string;
    willRunOnMachine: string;
    noLocalFoldersInline: string;
    engineLabel: string;
    methodLabel: string;
    gpuArchLabel: string;
    gpuArchPlaceholder: string;
    gpuArchHint: string;
    optionsLegend: string;
    optionsLoading: string;
    optionsLoadError: string;
    optionsEmpty: string;
    blockedBadge: string;
    calibrationLabel: string;
    calibrationPlaceholder: string;
    calibrationNonePlaceholder: string;
    calibrationNoneHint: string;
    calibrationOptionalHint: string;
    calibrationRequiredHint: string;
    calibrationBadges: {
      none: string;
      optional: string;
      required: string;
    };
    formatDescriptions: Record<string, string>;
    outputKindFile: string;
    outputKindFolder: string;
    typicalDurationPrefix: string;
    durationSecondsUnit: string;
    durationMinutesUnit: string;
    submitButton: string;
    submittingButton: string;
    validation: {
      sourceModelRequired: string;
      sourceModelHfRequired: string;
      sourceModelMax: string;
      engineRequired: string;
      engineMax: string;
      optionRequired: string;
      optionBlocked: string;
      gpuArchInvalid: string;
      calibrationRequired: string;
      calibrationMax: string;
    };
    jobHeading: string;
    jobLastHeading: string;
    jobIdleHeading: string;
    jobEmpty: string;
    jobIdLabel: string;
    cancelJobButton: string;
    cancellingJobButton: string;
    cancelJobErrorFallback: string;
    queuedTitle: string;
    queuedDescription: string;
    failedTitle: string;
    failedLogHint: string;
    openFullLogButton: string;
    hideFullLogButton: string;
    retryJobButton: string;
    cancelledTitle: string;
    cancelledDescription: string;
    runAgainButton: string;
    completedTitle: string;
    completedDescription: string;
    seeInArtifactsButton: string;
    logsHeading: string;
    logsEmpty: string;
    logsWaiting: string;
    errorCodeLabel: string;
    artifactsHeading: string;
    artifactsSubtitle: string;
    artifactsLoading: string;
    artifactsLoadError: string;
    artifactsEmptyTitle: string;
    artifactsEmpty: string;
    artifactColFile: string;
    artifactColFormat: string;
    artifactColSize: string;
    artifactColCreated: string;
    artifactFromPrefix: string;
    artifactMethodLabel: string;
    artifactFormatLabel: string;
    artifactSizeLabel: string;
    artifactRecipeHashLabel: string;
    artifactSha256Label: string;
    artifactManifestSha256Label: string;
    artifactFolderBadge: string;
    artifactCreatedAtLabel: string;
    copyHashButton: string;
    copiedHashButton: string;
    copyHashAria: string;
    historyHeading: string;
    historySubtitle: string;
    historyHide: string;
    historyShow: string;
    historyLoading: string;
    historyLoadError: string;
    historyEmptyTitle: string;
    historyEmpty: string;
    historyRecipeHashLabel: string;
    historyCalibrationLabel: string;
    historyCalibrationNone: string;
    historyArtifactLink: string;
    historyOpenFullLog: string;
    historyLoadingLog: string;
    historyLogEmpty: string;
    rangeOf: string;
    submitErrorFallback: string;
  };
  inferenceProfiles: {
    heading: string;
    subtitle: string;
    listHeading: string;
    listSubtitle: string;
    newProfileButton: string;
    loadingBadge: string;
    errorBadge: string;
    loadingBanner: string;
    loadErrorTitle: string;
    loadErrorFallback: string;
    errorCodePrefix: string;
    emptyPill: string;
    emptyTitle: string;
    emptyDescription: string;
    colProfile: string;
    colEngine: string;
    colOptionsSummary: string;
    colUpdated: string;
    colActions: string;
    editButton: string;
    deleteButton: string;
    rangeOf: string;
    engineDefaultsSummary: string;
    capKvAndCuda: string;
    capKvOnly: string;
    capCudaOnly: string;
    capNone: string;
    summaryFullSampling: string;
    summarySampling: string;
    summaryContextOnly: string;
    summaryDefaultsOnly: string;
    formNewHeading: string;
    formEditPrefix: string;
    formSubtitleDefault: string;
    formSubtitleKvOnly: string;
    formSubtitleCudaOnly: string;
    formSubtitleNoRuntime: string;
    nameLabel: string;
    namePlaceholder: string;
    engineLabel: string;
    noEnginesOption: string;
    noRuntimeHelperPrefix: string;
    runtimeGroupTitle: string;
    kvCacheLabel: string;
    kvDefaultOption: string;
    kvSupportedPrefix: string;
    cudaGraphsLabel: string;
    cudaGraphsHint: string;
    samplingGroupTitle: string;
    samplingAllOptional: string;
    contextSizeLabel: string;
    contextSizePlaceholder: string;
    contextSizeHelper: string;
    temperatureLabel: string;
    temperaturePlaceholder: string;
    temperatureHelper: string;
    topPLabel: string;
    topPPlaceholder: string;
    topPHelper: string;
    topKLabel: string;
    topKPlaceholder: string;
    topKHelper: string;
    validationSummary: string;
    saveProfileButton: string;
    saveChangesButton: string;
    savingButton: string;
    editingTag: string;
    sideEmpty: string;
    submitErrorFallback: string;
    deleteErrorFallback: string;
    deleteDialog: {
      title: string;
      description: string;
      configLabel: string;
      confirmButton: string;
      deletingButton: string;
      closeAria: string;
    };
    validation: {
      nameRequired: string;
      nameMax: string;
      engineRequired: string;
      engineMax: string;
      contextInt: string;
      contextRange: string;
      temperatureNumber: string;
      temperatureRange: string;
      topPNumber: string;
      topPRange: string;
      topKInt: string;
      topKRange: string;
    };
  };
  evaluation: {
    heading: string;
    subtitle: string;
    loadingArtifacts: string;
    loadArtifactsError: string;
    emptyArtifactsTitle: string;
    emptyArtifactsDescription: string;
    goToQuantization: string;
    runHeading: string;
    runSubtitle: string;
    artifactLabel: string;
    benchmarkLabel: string;
    benchmarkPlaceholder: string;
    limitLabel: string;
    limitPlaceholder: string;
    limitHint: string;
    submitButton: string;
    submittingButton: string;
    submitErrorFallback: string;
    errorCodeLabel: string;
    logsHeading: string;
    validation: {
      artifactRequired: string;
      benchmarkRequired: string;
      benchmarkMax: string;
      limitInvalid: string;
      limitMin: string;
      leftArtifactRequired: string;
      rightArtifactRequired: string;
      datasetRequired: string;
      datasetMax: string;
    };
    compare: {
      heading: string;
      subtitle: string;
      leftArtifactLabel: string;
      rightArtifactLabel: string;
      datasetLabel: string;
      datasetPlaceholder: string;
      submitButton: string;
      comparingButton: string;
      compareErrorFallback: string;
      idleHint: string;
      loading: string;
      emptyComparison: string;
      colKpi: string;
      colLeft: string;
      colRight: string;
      colDifference: string;
      colRelative: string;
      colOverlap: string;
      colWarnings: string;
      overlapYes: string;
      overlapNo: string;
      noWarnings: string;
      warningLabels: Record<string, string>;
      onlyLeftHeading: string;
      onlyRightHeading: string;
      onlySideEmpty: string;
    };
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
  noteImport: {
    heading: string;
    subtitle: string;
    backToNotes: string;
    dropzoneTitle: string;
    dropzoneSubtitle: string;
    browseButton: string;
    sourceKindLabel: string;
    sourceUpload: string;
    sourceSamsung: string;
    selectedFilesHeading: string;
    removeFile: string;
    tooManyFilesError: string;
    clearFiles: string;
    submitButton: string;
    submittingButton: string;
    resultsHeading: string;
    importedHeading: string;
    failedHeading: string;
    fileCol: string;
    statusCol: string;
    actionCol: string;
    openNote: string;
    statusCreated: string;
    statusUpdated: string;
    statusQueued: string;
    statusImporting: string;
    statusFailed: string;
    reasonCol: string;
    ocrHint: string;
    submitError: string;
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
    confirmDeleteTitle: string;
    confirmDeleteBody: string;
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
    hfToken: {
      title: 'Token Hugging Face',
      description:
        'Necessario per scaricare modelli ad accesso riservato dopo aver accettato la licenza su Hugging Face.',
      notSetPill: 'Non impostato',
      savedPill: 'Token salvato',
      savedTitle: 'Token salvato',
      accessTokenLabel: 'Token di accesso',
      accessTokenPlaceholder: 'hf_••••••••••••••••••••',
      encryptionNote:
        'Salvato cifrato sul server. Dopo il salvataggio, il token non viene più mostrato.',
      saveButton: 'Salva',
      savingButton: 'Salvataggio…',
      replaceButton: 'Sostituisci',
      removeButton: 'Rimuovi',
      removingButton: 'Rimozione…',
      createTokenPrefix: 'Crea un token su',
      manageTokenPrefix: 'Gestisci su',
      tokenLinkText: 'huggingface.co/settings/tokens',
      rejectedTitle: 'Hugging Face non ha accettato questo token',
      rejectedHelper:
        'Controlla che il token sia attivo e abbia accesso in lettura, poi incollalo di nuovo.',
      unavailableTitle: 'Archiviazione token non disponibile su questo server',
      unavailableHelper:
        'La chiave di cifratura del server (HF_TOKEN_KEY) non è configurata.',
      hubUnavailableTitle: 'Hugging Face Hub non raggiungibile',
      hubUnavailableHelper:
        'Impossibile contattare Hugging Face Hub per verificare il token. Riprova tra poco.',
      forbiddenTitle: 'Permesso negato',
      forbiddenHelper: 'Ricarica la pagina e riprova.',
      rateLimitedTitle: 'Troppi tentativi',
      rateLimitedHelper: 'Puoi salvare un token 10 volte ogni 15 minuti. Attendi un attimo e riprova.',
      genericErrorTitle: 'Impossibile aggiornare il token',
      genericErrorHelper: 'Riprova tra un momento.',
      validationRequired: 'Inserisci un token di accesso.',
      validationMax: 'Il token deve avere al massimo 256 caratteri.',
      validationNoSpaces: 'Il token non può contenere spazi.',
    },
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
      addHfTokenButton: 'Aggiungi token HF',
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
  machines: {
    heading: 'Macchine',
    subtitle: 'Dispositivi disponibili, inventario hardware e motori di inferenza.',
    hardwareHeading: 'Inventario hardware',
    hardwareSubtitle: 'Risorse locali rilevate: GPU, VRAM, RAM, spazio su disco e banda di memoria.',
    hardwareLoading: 'Caricamento macchine e inventario hardware…',
    hardwareLoadError: 'Impossibile caricare le macchine e il relativo inventario hardware.',
    hardwareEmpty: 'Nessuna macchina disponibile.',
    hardwareForbidden: 'Non hai i permessi per visualizzare le macchine.',
    onlineBadge: 'Online',
    localMachineBadge: 'Questa macchina',
    remoteMachineBadge: 'Remota',
    telemetryLabel: 'Telemetria macchina',
    osLabel: 'Sistema operativo',
    cpuCoresSuffix: 'core CPU',
    totalRamLabel: 'RAM totale',
    freeDiskLabel: 'Disco libero',
    resourceUtilizationHeading: 'Utilizzo risorse',
    gpuAcceleratorsLabel: 'Acceleratori GPU',
    nodeStatusLabel: 'Stato nodo',
    nodeStatusOnline: 'Attivo',
    vramInUseLabel: 'VRAM in uso',
    telemetryFootnote: 'Metriche CPU % e slot job live non esposti dal contratto hardware.',
    gpusAndBandwidthHeading: 'Acceleratori GPU e banda di memoria',
    cpuOnlyEmpty: 'Nessuna GPU rilevata (modalità solo CPU).',
    vramFreePrefix: 'VRAM libera:',
    vramFreeOf: 'su',
    vramUsageAriaPrefix: 'Utilizzo VRAM',
    bandwidthMeasured: 'Misurata (inferenza reale)',
    bandwidthBenchmark: 'Stimata (benchmark)',
    bandwidthLookup: 'Stimata (tabella GPU)',
    downloadedHeading: 'Modelli scaricati',
    downloadedSubtitle: "Pesi scaricati e verificati pronti per l'esecuzione locale.",
    goToFirstAnswer: 'Vai a Prima risposta',
    downloadedLoading: 'Caricamento modelli scaricati…',
    downloadedLoadError: 'Impossibile caricare i modelli scaricati.',
    downloadedForbidden: 'Non hai i permessi per visualizzare i modelli scaricati.',
    downloadedEmpty: 'Nessun modello scaricato al momento.',
    goToSetup: 'Vai a Setup',
    folderBadge: 'Cartella',
    fileBadge: 'File',
    folderDescription: 'Cartella completa del modello (config, tokenizer, pesi safetensors)',
    sha256Verified: 'SHA-256 verificato',
    verificationUnavailable: 'Verifica non disponibile',
    sizeLabel: 'Dimensione',
    manifestSha256Label: 'SHA-256 del manifest',
    sha256Label: 'SHA-256',
    rangeOf: 'di',
    registeredHeading: 'Motori registrati e compatibilità',
    registeredSubtitle:
      'Capacità dichiarate dal registro e verifica delle opzioni bloccate per file pesi e GPU.',
    registeredLoading: 'Caricamento motori registrati…',
    registeredLoadError: 'Impossibile caricare i motori registrati.',
    registeredForbidden: 'Non hai i permessi per visualizzare i motori registrati.',
    registeredEmpty: 'Nessun motore registrato.',
    weightFileLabel: 'File pesi',
    weightFilePlaceholder: 'es. model-Q4_K_M.gguf…',
    cudaArchLabel: 'Architettura GPU CUDA (opzionale)',
    cudaArchPlaceholder: 'es. 8.6…',
    checkingCompat: 'Verifica…',
    checkCompatButton: 'Verifica compatibilità',
    compatResultFor: 'Esito compatibilità per',
    onCudaGpu: 'su GPU CUDA',
    compatCompatible: 'Compatibile',
    compatBlocked: 'Opzione bloccata',
    compatCheckForbidden: 'Non hai i permessi per verificare la compatibilità.',
    compatCheckEngineError: 'Impossibile verificare la compatibilità per questo motore.',
    compatCheckGlobalError: 'Errore durante la verifica della compatibilità.',
    compatNoEnginesError: 'Nessun motore registrato da verificare.',
    installedBadge: 'Installato',
    declaredOnlyBadge: 'Solo dichiarato',
    supportedWeightFormats: 'Formati pesi supportati',
    noneLabel: 'Nessuno',
    kvCacheTypes: 'Tipi KV cache',
    minGpuArch: 'Architettura GPU minima',
    anyGpuOrCpu: 'Qualsiasi GPU o CPU',
    overheadLabel: 'Overhead',
    logprobsLabel: 'Logprobs',
    toolCallLabel: 'Tool call',
    yesLabel: 'Sì',
    noLabel: 'No',
    installedEnginesHeading: 'Motori installati',
    installedEnginesSubtitle: "Motori locali pronti per l'esecuzione dei modelli.",
    importEngineButton: 'Import engine',
    installedEnginesLoading: 'Caricamento motori…',
    installedEnginesLoadError: 'Impossibile caricare i motori installati.',
    installedEnginesForbidden: 'Non hai i permessi per visualizzare i motori.',
    installedEnginesEmpty: 'Nessun motore installato.',
    importDialog: {
      title: 'Import engine',
      closeAria: 'Chiudi finestra',
      engineNameLabel: 'Nome motore',
      engineNamePlaceholder: 'es. llama-server…',
      supportedFormatsLegend: 'Formati supportati',
      presetLabel: 'Preset',
      customArgsLabel: 'Argomenti di avvio',
      customArgsHelp: 'Segnaposto supportati:',
      filesLabel: 'File del motore (eseguibile e librerie)',
      oneFileSelected: 'file selezionato',
      manyFilesSelected: 'file selezionati',
      executableLabel: 'File eseguibile',
      loadFilesFirstOption: 'Carica prima i file del motore…',
      selectExecutableOption: "Seleziona l'eseguibile…",
      importingButton: 'Importazione…',
      importButton: 'Importa',
      forbiddenError: 'Non hai i permessi per importare un motore.',
      payloadTooLargeError: 'Il caricamento supera il limite massimo di 2 GiB.',
      unexpectedError: "Errore imprevisto durante l'importazione del motore.",
    },
    validation: {
      weightFileRequired: 'Inserisci il nome del file pesi per verificare la compatibilità.',
      weightFileMax: 'Il nome del file non può superare 300 caratteri.',
      gpuArchInvalid: 'Inserisci una compute capability valida (es. 8.6).',
      engineNameRequired: 'Inserisci il nome del motore.',
      engineNameMax: 'Il nome non può superare 100 caratteri.',
      formatsMin: 'Seleziona almeno un formato supportato.',
      formatsMax: 'Puoi selezionare al massimo 10 formati.',
      invalidFile: 'File non valido.',
      filesMin: 'Seleziona almeno un file.',
      executableRequired: 'Seleziona il file eseguibile.',
      executableMax: 'Il nome del file non può superare 255 caratteri.',
      executableMustBeInFiles: "L'eseguibile selezionato deve far parte dei file caricati.",
      customArgsRequired: 'Inserisci gli argomenti di avvio per il preset custom.',
      customArgsMaxCount: 'Puoi inserire al massimo 50 argomenti.',
      customArgsMaxLen: 'Ogni argomento non può superare 200 caratteri.',
    },
    colab: {
      title: 'Google Colab',
      subtitle: 'Collega il tuo account Google per eseguire carichi di lavoro su un runtime Colab.',
      statusConnected: 'Collegato',
      statusNotConnected: 'Non collegato',
      statusNotConfigured: 'Non configurato',
      loadingStatus: 'Verifica stato Google Colab…',
      connectButton: 'Collega Google Colab',
      connectingButton: 'Collegamento…',
      disconnectButton: 'Scollega',
      disconnectingButton: 'Scollegamento…',
      notConfiguredMessage: 'Colab non è configurato su questo server',
      scopeHelp:
        'Viene richiesto solo lo scope Colab; il token è salvato cifrato e non viene mai mostrato.',
      toastConnected: 'Google Colab collegato.',
      toastError: 'Collegamento a Google Colab non riuscito. Riprova.',
      dismissToastAria: 'Chiudi notifica',
      loadError: 'Impossibile verificare lo stato di Google Colab.',
      actionError: 'Impossibile completare la richiesta per Google Colab.',
      forbiddenError: 'Non hai i permessi per gestire Google Colab.',
      disconnectDialogTitle: 'Scollegare Google Colab?',
      disconnectDialogText:
        'Le credenziali salvate verranno revocate su Google e rimosse dal server.',
      gpuHeading: 'GPU di Colab',
      checkingSpecs: 'Controllo Colab…',
      unreachableMessage: 'Colab non risponde, riprova tra poco',
      specsLoadError: 'Impossibile verificare le GPU di Colab.',
      cpuOption: 'Nessuna GPU (CPU)',
      gpuDisclaimer:
        "Colab può rifiutare una GPU anche se compare qui: se succede, riprova o scegline un'altra.",
      connectColabLink: 'Collega Colab',
      tileStatusCheckingOAuth: 'Verifica…',
      tileStatusChecking: 'Collegato · controllo…',
      tileStatusWorkingGpu: 'Collegato · funziona · GPU {gpu}',
      tileStatusWorkingCpu: 'Collegato · funziona · CPU',
      tileStatusUnreachable: 'Collegato · non risponde',
      tileStatusError: 'Errore verifica',
      panelWorkingGpu: 'Colab funziona: sei collegato e puoi usare la GPU {gpu}',
      panelWorkingCpu: 'Colab funziona: sei collegato e puoi usare la CPU',
      panelChecking: 'Verifica di Google Colab in corso…',
    },
  },
  providers: {
    title: 'Provider cloud',
    subtitle: 'Noleggia GPU da un provider che colleghi con la tua chiave. Ti fattura il provider, non TailorAI.',
    loadingProviders: 'Caricamento provider cloud…',
    loadProvidersError: 'Impossibile caricare i provider cloud.',
    providersForbidden: 'Non hai i permessi per visualizzare i provider cloud.',
    moreProvidersSoon: 'Altri provider in arrivo',
    statusConnected: 'Collegato',
    statusNotConnected: 'Non collegato',
    instanceSingular: 'istanza',
    instancePlural: 'istanze',
    sandboxSingular: 'sandbox',
    sandboxPlural: 'sandbox',
    summaryStopStartSupported: 'Avvio e arresto supportati',
    summaryEphemeral: 'Esecuzione temporanea',
    refreshButton: 'Aggiorna',
    replaceKeysButton: 'Sostituisci chiavi',
    disconnectButton: 'Scollega',
    disconnectingButton: 'Scollegamento…',
    connectTitlePrefix: 'Collega',
    replaceKeysTitlePrefix: 'Sostituisci chiavi ·',
    connectGenericHint: 'Collega questo provider con le tue chiavi API.',
    runpodFormHint: 'Crea una chiave con accesso in lettura e scrittura nelle impostazioni di RunPod.',
    vastaiFormHint: 'Inserisci la tua chiave API Vast.ai per gestire le tue istanze GPU.',
    modalFormHint: 'Modal richiede due chiavi. Creale nelle impostazioni di Modal.',
    runpodKeyLinkPrefix: 'Crea una chiave su',
    modalKeyLinkPrefix: 'Crea i token su',
    encryptionNote: 'Salvate cifrate sul server. Dopo il salvataggio le chiavi non si vedono più.',
    saveButton: 'Salva',
    savingButton: 'Salvataggio…',
    authFields: {
      api_key: 'Chiave API',
      token_id: 'ID token',
      token_secret: 'Segreto del token',
    },
    validation: {
      required: 'Inserisci un valore.',
      max: 'Massimo 512 caratteri.',
      noSpaces: 'Non può contenere spazi.',
    },
    errors: {
      invalidCredentialsTitle: 'Il provider non ha accettato queste chiavi',
      invalidCredentialsHelper:
        'Controlla le chiavi nelle impostazioni del provider e collegalo di nuovo.',
      connectAgainButton: 'Ricollega',
      invalidCredentialFields:
        'I campi delle credenziali non corrispondono a quelli richiesti dal provider.',
      tooManyAttemptsPrefix: 'Troppi tentativi di salvataggio delle chiavi.',
      retryAfterPrefix: 'Riprova tra',
      retrySecondsSuffix: 'secondi',
      credentialsUnavailable:
        'Archiviazione delle credenziali non disponibile su questo server (chiave di cifratura non configurata).',
      providerUnavailable:
        'Il provider non è raggiungibile in questo momento. Riprova tra poco.',
      providerNotFound: 'Provider non trovato.',
      providerNotConnected:
        'Questo provider non è collegato. Inserisci le chiavi per continuare.',
      instanceNotFound: 'Istanza non trovata presso il provider. Aggiorna la lista.',
      operationNotSupported: 'Il provider non supporta o ha rifiutato questo cambio di stato.',
      forbidden: 'Non hai i permessi per eseguire questa operazione.',
      genericError: 'Impossibile completare la richiesta del provider.',
    },
    costNoticeTitle: "L'avvio di un'istanza è fatturato dal provider.",
    costNoticeText:
      'Le tariffe orarie maturano sul tuo account {provider} finché l’istanza è in esecuzione. Fermala a lavoro finito per chiudere la fatturazione GPU.',
    modalNoticeTitle: 'Una Sandbox non si può riavviare',
    modalNoticeText:
      'Finisce quando ha finito il lavoro. "Termina sandbox" la chiude subito per sempre, senza annullamento.',
    loadingInstances: 'Caricamento istanze…',
    loadingSandboxes: 'Caricamento sandbox…',
    emptyInstances: 'Nessuna istanza trovata su questo provider.',
    emptySandboxes: 'Nessuna sandbox attiva su questo provider.',
    table: {
      colInstance: 'Istanza',
      colSandbox: 'Sandbox',
      colGpu: 'GPU',
      colDisk: 'Disco',
      colStatus: 'Stato',
      colCost: 'Costo / ora',
      colActions: 'Azioni',
      noSshHost: 'Nessun host SSH',
      soFarSuffix: 'finora',
      perHourSuffix: '/ora',
      vramUnit: 'GB VRAM',
      diskUsedSuffix: 'usati',
      copySshHostAria: 'Copia host SSH per',
      copySshCmdButton: 'Copia',
      copiedButton: 'Copiato',
      detailsToggleAria: 'Dettagli per',
      status: {
        running: 'in esecuzione',
        stopped: 'fermo',
        starting: 'in avvio',
        error: 'errore',
      },
      startButton: 'Avvia',
      startingButton: 'Avvio…',
      stopButton: 'Ferma',
      stoppingButton: 'Arresto…',
      endSandboxButton: 'Termina sandbox',
      endingSandboxButton: 'Chiusura…',
    },
    detail: {
      systemLabel: 'Sistema',
      regionNetworkLabel: 'Regione · rete',
      sshLabel: 'SSH',
      ramUnit: 'GB RAM',
      vcpuUnit: 'vCPU',
      cudaPrefix: 'CUDA',
      downSuffix: 'down',
      noExtraDetails: 'Nessun dettaglio hardware o SSH aggiuntivo comunicato.',
    },
    dialogs: {
      disconnectTitle: 'Scollegare {provider}?',
      disconnectText:
        'Le chiavi salvate verranno rimosse dal server. Le istanze sul tuo account non verranno fermate.',
      endSandboxTitle: 'Terminare questa Sandbox?',
      endSandboxText: 'Questo termina la Sandbox e non si può annullare.',
      closeAria: 'Chiudi finestra',
    },
  },
  harness: {
    heading: 'Harness',
    subtitle: 'Prova i modelli in streaming o esegui verifiche deterministiche in sandbox.',
    tabListLabel: 'Sezioni Harness',
    provaTabLabel: 'Prova',
    verificaTabLabel: 'Verifica',
  },
  studio: {
    linkLabel: 'Harness Studio',
    remoteEngine: {
      title: 'Motore remoto (RunPod)',
      subtitle: "Un server compatibile OpenAI (vLLM, llama.cpp) sul tuo pod, raggiunto tramite il proxy di RunPod. Quando è salvato, l'Harness lo usa al posto del motore locale.",
      podId: 'Id del pod',
      port: 'Porta',
      model: 'Modello',
      apiKey: 'Chiave API (facoltativa)',
      apiKeySaved: 'Una chiave è salvata: riscrivila per tenerla, o lascia vuoto per salvare senza chiave.',
      save: 'Prova e salva',
      saving: 'Prova in corso…',
      remove: 'Rimuovi',
      notConfigured: "Non configurato: l'Harness usa il motore locale.",
      connected: 'In uso',
      loadError: 'Impossibile caricare il motore remoto.',
      keyRejected: 'Il motore non ha accettato la chiave API.',
      modelNotFound: 'Il motore non serve quel modello.',
      unreachable: 'Il motore non ha risposto su quel pod e quella porta.',
    },
    confirm: { title: 'Modifiche non salvate', keepEditing: 'Continua a modificare', discard: 'Scarta' },
    hub: {
      heading: 'Harness Studio',
      subtitle: 'Progetti con sandbox, inferenza e plugin propri.',
      newProject: 'Nuovo progetto',
      searchLabel: 'Cerca progetti',
      searchPlaceholder: 'Cerca progetti',
      filtersLabel: 'Filtri progetti',
      filterAll: 'Tutti',
      filterRunning: 'In esecuzione',
      loading: 'Caricamento dei progetti…',
      loadError: 'Impossibile caricare i progetti.',
      empty: 'Nessun progetto ancora.',
      noMatch: 'Nessun progetto corrisponde.',
      createCard: 'Crea un progetto',
      statusRunning: 'In esecuzione',
      statusIdle: 'Inattivo',
      noProfile: 'Nessun profilo di inferenza',
      noPlugins: 'Nessun plugin',
      updatedPrefix: 'Aggiornato',
    },
    wizard: {
      title: 'Crea un progetto',
      description: 'Parti da una configurazione già creata, oppure costruiscine una nuova.',
      searchLabel: 'Cerca configurazioni salvate',
      searchPlaceholder: 'Cerca configurazioni salvate, motori o modelli…',
      savedHeading: 'Configurazioni salvate',
      savedEmpty: 'Nessuna configurazione salvata ancora.',
      savedNoMatch: 'Nessuna configurazione corrisponde.',
      newSetup: 'oppure nuova configurazione',
      nameLabel: 'Nome',
      nameHelp: 'La sandbox viene creata in automatico: l\'agente scrive solo in work/. Regole, hook e file .md stanno in control/, dove l\'agente non può scrivere.',
      nameRequired: 'Il nome è obbligatorio.',
      engineLabel: 'Motore di inferenza',
      enginePlaceholder: 'Scegli un motore installato…',
      engineRequired: 'Scegli un motore di inferenza.',
      engineInstalled: 'installato',
      enginesError: 'Impossibile caricare i motori.',
      noEngines: 'Nessun motore installato.',
      modelLabel: 'Modello',
      modelPlaceholder: 'Cerca tra i modelli scaricati…',
      modelHint: 'Solo i modelli scaricati compatibili con questo motore. Gli altri sono nascosti.',
      modelsError: 'Impossibile caricare i modelli scaricati.',
      noModels: 'Nessun modello compatibile scaricato.',
      noOptions: 'Nessun risultato.',
      checking: 'Controllo della compatibilità…',
      locationLabel: 'Dove vive il progetto',
      sourceKinds: { local: 'Cartella locale', github: 'GitHub', bitbucket: 'Bitbucket', other: 'Altro (GitLab, URL…)' },
      localHelp: 'Cartella nei dati dell\'app, creata per te (work/ per l\'agente, control/ per le regole).',
      repositoryLabel: 'Repository',
      repositoryRequired: 'Indica il repository come proprietario/nome.',
      urlLabel: 'URL del repository',
      urlRequired: 'Indica un URL https o ssh.',
      branchLabel: 'Branch (facoltativo)',
      pluginsHeading: 'Plugin MCP',
      pluginsHelp: 'collega servizi, facoltativo',
      pluginsEmpty: 'Nessun plugin disponibile.',
      pluginsError: 'Impossibile caricare i plugin.',
      profilesError: 'Impossibile caricare i profili.',
      cancel: 'Annulla',
      create: 'Crea progetto',
      creating: 'Creazione…',
      createError: 'Impossibile creare il progetto.',
      close: 'Chiudi',
    },
    workspace: {
      back: 'Tutti i progetti',
      loading: 'Caricamento del progetto…',
      loadError: 'Impossibile caricare il progetto.',
      notFound: 'Progetto non trovato.',
      tabsLabel: 'Sezioni del progetto',
      tabCanvas: 'Canvas',
      tabLive: 'Live',
      tabFiles: 'File',
      tabSettings: 'Impostazioni',
      paletteTitle: 'Aggiungi nodo',
      searchLabel: 'Cerca nodi e plugin',
      searchPlaceholder: 'Cerca nodi e plugin',
      coreHeading: 'Base',
      pluginsHeading: 'Plugin',
      pluginsEmpty: 'Nessun nodo da plugin.',
      noMatch: 'Nessun risultato.',
      addPrefix: 'Aggiungi',
      canvasLabel: 'Canvas del workflow',
      save: 'Salva',
      saving: 'Salvataggio…',
      saved: 'Salvato',
      unsaved: 'Modifiche non salvate',
      saveError: 'Impossibile salvare il workflow.',
      fixNodeErrors: 'Correggi i campi non validi del nodo prima di salvare.',
      removeSelected: 'Elimina selezione',
      run: 'Avvia',
      starting: 'Avvio…',
      stop: 'Ferma',
      runError: 'Impossibile gestire l\'esecuzione.',
      iterationPrefix: 'iterazione',
      runStatus: {
        queued: 'In coda',
        running: 'In esecuzione',
        waiting_input: 'In attesa di te',
        succeeded: 'Completata',
        failed: 'Fallita',
        cancelled: 'Annullata',
      },
      nodeStatus: {
        pending: 'in attesa',
        running: 'in corso',
        waiting_input: 'attende la tua risposta',
        succeeded: 'completato',
        failed: 'fallito',
        skipped: 'saltato',
        cancelled: 'annullato',
      },
      nodes: {
        trigger: { title: 'Avvio', subtitle: 'Chat o pianificazione' },
        agent: { title: 'Agente', subtitle: 'Modello nel sandbox' },
        tool: { title: 'Strumento', subtitle: 'Strumento di un plugin' },
        plugin: { title: 'Plugin', subtitle: 'Azione di un plugin' },
        router: { title: 'Router', subtitle: 'Espressione, rami true/false' },
        merge: { title: 'Unione', subtitle: 'Unisce i rami' },
        loop: { title: 'Ciclo', subtitle: 'Rami body e exit' },
        human: { title: 'Approvazione umana', subtitle: 'Attende la tua risposta' },
      },
    },
    live: {
      tabsLabel: 'Vista live',
      tabTerminal: 'Terminal',
      tabFiles: 'File',
      tabDiff: 'Diff',
      terminalEmpty: 'Ancora nessun comando.',
      status: { running: 'in corso…', completed: 'uscita: ok', failed: 'uscita: errore' },
      loadError: 'Impossibile caricare i dati.',
      notText: 'Questo file non si può mostrare (non è testo o non è leggibile).',
      cut: 'File troncato: è troppo lungo da mostrare.',
      pick: 'Scegli un file per leggerlo.',
      noChanges: 'Nessun file è cambiato dall’avvio dell’esecuzione.',
      noRun: 'Avvia un’esecuzione per vederne le modifiche.',
      changeStatus: { added: 'aggiunto', modified: 'modificato', removed: 'rimosso' },
    },
    run: {
      title: 'Esecuzione',
      empty: 'Avvia il workflow per vedere qui gli eventi.',
      runStarted: 'Run avviata',
      nodeStarted: 'Nodo avviato',
      nodeCompleted: 'Nodo completato',
      output: 'Output',
      copy: 'Copia',
      runFinished: 'Run terminata',
      approvalTitle: 'Serve la tua approvazione',
      humanText: 'Il nodo attende la tua risposta',
      toolText: 'Il plugin vuole eseguire',
      approve: 'Approva',
      reject: 'Rifiuta',
      resumeError: 'Impossibile inviare la risposta.',
    },
    inspector: {
      title: 'Ispettore del nodo',
      back: 'Torna all\'esecuzione',
      tabsLabel: 'Sezioni del nodo',
      tabState: 'Stato',
      tabIo: 'I/O',
      tabTools: 'Strumenti',
      tabLogs: 'Log',
      tabFiles: 'File',
      iterationLabel: 'iterazione',
      of: 'di',
      duration: 'Durata',
      error: 'Errore',
      loopTimeline: 'Timeline del ciclo',
      iteration: 'Iterazione',
      stepSucceeded: 'completata',
      stepRunning: 'in corso',
      stepFailed: 'fallita',
      stepPending: 'non iniziata',
      noEvents: 'Nessun evento per questo nodo in questa esecuzione.',
      jsonIn: 'JSON in',
      jsonOut: 'JSON out',
      noInput: 'Nessun input collegato.',
      noOutput: 'Nessun output ancora.',
      copy: 'Copia',
      copied: 'Copiato',
      showAll: 'Mostra tutto',
      configured: 'Configurato',
      toolsEmpty: 'Nessuna chiamata a strumenti.',
      approval: 'Approvazione',
      decisionPending: 'in attesa',
      decisionApproved: 'approvata',
      decisionRejected: 'rifiutata',
      logsEmpty: 'Nessun log per questo nodo.',
      filesEmpty: 'Nessun file indicato da questo nodo.',
      openFiles: 'Apri i file del progetto',
      noError: 'Nessun errore.',
    },
    files: {
      heading: 'File in work/',
      description: 'Sola lettura: è la cartella dove scrive l\'agente.',
      loading: 'Caricamento dei file…',
      error: 'Impossibile caricare i file.',
      empty: 'work/ è vuota.',
      truncated: 'Elenco troncato: ci sono altri file.',
    },
    control: {
      heading: 'File di istruzioni',
      listHeading: 'File del progetto',
      loading: 'Caricamento dei file…',
      loadError: 'Impossibile caricare i file.',
      emptyTitle: 'Ancora nessun file .md',
      emptyBody: 'Gli agenti seguono le regole che scrivi qui. Inizia da AGENTS.md: chi è l\'agente e quando ha finito.',
      createAgents: 'Crea AGENTS.md',
      newFile: '+ Nuovo file .md',
      newFileLabel: 'Percorso del file',
      newFileHelp: 'Percorsi ammessi: AGENTS.md, skills/<nome>/SKILL.md, prompts/<nome>.md, nodes/<id>.md.',
      create: 'Crea',
      cancel: 'Annulla',
      limitNote: 'Solo file .md. Massimo 64 KB ciascuno.',
      selectFile: 'Scegli un file dall\'elenco.',
      opening: 'Apertura del file…',
      openError: 'Impossibile aprire il file.',
      editorLabel: 'Contenuto del file',
      hint: 'L\'agente legge questo file all\'inizio di ogni run. Le modifiche valgono dal run successivo, non per quelli in corso.',
      unsaved: 'modifiche non salvate',
      saved: 'salvato',
      save: 'Salva',
      saving: 'Salvataggio…',
      revert: 'Annulla modifiche',
      delete: 'Elimina file',
      deleteConfirmText: 'Eliminare {name}? Non si può annullare.',
      deleteConfirm: 'Conferma eliminazione',
      sizeLabel: 'Dimensione',
      sizeOf: '{kb} KB su 64 KB',
      hashLabel: 'SHA-256',
      invalidFile: 'Il server segnala che il file non è valido.',
      tooLargeTitle: 'File troppo grande',
      tooLarge: '{name} pesa {kb} KB. Il limite è 64 KB: dividilo in file più piccoli.',
      notMdTitle: 'Non è un file .md',
      discardConfirm: 'Hai modifiche non salvate. Vuoi scartarle?',
      existsTitle: 'Il file esiste già',
      exists: '{name} esiste già. Aprilo dalla lista per modificarlo.',
      notMd: 'Sono ammessi solo file .md. Rinomina il file perché finisca con .md.',
      saveErrorTitle: 'Salvataggio non riuscito',
      saveError: 'Il file {name} non è stato salvato. Controlla il percorso e il contenuto, poi riprova.',
      networkTitle: 'Server non raggiungibile',
      network: 'Il testo resta nell\'editor. Riprova quando la connessione torna.',
      retry: 'Riprova',
      helpLines: [
        'AGENTS.md è letto da ogni agente.',
        'Al suo interno, ## role: <name> e ## node: <id> vanno solo all’agente con quel ruolo o nodo.',
        'Il testo prima del primo titolo va a tutti.',
        'prompts/<role>.md, nodes/<id>.md e skills vengono composti per ogni agente.',
        'Le modifiche si applicano dal run successivo.',
      ],
    },
    nodeSettings: {
      heading: 'Impostazioni nodo',
      back: 'Torna alla palette',
      titleLabel: 'Titolo',
      onErrorLabel: 'In caso di errore',
      onErrorFail: 'Ferma il run',
      onErrorContinue: 'Continua',
      humanHint: 'Questo nodo non ha impostazioni e attende semplicemente l’approvazione.',
      roleLabel: 'Ruolo',
      rolePlaceholder: 'coder…',
      roleHint: 'Corrisponde a ## role: <name> in AGENTS.md e prompts/<name>.md.',
      roleInvalid: 'Usa a-z, 0-9, punto, trattino o underscore, iniziando con una lettera o cifra.',
      taskLabel: 'Task',
      taskPlaceholder: 'Descrivi il compito…',
      taskHint: 'Puoi usare {{input.x}} e {{nodes.<id>.x}}.',
      taskRequired: 'Il task è obbligatorio.',
      taskNoAt: 'Il task non può iniziare con @.',
      otherNodesLabel: 'Altri nodi',
      maxMinutesLabel: 'Minuti massimi',
      maxMinutesHint: 'Da 1 a 60 minuti (predefinito 10).',
      maxMinutesInvalid: 'Inserisci un intero da 1 a 60.',
      expressionLabel: 'Espressione',
      expressionPlaceholder: 'True…',
      expressionHint: 'Il risultato sceglie il ramo in uscita.',
      expressionRequired: 'L’espressione è obbligatoria.',
      maxIterationsLabel: 'Iterazioni massime',
      maxIterationsInvalid: 'Inserisci un intero da 1 a 100.',
      exitLabel: 'Condizione di uscita',
      exitRequired: 'La condizione di uscita è obbligatoria.',
      argsLabel: 'Argomenti (JSON)',
      argsErrors: {
        invalidJson: 'JSON non valido.',
        notObject: 'Gli argomenti devono essere un oggetto JSON ({…}).',
        tooLarge: 'Gli argomenti superano i 64 KB.',
      },
      noExtraFields: 'Nessun altro campo per questo tipo di nodo.',
      composedFiles: 'File composti',
      openInstructions: 'Istruzioni per questo nodo',
      unsafeNodeIdHint: 'L’ID del nodo contiene caratteri non supportati per un percorso file.',
    },
    settings: {
      heading: 'Impostazioni del progetto',
      loading: 'Caricamento delle impostazioni…',
      loadError: 'Impossibile caricare le impostazioni.',
      nameLabel: 'Nome',
      nameRequired: 'Il nome è obbligatorio (massimo 100 caratteri).',
      locationLabel: 'Posizione',
      locationLocal: 'Cartella locale',
      locationHelp: 'Non si può cambiare dopo la creazione.',
      inferenceHeading: 'Inferenza',
      profileLabel: 'Profilo di inferenza',
      profileNone: 'Nessun profilo',
      modelLabel: 'Modello',
      modelNone: 'Nessun modello',
      save: 'Salva modifiche',
      saving: 'Salvataggio…',
      discard: 'Annulla',
      unsaved: 'modifiche non salvate',
      saved: 'Impostazioni salvate.',
      saveError: 'Impossibile salvare le impostazioni.',
      pluginsHeading: 'Plugin',
      pluginsHelp: 'Sono elencati solo i plugin offerti dal server.',
      pluginsEmpty: 'Nessun plugin disponibile.',
      toggleLabel: 'Abilita {name}',
      secretsHeading: 'Segreti',
      secretIsSet: 'impostato',
      secretIsMissing: 'non impostato',
      secretSet: 'Imposta {name}',
      secretReplace: 'Sostituisci {name}',
      secretRemove: 'Rimuovi {name}',
      secretValueLabel: 'Valore di {name}',
      secretSave: 'Salva segreto',
      secretCancel: 'Annulla',
      secretsNote: 'I segreti sono in sola scrittura: dopo il salvataggio il valore non viene mai mostrato, nemmeno a te. L\'agente lo riceve solo come variabile d\'ambiente durante il run.',
      secretErrorTitle: 'Segreto non salvato',
      secretError: '{name} non è stato salvato o rimosso. Riprova.',
      hooksHeading: 'Hook',
      hooksHelp: 'Definiti in control/hooks.json.',
      hooksEmpty: 'Nessun hook definito.',
      hooksError: 'Impossibile leggere gli hook.',
      hooksEditorLabel: 'JSON degli hook',
      hooksCount: '{count} hook validi',
      hooksInvalidJson: 'JSON non valido.',
      hooksInvalidSchema: 'Il file deve essere {"hooks": [...]} con eventi e tipi validi (prompt, plugin, command).',
      hooksInvalidSize: 'Il file supera i 64 KB.',
      hooksCommandWarning: 'Gli hook di tipo command non vengono ancora eseguiti nei nodi agent.',
      hooksSecretsWarning: 'Gli hook sono salvati in chiaro: non inserire mai segreti o token.',
      hooksExampleDesc: 'Prima dell’avvio di ogni agente, cerca nei file di controllo e aggiungi le righe corrispondenti alle istruzioni.',
      hooksInsertExample: 'Inserisci esempio',
      hooksSave: 'Salva hook',
      hooksSaved: 'Hook salvati.',
      hooksSaveError: 'Impossibile salvare gli hook.',
      dangerHeading: 'Zona pericolosa',
      deleteTitle: 'Elimina questo progetto',
      deleteBody: 'Rimuove la sua cartella, i workflow e i segreti. I modelli scaricati restano.',
      deleteButton: 'Elimina…',
      deleteConfirmText: 'Eliminare «{name}»? Non si può annullare.',
      deleteConfirm: 'Conferma eliminazione',
      deleteCancel: 'Annulla',
      deleteError: 'Impossibile eliminare il progetto.',
      permissions: {
        button: 'Permessi',
        title: 'Cosa può fare questo plugin?',
        description: 'progetto {project}. Decidi azione per azione; il tuo agente non può mai fare più di quanto permetti qui.',
        groupRead: 'LETTURA',
        groupReadHint: 'non cambia mai nulla',
        groupWrite: 'SCRITTURA',
        groupWriteHint: 'crea o modifica cose',
        groupDestructive: 'DISTRUTTIVE',
        groupDestructiveHint: 'difficili da annullare',
        allow: 'Consenti',
        ask: 'Chiedi',
        deny: 'Nega',
        defaultHint: 'predefinito: {mode}',
        presetReadOnly: 'Sola lettura',
        presetReadWrite: 'Lettura e scrittura',
        presetCustom: 'Personalizzato',
        counter: '{allow} consenti · {ask} chiedi · {deny} nega',
        noteTitle: 'Il limite reale è il tuo token.',
        noteBody: 'Queste impostazioni sono una seconda protezione. Un token senza accesso in scrittura non può scrivere, qualunque cosa scelga. Nega vince sempre.',
        cancel: 'Annulla',
        save: 'Salva',
        saving: 'Salvataggio…',
        saveError: 'Impossibile salvare i permessi.',
        discardConfirm: 'Scartare le modifiche non salvate?',
      },
      addPlugin: {
        button: '+ Aggiungi plugin',
        title: 'Aggiungi un plugin',
        description: 'Installa un preset pronto o registra un tuo server MCP.',
        close: 'Chiudi',
        tabPresets: 'Preset',
        tabCustom: 'Server MCP personalizzato',
        loading: 'Caricamento dei preset…',
        loadError: 'Impossibile caricare i preset.',
        groupCodeHost: 'Code host',
        groupCloud: 'Cloud',
        groupData: 'Dati',
        groupTools: 'Strumenti',
        hostsLabel: 'Host',
        toolsLabel: 'Strumenti',
        toolWrites: 'scrive',
        toolDestructive: 'distruttivo',
        install: 'Installa {name}',
        installed: 'Installato {name}',
        installedShort: 'Installato',
        installShort: 'Installa',
        formTitle: 'Aggiungi un plugin MCP',
        idLabel: 'ID',
        idHint: 'a-z, 0-9, punto, trattino',
        idInvalid: 'Usa a-z, 0-9, punto, trattino o underscore, a partire da una lettera o cifra (massimo 100 caratteri).',
        nameLabel: 'Nome',
        nameRequired: 'Il nome è obbligatorio (massimo 200 caratteri).',
        versionLabel: 'Versione',
        versionRequired: 'La versione è obbligatoria (massimo 50 caratteri).',
        commandLabel: 'Comando',
        commandHelp: 'un argomento per riga, mai una stringa di shell',
        commandArgument: 'Argomento del comando {n}',
        removeArgument: 'Rimuovi argomento {n}',
        addArgument: '+ Aggiungi argomento',
        commandInvalid: 'Indica da 1 a 20 argomenti, ciascuno da 1 a 500 caratteri.',
        capabilitiesLabel: 'Capacità',
        secretsLabel: 'Segreti richiesti',
        secretsHelp: 'nomi, MAIUSCOLO_CON_UNDERSCORE',
        secretsNote: 'I valori si impostano dopo nella scheda del plugin e restano in sola scrittura. PATH, HOME, LD_* e PYTHON* sono riservati.',
        newSecret: 'Nuovo nome di segreto',
        addSecret: '+ aggiungi nome',
        secretInvalid: 'Usa nomi MAIUSCOLO_CON_UNDERSCORE; PATH, HOME, LANG, TEMP, TMP, SYSTEMROOT, LD_*, DYLD_* e PYTHON* sono riservati.',
        hostsHeading: 'Host di rete',
        hostsHelp: 'nomi esatti, nessun carattere jolly',
        newHost: 'Nuovo host',
        addHost: '+ aggiungi host',
        hostInvalid: 'Usa un nome host esatto in minuscolo, senza schema, porta o carattere jolly.',
        remove: 'Rimuovi {value}',
        permissionsLabel: 'Permessi',
        permissionsHelp: 'limite massimo per i suoi strumenti',
        writesData: 'Scrive dati',
        destructiveActions: 'Azioni distruttive',
        toolsHeading: 'Strumenti',
        toolsHelp: 'ognuno diventa un nodo nella palette',
        toolId: 'ID strumento {n}',
        toolTitle: 'Titolo strumento {n}',
        toolCategory: 'Categoria strumento {n}',
        toolWritesLabel: 'Lo strumento {n} scrive',
        toolDestructiveLabel: 'Lo strumento {n} è distruttivo',
        removeTool: 'Rimuovi strumento {n}',
        addTool: '+ Aggiungi strumento',
        toolInvalid: 'Ogni strumento richiede un id (a-z, 0-9, punto, trattino), un titolo e una categoria; gli id devono essere unici.',
        toolExceeds: 'Uno strumento può scrivere o essere distruttivo solo se lo è il plugin.',
        sandboxTitle: 'Parte solo nella sandbox.',
        sandboxBody: 'Il server gira in una sandbox con solo Python e senza rete. Usa un comando come python -m tuo_modulo oppure uno script della cartella di lavoro del progetto. I server Node (npx, node) non sono disponibili.',
        cancel: 'Annulla',
        submit: 'Aggiungi plugin',
        submitting: 'Aggiunta…',
        genericError: 'Impossibile aggiungere il plugin.',
        errors: {
          plugin_exists: 'Id plugin già usato. Scegli un altro id o rimuovi prima il plugin esistente.',
          manifest_invalid: 'Il manifest non è valido. Controlla ogni campo.',
          command_invalid: 'Il comando non è valido. Usa un argomento per riga.',
          preset_not_found: 'Questo preset non esiste più. Ricarica l\'elenco.',
        },
        tabRemote: 'Server MCP remoto',
        remote: {
          formTitle: 'Collega un server MCP remoto',
          nameLabel: 'Nome',
          nameHint: 'Mostrato nelle impostazioni del progetto, nelle approvazioni e nei log.',
          urlLabel: 'URL (solo https)',
          urlHint: 'Deve essere un indirizzo https pubblico.',
          urlHttps: 'Inserisci un URL https pubblico.',
          authLabel: 'Nome dell\'header di autenticazione',
          authHint: 'Inviato a ogni richiesta. Lascia Authorization per i token Bearer o scrivi un header personalizzato.',
          headerInvalid: 'Usa solo lettere, cifre e trattini.',
          nameRequired: 'Inserisci un nome.',
          tokenLabel: 'Token',
          tokenHint: 'Salvato cifrato, non viene più mostrato.',
          showToken: 'Mostra il token',
          hideToken: 'Nascondi il token',
          noOauthTitle: 'Ancora niente OAuth: incolla un token o una chiave API',
          noOauthBody: 'Crea un token personale o una chiave API nel pannello del provider e incollala qui sopra. L\'endpoint viene controllato e gli strumenti elencati appena ti colleghi.',
          connect: 'Collega',
          connecting: 'Collegamento…',
          serversHeading: 'Server collegati',
          loading: 'Caricamento dei server…',
          loadError: 'Impossibile caricare i server remoti.',
          connected: 'Collegato',
          serverInfo: 'header {header} · {n} strumenti',
          refresh: 'Aggiorna strumenti',
          refreshing: 'Aggiornamento…',
          delete: 'Elimina',
          deleteTitle: 'Elimina server',
          deleteMessage: 'Eliminare {name} e il suo token salvato? Le decisioni sugli strumenti vanno perse.',
          toolsHeading: 'Cosa può fare questo server?',
          toolsHint: 'Strumenti trovati su {host}. Decidi per ogni strumento.',
          noTools: 'Nessuno strumento trovato',
          noteTitle: 'Ogni strumento chiede prima per impostazione predefinita, quelli distruttivi sono negati.',
          noteBody: 'Le etichette del server non sono verificate; puoi cambiare ogni decisione.',
          counter: '{allow} consenti · {ask} chiedi · {deny} nega',
          save: 'Salva',
          saving: 'Salvataggio…',
          saved: 'Salvato.',
          genericError: 'Impossibile completare la richiesta.',
          errors: {
            url_not_allowed: 'Questo URL non è consentito. Usa un indirizzo https pubblico sulla porta 443, senza utente, query o frammento.',
            remote_mcp_auth_rejected: 'Il server ha rifiutato il token. Controlla il token e il nome dell\'header.',
            remote_mcp_unavailable: 'Il server non ha risposto come server MCP. Riprova più tardi.',
            too_many_attempts: 'Troppi tentativi. Aspetta qualche minuto e riprova.',
            remote_mcp_limit: 'Hai già 10 server remoti. Eliminane uno prima.',
            plugin_exists: 'Esiste già un plugin con questo nome. Scegli un altro nome.',
            plugin_in_use: 'Un progetto usa questo server. Toglilo prima dal progetto.',
            secret_missing: 'Il token non è impostato. Elimina il server e collegalo di nuovo.',
            tool_not_found: 'Uno strumento non esiste più su questo server. Aggiorna gli strumenti.',
          },
        },
      },
    },
  },
  chat: {
    heading: 'Prima risposta',
    subtitle:
      'Seleziona motore e modello, invia un prompt in streaming e confronta la velocità misurata con quella stimata.',
    loadingConfig: 'Caricamento configurazione…',
    loadConfigError: 'Impossibile caricare la configurazione.',
    noEnginesHeading: 'Nessun motore disponibile',
    noEnginesDescription:
      'Registra o importa un motore di inferenza prima di generare una risposta.',
    goToMachines: 'Vai a Macchine',
    servedModelRequired: 'Inserisci il nome del modello servito.',
    loadSetupFallback: 'Impossibile caricare motori e modelli scaricati.',
    fitUnavailableFallback: 'Stima di velocità non disponibile al momento.',
    stopSessionError: 'Impossibile fermare la sessione del motore.',
    startSessionError: 'Impossibile avviare la sessione del motore.',
    invalidDoneEvent: 'Ricevuto un evento di completamento non valido.',
    streamConnectionLost: 'Connessione allo stream di generazione interrotta.',
    startGenerationError: 'Impossibile avviare la generazione della risposta.',
    cancelGenerationError: 'Impossibile annullare la generazione.',
    startingGenerationStatus: 'Avvio generazione…',
    cancellingGenerationStatus: 'Annullamento richiesto…',
    streamCancelledMessage: 'Generazione annullata: il testo già ricevuto è stato mantenuto.',
    config: {
      heading: 'Motore e modello',
      installedBadge: 'Installato',
      notInstalledBadge: 'Non installato',
      engineLabel: 'Motore di inferenza',
      notInstalledSuffix: '[non installato]',
      declaredOnlyWarning:
        'Questo motore è solo dichiarato e non risulta installato su questa macchina.',
      verifyOnMachines: 'Verifica su Macchine',
      managedHintPrefix: 'Il motore',
      managedHintSuffix: 'usa automaticamente il modello servito dalla sessione attiva.',
      servedModelLabel: 'Nome modello servito',
      servedModelPlaceholder: 'es. llama3.2:latest…',
      servedModelHelp: "Inserisci l'identificativo servito dal server OpenAI-compatibile locale.",
      emptyNoModelsTitle: 'Nessun modello scaricato',
      emptyNoFolderTitle: 'Nessuna cartella modello scaricata',
      emptyNoFileTitle: 'Nessun file modello scaricato',
      emptyNoModelsHint: 'Scarica un file pesi verificato per eseguirlo con questo motore locale.',
      emptyFolderHint:
        'Questo motore carica la cartella completa di un modello (safetensors, AWQ, GPTQ o FP8): scaricala dal Setup.',
      emptyFileHint:
        'Questo motore carica un singolo file pesi (per esempio GGUF): scaricalo dal Setup.',
      goToSetup: 'Vai al Setup',
      downloadedModelLabel: 'Modello scaricato',
      folderTag: 'cartella',
      shownPrefix: 'Mostrati',
      shownMiddle: 'di',
      shownSuffix: 'modelli scaricati.',
      seeFullList: 'Vedi la lista completa',
      preRunEstimate: 'Stima pre-esecuzione',
      calculatingEstimate: 'Calcolo stima in corso…',
      fitUnknownNotice: 'Stima non disponibile: il repository non ha config.json.',
      estimatedSpeed: 'Velocità stimata',
      gpuLayers: 'Layer su GPU',
      requiredMemory: 'Memoria richiesta',
      contextLabel: 'Contesto',
      tokensUnit: 'token',
      estimateUnavailable: 'Stima non disponibile per questo modello.',
      activeSessionsHeading: 'Sessioni motore attive',
      stopSessionButton: 'Ferma sessione',
      noSessionsText: 'Nessuna sessione gestita avviata al momento.',
      installedEngineLabel: 'Motore installato',
      sessionModelLabel: 'Modello della sessione',
      noMatchingFilesPrefix: 'Nessun file scaricato adatto a questo motore',
      formatsPrefix: 'formati:',
      startingSession: 'Avvio…',
      startSessionButton: 'Avvia sessione',
    },
    stream: {
      metricsAriaLabel: 'Confronto velocità stimata e misurata',
      speedLabel: 'Velocità',
      estimatedBadge: 'Stimato',
      measuredBadge: 'Misurato',
      serverEstimateHint: 'Non calcolabile per endpoint serviti da remoto locale.',
      localEstimateHint: 'Calcolata da banda memoria e peso del file.',
      tokensSuffix: 'token',
      vramCalibrated: 'Banda VRAM ricalibrata',
      vramNotCalibrated: 'Nessuna ricalibrazione VRAM',
      availableAfterDecode: 'Disponibile al termine della decodifica.',
      measuredUnavailableLt2: 'Non disponibile (< 2 token)',
      measuring: 'Misurazione…',
      waiting: 'In attesa',
      replyHeading: 'Risposta del modello',
      progressAriaLabel: 'Avanzamento generazione',
      statusCancelled: 'Annullato',
      statusError: 'Errore',
      statusEmptyAnswer: 'Risposta vuota',
      statusCompleted: 'Completato',
      statusRunning: 'In esecuzione',
      statusQueued: 'In coda',
      emptyAnswerTitle: 'Il modello non ha generato testo.',
      emptyAnswerHint:
        'Se è un modello Instruct usa il formato Chat; se è un modello base usa Testo grezzo.',
      coldLoadStatus: 'Caricamento del modello in corso…',
      waitingFirstTokens: 'Attesa dei primi token dal motore…',
      noTokensGenerated: 'Nessun token generato dal modello.',
      emptyPromptHint: 'Invia un prompt qui sotto per ricevere la prima risposta in streaming.',
      promptLabel: 'Prompt',
      promptPlaceholder: 'Scrivi una domanda o un prompt di prova…',
      maxTokensLabel: 'Token massimi',
      contextWindowLabel: 'Finestra di contesto',
      promptFormatLegend: 'Formato prompt',
      formatChatLabel: 'Chat (usa il template del modello)',
      formatRawLabel: 'Testo grezzo (continua il testo)',
      formatHelp: 'Chat va bene per i modelli Instruct; Testo grezzo per i modelli base.',
      cancellingButton: 'Annullamento…',
      cancelButton: 'Annulla generazione',
      generatingButton: 'Generazione…',
      submitButton: 'Invia prompt',
    },
    verdicts: {
      allGpu: 'Tutto su GPU',
      hybrid: 'Ibrido GPU + RAM',
      tooBig: 'Troppo grande',
      unknown: 'Non determinabile',
    },
    validation: {
      promptRequired: 'Inserisci un prompt da inviare al modello.',
      promptMax: 'Il prompt può contenere al massimo 8.000 caratteri.',
      maxTokensInvalid: 'Inserisci un numero intero valido.',
      maxTokensInt: 'Inserisci un numero intero.',
      maxTokensMin: 'Minimo 1 token.',
      maxTokensMax: 'Massimo 2.048 token.',
      contextInvalid: 'Inserisci un numero intero valido.',
      contextInt: 'Inserisci un numero intero.',
      contextMin: 'Contesto minimo 256 token.',
      contextMax: 'Contesto massimo 131.072 token.',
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
  quantization: {
    heading: 'Quantizzazione',
    subtitle: 'Comprimi un modello scaricato, segui il job e conserva gli artefatti.',
    tabsAriaLabel: 'Sezioni di quantizzazione',
    tabQuantization: 'Quantizzazione',
    tabLayers: 'Analisi layer',
    loadingSetup: 'Caricamento modelli scaricati e motori…',
    loadSetupError: 'Impossibile caricare modelli scaricati o motori.',
    emptyFoldersTitle: 'Nessun modello scaricato al momento',
    emptyFoldersDescription: 'Scarica prima un modello, poi torna qui per quantizzarlo.',
    goToModels: 'Vai a Modelli',
    recipeHeading: 'Ricetta di quantizzazione',
    recipeSubtitle: 'Scegli un modello, un motore e un formato di uscita.',
    sourceModelLabel: 'Modello sorgente',
    machineLabel: 'Macchina',
    whereLabel: 'Dove',
    localMachineOption: 'Questa macchina (locale)',
    localMachineShort: 'Questa macchina',
    colabTargetOption: 'Google Colab',
    costNoticeText:
      'Calcolo a pagamento su Google Colab: verifica i crediti del tuo piano prima di avviare.',
    targetBlockedReasons: {
      machine_offline: 'non in linea',
      machine_busy: 'occupata',
      job_type_not_supported: 'non supportato',
      no_gpu: 'nessuna GPU',
      insufficient_vram: 'VRAM insufficiente',
      not_connected: 'non collegato',
      colab_not_authorized: 'non autorizzato',
    },
    colabModelPlaceholder: 'es. Qwen/Qwen2.5-3B-Instruct…',
    colabModelHint:
      'Repository Hugging Face pubblico (org/modello): non serve averlo già scaricato.',
    colabRecipeNote:
      'Su Colab sono supportati solo GGUF standard (Q4_K_M, Q5_K_M, Q6_K, Q8_0), senza dataset di calibrazione né override dei tensori.',
    connectColabLink: 'Collega Colab',
    willRunOnColabGpu: 'Verrà eseguita su Google Colab (GPU {gpu})',
    willRunOnColabCpu: 'Verrà eseguita su Google Colab (CPU)',
    willRunOnMachine: 'Verrà eseguita su {machine}',
    noLocalFoldersInline: 'Nessun modello scaricato su questa macchina.',
    engineLabel: 'Motore',
    methodLabel: 'Metodo',
    gpuArchLabel: 'Architettura CUDA (opzionale)',
    gpuArchPlaceholder: 'es. 8.6…',
    gpuArchHint: 'Lascia vuoto per verificare senza vincoli su architettura GPU.',
    optionsLegend: 'Formato di uscita',
    optionsLoading: 'Caricamento opzioni di quantizzazione…',
    optionsLoadError: 'Impossibile caricare le opzioni di quantizzazione.',
    optionsEmpty: 'Nessuna opzione di quantizzazione disponibile per questo motore.',
    blockedBadge: 'Bloccata',
    calibrationLabel: 'Dataset di calibrazione',
    calibrationPlaceholder: 'es. wikitext-2-raw-v1…',
    calibrationNonePlaceholder: 'Non necessario per {format}',
    calibrationNoneHint: 'Usato da imatrix, AWQ e GPTQ',
    calibrationOptionalHint: 'Opzionale per questo formato.',
    calibrationRequiredHint: 'Obbligatorio per questo formato.',
    calibrationBadges: {
      none: 'Nessuna calibrazione',
      optional: 'Calibrazione opzionale',
      required: 'Calibrazione obbligatoria',
    },
    formatDescriptions: {
      Q4_K_M: 'Dimensione e qualità bilanciate',
      Q5_K_M: 'Qualità più alta, dimensione media',
      Q5_K_S: 'Qualità più alta, file più grande',
      Q6_K: 'Qualità molto alta, file grande',
      Q8_0: 'Più vicino all’originale',
      IQ4_XS: 'Dimensione compatta, calibrazione opzionale',
      INT4: 'Quantizzazione a 4 bit con calibrazione',
      INT8: 'Quantizzazione a 8 bit per GPU',
      FP8: 'Virgola mobile a 8 bit',
      fp8: 'Virgola mobile a 8 bit',
    },
    outputKindFile: 'Output: un file',
    outputKindFolder: 'Output: una cartella di file',
    typicalDurationPrefix: 'Durata tipica:',
    durationSecondsUnit: 's',
    durationMinutesUnit: 'min',
    submitButton: 'Avvia quantizzazione',
    submittingButton: 'Avvio in corso…',
    validation: {
      sourceModelRequired: 'Seleziona un modello sorgente scaricato.',
      sourceModelHfRequired: 'Inserisci un repository Hugging Face (es. org/modello).',
      sourceModelMax: 'Il nome del modello non può superare 300 caratteri.',
      engineRequired: 'Seleziona un motore di destinazione.',
      engineMax: 'Il nome del motore non può superare 100 caratteri.',
      optionRequired: 'Seleziona un metodo e un formato abilitati.',
      optionBlocked: 'Questa opzione è bloccata per il motore o la GPU selezionata.',
      gpuArchInvalid: 'Inserisci una compute capability valida (es. 8.6).',
      calibrationRequired: 'Inserisci il dataset di calibrazione richiesto da questa opzione.',
      calibrationMax: 'Il nome del dataset non può superare 300 caratteri.',
    },
    jobHeading: 'Job in corso',
    jobLastHeading: 'Ultimo job',
    jobIdleHeading: 'Job di quantizzazione',
    jobEmpty: 'Avvia una quantizzazione per seguire avanzamento e log in tempo reale.',
    jobIdLabel: 'Job ID',
    cancelJobButton: 'Annulla job',
    cancellingJobButton: 'Annullamento…',
    cancelJobErrorFallback: 'Impossibile annullare il job.',
    queuedTitle: 'In attesa di un worker libero',
    queuedDescription: 'Partirà quando la macchina sarà libera. Puoi lasciare questa pagina.',
    failedTitle: 'Quantizzazione non riuscita',
    failedLogHint: 'Il log completo mostra il motivo.',
    openFullLogButton: 'Apri log completo',
    hideFullLogButton: 'Nascondi log completo',
    retryJobButton: 'Riprova',
    cancelledTitle: 'Annullato da te',
    cancelledDescription: 'Nessun file conservato. L’output parziale è stato rimosso.',
    runAgainButton: 'Esegui di nuovo',
    completedTitle: 'Artefatto pronto',
    completedDescription: 'Il file e il relativo hash si trovano in Artefatti.',
    seeInArtifactsButton: 'Vedi in Artefatti',
    logsHeading: 'Log di esecuzione',
    logsEmpty: 'Nessuna riga di log ricevuta.',
    logsWaiting: 'In attesa di righe di log…',
    errorCodeLabel: 'Codice',
    artifactsHeading: 'Artefatti',
    artifactsSubtitle: 'Artefatti quantizzati, dal più recente',
    artifactsLoading: 'Caricamento artefatti…',
    artifactsLoadError: 'Impossibile caricare gli artefatti.',
    artifactsEmptyTitle: 'Nessun file quantizzato al momento',
    artifactsEmpty: 'I job completati appaiono qui con dimensione e SHA-256.',
    artifactColFile: 'Artefatto',
    artifactColFormat: 'Formato',
    artifactColSize: 'Dimensione',
    artifactColCreated: 'Creato',
    artifactFromPrefix: 'da',
    artifactMethodLabel: 'Metodo',
    artifactFormatLabel: 'Formato',
    artifactSizeLabel: 'Dimensione',
    artifactRecipeHashLabel: 'Hash ricetta',
    artifactSha256Label: 'SHA-256',
    artifactManifestSha256Label: 'SHA-256 del manifest',
    artifactFolderBadge: 'Cartella',
    artifactCreatedAtLabel: 'Creato il',
    copyHashButton: 'Copia hash',
    copiedHashButton: 'Copiato',
    copyHashAria: 'Copia SHA-256 completo',
    historyHeading: 'Cronologia',
    historySubtitle: 'Ogni quantizzazione avviata, incluse quelle fallite e annullate',
    historyHide: 'Nascondi',
    historyShow: 'Mostra',
    historyLoading: 'Caricamento cronologia…',
    historyLoadError: 'Impossibile caricare la cronologia delle quantizzazioni.',
    historyEmptyTitle: 'La cronologia è vuota',
    historyEmpty: 'Avvia la tua prima quantizzazione dalla ricetta.',
    historyRecipeHashLabel: 'Hash ricetta',
    historyCalibrationLabel: 'Calibrazione',
    historyCalibrationNone: 'nessuno',
    historyArtifactLink: 'Vedi artefatto',
    historyOpenFullLog: 'Apri log completo',
    historyLoadingLog: 'Caricamento log…',
    historyLogEmpty: 'Nessuna riga di log disponibile.',
    rangeOf: 'di',
    submitErrorFallback: 'Impossibile avviare il job di quantizzazione.',
  },
  inferenceProfiles: {
    heading: 'Profili di inferenza',
    subtitle: 'Salva configurazioni riutilizzabili di runtime e campionamento per i motori di inferenza',
    listHeading: 'Profili salvati',
    listSubtitle: 'I tuoi profili di inferenza, dal più recente',
    newProfileButton: '+ Nuovo profilo',
    loadingBadge: 'Caricamento…',
    errorBadge: 'Errore',
    loadingBanner: 'Caricamento dei profili di inferenza e delle capacità dei motori…',
    loadErrorTitle: 'Impossibile caricare i profili di inferenza',
    loadErrorFallback: 'Impossibile caricare i profili di inferenza.',
    errorCodePrefix: 'Codice:',
    emptyPill: '0 profili',
    emptyTitle: 'Nessun profilo di inferenza salvato',
    emptyDescription:
      'Crea un profilo per salvare tipo di KV cache, CUDA graphs, dimensione del contesto e parametri di campionamento per i tuoi motori.',
    colProfile: 'Profilo',
    colEngine: 'Motore',
    colOptionsSummary: 'Riepilogo opzioni',
    colUpdated: 'Aggiornato',
    colActions: 'Azioni',
    editButton: 'Modifica',
    deleteButton: 'Elimina',
    rangeOf: 'di',
    engineDefaultsSummary: 'predefiniti motore',
    capKvAndCuda: 'KV cache + CUDA graphs',
    capKvOnly: 'Solo KV cache',
    capCudaOnly: 'Solo CUDA graphs',
    capNone: 'Nessuna opzione runtime',
    summaryFullSampling: 'campionamento completo',
    summarySampling: 'campionamento personalizzato',
    summaryContextOnly: 'solo contesto',
    summaryDefaultsOnly: 'valori predefiniti',
    formNewHeading: 'Nuovo profilo di inferenza',
    formEditPrefix: 'Modifica profilo ·',
    formSubtitleDefault: 'Configura opzioni runtime e campionamento in base alle capacità del motore.',
    formSubtitleKvOnly:
      'Il motore selezionato espone solo il tipo di KV cache (switch CUDA graphs nascosto).',
    formSubtitleCudaOnly:
      'Il motore selezionato espone solo CUDA graphs (tipo KV cache non dichiarato).',
    formSubtitleNoRuntime:
      'Il motore selezionato non espone opzioni runtime (gruppo Opzioni runtime nascosto).',
    nameLabel: 'Nome profilo',
    namePlaceholder: 'es. Ragionamento veloce…',
    engineLabel: 'Motore',
    noEnginesOption: 'Nessun motore disponibile',
    noRuntimeHelperPrefix: 'Nessun tipo di KV cache o supporto CUDA graphs dichiarato da',
    runtimeGroupTitle: 'Opzioni runtime',
    kvCacheLabel: 'Tipo KV cache',
    kvDefaultOption: 'Predefinito motore',
    kvSupportedPrefix: 'Tipi supportati da questo motore:',
    cudaGraphsLabel: 'CUDA graphs',
    cudaGraphsHint: 'Abilita grafi CUDA per ridurre la latenza',
    samplingGroupTitle: 'Contesto e campionamento',
    samplingAllOptional: 'Tutti opzionali',
    contextSizeLabel: 'Dimensione contesto (opzionale)',
    contextSizePlaceholder: 'es. 32768',
    contextSizeHelper: '1–1.048.576 token',
    temperatureLabel: 'Temperatura (opzionale)',
    temperaturePlaceholder: 'es. 0.2',
    temperatureHelper: 'Intervallo 0–2',
    topPLabel: 'Top P (opzionale)',
    topPPlaceholder: 'es. 0.9',
    topPHelper: 'Intervallo 0–1',
    topKLabel: 'Top K (opzionale)',
    topKPlaceholder: 'es. 40',
    topKHelper: 'Intero 0–1000',
    validationSummary: 'Correggi i campi non validi prima di salvare il profilo.',
    saveProfileButton: 'Salva profilo',
    saveChangesButton: 'Salva modifiche',
    savingButton: 'Salvataggio…',
    editingTag: '(in modifica)',
    sideEmpty: 'Nessun altro profilo salvato.',
    submitErrorFallback: 'Impossibile salvare il profilo di inferenza.',
    deleteErrorFallback: 'Impossibile eliminare il profilo di inferenza.',
    deleteDialog: {
      title: 'Eliminare questo profilo di inferenza?',
      description: "Il profilo verrà rimosso definitivamente. L'operazione non è annullabile.",
      configLabel: 'Configurazione salvata',
      confirmButton: 'Elimina profilo',
      deletingButton: 'Eliminazione…',
      closeAria: 'Chiudi finestra',
    },
    validation: {
      nameRequired: 'Inserisci il nome del profilo.',
      nameMax: 'Il nome può avere al massimo 100 caratteri.',
      engineRequired: 'Seleziona un motore di inferenza.',
      engineMax: 'Il motore può avere al massimo 100 caratteri.',
      contextInt: 'Inserisci un numero intero.',
      contextRange: 'Inserisci un intero compreso tra 1 e 1.048.576.',
      temperatureNumber: 'Inserisci un numero valido.',
      temperatureRange: 'Inserisci un valore compreso tra 0 e 2.',
      topPNumber: 'Inserisci un numero valido.',
      topPRange: 'Inserisci un valore compreso tra 0 e 1.',
      topKInt: 'Inserisci un numero intero.',
      topKRange: 'Inserisci un intero compreso tra 0 e 1000.',
    },
  },
  evaluation: {
    heading: 'Valutazione',
    subtitle: 'Esegui benchmark sugli artefatti e confronta i KPI memorizzati su un dataset.',
    loadingArtifacts: 'Caricamento artefatti…',
    loadArtifactsError: 'Impossibile caricare gli artefatti.',
    emptyArtifactsTitle: 'Nessun artefatto disponibile',
    emptyArtifactsDescription: 'Quantizza prima un modello per poterlo valutare e confrontare.',
    goToQuantization: 'Vai a Quantizzazione',
    runHeading: 'Esegui valutazione',
    runSubtitle: 'Scegli un artefatto e il nome di un benchmark supportato.',
    artifactLabel: 'Artefatto',
    benchmarkLabel: 'Benchmark',
    benchmarkPlaceholder: 'es. hellaswag, mmlu…',
    limitLabel: 'Limite esempi (opzionale)',
    limitPlaceholder: 'es. 100…',
    limitHint: 'Intero positivo opzionale',
    submitButton: 'Avvia valutazione',
    submittingButton: 'Avvio…',
    submitErrorFallback: 'Impossibile avviare il job di valutazione.',
    errorCodeLabel: 'Codice',
    logsHeading: 'Log di esecuzione',
    validation: {
      artifactRequired: 'Seleziona un artefatto.',
      benchmarkRequired: 'Inserisci il nome del benchmark.',
      benchmarkMax: 'Il nome del benchmark può avere al massimo 100 caratteri.',
      limitInvalid: 'Inserisci un numero intero valido.',
      limitMin: 'Il limite deve essere almeno 1.',
      leftArtifactRequired: 'Seleziona l’artefatto sinistro.',
      rightArtifactRequired: 'Seleziona l’artefatto destro.',
      datasetRequired: 'Inserisci il nome del dataset.',
      datasetMax: 'Il nome del dataset può avere al massimo 100 caratteri.',
    },
    compare: {
      heading: 'Confronta artefatti',
      subtitle: 'Confronta le misure registrate di due artefatti sullo stesso dataset.',
      leftArtifactLabel: 'Artefatto sinistro',
      rightArtifactLabel: 'Artefatto destro',
      datasetLabel: 'Dataset',
      datasetPlaceholder: 'es. hellaswag…',
      submitButton: 'Confronta artefatti',
      comparingButton: 'Confronto…',
      compareErrorFallback: 'Impossibile confrontare gli artefatti.',
      idleHint: 'Seleziona due artefatti e un dataset per visualizzare le differenze dei KPI.',
      loading: 'Calcolo del confronto in corso…',
      emptyComparison: 'Nessun KPI trovato per questo confronto.',
      colKpi: 'KPI',
      colLeft: 'Sinistro',
      colRight: 'Destro',
      colDifference: 'Differenza',
      colRelative: 'Relativa',
      colOverlap: 'Sovrapposizione IC',
      colWarnings: 'Avvisi',
      overlapYes: 'Sì',
      overlapNo: 'No',
      noWarnings: 'Nessuno',
      warningLabels: {
        config_hash_differs: 'Configurazione diversa',
        env_hash_differs: 'Ambiente diverso',
      },
      onlyLeftHeading: 'KPI solo su sinistro',
      onlyRightHeading: 'KPI solo su destro',
      onlySideEmpty: 'Nessuno',
    },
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
  noteImport: {
    heading: 'Importa note',
    subtitle: 'Carica fino a 20 file (txt, md, pdf, png, jpg) da convertire in note.',
    backToNotes: 'Torna alle note',
    dropzoneTitle: 'Trascina qui i file oppure selezionali dal dispositivo',
    dropzoneSubtitle: 'Formati supportati: .txt, .md, .pdf, .png, .jpg (max 20 file, 10 MB ciascuno).',
    browseButton: 'Scegli file',
    sourceKindLabel: 'Origine dei file',
    sourceUpload: 'Upload',
    sourceSamsung: 'Samsung Notes',
    selectedFilesHeading: 'File selezionati',
    removeFile: 'Rimuovi',
    tooManyFilesError: 'Puoi selezionare al massimo 20 file alla volta.',
    clearFiles: 'Svuota elenco',
    submitButton: 'Avvia importazione',
    submittingButton: 'Importazione in corso…',
    resultsHeading: 'Risultato importazione',
    importedHeading: 'Note importate',
    failedHeading: 'File non importati',
    fileCol: 'File',
    statusCol: 'Stato',
    actionCol: 'Azione',
    openNote: 'Apri nota',
    statusCreated: 'Creata',
    statusUpdated: 'Aggiornata',
    statusQueued: 'In coda',
    statusImporting: 'Importazione…',
    statusFailed: 'Fallita',
    reasonCol: 'Motivo',
    ocrHint:
      'Questo file richiede il riconoscimento ottico (OCR) perché è un’immagine o un PDF senza testo, ma l’OCR non è disponibile sul server.',
    submitError: 'Impossibile completare l’importazione.',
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
    deleteButton: 'Elimina grafo',
    confirmDeleteTitle: 'Eliminare il grafo?',
    confirmDeleteBody: 'Elimina per sempre ogni proposizione e catena del grafo. Le note restano. Non si può annullare.',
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
