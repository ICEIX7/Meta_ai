export function isLoopbackInput(label: string) {
  return /blackhole|soundflower|loopback|stereo\s*mix|what\s*u\s*hear|system\s*audio|system capture|screen capture|vb[- ]?cable|monitor of|aggregate device|multi-output/i.test(label);
}

export function preferredMicrophoneDevice(devices: Array<Pick<MediaDeviceInfo, "deviceId" | "kind" | "label">>) {
  const inputs = devices.filter((device) => device.kind === "audioinput" && !isLoopbackInput(device.label));
  if (!inputs.length) return null;
  const physical = inputs.find((device) => /macbook.*microphone|built[- ]?in.*microphone|internal microphone|ไมโครโฟน.*macbook/i.test(device.label));
  return physical || inputs.find((device) => /microphone|mic|ไมโครโฟน/i.test(device.label)) || inputs[0];
}

export async function protectMicrophoneInput(track: MediaStreamTrack) {
  if (isLoopbackInput(track.label)) {
    track.stop();
    throw new Error("เลือกไมโครโฟนจริงในระบบแทนช่องรับเสียงเครื่อง เช่น BlackHole หรือ Loopback ค่ะ");
  }
  // New Chromium builds can reference all system playback, not only WebRTC audio.
  // Older builds reject this mode; retain ordinary AEC as the safe fallback.
  try {
    await track.applyConstraints({ echoCancellation: { exact: "all" } } as unknown as MediaTrackConstraints);
  } catch {
    await track.applyConstraints({ echoCancellation: true }).catch(() => undefined);
  }
  const settings = track.getSettings?.() || {};
  return { echoCancellationReported: settings.echoCancellation === true || String(settings.echoCancellation) === 'all',
    noiseSuppressionReported: settings.noiseSuppression === true,
    automaticGainReported: settings.autoGainControl === true,
    acousticVerification: 'not_tested' as const };
}
