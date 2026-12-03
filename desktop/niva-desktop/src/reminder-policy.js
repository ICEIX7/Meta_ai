function dueReminders(reminders, now) {
  return reminders.filter(item => item && item.status === 'pending' &&
    Number.isFinite(Number(item.dueAt)) && Number(item.dueAt) <= now &&
    typeof item.message === 'string' && item.message.trim());
}

function reminderAnnouncement(reminder, now) {
  const due = Number(reminder.dueAt);
  const scheduled = new Intl.DateTimeFormat('th-TH', { timeZone: 'Asia/Bangkok',
    hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).format(new Date(due));
  const minutes = Math.floor(Math.max(0, now - due) / 60000);
  const prefix = minutes >= 1
    ? `รายการเตือนที่ตั้งไว้เวลา ${scheduled} น. เลยเวลามา ${minutes} นาทีแล้วค่ะ`
    : `ถึงเวลา ${scheduled} น. ตามที่ตั้งแจ้งเตือนไว้แล้วค่ะ`;
  return /^แจ้งเตือน(?:ตามเวลา)?$/.test(reminder.message.trim())?prefix:`${prefix} เรื่อง ${reminder.message}`;
}

function createStoredReminder(payload,{read,write,now=Date.now,makeId=()=>require('node:crypto').randomUUID()}){
 const message=String(payload?.message||'').trim(),dueAt=Number(payload?.dueAt),time=now();
 if(!message||message.length>300||message.includes('\0')||!Number.isFinite(dueAt)||dueAt<=time||dueAt>time+366*86400000)throw Error('ต้องมีหัวข้อไม่เกิน 300 ตัวอักษรและเวลาในอนาคตไม่เกินหนึ่งปีค่ะ');
 const items=read();if(items.length>=500)throw Error('รายการแจ้งเตือนเต็มแล้วค่ะ กรุณาจัดการรายการเก่าก่อน');
 const item={id:makeId(),message,dueAt,status:'pending',createdAt:new Date(time).toISOString()};
 write([...items,item]);
 const saved=read().find(record=>record.id===item.id);
 if(!saved||saved.message!==message||saved.dueAt!==dueAt||saved.status!=='pending')throw Error('ยังตรวจยืนยันการบันทึกแจ้งเตือนไม่ได้ค่ะ');
 return {...saved,verified:true};
}

function acknowledgeReminder(items,id,deliveryId,spoken,now=Date.now()){
 const item=items.find(item=>item.id===id&&item.deliveryId===deliveryId&&item.status==='notified');
 if(!item||item.speechStatus!=='pending')return false;
 item.speechStatus=spoken?'spoken':'not_confirmed';
 if(spoken){item.status='completed';item.completedAt=new Date(now).toISOString();}
 return true;
}

function deliverDueReminders({read,write,notify,speak,emit,allowed=()=>true,voiceAllowed=()=>true,now=Date.now(),makeId=()=>require('node:crypto').randomUUID()}){
 if(!allowed())return [];
 const items=read(),due=dueReminders(items,now);
 if(!due.length)return [];
 for(const item of due){
  item.status='notified';item.notifiedAt=new Date(now).toISOString();item.deliveryId=makeId();
  item.speechStatus=voiceAllowed()?'pending':'muted';item.announcement=reminderAnnouncement(item,now);
 }
 // Persist the delivery claim before dispatch; polling/restart cannot replay it.
 write(items);
 for(const item of due){
  try{notify(item);}catch{/* A notification failure must not prevent speech. */}
  try{emit(item);}catch{}
  if(item.speechStatus==='pending'){
   Promise.resolve().then(()=>speak(item)).then(result=>{
    if(result?.ok&&result?.delegated)return;
    const latest=read();if(acknowledgeReminder(latest,item.id,item.deliveryId,false))write(latest);
   }).catch(()=>{
    try{const latest=read();if(acknowledgeReminder(latest,item.id,item.deliveryId,false))write(latest);}catch{}
   });
  }
 }
 return due;
}

module.exports = { dueReminders, reminderAnnouncement,createStoredReminder,acknowledgeReminder,deliverDueReminders };
