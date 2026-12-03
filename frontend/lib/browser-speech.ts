export function speakAssistantReply(text: string, enabled: boolean, onComplete = () => {}, isCurrent = () => true) {
  if (!enabled || typeof window === "undefined" || !("speechSynthesis" in window)) {
    onComplete();
    return;
  }

  const cleanText = humanizeSpeechText(text).slice(0, 3000);

  if (!cleanText.trim()) {
    onComplete();
    return;
  }

  window.speechSynthesis.cancel();
  const lang = /[\u0E00-\u0E7F]/.test(cleanText) ? "th-TH" : "en-US";
  const chunks = splitSpeechIntoChunks(cleanText);
  const voices = window.speechSynthesis.getVoices();
  const voice = pickNaturalVoice(voices, lang);
  if (!voice) throw new Error("ยังไม่พบเสียงอ่านในเครื่องสำหรับภาษานี้ค่ะ กรุณาเปิดใช้เสียงไทยในระบบ");
  speakChunksSequentially(chunks, lang, voice, onComplete, isCurrent);
}

function speakChunksSequentially(
  chunks: string[],
  lang: string,
  voice: SpeechSynthesisVoice | null,
  onComplete: () => void,
  isCurrent: () => boolean,
) {
  if (!isCurrent()) return;
  const [chunk, ...rest] = chunks;
  if (!chunk) {
    onComplete();
    return;
  }

  const utterance = new SpeechSynthesisUtterance(chunk);
  utterance.lang = lang;
  utterance.rate = 0.95;
  utterance.pitch = 1;
  utterance.volume = 1;
  if (voice) {
    utterance.voice = voice;
  }

  utterance.onend = () => {
    window.setTimeout(() => speakChunksSequentially(rest, lang, voice, onComplete, isCurrent), speechPauseFor(chunk));
  };
  utterance.onerror = () => { if (isCurrent()) onComplete(); };

  try { window.speechSynthesis.speak(utterance); }
  catch { if (isCurrent()) onComplete(); }
}

