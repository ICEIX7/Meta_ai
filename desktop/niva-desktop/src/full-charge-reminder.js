const full=state=>state?.available===true&&state.charging===true&&state.percent===100;
const valid=text=>typeof text==='string'&&text.length>=20&&text.length<=240
  && /แบต(?:เตอรี่)?(?:เต็ม|.*100)|ชาร์จเต็ม/.test(text)&&/ถอด.*(?:สาย|ปลั๊ก)/.test(text)
  && !/ระเบิด|ไฟไหม้|อันตราย|เสื่อม|พัง|ไหม้|ไม่รับ.*ไฟ|ไม่มีที่.*ไฟ|เดี๋ยวนี้|ทันที|https?:\/\/|[<>]/.test(text);

function fallback(recent,round){
 const starts=['ไอซ์คะ แบตเต็มแล้วค่ะ','ตอนนี้แบตเต็มเรียบร้อยค่ะ','นีว่ามาบอกว่าแบตเต็มแล้วนะคะ','ข่าวดีค่ะไอซ์ ชาร์จเต็มแล้ว','ไอซ์ แบตเตอรี่เต็มแล้วนะ','ชาร์จเต็มแล้วค่ะไอซ์'];
 const ends=['ถ้าสะดวกก็ถอดสายชาร์จได้เลยนะคะ','ว่างเมื่อไหร่ค่อยถอดสายชาร์จนะคะ','อย่าลืมถอดสายเมื่อสะดวกค่ะ','พร้อมแล้วก็ถอดสายชาร์จได้ค่ะ','ถอดสายชาร์จได้แล้วเมื่อพร้อมนะคะ','นีว่าขอเตือนให้ถอดสายตอนสะดวกค่ะ'];
 for(let i=0;i<36;i++){const n=(round*7+i)%36;const text=starts[n%6]+' '+ends[Math.floor(n/6)];if(!recent.includes(text))return text;}
 return starts[round%6]+' '+ends[round%6];
}

class FullChargeReminder {
 constructor({generate,readState,speak,allowed=()=>true,now=Date.now,interval=300000}){
  Object.assign(this,{generate,readState,speak,allowed,now,interval});this.history=[];this.round=0;this.lastAt=null;this.busy=false;this.epoch=0;
 }
 reset(){this.epoch++;this.lastAt=null;this.round=0;}
 async poll(state){
  if(!full(state)){this.reset();return;}
  if(this.busy||!this.allowed()||(this.lastAt!==null&&this.now()-this.lastAt<this.interval))return;
  this.busy=true;const epoch=this.epoch;
  try{
   let text;try{text=await this.generate({round:this.round+1,recent:this.history.slice(-8)});}catch{}
   if(epoch!==this.epoch||!this.allowed())return;
   const fresh=await this.readState();
   if(epoch!==this.epoch||!this.allowed()||!full(fresh))return;
   const model=valid(text)&&!this.history.includes(text);
   const message=model?text:fallback(this.history,this.round);
   const result=await this.speak(message,model?'local_model':'fallback');
   if(result?.ok&&epoch===this.epoch){this.lastAt=this.now();this.round++;this.history.push(message);this.history=this.history.slice(-24);}
  }finally{this.busy=false;}
 }
}
module.exports={FullChargeReminder,valid,fallback};
