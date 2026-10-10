export function isProjectRequest(command: string): boolean {
  return /โค้ด|โค๊ด|โปรเจ[คก]|ฟังก์ชัน|ฟังก์ชั่น|คอมไพล์|ดีบั[ก๊]|\b(?:code|project|function|debug|refactor|implement|build|test|bug|commit|diff)\b/i.test(command);
}

export function referencesCurrentContext(command: string): boolean {
  return /อันนี้|ตรงนี้|ส่วนนี้|ที่เปิด|กำลังทำ|ทำต่อ|ช่วยตรวจ|ตรวจให้|ช่วยดู|อธิบายให้|\b(?:this|current|continue)\b/i.test(command);
}

export function shouldUseEditorContext(command: string, appName: string, hasActiveBrowser: boolean): boolean {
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
