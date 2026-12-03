export const VOICE_ECHO_TAIL_MS = 500;
export const VOICE_END_PAUSE_SECONDS = 1.5;
export const VOICE_ONSET_SECONDS = 0.06;
export const VOICE_PRE_ROLL_SECONDS = 1.0;

export function voiceEndPauseSeconds(voicedSeconds: number, wakeOnly = false): number {
  return wakeOnly ? 0.65 : voicedSeconds < 4 ? 1.25 : VOICE_END_PAUSE_SECONDS;
}

export function shouldPauseAmbientCapture(commandSending: boolean, nivaSpeaking: boolean): boolean {
  // Before ASR runs, room/media audio is indistinguishable from the owner.
  // Spoken-output interruption remains available through the dedicated path.
  return commandSending && !nivaSpeaking;
}

export function canContinueVoiceTurn(pending: { at: number; voiceEpoch: number; chatEpoch: number },
  current: { now: number; voiceEpoch: number; chatEpoch: number; busy: boolean }): boolean {
  return current.busy && current.now >= pending.at && current.now - pending.at <= 2_000 &&
    current.voiceEpoch === pending.voiceEpoch && current.chatEpoch === pending.chatEpoch;
}

export function microphoneFrameMetrics(frame: Float32Array): { rms: number; peak: number } {
  if (!frame.length) return { rms: 0, peak: 0 };
  let mean = 0;
  for (const value of frame) mean += value;
  mean /= frame.length;
  let energy = 0, peak = 0;
  for (const value of frame) {
    const centered = value - mean;
    energy += centered * centered;
    peak = Math.max(peak, Math.abs(centered));
  }
  return { rms: Math.sqrt(energy / frame.length), peak };
}

export function canResumeQueuedVoice(queued: { at: number; voiceEpoch: number; chatEpoch: number },
  current: { now: number; voiceEpoch: number; chatEpoch: number; listening: boolean; guardUntil: number }): boolean {
  return current.listening && current.now >= queued.at && current.now - queued.at <= 15_000 &&
    queued.voiceEpoch === current.voiceEpoch && queued.chatEpoch === current.chatEpoch &&
    current.now >= current.guardUntil;
}

export function voiceCaptureThreshold(noiseFloor: number, recording: boolean): number {
  const floor = Number.isFinite(noiseFloor) ? Math.max(0, noiseFloor) : 0.003;
  // Capture is only a candidate gate; neural VAD/overlap still decides acceptance.
  // A past noisy interval must not permanently exclude softer speech.
  return Math.max(recording ? 0.0008 : 0.0012,
    Math.min(recording ? 0.004 : 0.006, floor * (recording ? 1.05 : 1.2)));
}

export function adaptCaptureNoiseFloor(current: number, observed: number, evidence: VoiceEvidence): number {
  if (!Number.isFinite(observed) || observed <= 0 || evidence.vad?.verified !== true ||
      evidence.vad.speech !== false || !Number.isFinite(evidence.vad.peak_probability) ||
      (evidence.vad.peak_probability ?? 1) > 0.15) return current;
  return Math.max(current, Math.min(0.05, observed));
}

export function shouldRetainVoiceReview(evidence: VoiceEvidence, candidate: VoiceRepeatCandidate | null, now: number): boolean {
  return Boolean(candidate && now >= candidate.at && now - candidate.at <= 60_000 &&
    decideVoiceSubmission(evidence, true) === "discard");
}

export function voiceFollowupDeadline(now: number, deadline: number, listening: boolean, explicitlyEngaged: boolean, windowMs: number): number {
  return listening && (explicitlyEngaged || now <= deadline) ? now + windowMs : deadline;
}

export type VoiceEvidence = {
  text: string;
  no_speech?: boolean;
  needs_confirmation?: boolean;
  confidence?: number;
  agreement?: number;
  candidates?: Array<{ provider: string; text: string }>;
  voice_decision?: "discard" | "repeat" | "accept";
  overlap?: { verified?: boolean; detected?: boolean | null; reason?: string; review_passed?: boolean };
  vad?: { verified?: boolean; speech?: boolean; speech_ms?: number; reason?: string; peak_probability?: number };
};

function normalizedVoiceIntent(text: string): string {
  return text.normalize("NFC").trim().replace(/\s+/g, " ")
    .replace(/^(?:(?:นีว่า|นี่ว่า|niva)[\s,;:!?-]*)+/i, "")
    .replace(/(?:ครับ|ค่ะ|คะ)[.!?\s]*$/i, "").trim();
}

type LowRiskVoiceIntent = "media" | "search" | "open" | "conversation";

