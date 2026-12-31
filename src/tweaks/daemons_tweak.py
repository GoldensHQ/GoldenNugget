from enum import Enum

# Daemon controls remain user-selectable; keep this empty for compatibility
# with the shared tweak loader's protected-key interface.
DANGEROUS_KEYS = frozenset()

class Daemon(Enum):
    appinstallationmetricsd = ['com.apple.AppInstallationMetrics']
    geoanalyticsd = ['com.apple.geoanalyticsd']
    hangtelemetryd = ['com.apple.hangtelemetryd']
    fitnessintelligenced = ['com.apple.fitnessintelligenced']
    icloudsubscriptionoptimizerd = ['com.apple.icloudsubscriptionoptimizerd']
    gamepolicyd = ['com.apple.gamepolicyd']
    batteryintelligenced = ['com.apple.batteryintelligenced']
    anomalydetectiond = ['com.apple.anomalydetectiond']
    callintelligenced = ['com.apple.callintelligenced']
    appmanagedfeaturesd = ['com.apple.appmanagedfeaturesd']
    appprotectiond = ['com.apple.appprotectiond']
    iconservicesagent = ['com.apple.iconservices.iconservicesagent']
    biomesyncd = ['com.apple.biomesyncd']
    eligibilityd = ['com.apple.eligibilityd']
    mlhostd = ['com.apple.mlhostd']
    inboxupdaterd = ['com.apple.inboxupdaterd']
    visioncompaniond = ['com.apple.visioncompaniond']
    icloudmailagent = ['com.apple.icloudmailagent']
    attributionkitd = ['com.apple.attributionkitd']
    wirelessinsightsd = ['com.apple.wirelessinsightsd']
    axauditd = ['com.apple.accessibility.axAuditDaemon.deviceservice']
    bookdatastored = ['com.apple.bookdatastored']
    bookassetd = ['com.apple.bookassetd']
    calaccessd = ['com.apple.calaccessd']
    callhistoryd = ['com.apple.callhistoryd']
    chronod = ['com.apple.chronod']
    cloudphotod = ['com.apple.cloudphotod']
    donotdisturbd = ['com.apple.donotdisturbd']
    photoanalysisd = ['com.apple.photoanalysisd']
    stickersd = ['com.apple.stickersd']
    storekitd = ['com.apple.storekitd']
    appstorecomponentsd = ['com.apple.appstorecomponentsd']
    avatarsd = ['com.apple.avatarsd']
    medialibraryd = ['com.apple.medialibraryd']
    mediaartworkd = ['com.apple.mediaartworkd']
    liveactivitiesd = ['com.apple.liveactivitiesd']
    contactsd = ['com.apple.contactsd']
    postersyncd = ['com.apple.contacts.postersyncd']
    fileproviderd = ['com.apple.FileProvider']
    axremoted = ['com.apple.accessibility.axremoted']
    motiontrackingd = ['com.apple.accessibility.motiontrackingd']
    biomed = ['com.apple.biomed']
    ckdiscretionaryd = ['com.apple.ckdiscretionaryd']
    dataaccessd = ['com.apple.dataaccess.dataaccessd']
    exchangesyncd = ['com.apple.exchangesyncd']
    eyedropperd = ['com.apple.uikit.eyedropperd']
    homeenergyd = ['com.apple.homeenergyd']
    homeeventsd = ['com.apple.homeeventsd']
    jetpackassetd = ['com.apple.jetpackassetd']
    mstreamd = ['com.apple.mediastream.mstreamd']
    pointeruid = ['com.apple.PointerUI.pointeruid']
    previewsd = ['com.apple.dt.previewsd']
    replicatord = ['com.apple.replicatord']
    contentlinkingd = ['com.apple.synapse.contentlinkingd']
    cloudtelemetryd = ['com.apple.cloudtelemetryd']
    filederivatived = ['com.apple.filederivatived']
    shazameventsd = ['com.apple.shazameventsd']
    visualintelligenced = ['com.apple.visualintelligenced']
    agentstored = ['com.apple.GenerativeFunctions.agentstored']
    cksharingmanagementd = ['com.apple.cksharingmanagementd']
    messagesescrowd = ['com.apple.messagesescrowd']
    imageplaygroundd = ['com.apple.imageplaygroundd']
    callverificationd = ['com.apple.callverificationd']
    cameraispd = ['com.apple.cameraispd']
    clocksyncd = ['com.apple.clocksyncd']
    dbtelemetryd = ['com.apple.libsqlite3.dbtelemetryd']
    diagnosticscheckupd = ['com.apple.diagnosticscheckupd']
    fpassetmanagerd = ['com.apple.fpassetmanagerd']
    hybridsearchd = ['com.apple.hybridsearchd']
    riskdatad = ['com.apple.riskdatad']
    sharereportingd = ['com.apple.sharereportingd']
    symptomsd_darwin = ['com.apple.symptomsd-darwin']
    inputanalyticsd = ['com.apple.inputanalyticsd']
    metrickitd = ['com.apple.metrickitd']
    photosfaced = ['com.apple.photosface']
    sportsd = ['com.apple.sportsd']
    wifivelocityd = ['com.apple.wifivelocityd']
    textunderstandingd = ['com.apple.textunderstandingd']
    proactiveeventtrackerd = ['com.apple.proactiveeventtrackerd']
    locationpushd = ['com.apple.locationpushd']
    modelmanagerd = ['com.apple.modelmanagerd']
    gamesaved = ['com.apple.gamesaved']
    syncdefaultsd = ['com.apple.syncdefaultsd']
    securityuploadd = ['com.apple.securityuploadd']
    watchlistd = ['com.apple.watchlistd']
    swiftuitraced = ['com.apple.swiftuitracingsupport.xpc']
    soundanalysisd = ['com.apple.soundanalysisd']
    powerdatad = ['com.apple.powerdatad']
    facemetricsd = ['com.apple.facemetricsd']
    contactsdonationagent = ['com.apple.contacts.donation-agent']
    voicebankingd = ['com.apple.voicebankingd']
    voicememod = ['com.apple.voicememod']
    amsondevicestoraged = ['com.apple.amsondevicestoraged']
    intelligencetasksd = ['com.apple.intelligencetasksd']
    accessoryupdaterd = ['com.apple.accessoryupdaterd']
    deferredmediad = ['com.apple.deferredmediad']
    mediaplaybackd = ['com.apple.mediaplaybackd']
    mediasetupd = ['com.apple.mediasetupd']
    enhancedloggingd = ['com.apple.enhancedloggingd']
    betaenrollmentd = ['com.apple.betaenrollmentd']
    remoteappintentsd = ['com.apple.remoteappintentsd']
    safetyalertsd = ['com.apple.safetyalertsd']
    relatived = ['com.apple.relatived']
    naturallanguaged = ['com.apple.naturallanguaged']
    textcontextd = ['com.apple.textcontextd']
    ospredictiond = ['com.apple.ospredictiond']
    locationaccessstored = ['com.apple.locationaccessstored']
    powerexperienced = ['com.apple.powerexperienced']
    powerexceptionsd = ['com.apple.powerexceptionsd']
    proximitycontrold = ['com.apple.proximitycontrold']
    webkit_adattributiond = ['com.apple.webkit.adattributiond']
    privacyaccountingd = ['com.apple.privacyaccountingd']
    parsec_fbf = ['com.apple.parsec-fbf']
    sensorkitd = ['com.apple.sensorkitd']
    activitysharingd = ['com.apple.activitysharingd']
    activityawardsd = ['com.apple.activityawardsd']
    maps_geocorrectiond = ['com.apple.Maps.geocorrectiond']
    maps_pushdaemon = ['com.apple.Maps.mapspushd']
    safarifetcherd = ['com.apple.safarifetcherd']
    safari_historyd = ['com.apple.Safari.History']
    safari_safebrowsing = ['com.apple.Safari.SafeBrowsing.Service']
    webkit_webpushd = ['com.apple.webkit.webpushd']
    textcomposerd = ['com.apple.textcomposerd']
    speechmodeltrainingd = ['com.apple.speechmodeltrainingd']
    reversetemplated = ['com.apple.reversetemplated']
    featureaccessd = ['com.apple.featureaccessd']
    cloudsettingssyncagent = ['com.apple.cloudsettingssyncagent']
    recentsd = ['com.apple.recentsd']
    keychainsharingmessagingd = ['com.apple.keychainsharingmessagingd']
    assetcachelocatorservice = ['com.apple.AssetCacheLocatorService']
    watchconnectivityd = ['com.apple.wcd']
    announced = ['com.apple.announced']
    barcodesupport_notification = ['com.apple.BarcodeSupport.BarcodeNotificationService']
    photos_imageconversionservice = ['com.apple.photos.ImageConversionService']
    photos_videoconversionservice = ['com.apple.photos.VideoConversionService']
    quicklook_thumbnailsagent = ['com.apple.quicklook.ThumbnailsAgent']
    healtheventsd = ['com.apple.healtheventsd']
    webinspectord = ['com.apple.webinspectord']
    abdatabasedoctor = ['com.apple.ABDatabaseDoctor']
    asktod = ['com.apple.asktod']
    progressd = ['com.apple.progressd']
    storagedatad = ['com.apple.storagedatad']
    tzlinkd = ['com.apple.tzlinkd']
    businessservicesd = ['com.apple.businessservicesd']
    carkitd = ['com.apple.carkitd']
    useractivityd = ['com.apple.coreservices.useractivityd']
    maps_destinationd = ['com.apple.maps.destinationd']
    nanobackupd = ['com.apple.nanobackupd']
    passcodenagd = ['com.apple.managedconfiguration.passcodenagd']
    safetycheckd = ['com.apple.safetycheckd']
    hearingaid_heard = ['com.apple.accessibility.heard']
    cmfsyncagent = ['com.apple.cmfsyncagent']
    agxgpu_raw_counter = ['com.apple.AGXGPURawCounter']
    ak_diagnostic_extension = ['com.apple.AKDiagnosticExtension']
    biomeagent = ['com.apple.BiomeAgent']
    classkit_diagnostic_extension = ['com.apple.ClassKitDiagnosticExtension']
    core_location_agent = ['com.apple.CoreLocationAgent']
    crash_housekeeping = ['com.apple.CrashHousekeeping']
    duet_expert_center = ['com.apple.DuetExpertCenter']
    dumppanic_accessory = ['com.apple.DumpPanic.Accessory']
    dumppanic_recoveryos = ['com.apple.DumpPanic.RecoveryOS']
    gpu_raw_counter = ['com.apple.GPURawCounter']
    maps_map_push_agent = ['com.apple.Maps.MapsMapPushAgent']
    problem_reporter = ['com.apple.ProblemReporter']
    reportcrash_root = ['com.apple.ReportCrash.Root']
    reportcrash_self = ['com.apple.ReportCrash.Self']
    screentimeagent = ['com.apple.ScreenTimeAgent']
    spotlight_diagnostic = ['com.apple.SpotlightDiagnostic']
    submit_diag_info = ['com.apple.SubmitDiagInfo']
    tv_provider_signin_helper = ['com.apple.TVProviderSignInHelper']
    taptoradar = ['com.apple.TapToRadar']
    trace_harvest = ['com.apple.TraceHarvest']
    adtrackingd = ['com.apple.adtrackingd']
    aggregated = ['com.apple.aggregated']
    aggregated_addaily = ['com.apple.aggregated.addaily']
    analyticsagent = ['com.apple.analyticsagent']
    analyticsd_report = ['com.apple.analyticsd.report']
    analyticsd_upload = ['com.apple.analyticsd.upload']
    and_daemon = ['com.apple.and']
    ap_adprivacyd = ['com.apple.ap.adprivacyd']
    ap_adservicesd = ['com.apple.ap.adservicesd']
    ap_promotedcontentd = ['com.apple.ap.promotedcontentd']
    applessdstatistics = ['com.apple.applessdstatistics']
    appstored = ['com.apple.appstored']
    asp_carry_log = ['com.apple.aspCarryLog']
    awdd = ['com.apple.awdd']
    bosreporter = ['com.apple.bosreporter']
    boswatcher = ['com.apple.boswatcher']
    contactsdonationagent_direct = ['com.apple.contactsdonationagent']
    contentlinkingd_direct = ['com.apple.contentlinkingd']
    cplogd = ['com.apple.cplogd']
    cr4shedd = ['com.apple.cr4shedd']
    crashd = ['com.apple.crashd']
    daily = ['com.apple.daily']
    devicecheckd = ['com.apple.devicecheckd']
    dprivacyd = ['com.apple.dprivacyd']
    dt_fetchsymbolsd = ['com.apple.dt.fetchsymbolsd']
    familynotification = ['com.apple.familynotification']
    hangdetectiond = ['com.apple.hangdetectiond']
    helpd = ['com.apple.helpd']
    homed = ['com.apple.homed']
    homehubd = ['com.apple.homehubd']
    ios_diagnostics_d = ['com.apple.iosdiagnosticsd']
    locationmenu = ['com.apple.locationmenu']
    maps_destinationd_legacy = ['com.apple.maps_destinationd']
    marco_agent = ['com.apple.marcoagent']
    milod = ['com.apple.milod']
    mobile_obliteration = ['com.apple.mobile.obliteration']
    mobile_storage_mounter = ['com.apple.mobile.storage_mounter']
    mobile_storage_mounter_proxy = ['com.apple.mobile.storage_mounter_proxy']
    nand_aspcarry = ['com.apple.nand.aspcarry']
    navd = ['com.apple.navd']
    nearby_d = ['com.apple.nearbyd']
    newsyslog = ['com.apple.newsyslog']
    osanalytics_agent = ['com.apple.osanalytics.OsAnalyticsAgent']
    osanalytics_osanalyticshelper = ['com.apple.osanalytics.osanalyticshelper']
    osanalytics_osanalyticshelper_agent = ['com.apple.osanalytics.osanalyticshelper.agent']
    osanalyticshelper = ['com.apple.osanalyticshelper']
    perfdiags_selfenabled = ['com.apple.perfdiagsselfenabled']
    pfd = ['com.apple.pfd']
    photosfaced_direct = ['com.apple.photosfaced']
    powerlog = ['com.apple.powerlog']
    powerlog_helper_d = ['com.apple.powerlogHelperd']
    powerlogd = ['com.apple.powerlogd']
    problem_reporter_d = ['com.apple.problemreporterd']
    rapportd = ['com.apple.rapportd']
    reportd = ['com.apple.reportd']
    routine_d = ['com.apple.routined']
    screentimed = ['com.apple.screentimed']
    sharingd = ['com.apple.sharingd']
    sharktrace = ['com.apple.sharktrace']
    siri_actions_d = ['com.apple.siriactionsd']
    spindump_agent = ['com.apple.spindump_agent']
    symptomsd_diag_agent = ['com.apple.symptomsd-diag.agent']
    symptomsd_distributed = ['com.apple.symptomsd.distributed']
    symptomsd_distributed_agent = ['com.apple.symptomsd.distributed-agent']
    symptomsd_helper = ['com.apple.symptomsd.helper']
    sysdiagnose_agent = ['com.apple.sysdiagnose_agent']
    tailspin = ['com.apple.tailspin']
    terminusd = ['com.apple.terminusd']
    triald_system = ['com.apple.triald.system']
    usbc_telemetry_d = ['com.apple.usbctelemetryd']
    userreportd = ['com.apple.userreportd']
    uwbd = ['com.apple.uwbd']
    vibrationmanagerd = ['com.apple.vibrationmanagerd']
    webprivacyd = ['com.apple.webprivacyd']
    wifi_p2p_d = ['com.apple.wifip2pd']
    wifi_report_d = ['com.apple.wifireportd']

    thermalmonitord = ["com.apple.thermalmonitord"]
    OTA = [
        "com.apple.mobile.softwareupdated",
        "com.apple.OTATaskingAgent",
        "com.apple.softwareupdateservicesd",
        "com.apple.mobile.NRDUpdated"
    ]
    UsageTrackingAgent = ["com.apple.UsageTrackingAgent"]
    GameCenter = ["com.apple.gamed"]
    CrashReports = [
        "com.apple.ReportCrash",
        "com.apple.ReportCrash.Jetsam",
        "com.apple.ReportMemoryException",
        "com.apple.OTACrashCopier",
        "com.apple.aslmanager",
        "com.apple.coresymbolicationd",
        "com.apple.crash_mover",
        "com.apple.crashreportcopymobile",
        "com.apple.DumpBasebandCrash",
        "com.apple.DumpPanic",
        "com.apple.logd",
        "com.apple.logd.admin",
        "com.apple.logd.events",
        "com.apple.logd.watchdog",
        "com.apple.logd_helper",
        "com.apple.logd_reporter",
        "com.apple.logd_reporter.report_statistics",
        "com.apple.system.logger",
        "com.apple.hangreporter",
        "com.apple.hangtracerd",
        "com.apple.spindump",
        "com.apple.tailspind",
        "com.apple.syslogd",
        "com.apple.signpost.signpost_reporter",
        "com.apple.pluginkit.pkreporter",
        "com.apple.ProxiedCrashCopier",
        "com.apple.ProxiedCrashCopier.ProxyingDevice",
        "com.apple.ReportSystemMemory"
    ]
    Diagnostics = [
        "com.apple.diagnosticd",
        "com.apple.diagnosticextensionsd",
        "com.apple.diagnosticservicesd",
        "com.apple.diagnosticspushd",
        "com.apple.symptomsd-diag",
        "com.apple.sysdiagnose",
        "com.apple.sysdiagnose.darwinos",
        "com.apple.sysdiagnose_helper"
    ]
    ATWAKEUP = ["com.apple.atc.atwakeup"]
    Tips = ["com.apple.tipsd"]
    VPN = ["com.apple.racoon"]
    Location = ["com.apple.locationd"]
    ChineseLAN = [
        "com.apple.wapic",
        "com.apple.wifi.wapic"
    ]
    HealthKit = ["com.apple.healthd"]
    AirPrint = ["com.apple.printd"]
    AssistiveTouch = ["com.apple.assistivetouchd"]
    iCloud = ["com.apple.itunescloudd"]
    InternetTethering = ["com.apple.MobileInternetSharing"]
    PassBook = ["com.apple.passd"]
    Spotlight = [
        "com.apple.searchd",
        "com.apple.corespotlightservice",
        "com.apple.spotlightknowledged",
        "com.apple.spotlightknowledged.updater",
        "com.apple.spotlight.IndexAgent"
    ]
    VoiceControl = [
        "com.apple.assistant_service",
        "com.apple.assistantd",
        "com.apple.voiced"
    ]
    FollowUp = ["com.apple.followupd"]
    # --- Safe additions (from MiniVoidyy/GoldenNugget-) grouped by function.
    # Only daemons whose disable is safe and not already removed/disabled by iOS.
    AppleAds = [
        "com.apple.promotedcontentd",
        "com.apple.adprivacyd",
        "com.apple.adservicesd"
    ]
    News = ["com.apple.newsd"]
    FamilySharing = [
        "com.apple.familycircled",
        "com.apple.familynotificationd"
    ]
    VideoSubscriptions = ["com.apple.videosubscriptionsd"]
    WebBookmarks = ["com.apple.webbookmarksd"]
    Feedback = ["com.apple.feedbackd"]
    WifiLogging = ["com.apple.wifilogd"]
    Maps = ["com.apple.geod"]
    SafariSuggestions = ["com.apple.parsecd"]
    Shazam = ["com.apple.shazamd"]
    SettingsStats = ["com.apple.settings-statsd"]
    Reminders = ["com.apple.reminderd"]
    AirPlay = ["com.apple.airplay"]
    GameKitService = ["com.apple.gamekitservice"]
    Sidecar = ["com.apple.sidecarcore"]
    SpeechRecognition = ["com.apple.speechrecognition"]
    MockLocation = ["com.apple.mocksynclocationd"]
    # --- Safe analytics/telemetry additions (from MiniVoidyy/GoldenNugget-) ---
    # Telemetry/analytics daemons ONLY. Nothing boot-critical, no core
    # wireless/cellular/auth services. These mirror the fork's curated
    # "Recommended" analytics set, whose disable is confirmed safe.
    WifiAnalytics = ["com.apple.wifianalyticsd"]
    AnalyticsHelper = [
        "com.apple.analyticsd",
        "com.apple.analyticsd.admin",
        "com.apple.analyticsd.events"
    ]
    AudioAnalytics = ["com.apple.audioanalyticsd"]
    EcosystemAnalytics = ["com.apple.ecosystemanalyticsd"]
    CallAnalytics = ["com.apple.rtcreportingd"]
    CoreDuet = ["com.apple.coreduetd"]
    Insight = ["com.apple.insightd"]
    Metrics = ["com.apple.metricsd"]
    MediaExperience = ["com.apple.mediaremoted"]
    Symptomsd = ["com.apple.symptomsd", "com.apple.symptomsd-app"]
    StatisticalDiagnostic = ["com.apple.StatisticalDiagnosticService"]
    WirelessDiagnostics = ["com.apple.wirelessdiagnostics"]
    DuetHeuristic = [
        "com.apple.DuetHeuristic-BM",
        "com.apple.DuetHeuristic-BM.Baseband"
    ]
    DuetExpert = ["com.apple.duetexpertd"]
    Triald = ["com.apple.triald"]
    Sociald = ["com.apple.sociald"]


