export function parseThaiSpokenNumber(value: string): number | null {
  value = value.replace(/\s+/g, "");
  const units: Record<string, number> = {ศูนย์:0,หนึ่ง:1,เอ็ด:1,สอง:2,ยี่:2,สาม:3,สี่:4,ห้า:5,หก:6,เจ็ด:7,แปด:8,เก้า:9};
  if (value === "หนึ่งร้อย" || value === "ร้อย") return 100;
  if (value === "สิบ") return 10;
  if (value in units) return units[value];
  const match = value.match(/^(สิบ|ยี่สิบ|สามสิบ|สี่สิบ|ห้าสิบ|หกสิบ|เจ็ดสิบ|แปดสิบ|เก้าสิบ)(.*)$/);
  if (!match) return null;
  const tens = match[1] === "สิบ" ? 10 : units[match[1].replace("สิบ", "")] * 10;
  return !match[2] ? tens : match[2] in units ? tens + units[match[2]] : null;
}

export function parseEnglishSpokenNumber(value: string): number | null {
  const normalized = value.toLowerCase().replace(/-/g," ").replace(/\s+/g," ").trim();
  if (normalized === "one hundred" || normalized === "hundred") return 100;
  const units: Record<string,number> = {zero:0,one:1,two:2,three:3,four:4,five:5,six:6,seven:7,eight:8,nine:9,ten:10,eleven:11,twelve:12,thirteen:13,fourteen:14,fifteen:15,sixteen:16,seventeen:17,eighteen:18,nineteen:19};
  if (normalized in units) return units[normalized];
  const tens: Record<string,number> = {twenty:20,thirty:30,forty:40,fifty:50,sixty:60,seventy:70,eighty:80,ninety:90};
  const words = normalized.split(" ");
  if (words.length > 2 || !(words[0] in tens)) return null;
  return !words[1] ? tens[words[0]] : words[1] in units && units[words[1]] < 10 ? tens[words[0]] + units[words[1]] : null;
}

export function volumeReplyNumber(command: string): number | null {
  const text = command.trim().toLowerCase().replace(/^(?:นีว่า|niva)\s*/i, "")
    .replace(/(?:\s*(?:%|เปอร์เซ็นต์|เปอร์เซ็น|percent))?(?:\s*(?:ครับ|ค่ะ|คะ))?$/, "").trim()
    .replace(/[๐-๙]/g, digit => String(digit.charCodeAt(0) - 0x0e50));
  const value = /^\d+(?:\.\d+)?$/.test(text) ? Number(text) : parseThaiSpokenNumber(text) ?? parseEnglishSpokenNumber(text);
  return value !== null && value >= 0 && value <= 100 ? value : null;
}