function lowRiskVoiceIntent(text: string): LowRiskVoiceIntent | null {
  const value = normalizedVoiceIntent(text);
  if (!value || value.length < 2 || /\d/.test(value)) return null;
  // Keep confirmation for actions that can alter data, communicate externally,
  // spend money, change system state, or reverse the user's meaning.
  // `ปิด` needs the guard because it is also the final syllable of `เปิด`.
  if (/(?:ไม่|อย่า|ห้าม|หยุด|(?<!เ)ปิด|ลบ|ส่ง|โอน|ซื้อ|จ่าย|ติดตั้ง|ถอน|แก้|เขียน|พิมพ์|กรอก|บันทึก|ดาวน์โหลด|อัปโหลด|โพสต์|โทร|จอง|สมัคร|ยืนยัน|อนุมัติ|เพิ่ม|ลด|ตั้งค่า|delete|send|pay|buy|install|edit|write|type|upload|download|post|call|book|confirm)/i.test(value)) return null;
  if (/(?:เปิด|เล่น|หา|ค้นหา|เปลี่ยน|สุ่ม).{0,18}(?:เพลง|music)|(?:เพลง|music).{0,18}(?:เปิด|เล่น|หา|ค้นหา|เปลี่ยน|สุ่ม)/i.test(value)) return "media";
  if (/(?:หา|ค้นหา|ค้น|เสิร์ช|search|look\s*up|แนะนำ|ข้อมูลเกี่ยวกับ)/i.test(value)) return "search";
  if (/(?:^|\s)(?:เปิด|open)\s*(?:แอป|โปรแกรม|เว็บไซต์|เว็บ|chrome|google|youtube|vscode|code)?/i.test(value)) return "open";
  // Questions and ordinary conversation have no side effect. If decoders agree
  // that the utterance is conversation, continuing is less disruptive than a modal.
  if (!/(?:ควบคุม|สั่งงาน|command|execute|รัน|run)/i.test(value)) return "conversation";
  return null;
}

/** Continue low-risk, reversible work when decoders agree on the intent class. */
export function canAutoContinueVoiceReview(evidence: VoiceEvidence): boolean {
  if (evidence.vad?.verified !== true || evidence.vad.speech !== true || evidence.no_speech || !evidence.text.trim()) return false;
  if (evidence.overlap && (evidence.overlap.verified !== true ||
      (evidence.overlap.detected !== false && evidence.overlap.review_passed !== true))) return false;
  const candidates = [evidence.text, ...(evidence.candidates || []).map((item) => item.text)]
    .map((item) => item.trim()).filter((item, index, items) => Boolean(item) && items.indexOf(item) === index);
  // This exception exists only to settle decoder disagreement. A lone unclear
  // transcript still gets the normal second-pass review.
  if (candidates.length < 2) return false;
  const intents = candidates.map(lowRiskVoiceIntent);
  return intents[0] !== null && intents.every((intent) => intent === intents[0]);
}

export function preferredReversibleVoiceText(evidence: VoiceEvidence): string {
  const candidates = [evidence.text, ...(evidence.candidates || []).map((item) => item.text)]
    .map((item) => item.trim()).filter((item, index, items) => Boolean(item) && items.indexOf(item) === index)
    .filter((item) => lowRiskVoiceIntent(item) !== null);
  if (!candidates.length) return evidence.text.trim();
  const intent = lowRiskVoiceIntent(evidence.text);
  if (intent === "conversation") return evidence.text.trim();
  // Preserve explicit English names instead of sending their Thai phonetic approximation
  // for media, search, and open requests. Conversation keeps the primary transcript.
  return [...candidates].sort((left, right) => {
    const latin = (value: string) => (value.match(/[A-Za-z]+/g) || []).join(" ").length;
    return latin(right) - latin(left);
  })[0];
}

export function hasVerifiedSpeech(evidence: VoiceEvidence | null): boolean {
  return evidence?.vad?.verified === true && evidence.vad.speech === true && !evidence.no_speech;
}

export function shouldIgnoreUnaddressedVoice(evidence: VoiceEvidence, explicitlyAddressed: boolean, pushToTalk: boolean, mediaMayBePlaying = false): boolean {
  // An open follow-up window is not speaker identity while media is audible.
  if (mediaMayBePlaying && !explicitlyAddressed && !pushToTalk) return true;
  if (explicitlyAddressed || pushToTalk) return false;
  const text = evidence.text.trim();
  if (/^(?:ค่ะ|คะ|ครับ|อืม|ฮะ|อ่า)[.!?\s]*$/.test(text)) return true;
  // VAD detects any speaker, not the owner. Unaddressed English from a single
  // decoder must not become a hands-free command merely because it is readable.
  // Decoder agreement cannot establish that playback is the user speaking.
  // Idle hands-free speech must address NIVA, regardless of transcript language.
  return true;
}