# Preserve the old shortcut's scope for recovery of already-applied presets.
# Issue #58 reports missed-call notifications failing with this set + Spotlight.
# This is a recovery scope, not proof that any one member caused the failure.
NOTIFICATION_RECOVERY_DAEMONS = (
    Daemon.Spotlight,
    Daemon.Diagnostics, Daemon.UsageTrackingAgent,
    Daemon.AppleAds, Daemon.FollowUp, Daemon.Feedback, Daemon.Shazam,
    Daemon.SettingsStats, Daemon.WifiAnalytics, Daemon.AnalyticsHelper,
    Daemon.AudioAnalytics, Daemon.EcosystemAnalytics,
    Daemon.CallAnalytics, Daemon.CoreDuet, Daemon.Insight, Daemon.Metrics,
    Daemon.MediaExperience, Daemon.Symptomsd, Daemon.StatisticalDiagnostic,
    Daemon.WirelessDiagnostics, Daemon.DuetHeuristic, Daemon.DuetExpert,
    Daemon.Triald, Daemon.Sociald,
)

# Keep shared system services out of the one-tap analytics shortcut. Their
# individual controls remain available, but disabling them is not telemetry-only.
RECOMMENDED_ANALYTICS = [
    Daemon.Diagnostics, Daemon.UsageTrackingAgent,
    Daemon.AppleAds, Daemon.Feedback,
    Daemon.SettingsStats, Daemon.WifiAnalytics, Daemon.AnalyticsHelper,
    Daemon.AudioAnalytics, Daemon.EcosystemAnalytics,
    Daemon.Insight, Daemon.Metrics, Daemon.StatisticalDiagnostic,
    Daemon.WirelessDiagnostics,
]

