export type VoiceEvidence = {
  text: string;
  no_speech?: boolean;
  needs_confirmation?: boolean;
  confidence?: number;
  voice_decision?: "discard" | "repeat" | "accept";
  vad?: { verified?: boolean; speech?: boolean; speech_ms?: number; reason?: string };
};

export function shouldRequestVoiceRepeat(evidence: VoiceEvidence): boolean {
  return evidence.vad?.verified === true && evidence.vad.speech === true &&
    !evidence.no_speech &&
    (evidence.voice_decision !== undefined ? evidence.voice_decision === "repeat" :
      evidence.needs_confirmation === true || !evidence.text.trim() ||
      !Number.isFinite(evidence.confidence) || (evidence.confidence ?? 0) < 0.8);
}

export function decideVoiceSubmission(evidence: VoiceEvidence, autoSend: boolean): "discard" | "draft" | "send" {
  if (evidence.voice_decision !== undefined) {
    if (evidence.voice_decision !== "accept" || !evidence.vad?.verified ||
        !evidence.vad.speech || evidence.no_speech || evidence.needs_confirmation || !evidence.text.trim()) return "discard";
    return autoSend ? "send" : "draft";
  }
  if (!evidence.text.trim() || evidence.no_speech || evidence.needs_confirmation ||
      !evidence.vad?.verified || !evidence.vad.speech ||
      !Number.isFinite(evidence.confidence) || (evidence.confidence ?? 0) < 0.8) return "discard";
  return autoSend ? "send" : "draft";
}
