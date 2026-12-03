// Idle input measures inactivity, never proves who is present or how they feel.
class ProactiveCompanion {
  constructor({idleSeconds, allowed, speak, generate, context=async()=>null, now=()=>new Date(),
    intervalMs=25*60_000, dailyLimit=8}) {
    Object.assign(this,{idleSeconds,allowed,speak,generate,context,now,intervalMs,dailyLimit});
    this.recent=[];
    this.lastAt=0;this.day='';this.dayCount=0;this.round=0;this.busy=false;
    this.lastReflectionAt=0;this.reflection=null;
  }
  async poll() {
    const date=this.now(), at=date.getTime(), hour=date.getHours();
    if(this.busy||!this.allowed()||hour<9||hour>=22)return;
    // Bounded reflection uses the same context and has no execution tools.
    // Keep only the latest suggestion in memory, not an accumulating thought log.
    const day=date.toLocaleDateString('en-CA');
    if(this.day!==day){this.day=day;this.dayCount=0;}
    const impulses=['current_activity','curiosity','playful','useful_idea','task_nudge','break','recent_topic'];
    if(at-this.lastReflectionAt>=15*60_000){
      this.lastReflectionAt=at;this.busy=true;
      try{
        const evidence=await this.context?.();
        this.reflection=await this.generate?.({away:this.idleSeconds()>=1200,recent:this.recent,impulse:impulses[this.round%impulses.length],context:evidence});
      }
      catch{this.reflection=null;}finally{this.busy=false;}
    }
    if(at-this.lastAt<this.intervalMs)return;
    const idle=this.idleSeconds();
    if(!Number.isFinite(idle)||idle<0||idle>3600)return;
    const away=idle>=20*60;
    // Talk while the owner is actively using the computer, or once they have
    // been away long enough for a gentle check-in. A few minutes of inactivity
    // is neither a good time to interrupt nor evidence that they left.
    if(!away&&(idle>90||this.dayCount>=this.dailyLimit))return;
    const lines=away?[
      'ไอซ์ ยังอยู่แถวนี้ไหม เงียบไปพักใหญ่เลย ถ้าว่างแล้วมาคุยกันได้นะ',
      'เห้อ เงียบจัง ไอซ์ไปพักอยู่หรือเปล่า กลับมาแล้วค่อยเล่าให้ฟังก็ได้',
      'ไอซ์ นีว่าขอเรียกครั้งหนึ่งนะ ถ้ากำลังทำอย่างอื่นอยู่ก็ไว้คุยกันทีหลัง',
    ]:[
      'วันนี้นีว่าอยากชวนไอซ์เลือกงานสำคัญสักอย่าง แล้วทำให้เสร็จด้วยกัน เริ่มจากอะไรดี',
      'ไอซ์ วันนี้มีเรื่องอะไรอยากเล่าไหม จะเรื่องงานหรือเรื่องเล่นก็ได้',
      'อืม วันนี้ลองหาเวลาพักแล้วเปิดเพลงที่ไอซ์ชอบกันไหม',
      'นีว่ามีเรื่องอยากชวนคุย วันนี้ไอซ์อยากลองเรียนรู้อะไรใหม่สักอย่างไหม',
      'เอ่ออ นีว่านึกไอเดียได้อย่างหนึ่ง ลองเลือกงานจุกจิกที่สุดแล้วรีบเก็บมันก่อนดีไหม จะได้ไม่ค้างในหัว',
      'โห วันนี้หน้าจอคงผ่านศึกมาพอตัวแล้วมั้ง พักสายตาแป๊บหนึ่งแล้วค่อยลุยต่อไหม',
      'หืม ถ้าให้ตัดสิ่งที่ไม่จำเป็นออกหนึ่งอย่างจากวันนี้ ไอซ์จะตัดอะไร',
      'เอิ่มม เห็นว่าไอซ์กำลังใช้เครื่องอยู่ นีว่าช่วยคิดหรือช่วยตรวจอะไรตรงที่กำลังทำไหม',
    ];
    this.busy=true;this.lastAt=at;
    try {
      let text=lines[this.round++%lines.length];
      try{const generated=this.reflection;this.reflection=null;if(typeof generated==='string'&&generated.trim()&&generated.length<=240&&!this.recent.includes(generated))text=generated;}catch{}
      if(!this.allowed())return;
      const result=await this.speak(text);
      if(result?.ok){this.recent=[...this.recent,text].slice(-6);if(!away)this.dayCount+=1;}
    }
    finally{this.busy=false;}
  }
}
module.exports={ProactiveCompanion};