# Interface-visible daemons: the switches on the Daemons page plus the
# one-tap Recommended set. Any enum member without a visible control is
# excluded from stored presets and the apply pass.
INTERFACE_DAEMONS: frozenset["Daemon"] = frozenset({
    # main "Disable" section (src/gui/ios/daemons.py)
    Daemon.thermalmonitord, Daemon.OTA, Daemon.UsageTrackingAgent,
    Daemon.GameCenter, Daemon.ATWAKEUP, Daemon.Tips, Daemon.VPN,
    Daemon.ChineseLAN, Daemon.HealthKit, Daemon.AirPrint,
    Daemon.AssistiveTouch, Daemon.iCloud, Daemon.InternetTethering,
    Daemon.PassBook, Daemon.Spotlight,
    Daemon.VoiceControl, Daemon.FollowUp, Daemon.Location,
    Daemon.News, Daemon.FamilySharing, Daemon.VideoSubscriptions,
    Daemon.WebBookmarks,
    Daemon.WifiLogging, Daemon.Maps, Daemon.SafariSuggestions,
    Daemon.Reminders, Daemon.AirPlay, Daemon.GameKitService,
    Daemon.Sidecar, Daemon.SpeechRecognition,
    Daemon.MockLocation,
    # analytics / telemetry section
    Daemon.CrashReports, Daemon.WifiAnalytics, Daemon.AnalyticsHelper, Daemon.CallAnalytics,
    Daemon.AudioAnalytics, Daemon.EcosystemAnalytics,
    Daemon.CoreDuet, Daemon.Insight, Daemon.Metrics, Daemon.MediaExperience,
    Daemon.Symptomsd, Daemon.StatisticalDiagnostic, Daemon.WirelessDiagnostics,
    Daemon.DuetHeuristic, Daemon.DuetExpert, Daemon.Triald,
    Daemon.Sociald,
} | set(RECOMMENDED_ANALYTICS) | set(NOTIFICATION_RECOVERY_DAEMONS))

