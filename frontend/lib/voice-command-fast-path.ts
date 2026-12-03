// Route explicit requests only; questions ABOUT an action remain conversation.
export function isFastVoiceCommand(text: string, pendingDialogue = false): boolean {
  const value = text.trim().replace(/^(?:นีว่า|นี่ว่า|นี้ว่า|นิวา|niva)[\s,]*/i, "");
  if (/คืออะไร|หมายถึง|แปลว่า/.test(value)) return false;
  if (/^(?:(?:ช่วย|ลอง)\s*)?(?:หา|ค้นหา)\s*(?:เพลง|music|song)/i.test(value)&&!/ทำไม|วิธี|ยังไง|อย่างไร/.test(value)) return true;
  if (/^(?:(?:ช่วย|ลอง)\s*)?(?:(?:เปลี่ยน|ข้าม|ไป|เล่น)\s*(?:เป็น|ไป)?\s*)?เพลง\s*(?:ถัดไป|ต่อไป|หน้า|ก่อนหน้า|ที่แล้ว)(?=\s|นะ|จะ|จ้ะ|ให้|หน่อย|ครับ|ค่ะ|คะ|$)/.test(value)
    || /^(?:(?:เปิด|เล่น)\s*เพลง\s*(?:แล้ว|และ|ก่อน)?\s*)?(?:(?:เปลี่ยน|สลับ|ข้าม|เอา)\s*(?:เป็น|ไป)?\s*)?(?:เพลง\s*)?(?:อื่น|ใหม่)(?=\s|ให้|หน่อย|ครับ|ค่ะ|คะ|ที|$)/.test(value)
    || /^(?:next|previous|skip)\s+(?:song|track)\b/i.test(value) || /^ข้าม\s*เพลง(?=\s|ให้|หน่อย|ครับ|ค่ะ|$)/.test(value)) return true;
  if (pendingDialogue && /^(?:\d+(?:\.\d+)?|ใช่|ไม่|ยกเลิก|เสียงทั้งเครื่อง|เสียงยูทูบ)/i.test(value)) return true;
  return /^(?:(?:ช่วย|ลอง)\s*)?(?:เปิด|ปิด|หยุด|พัก|เล่น|เพิ่มเสียง|ลดเสียง|ปรับเสียง|ตั้งเสียง|ตั้ง(?:แจ้ง)?เตือน|แจ้งเตือน|เตือน|ตรวจ(?:งาน|โค้ด|\s*code)|ดู(?:งาน|โค้ด|\s*code)|ค้นหา|หยุดพูด|จบการสนทนา|ยกเลิก)/i.test(value)
    || /^(?:open|close|play|pause|stop|mute|unmute|set (?:the )?volume|remind me)\b/i.test(value);
}
