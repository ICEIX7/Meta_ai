export function extractWakeCommand(text: string) {
  const trimmed = text.trim();
  const prefix = /^(?:(?:เฮ้|สวัสดี|hey)\s*)?(?:นีว่า|นี่ว่า|นี้ว่า|หนีว่า|มีว่า|นิวา|นีวา|นี่วา|นิวะ|นีวะ|นี\s+ว่า|niva\b|neva\b)/i.exec(trimmed);
  const match = prefix || /(?:^|[\s,.;:!?])(?:นีว่า|นี่ว่า|นี้ว่า|นิวา|นีวา|นี่วา|นิวะ|นีวะ|niva|neva)(?=$|[\s,.;:!?])/i.exec(trimmed);
  if (!match) return { detected: false, command: "" };
  const remainder = `${trimmed.slice(0, match.index)} ${trimmed.slice(match.index + match[0].length)}`
    .replace(/^[\s,.;:!?-]+|[\s,.;:!?-]+$/g, "");
  const repeatedWake = /^(?:(?:นีว่า|นี่ว่า|นี้ว่า|นิวา|นีวา|นี่วา|นิวะ|นีวะ|นี\s+ว่า|niva|neva)[\s.!?,]*)+(?:(?:คะ|ค่ะ|ครับ|จ๋า|อยู่ไหม|อยู่มั้ย)[.!?\s]*)?$/i.test(remainder);
  const wakeOnly = !remainder || repeatedWake || /^(?:คะ|ค่ะ|ครับ|จ๋า|จ้ะ|เธอ|อยู่ไหม|อยู่มั้ย)[.!?\s]*$/.test(remainder);
  return { detected: true, command: wakeOnly ? "" : trimmed };
}

export function resolveWakeCommand(text: string, withinFollowup: boolean) {
  const wake = extractWakeCommand(text);
  return wake.detected ? wake.command : withinFollowup ? text.trim() : "";
}