ADDITIONAL_DAEMONS = (
    Daemon.appinstallationmetricsd,
    Daemon.geoanalyticsd,
    Daemon.hangtelemetryd,
    Daemon.fitnessintelligenced,
    Daemon.icloudsubscriptionoptimizerd,
    Daemon.gamepolicyd,
    Daemon.batteryintelligenced,
    Daemon.anomalydetectiond,
    Daemon.callintelligenced,
    Daemon.appmanagedfeaturesd,
    Daemon.appprotectiond,
    Daemon.iconservicesagent,
    Daemon.biomesyncd,
    Daemon.eligibilityd,
    Daemon.mlhostd,
    Daemon.inboxupdaterd,
    Daemon.visioncompaniond,
    Daemon.icloudmailagent,
    Daemon.attributionkitd,
    Daemon.wirelessinsightsd,
    Daemon.axauditd,
    Daemon.bookdatastored,
    Daemon.bookassetd,
    Daemon.calaccessd,
    Daemon.callhistoryd,
    Daemon.chronod,
    Daemon.cloudphotod,
    Daemon.donotdisturbd,
    Daemon.photoanalysisd,
    Daemon.stickersd,
    Daemon.storekitd,
    Daemon.appstorecomponentsd,
    Daemon.avatarsd,
    Daemon.medialibraryd,
    Daemon.mediaartworkd,
    Daemon.liveactivitiesd,
    Daemon.contactsd,
    Daemon.postersyncd,
    Daemon.fileproviderd,
    Daemon.axremoted,
    Daemon.motiontrackingd,
    Daemon.biomed,
    Daemon.ckdiscretionaryd,
    Daemon.dataaccessd,
    Daemon.exchangesyncd,
    Daemon.eyedropperd,
    Daemon.homeenergyd,
    Daemon.homeeventsd,
    Daemon.jetpackassetd,
    Daemon.mstreamd,
    Daemon.pointeruid,
    Daemon.previewsd,
    Daemon.replicatord,
    Daemon.contentlinkingd,
    Daemon.cloudtelemetryd,
    Daemon.filederivatived,
    Daemon.shazameventsd,
    Daemon.visualintelligenced,
    Daemon.agentstored,
    Daemon.cksharingmanagementd,
    Daemon.messagesescrowd,
    Daemon.imageplaygroundd,
    Daemon.callverificationd,
    Daemon.cameraispd,
    Daemon.clocksyncd,
    Daemon.dbtelemetryd,
    Daemon.diagnosticscheckupd,
    Daemon.fpassetmanagerd,
    Daemon.hybridsearchd,
    Daemon.riskdatad,
    Daemon.sharereportingd,
    Daemon.symptomsd_darwin,
    Daemon.inputanalyticsd,
    Daemon.metrickitd,
    Daemon.photosfaced,
    Daemon.sportsd,
    Daemon.wifivelocityd,
    Daemon.textunderstandingd,
    Daemon.proactiveeventtrackerd,
    Daemon.locationpushd,
    Daemon.modelmanagerd,
    Daemon.gamesaved,
    Daemon.syncdefaultsd,
    Daemon.securityuploadd,
    Daemon.watchlistd,
    Daemon.swiftuitraced,
    Daemon.soundanalysisd,
    Daemon.powerdatad,
    Daemon.facemetricsd,
    Daemon.contactsdonationagent,
    Daemon.voicebankingd,
    Daemon.voicememod,
    Daemon.amsondevicestoraged,
    Daemon.intelligencetasksd,
    Daemon.accessoryupdaterd,
    Daemon.deferredmediad,
    Daemon.mediaplaybackd,
    Daemon.mediasetupd,
    Daemon.enhancedloggingd,
    Daemon.betaenrollmentd,
    Daemon.remoteappintentsd,
    Daemon.safetyalertsd,
    Daemon.relatived,
    Daemon.naturallanguaged,
    Daemon.textcontextd,
    Daemon.ospredictiond,
    Daemon.locationaccessstored,
    Daemon.powerexperienced,
    Daemon.powerexceptionsd,
    Daemon.proximitycontrold,
    Daemon.webkit_adattributiond,
    Daemon.privacyaccountingd,
    Daemon.parsec_fbf,
    Daemon.sensorkitd,
    Daemon.activitysharingd,
    Daemon.activityawardsd,
    Daemon.maps_geocorrectiond,
    Daemon.maps_pushdaemon,
    Daemon.safarifetcherd,
    Daemon.safari_historyd,
    Daemon.safari_safebrowsing,
    Daemon.webkit_webpushd,
    Daemon.textcomposerd,
    Daemon.speechmodeltrainingd,
    Daemon.reversetemplated,
    Daemon.featureaccessd,
    Daemon.cloudsettingssyncagent,
    Daemon.recentsd,
    Daemon.keychainsharingmessagingd,
    Daemon.assetcachelocatorservice,
    Daemon.watchconnectivityd,
    Daemon.announced,
    Daemon.barcodesupport_notification,
    Daemon.photos_imageconversionservice,
    Daemon.photos_videoconversionservice,
    Daemon.quicklook_thumbnailsagent,
    Daemon.healtheventsd,
    Daemon.webinspectord,
    Daemon.abdatabasedoctor,
    Daemon.asktod,
    Daemon.progressd,
    Daemon.storagedatad,
    Daemon.tzlinkd,
    Daemon.businessservicesd,
    Daemon.carkitd,
    Daemon.useractivityd,
    Daemon.maps_destinationd,
    Daemon.nanobackupd,
    Daemon.passcodenagd,
    Daemon.safetycheckd,
    Daemon.hearingaid_heard,
    Daemon.cmfsyncagent,
    Daemon.agxgpu_raw_counter,
    Daemon.ak_diagnostic_extension,
    Daemon.biomeagent,
    Daemon.classkit_diagnostic_extension,
    Daemon.core_location_agent,
    Daemon.crash_housekeeping,
    Daemon.duet_expert_center,
    Daemon.dumppanic_accessory,
    Daemon.dumppanic_recoveryos,
    Daemon.gpu_raw_counter,
    Daemon.maps_map_push_agent,
    Daemon.problem_reporter,
    Daemon.reportcrash_root,
    Daemon.reportcrash_self,
    Daemon.screentimeagent,
    Daemon.spotlight_diagnostic,
    Daemon.submit_diag_info,
    Daemon.tv_provider_signin_helper,
    Daemon.taptoradar,
    Daemon.trace_harvest,
    Daemon.adtrackingd,
    Daemon.aggregated,
    Daemon.aggregated_addaily,
    Daemon.analyticsagent,
    Daemon.analyticsd_report,
    Daemon.analyticsd_upload,
    Daemon.and_daemon,
    Daemon.ap_adprivacyd,
    Daemon.ap_adservicesd,
    Daemon.ap_promotedcontentd,
    Daemon.applessdstatistics,
    Daemon.appstored,
    Daemon.asp_carry_log,
    Daemon.awdd,
    Daemon.bosreporter,
    Daemon.boswatcher,
    Daemon.contactsdonationagent_direct,
    Daemon.contentlinkingd_direct,
    Daemon.cplogd,
    Daemon.cr4shedd,
    Daemon.crashd,
    Daemon.daily,
    Daemon.devicecheckd,
    Daemon.dprivacyd,
    Daemon.dt_fetchsymbolsd,
    Daemon.familynotification,
    Daemon.hangdetectiond,
    Daemon.helpd,
    Daemon.homed,
    Daemon.homehubd,
    Daemon.ios_diagnostics_d,
    Daemon.locationmenu,
    Daemon.maps_destinationd_legacy,
    Daemon.marco_agent,
    Daemon.milod,
    Daemon.mobile_obliteration,
    Daemon.mobile_storage_mounter,
    Daemon.mobile_storage_mounter_proxy,
    Daemon.nand_aspcarry,
    Daemon.navd,
    Daemon.nearby_d,
    Daemon.newsyslog,
    Daemon.osanalytics_agent,
    Daemon.osanalytics_osanalyticshelper,
    Daemon.osanalytics_osanalyticshelper_agent,
    Daemon.osanalyticshelper,
    Daemon.perfdiags_selfenabled,
    Daemon.pfd,
    Daemon.photosfaced_direct,
    Daemon.powerlog,
    Daemon.powerlog_helper_d,
    Daemon.powerlogd,
    Daemon.problem_reporter_d,
    Daemon.rapportd,
    Daemon.reportd,
    Daemon.routine_d,
    Daemon.screentimed,
    Daemon.sharingd,
    Daemon.sharktrace,
    Daemon.siri_actions_d,
    Daemon.spindump_agent,
    Daemon.symptomsd_diag_agent,
    Daemon.symptomsd_distributed,
    Daemon.symptomsd_distributed_agent,
    Daemon.symptomsd_helper,
    Daemon.sysdiagnose_agent,
    Daemon.tailspin,
    Daemon.terminusd,
    Daemon.triald_system,
    Daemon.usbc_telemetry_d,
    Daemon.userreportd,
    Daemon.uwbd,
    Daemon.vibrationmanagerd,
    Daemon.webprivacyd,
    Daemon.wifi_p2p_d,
    Daemon.wifi_report_d,
)
INTERFACE_DAEMONS |= frozenset(ADDITIONAL_DAEMONS)

# Interface-visible daemon keys: everything a user can toggle in the UI.
# Any key outside this set is stripped from presets / the apply pass.
INTERFACE_KEYS = frozenset(k for d in INTERFACE_DAEMONS for k in d.value)