export function humanizeSpeechText(text: string) {
  return normalizeThaiNumericSpeech(text)
    .replace(/```[\s\S]*?```/g, "ส่งโค้ดไว้ให้แล้ว")
    .replace(/`([^`]+)`/g, "$1")
    .replace(/https?:\/\/\S+/g, "ลิงก์นี้")
    .replace(/\*\*([^*]+)\*\*/g, "$1")
    .replace(/[*_~>#-]+/g, " ")
    .replace(/[\u{1F000}-\u{1FAFF}\u{2600}-\u{27BF}\u{FE0F}]/gu, "")
    .replace(/[\u200D\u20E3]/g, "")
    .replace(/^[\s*-]+/gm, "")
    .replace(/\n+/g, ". ")
    .replace(/\s*[:：]\s*/g, ", ")
    .replace(/\bNIVA\b/g, "นีว่า")
    .replace(/\bAI-OS\b/g, "เอไอโอเอส")
    .replace(/\bAPI\b/g, "เอพีไอ")
    .replace(/\bURL\b/g, "ยูอาร์แอล")
    .replace(/\bLLM\b/g, "แอลแอลเอ็ม")
    .replace(/([ก-๙])(?:\s+\1){2,}/g, "$1")
    .replace(/([ก-๙])\1{2,}/g, "$1")
    .replace(/(โอ้ย|โอย|ว้าว|เย่|เฮ้ย|อ้าว|เอ้า)[ยวเ้๊๋์ๆ\s]{2,}/gi, "$1 ")
    .replace(/([!?！？]){2,}/g, "$1")
    .replace(/…+/g, ". ")
    .replace(/([.!?。！？])\s*/g, "$1 ")
    .replace(/\s+/g, " ")
    .trim();
}

const THAI_MONTHS = [
  "", "มกราคม", "กุมภาพันธ์", "มีนาคม", "เมษายน", "พฤษภาคม", "มิถุนายน",
  "กรกฎาคม", "สิงหาคม", "กันยายน", "ตุลาคม", "พฤศจิกายน", "ธันวาคม",
];

/** Convert numeric dates and times into deterministic Thai speech before TTS.
 *  This is deliberately context-scoped: arbitrary IDs, phone numbers and codes
 *  remain digits instead of being silently reinterpreted as dates or quantities.
 */
export function normalizeThaiNumericSpeech(value: string) {
  return value
    .replace(/(?:วันที่\s*)?(\d{1,2})[\/-](\d{1,2})[\/-](\d{4})(?!\d)/g, (source, day, month, year) => {
      const d = Number(day), m = Number(month), y = Number(year);
      if (d < 1 || d > 31 || m < 1 || m > 12) return source;
      return `วันที่ ${thaiCardinal(d)} เดือน ${THAI_MONTHS[m]} ปี ${thaiCardinal(y)}`;
    })
    .replace(/(?:วันที่\s*)?(\d{4})-(\d{1,2})-(\d{1,2})(?!\d)/g, (source, year, month, day) => {
      const d = Number(day), m = Number(month), y = Number(year);
      if (d < 1 || d > 31 || m < 1 || m > 12) return source;
      return `วันที่ ${thaiCardinal(d)} เดือน ${THAI_MONTHS[m]} ปี ${thaiCardinal(y)}`;
    })
    .replace(/\b(\d{1,2}):(\d{2})(?::(\d{2}))?\s*(?:น\.)?/g, (source, hour, minute, second) => {
      const h = Number(hour), m = Number(minute), s = second === undefined ? null : Number(second);
      if (h > 23 || m > 59 || (s !== null && s > 59)) return source;
      let spoken = `${thaiCardinal(h)} นาฬิกา`;
      if (m) spoken += ` ${thaiCardinal(m)} นาที`;
      else spoken += " ตรง";
      if (s) spoken += ` ${thaiCardinal(s)} วินาที`;
      return spoken;
    })
    .replace(/(พ\.?ศ\.?|ค\.?ศ\.?)\s*(\d{4})(?!\d)/gi, (_source, era, year) => `${era} ${thaiCardinal(Number(year))}`)
    .replace(/(\d+(?:\.\d+)?)\s*(%|เปอร์เซ็นต์|เปอร์เซ็น)(?![ก-๙])/g, (_source, number, unit) =>
      `${thaiDecimal(number)} ${unit === "%" ? "เปอร์เซ็นต์" : unit}`)
    .replace(/(\d+)\s*(บาท|ครั้ง|วัน|เดือน|ปี|ชั่วโมง|นาที|วินาที)(?![ก-๙])/g, (_source, number, unit) =>
      `${thaiCardinal(Number(number))} ${unit}`);
}

function thaiDecimal(value: string) {
  const [whole, fraction] = value.split(".");
  if (!fraction) return thaiCardinal(Number(whole));
  return `${thaiCardinal(Number(whole))} จุด ${[...fraction].map(digit => thaiDigit(Number(digit))).join(" ")}`;
}

function thaiDigit(value: number) {
  return ["ศูนย์", "หนึ่ง", "สอง", "สาม", "สี่", "ห้า", "หก", "เจ็ด", "แปด", "เก้า"][value] || "ศูนย์";
}

function thaiCardinal(value: number): string {
  if (!Number.isSafeInteger(value) || value < 0) return String(value);
  if (value === 0) return "ศูนย์";
  if (value >= 1_000_000) {
    const millions = Math.floor(value / 1_000_000), rest = value % 1_000_000;
    return `${thaiCardinal(millions)} ล้าน${rest ? thaiCardinal(rest) : ""}`;
  }
  const digits = ["", "หนึ่ง", "สอง", "สาม", "สี่", "ห้า", "หก", "เจ็ด", "แปด", "เก้า"];
  const places = ["", "สิบ", "ร้อย", "พัน", "หมื่น", "แสน"];
  const chars = String(value).split("").map(Number);
  return chars.map((digit, index) => {
    if (!digit) return "";
    const place = chars.length - index - 1;
    if (place === 1 && digit === 1) return "สิบ";
    if (place === 1 && digit === 2) return "ยี่สิบ";
    if (place === 0 && digit === 1 && chars.length > 1) return "เอ็ด";
    return `${digits[digit]}${places[place]}`;
  }).join("");
}

function speechPauseFor(chunk: string) {
  if (/[!?！？]$/.test(chunk.trim())) {
    return 180;
  }
  if (/[.。]$/.test(chunk.trim())) {
    return 130;
  }
  return 80;
}

function splitSpeechIntoChunks(text: string) {
  const sentences = text
    .replace(/\s+/g, " ")
    .split(/(?<=[.!?。！？])\s+|(?<=ครับ|ค่ะ|นะคะ|นะ|เลย|แล้ว|จ้า)\s+/)
    .map((item) => item.trim())
    .filter(Boolean);

  const chunks: string[] = [];
  let current = "";
  for (const sentence of sentences) {
    if (`${current} ${sentence}`.trim().length > 135 && current) {
      chunks.push(current);
      current = sentence;
    } else {
      current = `${current} ${sentence}`.trim();
    }
  }
  if (current) {
    chunks.push(current);
  }
  return chunks.length > 0 ? chunks : [text];
}

function pickNaturalVoice(voices: SpeechSynthesisVoice[], lang: string) {
  const language = lang.slice(0, 2).toLowerCase();
  const sameLang = voices.filter((voice) => voice.localService && voice.lang.toLowerCase().startsWith(language));
  const ranked = [
    /(kanya|narisa|female|woman|samantha|victoria|zira|susan|google.*female)/i,
    /(premium|enhanced|natural).*(kanya|narisa|female|woman|thai|ไทย|th)/i,
    /google.*(ไทย|thai|th)/i,
    /(apple|siri).*(ไทย|thai|th)/i,
    /(kanya|narisa|premium|natural|enhanced)/i,
    /google|apple|siri|premium|natural/i,
  ];

  for (const pattern of ranked) {
    const match = sameLang.find((voice) => pattern.test(`${voice.name} ${voice.lang}`));
    if (match) {
      return match;
    }
  }

  return sameLang[0] || null;
}
