export type SecretaryPlan = {chatId:string; title:string; steps:Array<{command:string; status:"pending"|"running"|"completed"|"needs_attention"}>; paused:boolean; cancelled:boolean};
export type Routine = {name:string; steps:string[]};

// Only explicit command separators count; quoted text is never split.
export function splitSecretarySteps(text:string):string[] {
  const parts:string[]=[]; let current="", quote="";
  for(let i=0;i<text.length;i++) {
    const char=text[i];
    if(quote) {current+=char;if(char===quote)quote="";continue;}
    if(char==='"'||char==='“') {quote=char==='“'?'”':char;current+=char;continue;}
    const match=/^(?:\s*(?:แล้ว(?:ก็)?|จากนั้น|และจากนั้น|;|\n)\s*)/.exec(text.slice(i));
    if(match) {if(current.trim())parts.push(current.trim());current="";i+=match[0].length-1;} else current+=char;
  }
  if(current.trim())parts.push(current.trim());
  return parts;
}

export function explicitSequence(text:string):string[]|null {
  const parts=splitSecretarySteps(text);
  if(parts.length<2||parts.length>8) return null;
  return parts.every(step=>/^(?:ช่วย\s*)?(?:เปิด|ปิด|สรุป|ตรวจ|อ่าน|ค้นหา|เปรียบเทียบ|ลด|เพิ่ม|ตั้ง|ส่ง|ลบ|บันทึก|สร้าง|แก้|รัน|ติดตั้ง|ทำ)/.test(step))?parts:null;
}

export function routineDefinition(text:string):Routine|null {
  const match=/^(?:จำ|บันทึก)กิจวัตร\s*[“"]?([^:：”"]{1,60})[”"]?\s*[:：]\s*([\s\S]+)$/.exec(text.trim());
  if(!match)return null;
  const steps=splitSecretarySteps(match[2]);
  if(!steps.length||steps.length>8)throw new Error("กิจวัตรต้องมี 1–8 ขั้นตอนค่ะ");
  return {name:match[1].trim(),steps};
}

export function requestedPlanIndex(text:string):number|null {
  const match=/^(?:ทำ|เริ่ม|ต่อ)\s*ข้อ\s*(แรก|หนึ่ง|สอง|สาม|สี่|ห้า|หก|เจ็ด|แปด|[1-8])(?:\s*ต่อ)?[.!?\s]*$/.exec(text.trim());
  if(!match)return null;
  const values:Record<string,number>={แรก:0,หนึ่ง:0,สอง:1,สาม:2,สี่:3,ห้า:4,หก:5,เจ็ด:6,แปด:7};
  return values[match[1]]??Number(match[1])-1;
}

export function numberedAnswerSteps(answer:string):string[] {
  return answer.split(/\n/).map(line=>/^\s*\d+[.)]\s+(.+)$/.exec(line)?.[1]?.trim()).filter((item):item is string=>Boolean(item)).slice(0,8);
}

