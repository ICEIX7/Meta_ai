import type { AIOSResult } from "./types.ts";

export function canExecuteVoiceAction(action: { status?: unknown; requires_approval?: unknown; [key: string]: unknown }) {
  return !["pending_approval", "blocked", "denied", "cancelled"].includes(String(action.status)) && action.requires_approval !== true;
}

export function isMedicalReferenceOnly(result: AIOSResult) {
  return result.intent?.intent==='medical_reference' && Boolean(result.actions?.length)
    && result.actions!.every(action=>action.type==='browser.navigate_to_url'&&action.input?.purpose==='medical_references');
}

export function voiceActionFeedback(result: AIOSResult, response: string) {
  if (result.error === "clarification_required" || result.verification?.status === "needs_clarification") {
    return { kind: "clarify", text: response.slice(0, 300) || "ต้องการให้นีว่าทำอะไรคะ" };
  }
  const actions = result.actions || [];
  if (actions.some(action => !canExecuteVoiceAction(action))) {
    return { kind: "approval", text: "งานนี้ต้องให้คุณยืนยันก่อนค่ะ ยังไม่ได้ดำเนินการ" };
  }
  if(isMedicalReferenceOnly(result)&&result.ok!==false&&/พบแพทย์|สัตวแพทย์|ฉุกเฉิน/.test(response)){
    const failed=result.results.some(item=>item.status==='failed');
    return {kind:'response',text:response+(failed?'\nยังเปิดหน้าแหล่งอ้างอิงไม่ได้ค่ะ':'')};
  }
  const ambiguous = result.results.find(item => item.verification?.status === "needs_clarification");
  if (ambiguous) return { kind: "clarify", text: String(ambiguous.verification?.question || "ต้องการใช้เป้าหมายไหนคะ").slice(0, 200) };
  if (result.ok === false || result.results.some(item => item.status === "failed")) {
    const musicError = actions.some(action=>action.type==='browser.navigate_to_url'&&action.input?.musicRequest||['browser.media_next','browser.media_previous'].includes(String(action.type)))
      ? result.results.find(item=>item.status==='failed'&&typeof item.error==='string')?.error : undefined;
    if(musicError) return {kind:'failed',text:musicError.slice(0,350)};
    return { kind: "failed", text: "คำสั่งนี้ยังไม่สำเร็จค่ะ ตรวจรายละเอียดข้อผิดพลาดในแชตได้เลย" };
  }
  const effects = actions.filter(action => /^(?:desktop\.(?:open|close)_app|desktop\.close_all_apps|browser\.(?:media_|navigate|open_url|click|type)|system\.volume|filesystem\.(?:write|delete)|terminal\.run|coding\.(?:write|patch|rollback)|calendar\.(?:create|update|delete)|github\.(?:commit|push))/.test(String(action.type)));
  if (!effects.length) return { kind: "response", text: response };
  const proven = result.results.filter(item => item.status === "success" && item.verification?.passed === true && item.verification.evidence_level === "action_postcondition");
  if (effects.every(action => proven.some(item => item.verification?.action === action.type)) && proven.length >= effects.length) {
    if (effects.some(action => action.type === 'browser.navigate_to_url' && action.input?.musicRequest || ['browser.media_next','browser.media_previous'].includes(String(action.type)))) {
      const music = proven.filter(item => {
        const proof=item.verification;
        return proof && ['browser.navigate_to_url','browser.media_next','browser.media_previous'].includes(String(proof.action))
          && proof.playbackStarted === true && typeof proof.musicTitle === 'string'
          && proof.musicTitle.trim() && proof.musicVideoId;
      });
      if (!music.length) return {kind:'unverified',text:'ยังยืนยันชื่อเพลงและการเล่นจากตัวเล่นไม่ได้ค่ะ'};
      return {kind:'verified',text:music.map(item => `กำลังเล่นเพลง ${String(item.verification!.musicTitle).trim().slice(0,500)} แล้วค่ะ`).join('\n')};
    }
    return { kind: "verified", text: "คำสั่งนี้ทำสำเร็จและตรวจยืนยันผลแล้วค่ะ" };
  }
  return { kind: "unverified", text: "ได้รับผลจากเครื่องมือแล้ว แต่ยังตรวจยืนยันผลสำเร็จไม่ได้ค่ะ" };
}
