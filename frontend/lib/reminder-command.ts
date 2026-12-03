import { parseThaiSpokenNumber, parseEnglishSpokenNumber } from "./spoken-number.ts";

type ParsedTime = { dueAt: number | null; span?: string; invalid?: boolean };
type PendingReminder = { message?: string; dueAt?: number };
const numberWord = "(?:\\d+(?:\\.\\d+)?|ครึ่ง|(?:ศูนย์|หนึ่ง|สอง|สาม|สี่|ห้า|หก|เจ็ด|แปด|เก้า|สิบ|เอ็ด|ยี่|ร้อย)+|(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty)(?:[ -](?:one|two|three|four|five|six|seven|eight|nine))?)";
const trigger = /ตั้ง\s*(?:เวลา\s*)?(?:แจ้ง\s*เตือน|เตือน)|ตั้ง\s*(?:เวลา|นาฬิกา(?:ปลุก)?|ปลุก)|ช่วย\s*เตือน|แจ้ง\s*เตือน|เตือน(?:ฉัน|ผม)?|\bremind me\b|\bset (?:a )?(?:reminder|timer|alarm)\b/i;

function normalized(text: string): string {
  return text.normalize("NFC").replace(/[๐-๙]/g, digit => String(digit.charCodeAt(0) - 0x0e50))
    .replace(/^(?:(?:นีว่า|นี่ว่า|นิวา|niva|ช่วย|รบกวน|please)\s*)+/i, "")
    .replace(/^ตั้ง\s*แจ้ง\s*(?:เกิน|เติน)(?=\s|ตอน|เวลา|ให้|อีก|เรื่อง|หัวข้อ|$)/, "ตั้งแจ้งเตือน")
    .replace(/\s+/g, " ").trim();
}

function number(value: string): number | null {
  if (value === "ครึ่ง") return 0.5;
  if (/^\d+(?:\.\d+)?$/.test(value)) return Number(value);
  return parseThaiSpokenNumber(value) ?? parseEnglishSpokenNumber(value);
}

function clockTime(hour: number, minute: number, text: string, now: number): number | null {
  if (!Number.isInteger(hour) || hour < 0 || hour > 23 || !Number.isInteger(minute) || minute < 0 || minute > 59) return null;
  // Work in Bangkok calendar days even when the computer uses another zone.
  const bangkok = new Date(now + 7 * 3600000);
  const days = /มะรืน|day after tomorrow/i.test(text) ? 2 : /พรุ่งนี้|tomorrow/i.test(text) ? 1 : 0;
  let due = Date.UTC(bangkok.getUTCFullYear(), bangkok.getUTCMonth(), bangkok.getUTCDate() + days, hour - 7, minute);
  if (due <= now && !days) {
    if (/วันนี้|today/i.test(text)) return null;
    due += 86400000;
  }
  return due;
}