export class SecretarySession {
  plan:SecretaryPlan|null=null;
  private epoch=0;
  private changed:(plan:SecretaryPlan|null)=>void;
  constructor(changed:(plan:SecretaryPlan|null)=>void=()=>{}){this.changed=changed;}
  restore(plan:SecretaryPlan|null) {
    this.epoch++;
    this.plan=plan ? {...plan,paused:true,steps:plan.steps.map(step=>({...step,status:step.status==='running'?'needs_attention':step.status}))} : null;
  }
  create(chatId:string,title:string,commands:string[]) {
    if(this.plan?.steps.some(step=>step.status==='running'))throw new Error("มีแผนกำลังทำอยู่ค่ะ หยุดแผนก่อนเริ่มแผนใหม่");
    if(!commands.length||commands.length>8||commands.some(step=>!step.trim()||step.length>2000))throw new Error("แผนไม่ถูกต้องค่ะ");
    this.epoch++;this.plan={chatId,title,steps:commands.map(command=>({command,status:"pending"})),paused:false,cancelled:false};this.changed(this.plan);
  }
  pause(cancel=false) {this.epoch++;if(this.plan){this.plan.paused=true;this.plan.cancelled=this.plan.cancelled||cancel;for(const step of this.plan.steps)if(step.status==='running')step.status='needs_attention';this.changed(this.plan);}}
  describe(chatId:string) {
    const p=this.plan;if(!p||p.chatId!==chatId)return "แชตนี้ยังไม่มีแผนหลายขั้นค่ะ";
    const labels={pending:"รอทำ",running:"กำลังทำ",completed:"ยืนยันผลแล้ว",needs_attention:"ต้องตรวจสอบก่อนทำต่อ"};
    return `${p.title}${p.cancelled?' · ยกเลิกแล้ว':p.paused?' · พักไว้':''}\n`+p.steps.map((s,i)=>`${i+1}. ${s.command} — ${labels[s.status]}`).join('\n');
  }
  async run(chatId:string,execute:(command:string)=>Promise<boolean|undefined>,current:()=>boolean,start?:number) {
    const p=this.plan;if(!p||p.chatId!==chatId||p.cancelled)throw new Error("ไม่มีแผนที่ทำต่อได้ในแชตนี้ค่ะ");
    const index=start??p.steps.findIndex(step=>step.status!=='completed');
    if(index<0)return;
    if(index>=p.steps.length)throw new Error("ไม่มีขั้นตอนนี้ค่ะ");
    if(p.steps[index].status==='running'||p.steps[index].status==='needs_attention')throw new Error("ขั้นนี้อาจทำไปบางส่วนแล้วค่ะ ตรวจผลหรือการอนุมัติในแชตก่อน ไม่ทำซ้ำอัตโนมัติ");
    // Never silently replay a completed effect or skip uncompleted prerequisites.
    if(p.steps[index].status==='completed'||p.steps.slice(0,index).some(step=>step.status!=='completed'))throw new Error("ต้องตรวจขั้นก่อนหน้าก่อน และไม่ทำขั้นที่สำเร็จแล้วซ้ำค่ะ");
    const epoch=++this.epoch;p.paused=false;
    for(let i=index;i<p.steps.length;i++) {
      if(epoch!==this.epoch||!current())return;
      const step=p.steps[i];step.status='running';this.changed(p);
      let verified=false;
      try{verified=await execute(step.command)===true;}catch{/* Stop at an unconfirmed result. */}
      if(epoch!==this.epoch||!current()){if(step.status==='running')step.status='needs_attention';p.paused=true;if(this.plan===p)this.changed(p);return;}
      step.status=verified?'completed':'needs_attention';p.paused=!verified;this.changed(p);
      if(!verified||start!==undefined)return;
    }
  }
}

const PLAN_KEY='niva:secretary-plans';
type PlanStorage=Pick<Storage,'getItem'|'setItem'>;
function storedPlans(storage:Pick<Storage,'getItem'>):SecretaryPlan[] {
  try {
    const raw=storage.getItem(PLAN_KEY)||'[]';
    if(raw.length>500000)return [];
    const rows:unknown=JSON.parse(raw);
    if(!Array.isArray(rows))return [];
    return rows.filter((p):p is SecretaryPlan=>Boolean(p&&typeof p.chatId==='string'&&p.chatId.length>0&&p.chatId.length<=120&&
      typeof p.title==='string'&&p.title.length<=200&&typeof p.paused==='boolean'&&typeof p.cancelled==='boolean'&&
      Array.isArray(p.steps)&&p.steps.length>0&&p.steps.length<=8&&p.steps.every((s:unknown)=>{
        if(!s||typeof s!=='object')return false;
        const step=s as Record<string,unknown>;
        return typeof step.command==='string'&&Boolean(step.command.trim())&&step.command.length<=2000&&
          typeof step.status==='string'&&['pending','running','completed','needs_attention'].includes(step.status);
      }))).slice(-20);
  } catch {return [];}
}
export function readSecretaryPlan(storage:Pick<Storage,'getItem'>,chatId:string):SecretaryPlan|null {
  return storedPlans(storage).find(p=>p.chatId===chatId)||null;
}
export function saveSecretaryPlan(storage:PlanStorage,plan:SecretaryPlan) {
  const rows=storedPlans(storage).filter(p=>p.chatId!==plan.chatId);
  const candidate={...plan,title:plan.title.slice(0,200)};
  rows.push(candidate);
  const bounded=rows.slice(-20);
  while(bounded.length>1&&JSON.stringify(bounded).length>500000)bounded.shift();
  storage.setItem(PLAN_KEY,JSON.stringify(bounded));
}
export function removeSecretaryPlan(storage:PlanStorage,chatId:string) {
  storage.setItem(PLAN_KEY,JSON.stringify(storedPlans(storage).filter(p=>p.chatId!==chatId)));
}

