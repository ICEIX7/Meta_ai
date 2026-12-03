const APPS = new Set(['TextEdit', 'Notes', 'Pages', 'Numbers', 'Keynote', 'Preview']);
async function inspectDocumentContext(run, appName, enabled = () => true) {
  if (!enabled() || typeof appName !== 'string' || !appName.trim() || appName.length > 150 || /[\x00-\x1f]/.test(appName) || /1password|bitwarden|keychain|lastpass|keepass|passwords/i.test(appName)) return { available: false, error: 'ไม่อ่านโปรแกรมข้อมูลลับหรือชื่อโปรแกรมไม่ถูกต้อง' };
  try {
    const script = `tell application "System Events"
if not (exists process ${JSON.stringify(appName)}) then error "App is not running"
tell process ${JSON.stringify(appName)}
if (count windows) is 0 then error "No window available"
set w to front window
set heading to name of w
ignoring case
if heading contains "password" or heading contains "OTP" or heading contains "รหัสผ่าน" or heading contains "รหัสยืนยัน" then error "Sensitive window"
end ignoring
set resultText to ""
set elementsList to entire contents of w
set limitCount to count elementsList
if limitCount > 300 then set limitCount to 300
repeat with idx from 1 to limitCount
set e to item idx of elementsList
try
set r to role of e
if r is "AXTextArea" or r is "AXStaticText" then
set v to value of e
if class of v is text then
if length of v > 2000 then set v to text 1 thru 2000 of v
set resultText to resultText & v & linefeed
end if
end if
end try
if length of resultText > 12000 then exit repeat
end repeat
return heading & (ASCII character 31) & resultText
end tell
end tell`;
    const raw = String(await run(script));
    if (!enabled()) return { available: false, error: 'หยุดแชร์บริบทแล้ว' };
    const split = raw.indexOf('\x1f');
    if (split < 0) throw new Error('ไม่พบผลอ่านเอกสาร');
    const title = raw.slice(0, split).trim();
    if (/password|otp|รหัสผ่าน|รหัสยืนยัน/i.test(title)) return { available: false, error: 'ไม่อ่านหน้าต่างข้อมูลลับ' };
    const text = raw.slice(split + 1).trim().slice(0, 12000);
    return { available: Boolean(text), appName, title: title.slice(0, 300), text,
      observedAt: new Date().toISOString(), source: 'owner_selected_accessibility_excerpt',
      coverage: 'visible_accessibility_excerpt_not_full_document',
      error: text ? undefined : 'แอปไม่เปิดเผยข้อความผ่าน Accessibility' };
  } catch (error) { return { available: false, appName, error: error.message || 'อ่านเอกสารไม่ได้ ตรวจสิทธิ์ Accessibility' }; }
}
module.exports = { inspectDocumentContext, APPS };
