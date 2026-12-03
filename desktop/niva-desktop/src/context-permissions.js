const SETTINGS_LINKS = Object.freeze({
  accessibility: "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility",
  screen: "x-apple.systempreferences:com.apple.preference.security?Privacy_ScreenCapture",
  microphone: "x-apple.systempreferences:com.apple.preference.security?Privacy_Microphone",
  camera: "x-apple.systempreferences:com.apple.preference.security?Privacy_Camera",
  automation: "x-apple.systempreferences:com.apple.preference.security?Privacy_Automation",
});

const PROTECTED_CONTEXT = Object.freeze([
  "Keychain และรหัสผ่าน",
  ".env และคีย์ API",
  "แท็บ Private/Incognito",
  "หน้าต่างและแอปที่มีข้อมูลอ่อนไหว",
]);

function mediaStatus(systemPreferences, kind) {
  try {
    const value = String(systemPreferences?.getMediaAccessStatus?.(kind) || "unknown");
    return ["granted", "denied", "restricted", "not-determined"].includes(value) ? value : "unknown";
  } catch {
    return "unknown";
  }
}

function contextPermissionSnapshot({ platform, systemPreferences, enabled, setupComplete }) {
  if (platform !== "darwin") {
    return {
      platform,
      enabled: Boolean(enabled),
      setupComplete: Boolean(setupComplete),
      permissions: { accessibility: "unsupported", screen: "unsupported", microphone: "unsupported", camera: "unsupported", automation: "on-demand" },
      protectedContext: [...PROTECTED_CONTEXT],
    };
  }
  let accessibility = "unknown";
  try {
    accessibility = systemPreferences?.isTrustedAccessibilityClient?.(false) ? "granted" : "not-determined";
  } catch { /* Keep the status honest when Electron cannot inspect it. */ }
  return {
    platform,
    enabled: Boolean(enabled),
    setupComplete: Boolean(setupComplete),
    permissions: {
      accessibility,
      screen: mediaStatus(systemPreferences, "screen"),
      microphone: mediaStatus(systemPreferences, "microphone"),
      camera: mediaStatus(systemPreferences, "camera"),
      automation: "on-demand",
    },
    protectedContext: [...PROTECTED_CONTEXT],
  };
}

function contextSettingsLink(kind) {
  return SETTINGS_LINKS[String(kind || "")] || "";
}

module.exports = { contextPermissionSnapshot, contextSettingsLink, PROTECTED_CONTEXT };
