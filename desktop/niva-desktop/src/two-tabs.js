const sensitive=/password|accounts\.google|login|sign.?in|otp|รหัสผ่าน|รหัสยืนยัน/i;
async function inspectTwoTabs(run,enabled=()=>true){
 if(!enabled())return {available:false,error:'ยังไม่ได้เปิดแชร์บริบทค่ะ'};
 // This command reads the active tab and its adjacent tab, not every open tab.
 const js=`(()=>{if(!/^https?:$/.test(location.protocol))return JSON.stringify({blocked:true});if(document.querySelector('input[type=password]'))return JSON.stringify({blocked:true});const c=document.body.cloneNode(true);c.querySelectorAll('script,style,nav,header,footer,form,input,textarea,[contenteditable]').forEach(e=>e.remove());return JSON.stringify({title:document.title,url:location.origin+location.pathname,text:(c.textContent||'').replace(/\\s+/g,' ').trim().slice(0,5000)});})()`;
 const script=`tell application "Google Chrome"
if (count windows) is 0 then error "No browser window"
set w to front window
set windowID to id of w
set n to count tabs of w
if n < 2 then error "Need two tabs"
set a to active tab index of w
set b to a + 1
if b > n then set b to a - 1
set firstID to id of tab a of w
set secondID to id of tab b of w
set outputText to ""
repeat with idx in {a, b}
set t to tab idx of w
set heading to title of t
set address to URL of t
ignoring case
if heading contains "password" or heading contains "รหัสผ่าน" or address contains "accounts.google" or address contains "login" or address contains "signin" then error "Sensitive tab"
end ignoring
set outputText to outputText & (execute t javascript ${JSON.stringify(js)}) & linefeed
end repeat
if id of front window is not windowID then error "Window changed"
if active tab index of w is not a then error "Active tab changed"
if id of tab a of w is not firstID then error "Tab changed"
if id of tab b of w is not secondID then error "Tab changed"
return outputText
end tell`;
 try{
  const raw=await run(script);if(!enabled())return {available:false,error:'หยุดแชร์บริบทแล้วค่ะ'};
  const tabs=String(raw).trim().split('\n').map(line=>JSON.parse(line));
  if(tabs.length!==2||tabs.some(t=>t.blocked||typeof t.text!=='string'||!t.text.trim()||sensitive.test(String(t.title)+' '+String(t.url))))throw new Error('อ่านไม่ได้หรือมีแท็บข้อมูลลับ');
  return {available:true,tabs:tabs.map(t=>({title:String(t.title).slice(0,300),url:String(t.url).slice(0,2000),text:t.text.slice(0,5000)})),source:'active_and_adjacent_chrome_tabs',observedAt:new Date().toISOString()};
 }catch{return {available:false,error:'ยังอ่านสองแท็บไม่ได้ค่ะ เปิดแท็บที่ต้องการไว้ติดกันใน Chrome และตรวจสิทธิ์ Automation'};}
}
module.exports={inspectTwoTabs};
