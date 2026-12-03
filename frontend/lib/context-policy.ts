export function isProjectRequest(command: string): boolean {
  return /โค้ด|โค๊ด|โปรเจ[คก]|ฟังก์ชัน|ฟังก์ชั่น|คอมไพล์|ดีบั[ก๊]|\b(?:code|project|function|debug|refactor|implement|build|test|bug|commit|diff)\b/i.test(command);
}

export function referencesCurrentContext(command: string): boolean {
  return /อันนี้|ตรงนี้|ส่วนนี้|ที่เปิด|กำลังทำ|ทำต่อ|ช่วยตรวจ|ตรวจให้|ช่วยดู|(?:ดู|ตรวจ)งาน|อธิบายให้|\b(?:this|current|continue)\b/i.test(command);
}

export function isContentInterpretation(command: string): boolean {
  return /สื่อถึง|สื่ออะไร|หมายความ|ความหมาย|เกี่ยวกับอะไร|เล่าเรื่องอะไร|เนื้อหา.*(?:อะไร|ยังไง|อย่างไร)|แปล(?:\s|เนื้อ|เพลง|ข้อความ|ภาษา|ว่า|ให้|ประโยค|เอกสาร|บทความ)|(?:สรุป|อธิบาย|วิเคราะห์)(?:\s|เนื้อ|เพลง|ความหมาย|ข้อความ|บทความ)|\b(?:translate|summarize|explain|interpret|meaning)\b|what.*(?:song|lyrics?).*(?:about|mean)/i.test(command);
}

export function requestsContextInventory(command: string): boolean {
  return /ทุก(?:แท็บ|แอป|โปรแกรม|หน้าต่าง)|(?:แท็บ|แอป|แอพ|โปรแกรม|หน้าต่าง|เว็บไซต์).*(?:ทั้งหมด|ที่เปิด|อะไรบ้าง|ไหนบ้าง|อะไรอยู่|เปิดอยู่)|(?:ดู|เช็ก|เช็ค|ตรวจสอบ|แสดง|รายชื่อ)\s*(?:โปรแกรม|แอป|แอพ|แท็บ|เว็บไซต์)|\b(?:list|show|running)\s+(?:apps|programs|tabs)|all\s+(?:tabs|apps|windows)|open\s+(?:tabs|apps|windows)/i.test(command);
}

export function observedBrowser(context: {available?: boolean; redacted?: boolean; appName?: string; observedAt?: string; activeBrowserTab?: {domain: string}} | undefined, now = Date.now()): string | undefined {
  if (!context?.available || context.redacted || !context.activeBrowserTab ||
      !["Google Chrome", "Safari", "Microsoft Edge", "Brave Browser"].includes(context.appName || "")) return;
  const age = now - Date.parse(context.observedAt || "");
  return Number.isFinite(age) && age >= 0 && age <= 60_000 ? context.appName : undefined;
}

export function pageMatchesObservation(page: {ok?: boolean; url?: string} | undefined, domain: string | undefined, expectedUrl?: string, originOnly = false): boolean {
  if (!page?.ok || !domain) return false;
  try {
    const actual = new URL(page.url || "");
    if (actual.hostname.toLowerCase() !== domain.toLowerCase()) return false;
    if (expectedUrl) {
      const expected = new URL(expectedUrl);
      if (originOnly) return actual.origin === expected.origin;
      return actual.origin === expected.origin && actual.pathname === expected.pathname && actual.search === expected.search;
    }
    return true;
  }
  catch { return false; }
}

export function shouldUseEditorContext(command: string, appName: string, hasActiveBrowser: boolean): boolean {
  if (hasActiveBrowser) return false;
  if (isProjectRequest(command)) return true;
  return !hasActiveBrowser && /visual studio code|^code$|cursor|xcode|intellij|pycharm|webstorm/i.test(appName) && referencesCurrentContext(command);
}

export function matchKnownProject(appName: string, windowTitle: string, projects: Array<{path: string; name: string}>): string | undefined {
  if (!/visual studio code|^code$|cursor|xcode|intellij|pycharm|webstorm/i.test(appName)) return;
  const title = windowTitle.toLocaleLowerCase();
  const matches = projects.filter((project) => {
    const name = project.name.toLocaleLowerCase();
    return name.length >= 3 && title.split(/\s+[—–-]\s+|\s+\[|\]\s*/).some((part) => part.trim() === name);
  });
  return matches.length === 1 ? matches[0].path : undefined;
}