export function shouldRequestVoiceRepeat(evidence: VoiceEvidence): boolean {
  if (canAutoContinueVoiceReview(evidence)) return false;
  return evidence.vad?.verified === true && evidence.vad.speech === true &&
    !evidence.no_speech &&
    (evidence.voice_decision !== undefined ? evidence.voice_decision === "repeat" :
      evidence.needs_confirmation === true || !evidence.text.trim() ||
      !Number.isFinite(evidence.confidence) || (evidence.confidence ?? 0) < 0.8);
}

export function decideVoiceSubmission(evidence: VoiceEvidence, autoSend: boolean): "discard" | "draft" | "send" {
  if (evidence.overlap && (evidence.overlap.verified !== true ||
      (evidence.overlap.detected !== false && evidence.overlap.review_passed !== true))) return "discard";
  if (canAutoContinueVoiceReview(evidence)) return autoSend ? "send" : "draft";
  if (evidence.voice_decision !== undefined) {
    if (evidence.voice_decision === "repeat" && canAutoContinueVoiceReview(evidence)) return autoSend ? "send" : "draft";
    if (evidence.voice_decision !== "accept" || !evidence.vad?.verified ||
        !evidence.vad.speech || evidence.no_speech || evidence.needs_confirmation || !evidence.text.trim()) return "discard";
    return autoSend ? "send" : "draft";
  }
  if (!evidence.text.trim() || evidence.no_speech || evidence.needs_confirmation ||
      !evidence.vad?.verified || !evidence.vad.speech ||
      !Number.isFinite(evidence.confidence) || (evidence.confidence ?? 0) < 0.8) return "discard";
  return autoSend ? "send" : "draft";
}

export type VoiceRepeatCandidate = { text: string; at: number };

function normalizeRepeatedVoiceCommand(text: string): string {
  let normalized = text.normalize("NFC").trim().replace(/\s+/g, " ");
  // Wake words are addressing wrappers, not part of the command payload. ASR
  // may include them on either pass, so ignore only leading/trailing wrappers.
  normalized = normalized
    .replace(/^(?:(?:นีว่า|นี่ว่า|niva)[\s,;:!?-]*)+/i, "")
    .replace(/(?:[\s,;:!?-]*(?:นีว่า|นี่ว่า|niva))+$/i, "")
    .trim();
  return normalized;
}

export function refreshVoiceRepeatCandidate(evidence: VoiceEvidence, candidate: VoiceRepeatCandidate | null,
  now: number): VoiceRepeatCandidate | null {
  if (!candidate || now < candidate.at || now - candidate.at > 60_000 || evidence.no_speech ||
      evidence.vad?.verified !== true || evidence.vad.speech !== true || evidence.voice_decision === "discard" ||
      !evidence.text.trim()) return candidate;
  if (normalizeRepeatedVoiceCommand(evidence.text) === normalizeRepeatedVoiceCommand(candidate.text)) return candidate;
  // A disagreement must never silently execute a different name/number. Make
  // the newest hearing the pending candidate and require one matching pass.
  return { text: evidence.text.trim(), at: now };
}

export function voiceReviewCommand(evidence: VoiceEvidence, candidate: VoiceRepeatCandidate | null, now: number): "confirm" | "send" | "discard" | null {
  if (!candidate || now < candidate.at || now - candidate.at > 60_000 ||
      decideVoiceSubmission(evidence, true) !== "send") return null;
  const text = evidence.text.normalize("NFC").replace(/[\s.!?,]/g, "").replace(/^(?:นีว่า|นี่ว่า)/, "").replace(/(?:ครับ|ค่ะ|คะ)$/, "");
  if (/^(?:ถูกแล้วส่งเลย|ใช่ส่งเลย|ส่งเลย|ส่งข้อความนี้)$/.test(text)) return "send";
  if (/^(?:ถูกแล้ว|ถูกต้อง|ใช่|ใช่แล้ว|ยืนยัน)$/.test(text)) return "confirm";
  if (/^(?:ทิ้งข้อความ|ยกเลิกข้อความ|ไม่ใช่ยกเลิก)$/.test(text)) return "discard";
  return null;
}

export function confirmsVoiceRepeat(evidence: VoiceEvidence, candidate: VoiceRepeatCandidate | null, now: number): boolean {
  if (evidence.overlap && (evidence.overlap.verified !== true ||
      (evidence.overlap.detected !== false && evidence.overlap.review_passed !== true))) return false;
  if (!candidate || now < candidate.at || now - candidate.at > 60_000 ||
      evidence.no_speech || evidence.vad?.verified !== true || evidence.vad.speech !== true ||
      evidence.voice_decision === "discard") return false;
  const repeated = normalizeRepeatedVoiceCommand(evidence.text);
  return Boolean(repeated) && repeated === normalizeRepeatedVoiceCommand(candidate.text);
}
