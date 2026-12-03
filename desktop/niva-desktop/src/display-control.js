const {execFile}=require('node:child_process');
const {promisify}=require('node:util');
const execute=promisify(execFile);

async function controlDisplay(action,run=execute,platform=process.platform){
  if(platform!=='darwin'||!['sleep','wake'].includes(action))return {ok:false,message:'ไม่รองรับคำสั่งหน้าจอนี้ค่ะ'};
  try{
    // Display sleep is distinct from system sleep; never alter pmset settings.
    if(action==='sleep')await run('/usr/bin/pmset',['displaysleepnow'],{timeout:5000});
    else await run('/usr/bin/caffeinate',['-u','-t','1'],{timeout:5000});
    return {ok:true,verified:false,message:action==='sleep'
      ?'ส่งคำสั่งดับจอแล้วค่ะ ถ้าไมค์เปิดและเครื่องยังไม่หลับ เรียกนีว่าเพื่อปลุกจอได้'
      :'ส่งคำสั่งปลุกจอแล้วค่ะ ถ้ามีหน้าล็อกต้องปลดล็อกเองนะคะ'};
  }catch{return {ok:false,message:'ส่งคำสั่งควบคุมจอไม่สำเร็จค่ะ ยังไม่ยืนยันว่าจอเปลี่ยนสถานะ'};}
}
module.exports={controlDisplay};
