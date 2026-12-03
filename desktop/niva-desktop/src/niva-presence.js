const DEFAULT_TTL = {
  camera: 45_000,
  foreground: 90_000,
  interaction: 10 * 60_000,
  task: 5 * 60_000,
};

function clampConfidence(value, fallback = 0.5) {
  const number = Number(value);
  if (!Number.isFinite(number)) return fallback;
  return Math.max(0, Math.min(1, number));
}

function cleanText(value, maximum = 180) {
  return String(value || '').replace(/\s+/g, ' ').trim().slice(0, maximum);
}

class NivaPresence {
  constructor({ now = () => Date.now(), focusAfterMs = 25 * 60_000 } = {}) {
    this.now = now;
    this.focusAfterMs = focusAfterMs;
    this.signals = new Map();
    this.foregroundSince = 0;
    this.foregroundKey = '';
    this.lastSpokenAt = 0;
  }

  observe(kind, value, options = {}) {
    const observedAt = Number(options.observedAt) || this.now();
    const ttlMs = Math.max(1_000, Number(options.ttlMs) || DEFAULT_TTL[kind] || 60_000);
    const signal = {
      kind,
      value,
      source: cleanText(options.source || 'niva-runtime', 80),
      observedAt,
      expiresAt: observedAt + ttlMs,
      confidence: clampConfidence(options.confidence),
    };
    this.signals.set(kind, signal);
    return signal;
  }

  observeCamera(present, options = {}) {
    return this.observe('camera', { present: Boolean(present) }, {
      ...options,
      source: options.source || 'visible-camera-awareness',
      confidence: options.confidence ?? 0.85,
    });
  }

  observeForeground(context = {}, options = {}) {
    if (!context.available || context.redacted) return null;
    const appName = cleanText(context.appName, 100);
    const project = cleanText(context.projectEvidence?.find?.(item => item?.path || item?.url)?.path || '', 180);
    const key = `${appName}|${project}`;
    const observedAt = Number(options.observedAt) || this.now();
    if (key !== this.foregroundKey) {
      this.foregroundKey = key;
      this.foregroundSince = observedAt;
    }
    return this.observe('foreground', { appName, project, since: this.foregroundSince }, {
      ...options,
      observedAt,
      source: options.source || context.source || 'foreground-window',
      confidence: options.confidence ?? 0.8,
    });
  }

  noteInteraction(channel = 'chat', options = {}) {
    return this.observe('interaction', { channel: cleanText(channel, 40) }, {
      ...options,
      source: options.source || 'owner-interaction',
      confidence: options.confidence ?? 1,
    });
  }

  observeTask(task = {}, options = {}) {
    return this.observe('task', {
      id: cleanText(task.id, 80),
      status: cleanText(task.status, 40),
      title: cleanText(task.title, 160),
    }, {
      ...options,
      source: options.source || 'durable-task-runtime',
      confidence: options.confidence ?? 1,
    });
  }

  noteSpoken(at = this.now()) {
    this.lastSpokenAt = Number(at) || this.now();
  }

  resetCamera() {
    this.signals.delete('camera');
  }

  snapshot(policy = {}) {
    const now = Number(policy.now) || this.now();
    const active = [...this.signals.values()].filter(signal => signal.expiresAt >= now);
    const byKind = Object.fromEntries(active.map(signal => [signal.kind, signal]));
    const cameraPresent = byKind.camera?.value?.present;
    const taskRunning = ['running', 'waiting', 'verifying'].includes(byKind.task?.value?.status);
    const focusedForMs = byKind.foreground ? Math.max(0, now - Number(byKind.foreground.value.since || now)) : 0;

    let mode = 'unknown';
    if (cameraPresent === false) mode = 'away';
    else if (taskRunning || policy.assistantBusy) mode = 'busy';
    else if (byKind.foreground && focusedForMs >= this.focusAfterMs) mode = 'focused';
    else if (cameraPresent === true || byKind.foreground || byKind.interaction) mode = 'available';
    else if (policy.contextAwareness === false) mode = 'private';

    let suppressionReason = null;
    if (policy.backgroundEnabled === false) suppressionReason = 'background_assistant_disabled';
    else if (policy.speechMuted === true) suppressionReason = 'speech_muted';
    else if (policy.doNotDisturb === true) suppressionReason = 'do_not_disturb';
    else if (policy.assistantBusy === true) suppressionReason = 'assistant_busy';
    else if (mode === 'away') suppressionReason = 'owner_away';
    else if (now - this.lastSpokenAt < (Number(policy.minimumSpeechGapMs) || 5 * 60_000)) suppressionReason = 'recently_spoke';

    const observations = active.map(signal => ({
      kind: signal.kind,
      source: signal.source,
      observedAt: new Date(signal.observedAt).toISOString(),
      ageMs: Math.max(0, now - signal.observedAt),
      confidence: signal.confidence,
      value: signal.value,
    }));
    const inferences = [];
    if (mode === 'focused') inferences.push({ claim: 'ผู้ใช้อาจกำลังจดจ่อกับงานหน้าเครื่อง', basis: ['foreground'], certainty: 'medium' });
    if (mode === 'away') inferences.push({ claim: 'กล้องที่เปิดใช้งานอยู่ตรวจไม่พบผู้ใช้', basis: ['camera'], certainty: 'medium' });
    if (mode === 'busy') inferences.push({ claim: 'NIVA หรืองานที่ติดตามอยู่กำลังทำงาน', basis: taskRunning ? ['task'] : [], certainty: 'high' });

    return {
      feature: 'NIVA Presence',
      observedAt: new Date(now).toISOString(),
      mode,
      confidence: active.length ? Math.max(...active.map(signal => signal.confidence)) : 0,
      attention: {
        canSpeak: suppressionReason === null,
        suppressionReason,
        focusedForMs,
      },
      receipt: {
        observations,
        inferences,
        rawCameraStored: false,
        rawMicrophoneStored: false,
        limitation: 'สถานะนี้สรุปจากสัญญาณที่เปิดใช้และยังไม่หมดอายุ ไม่ใช่การอ่านใจหรือการรับรู้ทุกสิ่งในห้อง',
      },
    };
  }
}

module.exports = { NivaPresence, DEFAULT_TTL };