ADDITIONAL_DAEMON_CONTROLS = {
    "appinstallationmetricsd": (
        "Disable App Installation Reports",
        "Stops reports about app installations.",
    ),
    "geoanalyticsd": (
        "Disable Location Reports",
        "Stops location-related usage reports.",
    ),
    "hangtelemetryd": (
        "Disable App Freeze Reports",
        "Stops collecting reports about apps that freeze or stop responding.",
    ),
    "fitnessintelligenced": (
        "Disable Fitness Insights",
        "Stops personalized activity insights updating.",
    ),
    "icloudsubscriptionoptimizerd": (
        "Disable iCloud Subscription Helper",
        "Stops an iCloud subscription helper.",
    ),
    "gamepolicyd": (
        "Disable Game Performance Management",
        "May change Game Mode and game performance.",
    ),
    "batteryintelligenced": (
        "Disable Battery Analysis",
        "Stops background battery analysis.",
    ),
    "anomalydetectiond": (
        "Disable Unusual-Event Detection",
        "Stops a hidden event-detection service.",
    ),
    "callintelligenced": (
        "Disable Smart Calling Features",
        "Stops calling features that use this service.",
    ),
    "appmanagedfeaturesd": (
        "Disable Managed App Features",
        "Interrupts checks for apps managed by an organization or administrator.",
    ),
    "appprotectiond": (
        "Disable App Protection Helper",
        "Stops an app-protection service.",
    ),
    "iconservicesagent": (
        "Disable App Icons",
        "Can remove icons from the Home Screen, App Library and Dock.",
    ),
    "biomesyncd": (
        "Disable Activity Data Sync",
        "Stops sharing activity data used by suggestions between devices.",
    ),
    "eligibilityd": (
        "Disable Feature Availability Checks",
        "Interrupts checks for which features your device can use.",
    ),
    "mlhostd": (
        "Disable Background AI Tasks",
        "Stops features that need this service's background AI tasks.",
    ),
    "inboxupdaterd": (
        "Disable Inbox Updater",
        "The effect of stopping this service is unknown.",
    ),
    "visioncompaniond": (
        "Disable Vision Companion Helper",
        "Interrupts companion-device features.",
    ),
    "icloudmailagent": (
        "Disable iCloud Mail Helper",
        "Stops background iCloud Mail tasks from completing.",
    ),
    "attributionkitd": (
        "Disable Ad Download Measurement",
        "Stops measuring which ads lead to app downloads.",
    ),
    "wirelessinsightsd": (
        "Disable Wireless Connection Reports",
        "Stops collecting wireless connection information for troubleshooting.",
    ),
    "axauditd": (
        "Disable Accessibility Inspection",
        "Stops accessibility checks used by app inspection and development tools.",
    ),
    "bookdatastored": (
        "Disable Books Library Data",
        "Interrupts access to book library information and updates.",
    ),
    "bookassetd": ("Disable Book Downloads", "Stops books downloading or opening."),
    "calaccessd": (
        "Disable Calendar Data Service",
        "Stops calendars being read, changed or synced.",
    ),
    "callhistoryd": (
        "Disable Recent Call History",
        "Stops recent calls being saved or synced between devices.",
    ),
    "chronod": (
        "Disable Widget Refreshing",
        "Stops widgets refreshing in the background.",
    ),
    "cloudphotod": (
        "Disable iCloud Photos Sync",
        "Stops photos and videos uploading to or downloading from iCloud.",
    ),
    "donotdisturbd": (
        "Disable Focus Mode",
        "Stops Focus controls opening, schedules running or modes changing.",
    ),
    "photoanalysisd": (
        "Disable Photo Content Analysis",
        "Experimental: requests stopping the PhotoAnalysis service, including its photoLibraryOnBatteryTasks activity (scheduled every 8 hours and not marked external-power-only in the inspected iOS 27.2 policy). The schedule does not prove actual execution or battery cost. People recognition, photo search, Memories and other Photos analysis may stop. Device disable behavior and battery savings are unverified.",
    ),
    "stickersd": (
        "Disable Sticker Service",
        "Interrupts sticker creation or make stickers unavailable in apps.",
    ),
    "storekitd": (
        "Disable In-App Purchases",
        "Interrupts purchases and subscription checks inside apps.",
    ),
    "appstorecomponentsd": (
        "Disable App Store Helpers",
        "Interrupts App Store content or features that use its helper services.",
    ),
    "avatarsd": (
        "Disable Memoji Service",
        "Stops Memoji being created, changed or made available to apps.",
    ),
    "medialibraryd": (
        "Disable Media Library Service",
        "Stops apps reading or updating music and other media library information.",
    ),
    "mediaartworkd": (
        "Disable Album Cover Downloads",
        "Stops album covers and other media artwork loading or updating.",
    ),
    "liveactivitiesd": (
        "Disable Live Activity Updates",
        "Stops Live Activities updating on the Lock Screen and Dynamic Island.",
    ),
    "contactsd": (
        "Disable Contacts Service",
        "Stops contacts being read, edited or synced.",
    ),
    "postersyncd": (
        "Disable Contact Poster Sync",
        "Stops contact photos and posters syncing between devices.",
    ),
    "fileproviderd": (
        "Disable Cloud File Access",
        "Stops cloud documents appearing, downloading or opening in Files and other apps.",
    ),
    "axremoted": (
        "Disable Remote Accessibility Control",
        "Interrupts accessibility features that control another device.",
    ),
    "motiontrackingd": (
        "Disable Accessibility Motion Tracking",
        "Interrupts accessibility features that use this service's movement tracking.",
    ),
    "biomed": (
        "Disable Activity-Based Suggestions Data",
        "Stops processing activity data used by system suggestions. Disabling it can also stop Screen Time from recording local usage.",
    ),
    "ckdiscretionaryd": (
        "Disable Background iCloud Task Scheduling",
        "May delay or stop background iCloud database syncing for apps.",
    ),
    "dataaccessd": (
        "Disable Account Data Sync",
        "Stops Mail, Contacts and Calendar syncing data for accounts that use this service.",
    ),
    "exchangesyncd": (
        "Disable Exchange Account Sync",
        "Stops mail, contacts and calendars syncing for Exchange accounts.",
    ),
    "eyedropperd": (
        "Disable Screen Color Picker",
        "Stops the color picker sampling colors from the screen.",
    ),
    "homeenergyd": (
        "Disable Home Energy Updates",
        "Stops energy-related features in Home updating.",
    ),
    "homeeventsd": (
        "Disable Home Event Helper",
        "Interrupts smart-home features that use this helper.",
    ),
    "jetpackassetd": (
        "Disable Jetpack Content Helper",
        "Stops a hidden content-download helper.",
    ),
    "mstreamd": (
        "Disable Photo Stream Helper",
        "Interrupts photo-stream features that still use this service.",
    ),
    "pointeruid": (
        "Disable Mouse and Trackpad Pointer",
        "Stops the on-screen mouse or trackpad pointer working.",
    ),
    "previewsd": (
        "Disable App Design Previews",
        "Stops development tools previewing an app's interface on the connected device.",
    ),
    "replicatord": ("Disable Data Copy Helper", "Stops a hidden data-copy service."),
    "contentlinkingd": (
        "Disable Related Content Links",
        "Stops links and suggestions based on related content.",
    ),
    "cloudtelemetryd": (
        "Disable iCloud Diagnostic Reports",
        "Stops collecting troubleshooting reports about cloud services.",
    ),
    "filederivatived": (
        "Disable File Preview Copy Generation",
        "Stops apps creating alternate versions of files they need.",
    ),
    "shazameventsd": (
        "Disable Music Recognition History Updates",
        "Stops recognized-song events being processed and added to history.",
    ),
    "visualintelligenced": (
        "Disable Visual Intelligence",
        "Stops features that understand images or what the camera sees.",
    ),
    "agentstored": (
        "Disable AI Task Storage Helper",
        "Interrupts AI tasks that use this storage helper.",
    ),
    "cksharingmanagementd": (
        "Disable Shared iCloud App Data",
        "Interrupts shared app data and invitations that use iCloud databases.",
    ),
    "messagesescrowd": (
        "Disable Messages Recovery Helper",
        "Stops a Messages recovery-related helper.",
    ),
    "imageplaygroundd": (
        "Disable Image Playground",
        "Stops Image Playground generating images.",
    ),
    "callverificationd": (
        "Disable Call Verification Helper",
        "Interrupts call-verification features.",
    ),
    "cameraispd": (
        "Disable Camera Image Processing",
        "Stops the camera taking photos or video.",
    ),
    "clocksyncd": (
        "Disable Device Clock Sync Helper",
        "Stops a low-level clock-sync helper.",
    ),
    "dbtelemetryd": (
        "Disable Database Error Reports",
        "Stops collecting database troubleshooting reports.",
    ),
    "diagnosticscheckupd": (
        "Disable Diagnostic Checkups",
        "Stops system troubleshooting checks that use this service.",
    ),
    "fpassetmanagerd": (
        "Disable Cloud File Download Helper",
        "Stops cloud documents downloading through file-provider apps.",
    ),
    "hybridsearchd": (
        "Disable Combined Search Helper",
        "May leave results missing in features that use this search service.",
    ),
    "riskdatad": (
        "Disable Risk Assessment Helper",
        "Stops a hidden risk-checking service.",
    ),
    "sharereportingd": (
        "Disable Sharing Report Helper",
        "Stops Apple's sharing-report service.",
    ),
    "symptomsd_darwin": (
        "Disable System Health Reports",
        "May reduce troubleshooting information about system problems.",
    ),
    "inputanalyticsd": (
        "Disable Input Usage Reports",
        "Stops collecting troubleshooting reports about user input.",
    ),
    "metrickitd": (
        "Disable App Performance Reports",
        "Stops apps receiving reports about crashes, freezes, memory use and performance.",
    ),
    "photosfaced": ("Disable Photos Face Helper", "Stops the Photos Face helper."),
    "sportsd": (
        "Disable Sports Updates",
        "Stops scores and other sports information updating.",
    ),
    "wifivelocityd": (
        "Disable Wi-Fi Troubleshooting Helper",
        "Stops Wi-Fi troubleshooting data being collected.",
    ),
    "textunderstandingd": (
        "Disable Text Understanding",
        "Interrupts system features that interpret the meaning of text.",
    ),
    "proactiveeventtrackerd": (
        "Disable Activity-Based Event Suggestions",
        "Stops event suggestions based on your activity updating.",
    ),
    "locationpushd": (
        "Disable Remote Location Update Helper",
        "Stops features that request location updates remotely.",
    ),
    "modelmanagerd": (
        "Disable AI Model Loading",
        "Stops AI features loading or updating the files they need.",
    ),
    "gamesaved": (
        "Disable Game Save Helper",
        "Stops games saving progress or syncing saves.",
    ),
    "syncdefaultsd": (
        "Disable Settings Sync",
        "Stops app or system settings syncing between devices.",
    ),
    "securityuploadd": (
        "Disable Security Report Uploads",
        "Stops uploading security-related troubleshooting reports.",
    ),
    "watchlistd": ("Disable TV Watchlist Updates", "Stops TV watchlists updating."),
    "swiftuitraced": (
        "Disable App Interface Tracing",
        "Stops interface troubleshooting traces used by development tools.",
    ),
    "soundanalysisd": (
        "Disable Sound Recognition Service",
        "Stops features that identify or analyze sounds.",
    ),
    "powerdatad": (
        "Disable Power Use Reports",
        "Stops collecting battery and power-use troubleshooting data.",
    ),
    "facemetricsd": (
        "Disable Face Metrics Helper",
        "The effect of stopping this service is unknown.",
    ),
    "contactsdonationagent": (
        "Disable Contact Suggestions Data",
        "Stops contact information being shared with system suggestion features.",
    ),
    "voicebankingd": (
        "Disable Personal Voice Processing",
        "Stops Personal Voice creating or processing a saved voice.",
    ),
    "voicememod": (
        "Disable Voice Memos Background Tasks",
        "Stops Voice Memos managing recordings or syncing them.",
    ),
    "amsondevicestoraged": (
        "Disable Apple Media Storage Helper",
        "Interrupts locally stored data used by Apple media and store features.",
    ),
    "intelligencetasksd": (
        "Disable Background Intelligence Tasks",
        "Stops AI features completing background work or updating results.",
    ),
    "accessoryupdaterd": (
        "Disable Accessory Software Updates",
        "Stops accessories receiving software updates.",
    ),
    "deferredmediad": (
        "Disable Photo and Video Finishing",
        "May leave captured photos or videos without their final background processing.",
    ),
    "mediaplaybackd": (
        "Disable Media Playback Helper",
        "Stops audio or video playing in apps that depend on this service.",
    ),
    "mediasetupd": (
        "Disable Media Setup Helper",
        "Stops a hidden media-setup service.",
    ),
    "enhancedloggingd": (
        "Disable Extra System Logs",
        "Stops additional system troubleshooting logs.",
    ),
    "betaenrollmentd": (
        "Disable Beta Update Enrollment",
        "Stops the device joining a beta software update program.",
    ),
    "remoteappintentsd": (
        "Disable App Actions Across Devices",
        "Stops app actions running between devices.",
    ),
    "safetyalertsd": (
        "Disable Safety Alert Helper",
        "May prevent safety alerts that depend on this service.",
    ),
    "relatived": (
        "Disable Relative Service",
        "The effect of stopping this service is unknown.",
    ),
    "naturallanguaged": (
        "Disable System Text Analysis",
        "Interrupts text features that analyze language or meaning.",
    ),
    "textcontextd": (
        "Disable Context-Aware Text Help",
        "Interrupts text assistance that uses nearby words or context.",
    ),
    "ospredictiond": (
        "Disable Battery Predictions",
        "Stops battery and charging predictions updating.",
    ),
    "locationaccessstored": (
        "Disable Location Access History",
        "Stops location-access records used by privacy reporting being saved.",
    ),
    "powerexperienced": (
        "Disable Power Mode Management",
        "Interrupts power modes and battery-related system behavior.",
    ),
    "powerexceptionsd": (
        "Disable Power Limit Exception Helper",
        "Interrupts system checks for tasks exceeding power limits.",
    ),
    "proximitycontrold": (
        "Disable Nearby Device Controls",
        "Interrupts interactions and controls between nearby devices.",
    ),
    "webkit_adattributiond": (
        "Disable WebKit Ad Attribution",
        "Stops WebKit measuring ad clicks and conversion events in Safari and web views.",
    ),
    "privacyaccountingd": (
        "Disable Privacy Accounting Service",
        "Stops background tracking of app sensor, camera, and microphone usage.",
    ),
    "parsec_fbf": (
        "Disable Parsec Feedback Telemetry",
        "Stops CoreParsec uploading search and Siri feedback logs.",
    ),
    "sensorkitd": (
        "Disable SensorKit Research Service",
        "Stops SensorKit collecting sensor research and study data.",
    ),
    "activitysharingd": (
        "Disable Activity Sharing Sync",
        "Stops Fitness activity and workout sharing with friends.",
    ),
    "activityawardsd": (
        "Disable Fitness Awards Service",
        "Stops calculating and generating Fitness badges and award notifications.",
    ),
    "maps_geocorrectiond": (
        "Disable Maps Geo Correction",
        "Stops Maps submitting correction logs and map feedback.",
    ),
    "maps_pushdaemon": (
        "Disable Maps Push Daemon",
        "Stops push updates and notifications for Apple Maps.",
    ),
    "safarifetcherd": (
        "Disable Safari Background Fetcher",
        "Stops Safari pre-fetching Reading List articles and web pages in the background.",
    ),
    "safari_historyd": (
        "Disable Safari History Indexing",
        "Stops background indexing and maintenance of Safari browsing history.",
    ),
    "safari_safebrowsing": (
        "Disable Safari Safe Browsing Service",
        "Stops Safari verifying suspicious websites against Apple anti-phishing service.",
    ),
    "webkit_webpushd": (
        "Disable Web Push Notifications",
        "Stops Safari and web apps from receiving background web push notifications.",
    ),
    "textcomposerd": (
        "Disable Text Composer Service",
        "Stops background text proofreading and composition tools in Apple Intelligence.",
    ),
    "speechmodeltrainingd": (
        "Disable Speech Model Training",
        "Stops background training and fine-tuning of personal speech recognition models.",
    ),
    "reversetemplated": (
        "Disable Suggestions Template Extraction",
        "Stops extracting events, flight details, and reservation suggestions from messages.",
    ),
    "featureaccessd": (
        "Disable Feature Entitlements Service",
        "Disrupts cloud subscription and feature entitlement checks.",
    ),
    "cloudsettingssyncagent": (
        "Disable Cloud Settings Sync",
        "Stops syncing system settings across iCloud devices.",
    ),
    "recentsd": (
        "Disable Recent Contacts History",
        "Stops CoreRecents logging recent contacts, recipients, and message history.",
    ),
    "keychainsharingmessagingd": (
        "Disable Keychain Group Sharing Sync",
        "Stops background communication for shared iCloud Keychain password groups.",
    ),
    "assetcachelocatorservice": (
        "Disable Content Caching Discovery",
        "Stops searching local network for macOS Content Caching servers.",
    ),
    "watchconnectivityd": (
        "Disable Watch Connectivity Daemon",
        "Stops background WatchConnectivity communication and data transfers with Apple Watch.",
    ),
    "announced": (
        "Disable Announce Notifications",
        "Stops Siri announcing notifications through AirPods and HomePod.",
    ),
    "barcodesupport_notification": (
        "Disable Barcode Notification Service",
        "Stops automatic QR code and barcode banner notifications from camera detections.",
    ),
    "photos_imageconversionservice": (
        "Disable Photo Conversion Service",
        "Stops background image transcoding and media format conversion.",
    ),
    "photos_videoconversionservice": (
        "Disable Video Conversion Service",
        "Stops background video transcoding and media format conversion.",
    ),
    "quicklook_thumbnailsagent": (
        "Disable Thumbnail Generation Service",
        "Stops generating QuickLook preview thumbnails for documents and media.",
    ),
    "healtheventsd": (
        "Disable Health Events Daemon",
        "Stops background health event detection and alert evaluations.",
    ),
    "webinspectord": (
        "Disable Remote Web Inspector",
        "Stops remote WebKit inspection and debugging connections from Safari on Mac.",
    ),
    "abdatabasedoctor": (
        "Disable Address Book Doctor",
        "Stops periodic database optimization and checkup on local contacts.",
    ),
    "asktod": (
        "Disable Ask To Buy Daemon",
        "Stops background handling of Ask To Buy notifications and family approvals.",
    ),
    "progressd": (
        "Disable ClassKit Progress Daemon",
        "Stops ClassKit tracking and syncing school and assignment progress.",
    ),
    "storagedatad": (
        "Disable Storage Breakdown Service",
        "Stops background calculation of app storage and disk category breakdowns.",
    ),
    "tzlinkd": (
        "Disable Time Zone Database Linker",
        "Stops background updates and linking of system timezone data.",
    ),
    "businessservicesd": (
        "Disable Apple Business Chat Service",
        "Stops background sync of business icons and business messaging profiles.",
    ),
    "carkitd": (
        "Disable CarPlay Daemon",
        "Disrupts wireless and wired Apple CarPlay connection handling.",
    ),
    "useractivityd": (
        "Disable Handoff & Universal Clipboard",
        "Stops Handoff activity broadcasting and Universal Clipboard sync between devices.",
    ),
    "maps_destinationd": (
        "Disable Maps Suggested Destinations",
        "Stops proactive destination predictions and suggested commute alerts.",
    ),
    "nanobackupd": (
        "Disable Apple Watch Backup Service",
        "Stops background backups of paired Apple Watches.",
    ),
    "passcodenagd": (
        "Disable Passcode Policy Nag Daemon",
        "Stops periodic notifications prompting you to change or update passcodes.",
    ),
    "safetycheckd": (
        "Disable Safety Check Daemon",
        "Stops background reviews and auditing of shared permissions and devices.",
    ),
    "hearingaid_heard": (
        "Disable Hearing Devices Daemon",
        "Stops background audio routing and connection to MFi hearing aids.",
    ),
    "cmfsyncagent": (
        "Disable Blocked Contacts Sync",
        "Stops syncing blocked phone numbers and message spam filters across devices.",
    ),
    "agxgpu_raw_counter": (
        "Disable AGX GPU Counters",
        "Stops AGX GPU performance counter collection.",
    ),
    "ak_diagnostic_extension": (
        "Disable AuthKit Diagnostics",
        "Stops AuthKit diagnostic reports.",
    ),
    "biomeagent": (
        "Disable Biome Agent",
        "Stops a background activity-reporting agent.",
    ),
    "classkit_diagnostic_extension": (
        "Disable ClassKit Diagnostics",
        "Stops ClassKit diagnostic reports.",
    ),
    "core_location_agent": (
        "Disable Location Helper Agent",
        "May affect location features that use this agent.",
    ),
    "crash_housekeeping": (
        "Disable Crash Cleanup",
        "Stops cleanup of old crash reports.",
    ),
    "duet_expert_center": (
        "Disable Activity Prediction Center",
        "May change Siri suggestions and activity predictions.",
    ),
    "dumppanic_accessory": (
        "Disable Accessory Panic Dumps",
        "Stops accessory panic report dumps.",
    ),
    "dumppanic_recoveryos": (
        "Disable RecoveryOS Panic Dumps",
        "Stops RecoveryOS panic report dumps.",
    ),
    "gpu_raw_counter": (
        "Disable GPU Raw Counters",
        "Stops GPU performance counter collection.",
    ),
    "maps_map_push_agent": (
        "Disable Maps Push Agent",
        "Stops Maps push updates from this agent.",
    ),
    "problem_reporter": (
        "Disable Problem Reporter",
        "Stops automatic problem reports.",
    ),
    "reportcrash_root": (
        "Disable Root Crash Reporter",
        "Stops root-level crash reporting.",
    ),
    "reportcrash_self": (
        "Disable Self Crash Reporter",
        "Stops self crash reporting.",
    ),
    "screentimeagent": (
        "Disable Screen Time Agent",
        "Disrupts Screen Time tracking and limits.",
    ),
    "spotlight_diagnostic": (
        "Disable Spotlight Diagnostics",
        "Stops Spotlight diagnostic reports.",
    ),
    "submit_diag_info": (
        "Disable Diagnostic Submission",
        "Stops sending diagnostic information to Apple.",
    ),
    "tv_provider_signin_helper": (
        "Disable TV Provider Sign-In Helper",
        "Stops TV provider sign-in helper tasks.",
    ),
    "taptoradar": (
        "Disable Tap to Radar",
        "Stops internal bug report prompts.",
    ),
    "trace_harvest": (
        "Disable Trace Harvesting",
        "Stops collecting system traces.",
    ),
    "adtrackingd": (
        "Disable Ad Tracking",
        "Stops app ad-tracking attribution.",
    ),
    "aggregated": (
        "Disable Aggregated Data",
        "Stops aggregated data collection.",
    ),
    "aggregated_addaily": (
        "Disable Daily Aggregated Data",
        "Stops daily aggregated data collection.",
    ),
    "analyticsagent": (
        "Disable Analytics Agent",
        "Stops an analytics collection agent.",
    ),
    "analyticsd_report": (
        "Disable Analytics Report Upload",
        "Stops analytics report uploads.",
    ),
    "analyticsd_upload": (
        "Disable Analytics Upload",
        "Stops background analytics uploads.",
    ),
    "and_daemon": (
        "Disable Background Activity Daemon",
        "Stops a background activity daemon.",
    ),
    "ap_adprivacyd": (
        "Disable Ad Privacy Daemon",
        "Stops ad-privacy processing.",
    ),
    "ap_adservicesd": (
        "Disable Ad Services Daemon",
        "Stops Apple ad services.",
    ),
    "ap_promotedcontentd": (
        "Disable Promoted Content Daemon",
        "Stops promoted content and ad features.",
    ),
    "applessdstatistics": (
        "Disable App Store Statistics",
        "Stops App Store usage statistics.",
    ),
    "appstored": (
        "Disable App Store Daemon",
        "Disrupts App Store updates and downloads.",
    ),
    "asp_carry_log": (
        "Disable ASP Carry Log",
        "Stops Apple Support diagnostics log collection.",
    ),
    "awdd": (
        "Disable Wireless Analytics Daemon",
        "Stops wireless analytics collection.",
    ),
    "bosreporter": (
        "Disable BOS Reporter",
        "Stops a background diagnostic reporter.",
    ),
    "boswatcher": (
        "Disable BOS Watcher",
        "Stops a background diagnostic watcher.",
    ),
    "contactsdonationagent_direct": (
        "Disable Contacts Donation Agent",
        "Stops contact suggestion donations.",
    ),
    "contentlinkingd_direct": (
        "Disable Content Linking Daemon",
        "Stops related content linking.",
    ),
    "cplogd": (
        "Disable Carrier Log Daemon",
        "Stops cellular carrier log collection.",
    ),
    "cr4shedd": (
        "Disable Crash Reporter Helper",
        "Stops extra crash report collection.",
    ),
    "crashd": (
        "Disable Crash Daemon",
        "Stops background crash report handling.",
    ),
    "daily": (
        "Disable Daily Data Collection",
        "Stops daily background data collection.",
    ),
    "devicecheckd": (
        "Disable DeviceCheck Daemon",
        "May affect DeviceCheck and app attestation.",
    ),
    "dprivacyd": (
        "Disable Data Privacy Daemon",
        "Stops data privacy processing.",
    ),
    "dt_fetchsymbolsd": (
        "Disable Symbol Fetch Daemon",
        "Stops fetching debug symbols.",
    ),
    "familynotification": (
        "Disable Family Notifications",
        "Stops family notification delivery.",
    ),
    "hangdetectiond": (
        "Disable Hang Detection",
        "Stops detecting unresponsive apps.",
    ),
    "helpd": (
        "Disable Help Daemon",
        "Stops Spotlight help index updates.",
    ),
    "homed": (
        "Disable Home Daemon",
        "Disrupts HomeKit accessory control.",
    ),
    "homehubd": (
        "Disable Home Hub Daemon",
        "Disrupts HomeKit hub features.",
    ),
    "ios_diagnostics_d": (
        "Disable iOS Diagnostics",
        "Stops iOS diagnostics collection.",
    ),
    "locationmenu": (
        "Disable Location Menu Helper",
        "Stops the location menu helper.",
    ),
    "maps_destinationd_legacy": (
        "Disable Maps Destination Daemon",
        "Stops Maps suggested destination updates.",
    ),
    "marco_agent": (
        "Disable Marco Agent",
        "Stops a background Spotlight helper.",
    ),
    "milod": (
        "Disable Milod Helper",
        "Stops a hidden background helper.",
    ),
    "mobile_obliteration": (
        "Disable Erase Daemon",
        "Stops remote erase support.",
    ),
    "mobile_storage_mounter": (
        "Disable Storage Mounter",
        "Stops mounting storage images; may break updates.",
    ),
    "mobile_storage_mounter_proxy": (
        "Disable Storage Mounter Proxy",
        "Stops storage mounting proxy tasks.",
    ),
    "nand_aspcarry": (
        "Disable NAND Carry Log",
        "Stops NAND diagnostics log collection.",
    ),
    "navd": (
        "Disable Navigation Daemon",
        "Stops background navigation updates.",
    ),
    "nearby_d": (
        "Disable Nearby Daemon",
        "Stops nearby device discovery.",
    ),
    "newsyslog": (
        "Disable System Log Rotation",
        "Stops system log rotation.",
    ),
    "osanalytics_agent": (
        "Disable OS Analytics Agent",
        "Stops OS analytics collection.",
    ),
    "osanalytics_osanalyticshelper": (
        "Disable OS Analytics Helper",
        "Stops OS analytics helper tasks.",
    ),
    "osanalytics_osanalyticshelper_agent": (
        "Disable OS Analytics Helper Agent",
        "Stops OS analytics helper agent tasks.",
    ),
    "osanalyticshelper": (
        "Disable Analytics Helper",
        "Stops an analytics helper.",
    ),
    "perfdiags_selfenabled": (
        "Disable Performance Diagnostics",
        "Stops performance diagnostics collection.",
    ),
    "pfd": (
        "Disable Power Failure Diagnostics",
        "Stops power-failure diagnostics.",
    ),
    "photosfaced_direct": (
        "Disable Photos Face Daemon",
        "Stops Photos face analysis helper.",
    ),
    "powerlog": (
        "Disable Power Log",
        "Stops power logging.",
    ),
    "powerlog_helper_d": (
        "Disable Power Log Helper",
        "Stops power log helper collection.",
    ),
    "powerlogd": (
        "Disable Power Log Daemon",
        "Stops power log collection.",
    ),
    "problem_reporter_d": (
        "Disable Problem Reporter Daemon",
        "Stops background problem reports.",
    ),
    "rapportd": (
        "Disable Rapport Daemon",
        "Disrupts Continuity and nearby device features.",
    ),
    "reportd": (
        "Disable Reporting Daemon",
        "Stops background report collection.",
    ),
    "routine_d": (
        "Disable Routine Daemon",
        "Stops location routine and frequent-location tracking.",
    ),
    "screentimed": (
        "Disable Screen Time Daemon",
        "Disrupts Screen Time tracking and limits.",
    ),
    "sharingd": (
        "Disable Sharing Daemon",
        "Disrupts AirDrop and Continuity sharing.",
    ),
    "sharktrace": (
        "Disable Shark Trace",
        "Stops background trace collection.",
    ),
    "siri_actions_d": (
        "Disable Siri Actions",
        "Stops Siri action suggestions.",
    ),
    "spindump_agent": (
        "Disable Spin Dump Agent",
        "Stops automatic hang dumps.",
    ),
    "symptomsd_diag_agent": (
        "Disable Symptoms Diagnostic Agent",
        "Stops network diagnostic agent reports.",
    ),
    "symptomsd_distributed": (
        "Disable Symptoms Distributed",
        "Stops distributed network health checks.",
    ),
    "symptomsd_distributed_agent": (
        "Disable Symptoms Distributed Agent",
        "Stops distributed network health agent reports.",
    ),
    "symptomsd_helper": (
        "Disable Symptoms Helper",
        "Stops network health helper tasks.",
    ),
    "sysdiagnose_agent": (
        "Disable Sysdiagnose Agent",
        "Stops automatic system diagnostics.",
    ),
    "tailspin": (
        "Disable Tailspin Tracer",
        "Stops collecting system traces.",
    ),
    "terminusd": (
        "Disable Terminus Daemon",
        "Stops a background system service.",
    ),
    "triald_system": (
        "Disable System Trial Daemon",
        "Stops system feature trial checks.",
    ),
    "usbc_telemetry_d": (
        "Disable USB-C Telemetry",
        "Stops USB-C telemetry collection.",
    ),
    "userreportd": (
        "Disable User Report Daemon",
        "Stops user report collection.",
    ),
    "uwbd": (
        "Disable Ultra Wideband Daemon",
        "Disrupts Ultra Wideband features.",
    ),
    "vibrationmanagerd": (
        "Disable Vibration Manager",
        "Disrupts haptic feedback.",
    ),
    "webprivacyd": (
        "Disable Web Privacy Daemon",
        "Stops WebKit privacy reporting.",
    ),
    "wifi_p2p_d": (
        "Disable Wi-Fi Peer-to-Peer Daemon",
        "Disrupts AirDrop, AirPlay and peer Wi-Fi.",
    ),
    "wifi_report_d": (
        "Disable Wi-Fi Report Daemon",
        "Stops Wi-Fi troubleshooting reports.",
    ),
}


