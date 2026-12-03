import { inventoryIsFresh, type ContextInventory } from './context-inventory.ts';

export type InventoryQuestion = {kind:'apps'|'tabs';browser?:string};

export function parseInventoryQuestion(command:string):InventoryQuestion|null {
  const text=command.normalize('NFC').trim();
  const asking=/(?:อะไร|ไหน)\s*(?:(?:เอา|ค้าง)?ไว้\s*)?(?:บ้าง|อยู่)|เปิดอยู่บ้าง|รายชื่อ|รายการ|\b(?:list|show|which|what)\b/i.test(text)
    || (/ที่เปิดอยู่|เปิดอยู่/.test(text)&&/ดู|เช็ค|เช็ก|ตรวจสอบ|แสดง/.test(text))
    || (/ทั้งหมด|ทุก(?:แอป|โปรแกรม|แท็บ)|\ball\b/i.test(text)&&/ดู|เช็ค|เช็ก|ตรวจสอบ|แสดง|กำลังเปิด|เปิดอยู่|ที่เปิด|\brunning\b/i.test(text));
  if(!asking||/ไม่ต้อง|อย่า|ห้าม|(?<!เ)ปิด|ลบ|ย้าย|\b(?:don't|do not|close|delete|move)\b/i.test(text))return null;
  const kind=/แท็บ|แทป|\btabs?\b/i.test(text)?'tabs':/โปรแกรม|แอป|แอพ|\b(?:apps?|programs?|applications?)\b/i.test(text)?'apps':null;
  if(!kind)return null;
  // Inventory questions are observations, never an open/launch command.
  const browser=/\bchrome\b|โครม|โคม/i.test(text)?'Google Chrome':/\bedge\b|เอดจ์/i.test(text)?'Microsoft Edge':/\bbrave\b|เบรฟ/i.test(text)?'Brave Browser':/\bsafari\b|ซาฟารี/i.test(text)?'Safari':/\bfirefox\b|ไฟร์ฟอกซ์/i.test(text)?'Firefox':undefined;
  return {kind,...(kind==='tabs'&&browser?{browser}:{})};
}

export function inventoryAnswer(query:InventoryQuestion,inventory:ContextInventory|undefined,now=Date.now()):string {
  if(!inventoryIsFresh(inventory,now))return 'ยังอ่านรายการปัจจุบันจากเครื่องไม่ได้ค่ะ จึงยังบอกไม่ได้ว่าเปิดอะไรอยู่ ลองตรวจสิทธิ์การเข้าถึงข้อมูลแอปของ NIVA';
  if(query.kind==='apps'){
    const names=[...new Set((inventory!.applications||[]).map(app=>app.appName).filter(Boolean))];
    if(!names.length)return 'อ่านข้อมูลได้ แต่ยังไม่พบรายชื่อแอปที่เปิดอยู่ในส่วนที่อนุญาตให้ดูค่ะ ไม่ได้หมายความว่าไม่มีโปรแกรมเปิดอยู่';
    return `แอปที่ตรวจพบว่าเปิดอยู่ ${names.length} แอปค่ะ\n${names.slice(0,30).map((name,i)=>`${i+1}. ${name}`).join('\n')}`
      +(names.length>30?`\nและอีก ${names.length-30} แอป`: '')
      +(inventory!.applicationsComplete!==true?'\nรายการนี้อาจยังไม่ครบทุกแอปค่ะ':'');
  }
  const tabs=(inventory!.tabs||[]).filter(tab=>!query.browser||tab.browser===query.browser);
  const browsers=query.browser?[query.browser]:(inventory!.applications||[]).map(app=>app.appName).filter(name=>/chrome|edge|brave|safari|firefox|opera|vivaldi|^arc$/i.test(name));
  const incomplete=browsers.some(name=>!inventory!.tabsComplete?.includes(name));
  if(!tabs.length)return `ยังไม่พบชื่อแท็บ${query.browser?`ใน ${query.browser}`:''}ในส่วนที่อ่านได้ค่ะ${incomplete?' ยังอ่านรายการแท็บไม่ครบ อาจขาดสิทธิ์หรือเบราว์เซอร์นี้ยังไม่รองรับการอ่านแท็บ':''} ไม่ได้หมายความว่าไม่มีแท็บเปิดอยู่`;
  return `แท็บปกติที่อ่านได้${query.browser?`ใน ${query.browser}`:''} ${tabs.length} แท็บค่ะ\n`
    +tabs.slice(0,20).map((tab,i)=>`${i+1}. ${tab.title?.trim()||'(แท็บไม่มีชื่อ)'}${query.browser?'':` · ${tab.browser}`}`).join('\n')
    +(tabs.length>20?`\nและอีก ${tabs.length-20} แท็บ`:'')
    +(incomplete?'\nยังอ่านไม่ครบทุกเบราว์เซอร์ค่ะ':'')
    +'\nไม่รวมแท็บส่วนตัวหรือข้อมูลที่ถูกปกป้องค่ะ';
}