export function secretaryNextAdvice(plan:SecretaryPlan|null,chatId:string):string {
  if(!plan||plan.chatId!==chatId)return "ยังไม่มีแผนในแชตนี้ค่ะ บอกเป้าหมายกับสิ่งที่ทำแล้ว นีว่าจะช่วยแยกขั้นตอนและจุดที่ต้องตัดสินใจ โดยยังไม่ลงมือแทนค่ะ";
  if(plan.cancelled)return "แผนนี้ยกเลิกแล้วค่ะ ต้องกำหนดเป้าหมายใหม่ก่อน ไม่เริ่มขั้นเก่าซ้ำเอง";
  const index=plan.steps.findIndex(step=>step.status!=='completed');
  if(index<0)return "ทุกขั้นในแผนนี้มีผลยืนยันแล้วค่ะ ขั้นต่อไปควรตรวจว่าได้ผลตามเป้าหมายจริงหรือยัง ก่อนเพิ่มงานใหม่";
  const step=plan.steps[index];
  if(step.status==='running')return `ข้อ ${index+1} ยังทำอยู่ค่ะ: ${step.command}\nรอผลหรือตรวจสถานะก่อน ไม่เริ่มซ้ำ`;
  if(step.status==='needs_attention')return `ควรตรวจผลข้อ ${index+1} ก่อนค่ะ: ${step.command}\nขั้นนี้อาจทำไปบางส่วนแล้ว ต้องตรวจหลักฐานหรือสิทธิ์ที่ขาดก่อน ไม่เริ่มซ้ำอัตโนมัติ`;
  return `ขั้นถัดไปที่เสนอคือข้อ ${index+1}: ${step.command}\n${plan.paused?'แผนพักอยู่ค่ะ ':''}นี่เป็นข้อเสนอ ยังไม่ได้เริ่มทำ ต้องสั่งให้ทำขั้นถัดไปก่อนค่ะ`;
}

export function secretaryContext(plan:SecretaryPlan|null,chatId:string) {
  if(!plan||plan.chatId!==chatId)return undefined;
  return {title:plan.title.slice(0,200),paused:plan.paused,cancelled:plan.cancelled,
    steps:plan.steps.slice(0,8).map(step=>({command:step.command.slice(0,500),status:step.status}))};
}

export function readRoutines(storage:Pick<Storage,'getItem'>):Routine[] {
  try{const data:unknown=JSON.parse(storage.getItem('niva:secretary-routines')||'[]');
    return Array.isArray(data)?data.filter((r):r is Routine=>Boolean(r&&typeof r.name==='string'&&r.name.length<=60&&Array.isArray(r.steps)&&r.steps.length>0&&r.steps.length<=8&&r.steps.every((s:unknown)=>typeof s==='string'&&s.length<=2000))).slice(-20):[];
  }catch{return [];}
}
export function saveRoutine(storage:Pick<Storage,'getItem'|'setItem'>,routine:Routine){
  const values=readRoutines(storage).filter(r=>r.name!==routine.name);values.push(routine);
  storage.setItem('niva:secretary-routines',JSON.stringify(values.slice(-20)));
}