# --- Display grouping for the daemon sections ---

DAEMON_CATEGORIES = {'Diagnostics': 'Reports & Diagnostics',
 'UsageTrackingAgent': 'Reports & Diagnostics',
 'AppleAds': 'Reports & Diagnostics',
 'Feedback': 'Reports & Diagnostics',
 'SettingsStats': 'Reports & Diagnostics',
 'WifiAnalytics': 'Reports & Diagnostics',
 'AnalyticsHelper': 'Reports & Diagnostics',
 'AudioAnalytics': 'Reports & Diagnostics',
 'EcosystemAnalytics': 'Reports & Diagnostics',
 'CallAnalytics': 'Reports & Diagnostics',
 'CoreDuet': 'Siri & Intelligence',
 'Insight': 'Reports & Diagnostics',
 'Metrics': 'Reports & Diagnostics',
 'MediaExperience': 'Apps & Media',
 'Symptomsd': 'Reports & Diagnostics',
 'StatisticalDiagnostic': 'Reports & Diagnostics',
 'WirelessDiagnostics': 'Reports & Diagnostics',
 'DuetHeuristic': 'Siri & Intelligence',
 'DuetExpert': 'Siri & Intelligence',
 'Triald': 'System Services',
 'Sociald': 'Reports & Diagnostics',
 'CrashReports': 'Reports & Diagnostics',
 'WifiLogging': 'Reports & Diagnostics',
 'VPN': 'Connections & Devices',
 'ChineseLAN': 'Connections & Devices',
 'InternetTethering': 'Connections & Devices',
 'AirPrint': 'Connections & Devices',
 'Location': 'Connections & Devices',
 'Maps': 'Connections & Devices',
 'AirPlay': 'Connections & Devices',
 'Sidecar': 'Connections & Devices',
 'VoiceControl': 'Siri & Intelligence',
 'SpeechRecognition': 'Siri & Intelligence',
 'MockLocation': 'Siri & Intelligence',
 'SafariSuggestions': 'Siri & Intelligence',
 'Spotlight': 'Siri & Intelligence',
 'Shazam': 'Apps & Media',
 'OTA': 'Apps & Media',
 'GameCenter': 'Apps & Media',
 'GameKitService': 'Apps & Media',
 'Tips': 'Apps & Media',
 'News': 'Apps & Media',
 'Reminders': 'Apps & Media',
 'PassBook': 'Apps & Media',
 'VideoSubscriptions': 'Apps & Media',
 'iCloud': 'Accounts & Cloud',
 'FamilySharing': 'Accounts & Cloud',
 'WebBookmarks': 'Accounts & Cloud',
 'FollowUp': 'Accounts & Cloud',
 'AssistiveTouch': 'Accessibility & Controls',
 'HealthKit': 'System Services',
 'ak_diagnostic_extension': 'Reports & Diagnostics',
 'biomeagent': 'Reports & Diagnostics',
 'classkit_diagnostic_extension': 'Reports & Diagnostics',
 'crash_housekeeping': 'Reports & Diagnostics',
 'dumppanic_accessory': 'Reports & Diagnostics',
 'dumppanic_recoveryos': 'Reports & Diagnostics',
 'problem_reporter': 'Reports & Diagnostics',
 'reportcrash_root': 'Reports & Diagnostics',
 'reportcrash_self': 'Reports & Diagnostics',
 'spotlight_diagnostic': 'Reports & Diagnostics',
 'submit_diag_info': 'Reports & Diagnostics',
 'taptoradar': 'Reports & Diagnostics',
 'trace_harvest': 'Reports & Diagnostics',
 'analyticsagent': 'Reports & Diagnostics',
 'analyticsd_report': 'Reports & Diagnostics',
 'analyticsd_upload': 'Reports & Diagnostics',
 'asp_carry_log': 'Reports & Diagnostics',
 'awdd': 'Reports & Diagnostics',
 'bosreporter': 'Reports & Diagnostics',
 'boswatcher': 'Reports & Diagnostics',
 'cplogd': 'Reports & Diagnostics',
 'cr4shedd': 'Reports & Diagnostics',
 'crashd': 'Reports & Diagnostics',
 'ios_diagnostics_d': 'Reports & Diagnostics',
 'nand_aspcarry': 'Reports & Diagnostics',
 'newsyslog': 'Reports & Diagnostics',
 'osanalytics_agent': 'Reports & Diagnostics',
 'osanalytics_osanalyticshelper': 'Reports & Diagnostics',
 'osanalytics_osanalyticshelper_agent': 'Reports & Diagnostics',
 'osanalyticshelper': 'Reports & Diagnostics',
 'perfdiags_selfenabled': 'Reports & Diagnostics',
 'pfd': 'Reports & Diagnostics',
 'powerlog': 'Reports & Diagnostics',
 'powerlog_helper_d': 'Reports & Diagnostics',
 'powerlogd': 'Reports & Diagnostics',
 'problem_reporter_d': 'Reports & Diagnostics',
 'reportd': 'Reports & Diagnostics',
 'sharktrace': 'Reports & Diagnostics',
 'symptomsd_diag_agent': 'Reports & Diagnostics',
 'symptomsd_distributed_agent': 'Reports & Diagnostics',
 'sysdiagnose_agent': 'Reports & Diagnostics',
 'tailspin': 'Reports & Diagnostics',
 'usbc_telemetry_d': 'Reports & Diagnostics',
 'userreportd': 'Reports & Diagnostics',
 'webprivacyd': 'Reports & Diagnostics',
 'wifi_report_d': 'Reports & Diagnostics'}

