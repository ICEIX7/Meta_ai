export function stripMusicWakePrefix(text:string):string {
  return text.trim().replace(/^(?:(?:(?:ไอ้\s*)?(?:นีว่า|นิวา|นี่ว่า|นี้ว่า|มีว่า|ในว่า)|niva\b|ช่วย|รบกวน|please\b)[\s,，:!?.]*)+/i,'');
}

export function isGenericMusicRequest(command:string):boolean {
  const text=stripMusicWakePrefix(command).toLowerCase();
  return /^(?:(?:เปิด|เล่น|ฟัง|หา|ค้นหา)\s*(?:เพลง|music|song)|(?:play|open|find|search(?:\s+for)?)\s+(?:some\s+)?(?:music|a song|songs?))(?:\s*(?:ให้หน่อย|หน่อย|ด้วย|ที|ค่ะ|คะ|ครับ|คับ))*\s*(?:please)?[.!?\s]*$/i.test(text);
}

export function isGenericMusicPlayback(command:string):boolean {
  return isGenericMusicRequest(command) && /^(?:เปิด|เล่น|ฟัง|play\b|open\b)/i.test(stripMusicWakePrefix(command));
}
