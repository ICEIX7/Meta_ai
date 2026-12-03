class VolumeUndo {
  constructor(now=Date.now){this.now=now;this.receipts=new Map();}
  record(scope,before,after){
    if(typeof scope!=='string'||!scope.startsWith('chat:')||![before,after].every(n=>Number.isFinite(n)&&n>=0&&n<=100))return;
    this.receipts.delete(scope);this.receipts.set(scope,{before,after,at:this.now()});
    while(this.receipts.size>50)this.receipts.delete(this.receipts.keys().next().value);
  }
  async undo(scope,read,write){
    const r=this.receipts.get(scope);
    if(!r||this.now()-r.at>600000)return {ok:false,message:'ไม่มีระดับเสียงก่อนหน้าที่ตรวจคืนได้ในแชตนี้ค่ะ ไม่ย้อนส่งข้อความ ลบไฟล์ หรือแก้โค้ดโดยเดา'};
    // Consume before awaiting, so concurrent undo cannot replay the same receipt.
    this.receipts.delete(scope);
    const current=await read();
    if(current!==r.after)return {ok:false,message:'ระดับเสียงถูกเปลี่ยนหลังคำสั่งเดิมแล้วค่ะ จึงไม่ย้อนทับค่าปัจจุบัน'};
    this.receipts.delete(scope);await write(r.before);
    const verified=await read()===r.before;
    return {ok:verified,message:verified?`คืนระดับเสียงเครื่องเป็น ${r.before} เปอร์เซ็นต์แล้วค่ะ`:'ส่งคำสั่งคืนเสียงแล้ว แต่ยังยืนยันผลไม่ได้ค่ะ'};
  }
}
module.exports={VolumeUndo};
