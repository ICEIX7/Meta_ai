const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("nivaDesktop", {
  platform: process.platform,
  shell: "electron",
  backendUrl: () => ipcRenderer.invoke("niva:backend-url"),
  pingBackend: () => ipcRenderer.invoke("niva:ping-backend"),
  modelHealth: () => ipcRenderer.invoke("niva:model-health"),
  desktopState: () => ipcRenderer.invoke("niva:desktop-state"),
  getModels: () => ipcRenderer.invoke("niva:get-models"),
  selectModel: (payload) => ipcRenderer.invoke("niva:select-model", payload),
  selectProfile: (payload) => ipcRenderer.invoke("niva:select-profile", payload),
  pickFiles: () => ipcRenderer.invoke("niva:pick-files"),
  pickImages: () => ipcRenderer.invoke("niva:pick-images"),
  pickFolder: () => ipcRenderer.invoke("niva:pick-folder"),
  pickProject: () => ipcRenderer.invoke("niva:pick-project"),
  runCommand: (payload) => ipcRenderer.invoke("niva:run-command", payload),
  listApprovals: () => ipcRenderer.invoke("niva:list-approvals"),
  decideApproval: (payload) => ipcRenderer.invoke("niva:decide-approval", payload),
  openExternal: (url) => ipcRenderer.invoke("niva:open-external", url),
  browserAction: (payload) => ipcRenderer.invoke("niva:browser-action", payload),
  cancelDesktopRun: (runId) => ipcRenderer.invoke("niva:cancel-desktop-run", runId),
  desktopAction: (payload) => ipcRenderer.invoke("niva:desktop-action", payload),
  getSocialNotifications: () => ipcRenderer.invoke("niva:get-social-notifications"),
  setSocialNotifications: (enabled) => ipcRenderer.invoke("niva:set-social-notifications", enabled),
  setPrivacyShield: (enabled) => ipcRenderer.invoke("niva:set-privacy-shield", enabled),
  speak: (payload) => ipcRenderer.invoke("niva:speak", payload),
  naturalizeSpeech: (text) => ipcRenderer.invoke("niva:naturalize-speech", text),
  speakLocal: (text) => ipcRenderer.invoke("niva:speak-local", text),
  undoVolume: (scope) => ipcRenderer.invoke("niva:undo-volume", scope),
  notifyTask: (text) => ipcRenderer.invoke("niva:notify-task", text),
  inspectTwoTabs: () => ipcRenderer.invoke("niva:inspect-two-tabs"),
  setSpeechMuted: (muted) => ipcRenderer.invoke("niva:set-speech-muted", muted),
  stopSpeaking: () => ipcRenderer.invoke("niva:stop-speaking"),
  voiceDiagnostic: (payload) => ipcRenderer.invoke("niva:voice-diagnostic", payload),
  batteryStatus: () => ipcRenderer.invoke("niva:battery-status"),
  systemTemperature: () => ipcRenderer.invoke("niva:system-temperature"),
  suppressFullChargeNag: () => ipcRenderer.invoke("niva:suppress-full-charge-nag"),
  setLowPowerMode: (enabled) => ipcRenderer.invoke("niva:set-low-power-mode", enabled),
  listReminders: () => ipcRenderer.invoke("niva:list-reminders"),
  createReminder: (payload) => ipcRenderer.invoke("niva:create-reminder", payload),
  acknowledgeReminderSpeech: (payload) => ipcRenderer.invoke("niva:ack-reminder-speech", payload),
  cancelReminder: (id) => ipcRenderer.invoke("niva:cancel-reminder", id),
  reportPresence: (payload) => ipcRenderer.invoke("niva:report-presence", payload),
  presenceStatus: () => ipcRenderer.invoke("niva:presence-status"),
  getDoNotDisturb: () => ipcRenderer.invoke("niva:get-dnd"),
  setDoNotDisturb: (enabled) => ipcRenderer.invoke("niva:set-dnd", enabled),
  listBiometrics: () => ipcRenderer.invoke("niva:biometric-list"),
  enrollBiometric: (payload) => ipcRenderer.invoke("niva:biometric-enroll", payload),
  matchBiometric: (payload) => ipcRenderer.invoke("niva:biometric-match", payload),
  clearBiometrics: () => ipcRenderer.invoke("niva:biometric-clear"),
  desktopContext: () => ipcRenderer.invoke("niva:desktop-context"),
  contextInventory: query => ipcRenderer.invoke("niva:context-inventory", query),
  renderSpeech: text => ipcRenderer.invoke('niva:render-speech',text),
  startupGreeting: payload => ipcRenderer.invoke('niva:startup-greeting',payload),
  settleStartupGreeting: payload => ipcRenderer.invoke('niva:settle-startup-greeting',payload),
  duckVoiceMedia: () => ipcRenderer.invoke("niva:voice-media-duck"),
  restoreVoiceMedia: (lease) => ipcRenderer.invoke("niva:voice-media-restore", lease),
  documentContext: (appName) => ipcRenderer.invoke("niva:document-context", appName),
  setContextAwareness: (enabled) => ipcRenderer.invoke("niva:context-awareness", enabled),
  contextPermissionStatus: () => ipcRenderer.invoke("niva:context-permission-status"),
  openContextPermission: (kind) => ipcRenderer.invoke("niva:open-context-permission", kind),
  completeContextSetup: () => ipcRenderer.invoke("niva:complete-context-setup"),
  routineStatus: () => ipcRenderer.invoke("niva:routine-status"),
  clearRoutineMemory: () => ipcRenderer.invoke("niva:routine-memory-clear"),
  assistantSnapshot: () => ipcRenderer.invoke("niva:assistant-snapshot"),
  listDailyPlans: () => ipcRenderer.invoke("niva:list-daily-plans"),
  createDailyPlan: (payload) => ipcRenderer.invoke("niva:create-daily-plan", payload),
  morningBriefing: () => ipcRenderer.invoke("niva:morning-briefing"),
  environmentalStatus: () => ipcRenderer.invoke("niva:environmental-status"),
  approximateEnvironmentalLocation: () => ipcRenderer.invoke("niva:approximate-environmental-location"),
  updateEnvironmentalLocation: (payload) => ipcRenderer.invoke("niva:update-environmental-location", payload),
  checkEnvironmentalAlerts: (payload) => ipcRenderer.invoke("niva:check-environmental-alerts", payload),
  setEnvironmentalAlerts: (enabled) => ipcRenderer.invoke("niva:set-environmental-alerts", enabled),
  confirmMicrophoneDisable: () => ipcRenderer.invoke("niva:confirm-microphone-disable"),
  onBackgroundAssistantChanged: (callback) => {
    const listener = (_event, enabled) => callback(Boolean(enabled));
    ipcRenderer.on("niva:background-assistant-changed", listener);
    return () => ipcRenderer.removeListener("niva:background-assistant-changed", listener);
  },
  onSpeak: (callback) => {
    const listener = (_event, payload) => callback(payload);
    ipcRenderer.on("niva:speak", listener);
    return () => ipcRenderer.removeListener("niva:speak", listener);
  },
  onStopSpeaking: (callback) => {
    const listener = () => callback();
    ipcRenderer.on("niva:stop-speak", listener);
    return () => ipcRenderer.removeListener("niva:stop-speak", listener);
  },
  onSpeechState: (callback) => {
    const listener = (_event, payload) => callback({
      speaking: Boolean(payload?.speaking),
      text: String(payload?.text || ""),
    });
    ipcRenderer.on("niva:speech-state", listener);
    return () => ipcRenderer.removeListener("niva:speech-state", listener);
  },
  onBatteryChanged: (callback) => {
    const listener = (_event, payload) => callback(payload);
    ipcRenderer.on("niva:battery", listener);
    return () => ipcRenderer.removeListener("niva:battery", listener);
  },
  onBatteryAction: (callback) => {
    const listener = (_event, payload) => callback(payload);
    ipcRenderer.on("niva:battery-action", listener);
    return () => ipcRenderer.removeListener("niva:battery-action", listener);
  },
  onLowPowerAuto: (callback) => {
    const listener = (_event, payload) => callback(payload);
    ipcRenderer.on("niva:low-power-auto", listener);
    return () => ipcRenderer.removeListener("niva:low-power-auto", listener);
  },
  onSocialNotification: (callback) => {
    const listener = (_event, payload) => callback(payload);
    ipcRenderer.on("niva:social-notification", listener);
    return () => ipcRenderer.removeListener("niva:social-notification", listener);
  },
  onReminderFired: (callback) => {
    const listener = (_event, payload) => callback(payload);
    ipcRenderer.on("niva:reminder-fired", listener);
    return () => ipcRenderer.removeListener("niva:reminder-fired", listener);
  },
  onEnvironmentalAlert: (callback) => {
    const listener = (_event, payload) => callback(payload);
    ipcRenderer.on("niva:environmental-alert", listener);
    return () => ipcRenderer.removeListener("niva:environmental-alert", listener);
  },
  onDesktopContext: (callback) => {
    const listener = (_event, payload) => callback(payload);
    ipcRenderer.on("niva:desktop-context", listener);
    return () => ipcRenderer.removeListener("niva:desktop-context", listener);
  },
  onDoNotDisturbChanged: (callback) => {
    const listener = (_event, enabled) => callback(Boolean(enabled));
    ipcRenderer.on("niva:dnd-changed", listener);
    return () => ipcRenderer.removeListener("niva:dnd-changed", listener);
  },
  requestMediaPermission: (mediaType) => ipcRenderer.invoke("niva:request-media-permission", mediaType),
  setBackgroundAssistant: (enabled) => ipcRenderer.invoke("niva:set-background-assistant", enabled),
  controlDisplay: (action) => ipcRenderer.invoke("niva:display-control", action),
});