function readTime(text: string, now: number): ParsedTime {
  if (/ทุกวัน|ทุกสัปดาห์|every day|daily|weekly|วัน(?:จันทร์|อังคาร|พุธ|พฤหัส|ศุกร์|เสาร์|อาทิตย์)|วันที่\s*\d/i.test(text)) return { dueAt: null, invalid: true };
  const relative = text.match(new RegExp(`(?:อีก|\\bin)\\s*(${numberWord})\\s*(ชั่วโมง|ชม\\.?|นาที|วินาที|hours?|minutes?|seconds?)(?:\\s*(?:กับ|and)?\\s*(${numberWord})\\s*(นาที|วินาที|minutes?|seconds?))?`, "i"))
    ?? (/ตั้ง\s*เวลา|\bset (?:a )?timer\b/i.test(text) ? text.match(new RegExp(`(${numberWord})\\s*(นาที|ชั่วโมง|วินาที|minutes?|hours?|seconds?)`, "i")) : null);
  if (relative) {
    const scale = (unit: string) => /^(?:ชั่วโมง|ชม\.?|hours?)$/i.test(unit) ? 3600000 : /^(?:นาที|minutes?)$/i.test(unit) ? 60000 : 1000;
    const first = number(relative[1]), second = relative[3] ? number(relative[3]) : 0;
    const duration = first === null || second === null ? NaN : first * scale(relative[2]) + second * (relative[4] ? scale(relative[4]) : 0);
    return { dueAt: Number.isFinite(duration) && duration > 0 && duration <= 366 * 86400000 ? now + duration : null, span: relative[0], invalid: !(duration > 0) };
  }

  const numeric = text.match(/(?:^|[^\d])(\d{1,2})(?::|\.)(\d{2})\s*(am|pm)?\b/i);
  if (numeric) {
    let hour = Number(numeric[1]);
    if (numeric[3] && (hour < 1 || hour > 12)) return { dueAt: null, invalid: true, span: numeric[0] };
    if (numeric[3]) hour = hour % 12 + (/pm/i.test(numeric[3]) ? 12 : 0);
    const dueAt = clockTime(hour, Number(numeric[2]), text, now);
    // Do not remove a nonnumeric prefix consumed by the boundary assertion.
    const span = numeric[0].replace(/^[^\d]/, "");
    return { dueAt, span, invalid: dueAt === null };
  }
  const meridiem = text.match(/\b(\d{1,2})\s*(am|pm)\b/i);
  if (meridiem) {
    const hour = Number(meridiem[1]);
    const dueAt = hour >= 1 && hour <= 12 ? clockTime(hour % 12 + (/pm/i.test(meridiem[2]) ? 12 : 0), 0, text, now) : null;
    return { dueAt, span: meridiem[0], invalid: dueAt === null };
  }
  const spokenDecimal = text.match(new RegExp(`(${numberWord})\\s*จุด\\s*(${numberWord})`, "i"));
  if (spokenDecimal) {
    const hour = number(spokenDecimal[1]);
    let minute = number(spokenDecimal[2]);
    if (minute === null) {
      const digits: Record<string, string> = { ศูนย์: "0", หนึ่ง: "1", สอง: "2", สาม: "3", สี่: "4", ห้า: "5", หก: "6", เจ็ด: "7", แปด: "8", เก้า: "9" };
      const tokens = spokenDecimal[2].match(/ศูนย์|หนึ่ง|สอง|สาม|สี่|ห้า|หก|เจ็ด|แปด|เก้า/g);
      if (tokens && tokens.length <= 2 && tokens.join("") === spokenDecimal[2]) minute = Number(tokens.map(token => digits[token]).join(""));
    }
    const dueAt = hour === null || minute === null ? null : clockTime(hour, minute, text, now);
    return { dueAt, span: spokenDecimal[0], invalid: dueAt === null };
  }
  const midnight = text.match(/เที่ยง(?:คืน|วัน)?(?:\s*ครึ่ง)?/);
  const colloquial = text.match(new RegExp(`(ตี|บ่าย)\\s*(${numberWord})(?:\\s*(ครึ่ง|${numberWord}\\s*นาที))?`, "i"));
  const thaiClock = text.match(new RegExp(`(${numberWord})\\s*(โมง(?:เช้า|เย็น)?|นาฬิกา|ทุ่ม)(?:\\s*(ครึ่ง|${numberWord}\\s*นาที))?`, "i"));
  if (midnight || colloquial || thaiClock) {
    let hour: number | null = midnight ? (/คืน/.test(midnight[0]) ? 0 : 12) : number(colloquial ? colloquial[2] : thaiClock![1]);
    const period = colloquial?.[1] || thaiClock?.[2] || "";
    const minutes = midnight?.[0].includes("ครึ่ง") ? "ครึ่ง" : colloquial?.[3] || thaiClock?.[3];
    const minute = minutes === "ครึ่ง" ? 30 : minutes ? number(minutes.replace(/\s*นาที$/, "")) : 0;
    if (hour !== null) {
      if (period === "ทุ่ม") hour = hour >= 1 && hour <= 5 ? hour + 18 : NaN;
      else if (period === "บ่าย") hour = hour >= 1 && hour <= 5 ? hour + 12 : NaN;
      else if (period.includes("เย็น") && hour < 12) hour += 12;
      else if (period === "ตี" && (hour < 1 || hour > 5)) hour = NaN;
    }
    const dueAt = hour === null || minute === null ? null : clockTime(hour, minute, text, now);
    return { dueAt, span: (midnight || colloquial || thaiClock)![0], invalid: dueAt === null };
  }
  return { dueAt: null };
}

export function parseReminderFollowUpTime(text: string, now = Date.now()): number | null {
  return readTime(normalized(text), now).dueAt;
}

