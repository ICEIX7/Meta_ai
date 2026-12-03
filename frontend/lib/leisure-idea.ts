export function isLeisureIdeaRequest(command:string):boolean {
  const text=command.trim().replace(/^(?:(?:นีว่า|นี่ว่า|นี้ว่า|นิวา|niva|ช่วย|รบกวน|please)[\s,]*)+/i,'');
  if(/ค้นหา|เสิร์ช|\b(?:search|look up)\b|(?:ใน|บน|จาก|ทาง|\bon\b)\s*(?:google|กูเกิล|เว็บ|เว็บไซต์|youtube|ยูทูป|steam|สตีม)|ลบ|ส่ง|โอน|ซื้อ|ติดตั้ง|ตั้งเตือน|รัน|(?:แล้ว|จากนั้น|ช่วย)\s*(?:เปิด|ปิด|ทำ)/i.test(text))return false;
  return /^หา\s*อะไร\s*(?:เล่น|ทำ|ดู|ฟัง|กิน|อ่าน|สนุก)|^find\s+(?:something|anything)\s+(?:fun|to\s+(?:do|play|watch))\b/i.test(text);
}
