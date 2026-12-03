export type InterruptedTurn={chatId:string;at:number;previousUser:string;reply:string;heardPrefix:string;interruption:string;delivery:'interrupted_not_fully_heard'};
export class InterruptedTurnMemory{
 private active:{scope:string;text:string;previousUser:string;heardPrefix:string}|null=null;
 private pending:InterruptedTurn|null=null;
 begin(scope:string,text:string,previousUser:string){this.active={scope,text:text.slice(0,3000),previousUser:previousUser.slice(-2000),heardPrefix:''};}
 progress(scope:string,text:string){if(this.active?.scope===scope)this.active.heardPrefix=text.slice(0,3000);}
 complete(scope:string){if(this.active?.scope===scope)this.active=null;}
 interrupt(scope:string,text:string,now=Date.now()){
  if(!this.active||this.active.scope!==scope)return;
  const active=this.active;this.active=null;
  this.pending={chatId:scope,at:now,previousUser:active.previousUser,reply:active.text,heardPrefix:active.heardPrefix,interruption:text.slice(0,2000),delivery:'interrupted_not_fully_heard'};
 }
 take(scope:string,text:string,now=Date.now()){
  const value=this.pending;this.pending=null;
  return value&&value.chatId===scope&&value.interruption===text&&now>=value.at&&now-value.at<=180000?value:undefined;
 }
}
export function isConversationalCorrection(text:string){return /^(?:เดี๋ยว|เดี๋ยวก่อน|ไม่ใช่|ขอแก้|หมายถึง|ขอเปลี่ยน|เอาใหม่|wait\b|actually\b|no[,\s])/i.test(text.trim());}