export function meaningfulReminderMessage(text: string, now = Date.now()): string | null {
  let value = normalized(text);
  const time = readTime(value, now);
  if (time.span) {
    const index = value.indexOf(time.span);
    value = value.slice(0, index).replace(/(?:เวลา|ตอน|\bat)\s*$/i, " ") + " " + value.slice(index + time.span.length);
  }
  value = value.replace(trigger, " ")
    .replace(/\b(?:day after tomorrow|tomorrow|today)\b|มะรืน(?:นี้)?|พรุ่งนี้|วันนี้/gi, " ")
    .replace(/^(?:\s*(?:ตั้ง|ให้|ว่า|เรื่อง|หัวข้อ|ฉัน|ผม|อีก|to\b|at\b|in\b))+/i, "")
    .replace(/(?:\s*(?:ให้หน่อย|หน่อย|ด้วย|นะ|ค่ะ|ครับ|คะ|please|ที))+[.!?]*$/i, "")
    .replace(/\s+/g, " ").trim();
  return value || null;
}

export function parseIncompleteReminderCommand(text: string, now = Date.now()): PendingReminder | null {
  const value = normalized(text);
  if(isReminderStatusQuestion(value))return null;
  if (/^(?:ไม่ต้อง|อย่า|ยกเลิก|cancel|don't)\s*/i.test(value) || !trigger.test(value)) return null;
  // A question about the feature is not permission to create a reminder.
  if (/^(?:มี|สามารถ|ทำไม|วิธี|สอน)|^how\b|ตั้ง.*(?:ได้ไหม|ยังไง)|เตือน.*(?:ทำงานยังไง|คืออะไร)/i.test(value)) return null;
  const dueAt=parseReminderFollowUpTime(value, now)||undefined;
  const message=meaningfulReminderMessage(value, now)||undefined;
  return {message:message|| (dueAt&&/ตั้ง\s*(?:แจ้งเตือน|นาฬิกา|ปลุก|เวลา)|\bset (?:a )?(?:alarm|timer)/i.test(value)?'แจ้งเตือนตามเวลา':undefined),dueAt};
}

export function isReminderStatusQuestion(text:string):boolean {
  const value=normalized(text);
  return /^(?:ตอนนี้|แล้ว)?\s*(?:ตั้ง|บันทึก).*(?:นาฬิกา|ปลุก|แจ้งเตือน|เตือน).*(?:หรือยัง|รึยัง|แล้วไหม|ไว้ไหม|แล้วหรือยัง)[?？\s]*$/.test(value)
    || /^(?:ดู|ขอดู|รายการ|มี)(?:รายการ)?(?:แจ้งเตือน|นาฬิกาปลุก|เตือน)(?:อะไรบ้าง|บ้าง|ไว้ไหม|ที่ตั้งไว้)?[?？\s]*$/.test(value);
}

type SavedReminder={id:string;message:string;dueAt:number;status:string;verified?:boolean;speechStatus?:string};
export async function createVerifiedReminder(bridge:{createReminder?:(payload:{message:string;dueAt:number})=>Promise<SavedReminder>;listReminders?:()=>Promise<SavedReminder[]>}|undefined,payload:{message:string;dueAt:number}) {
  if(!bridge?.createReminder||!bridge.listReminders)throw new Error('ตั้งแจ้งเตือนจริงได้ในแอป NIVA บนเครื่องค่ะ ตอนนี้ยังไม่ได้บันทึก');
  const created=await bridge.createReminder(payload);
  const saved=(await bridge.listReminders()).find(item=>item.id===created?.id);
  if(!saved||saved.message!==payload.message||saved.dueAt!==payload.dueAt||!['pending','notified','completed'].includes(saved.status))throw new Error('ยังยืนยันรายการแจ้งเตือนที่บันทึกไม่ได้ค่ะ ลองตรวจรายการก่อน ไม่ตั้งซ้ำอัตโนมัติ');
  return saved;
}

export function parseReminderCommand(text: string, now = Date.now()): { message: string; dueAt: number } | null {
  const request = parseIncompleteReminderCommand(text, now);
  if (!request?.message || !request.dueAt || /ทุกวัน|ทุกสัปดาห์|every day|daily|weekly/i.test(text)) return null;
  return { message: request.message, dueAt: request.dueAt };
}
