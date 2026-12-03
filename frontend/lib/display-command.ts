export function parseDisplayCommand(text:string):'sleep'|'wake'|null {
 const value=text.trim().replace(/^(?:นีว่า|นีวา|niva)\s*/i,'').replace(/^ช่วย\s*/,'').replace(/(?:(?:ให้หน่อย|หน่อย|ด้วย|นะ|ค่ะ|ครับ|[.!?])\s*)+$/,'').trim();
 if(/^(?:ปิด(?:หน้า)?จอ|ดับ(?:หน้า)?จอ|พัก(?:หน้า)?จอ)$/.test(value))return 'sleep';
 if(/^(?:เปิด(?:หน้า)?จอ|ปลุก(?:หน้า)?จอ)$/.test(value))return 'wake';
 return null;
}