CATEGORY_ORDER = ('Apps & Media', 'Connections & Devices', 'Siri & Intelligence', 'Accounts & Cloud', 'Accessibility & Controls', 'Reports & Diagnostics', 'System Services', 'Risky tweaks')
REPORTS_CATEGORY = 'Reports & Diagnostics'
ACCOUNTS_CATEGORY = 'Accounts & Cloud'


RISKY_DAEMON_NAMES = frozenset({
    'ATWAKEUP',
    'Location',
    'Maps',
    'MediaExperience',
    'OTA',
    'Spotlight',
    'accessoryupdaterd',
    'appprotectiond',
    'appstorecomponentsd',
    'batteryintelligenced',
    'betaenrollmentd',
    'carkitd',
    'clocksyncd',
    'donotdisturbd',
    'keychainsharingmessagingd',
    'maps_geocorrectiond',
    'maps_pushdaemon',
    'mediaplaybackd',
    'messagesescrowd',
    'nanobackupd',
    'ospredictiond',
    'powerexceptionsd',
    'powerexperienced',
    'safari_historyd',
    'storagedatad',
    'storekitd',
    'tzlinkd',
    'watchconnectivityd',
    'appstored',
    'homed',
    'homehubd',
    'mobile_obliteration',
    'mobile_storage_mounter',
    'mobile_storage_mounter_proxy',
    'rapportd',
    'screentimeagent',
    'screentimed',
    'sharingd',
    'uwbd',
    'vibrationmanagerd',
    'wifi_p2p_d',
    'core_location_agent',
    'routine_d',
    'nearby_d',
})
