import {volumeReplyNumber} from './spoken-number.ts';
import {stripMusicWakePrefix} from './music-request.ts';

export type PendingVolumeAdjustment = {
  direction: 'down' | 'up';
  scope?: 'youtube' | 'system';
  percent?: number;
  createdAt?: number;
};

export const VOLUME_FOLLOWUP_WINDOW_MS = 5 * 60_000;

function isVolumeDiscussion(text: string): boolean {
  return /^(?:อย่า|ไม่ต้อง|ยังไม่|ห้าม|ถ้า|สมมติ|หาก|วิธี|สอน|how\b|why\b|what if\b|do not\b|don't\b|never\b)/i.test(text)
    || /(?:ยังไง|อย่างไร|ทำไม|เพราะอะไร|เกิดจากอะไร)/.test(text);
}

export function isExplicitVolumeAdjustmentRequest(command: string): boolean {
  const text = stripMusicWakePrefix(command).toLowerCase();
  if (isVolumeDiscussion(text)) return false;
  return /(?:เสียง|volume)/i.test(text)
    && /(?:ลดเสียง|เพิ่มเสียง|เบาเสียง|หรี่เสียง|เร่งเสียง|เสียงเบา|เสียงดัง|เสียงลง|เสียงขึ้น|lower\s+(?:the\s+)?volume|decrease\s+(?:the\s+)?volume|increase\s+(?:the\s+)?volume|raise\s+(?:the\s+)?volume|volume\s+(?:down|up))/i.test(text);
}

export function parseVolumeAdjustment(command: string, allowFollowUp = false): Partial<PendingVolumeAdjustment> | null {
  const text = stripMusicWakePrefix(command).toLowerCase().replace(/\s+/g, ' ').trim();
  if (isVolumeDiscussion(text)) return null;
  const direction = /(?:ลด|เบา|หรี่|ลง|decrease|lower|quieter|\bdown\b)/i.test(text) ? 'down'
    : /(?:เพิ่ม|เร่ง|ดัง|ขึ้น|increase|raise|louder|\bup\b)/i.test(text) ? 'up' : undefined;
  const youtube = /(?:youtube|ยูทูบ|ยูทูป|เพลง|วิดีโอ|คลิป|แท็บ)/i.test(text);
  const system = /(?:ทั้งเครื่อง|คอมพิวเตอร์|คอม|ระบบ|system|computer|mac)/i.test(text);
  if (youtube && system) return null;
  const scope = youtube ? 'youtube' : system ? 'system' : undefined;
  // Only the remaining numeric reply is parsed; unrelated tasks and units
  // cannot supply a partial percentage (e.g. 130 must not become 30).
  const remainder = text
    .replace(/(?:ลด|เพิ่ม|เบา|หรี่|เร่ง|ดัง|ลง|ขึ้น|เสียง|ทั้งเครื่อง|คอมพิวเตอร์|คอม|ระบบ|ยูทูบ|ยูทูป|เพลง|วิดีโอ|คลิป|แท็บ)/g, ' ')
    .replace(/\b(?:lower|decrease|increase|raise|quieter|louder|volume|down|up|youtube|system|computer|mac|the|by)\b/g, ' ')
    .replace(/(?:\s*(?:ให้หน่อย|หน่อย|ที|ได้ไหม|ได้มั้ย|ไหม|มั้ย|นะ|please))+(?:\s*(?:ครับ|ค่ะ|คะ))?[.!?\s]*$/i, '')
    .trim();
  const percent = volumeReplyNumber(remainder);
  if (remainder && percent === null && !/^(?:ให้หน่อย|หน่อย|ที|ครับ|ค่ะ|คะ)[.!?\s]*$/.test(remainder)) return null;
  if (!allowFollowUp && !isExplicitVolumeAdjustmentRequest(text)) return null;
  if (!direction && !scope && percent === null) return null;
  return {...(direction ? {direction} : {}), ...(scope ? {scope} : {}), ...(percent !== null ? {percent} : {})};
}

export function mergeVolumeAdjustment(request: Partial<PendingVolumeAdjustment>, pending: PendingVolumeAdjustment | null, now: number): PendingVolumeAdjustment {
  const previous = pending && now - (pending.createdAt || 0) <= VOLUME_FOLLOWUP_WINDOW_MS ? pending : null;
  return {direction: request.direction || previous?.direction || 'down', scope: request.scope || previous?.scope,
    percent: request.percent ?? previous?.percent, createdAt: now};
}
