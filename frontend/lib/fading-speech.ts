export class FadingSpeech {
 private context:AudioContext|null=null;
 private source:AudioBufferSourceNode|null=null;
 private gain:GainNode|null=null;
 private epoch=0;
 private finish:(()=>void)|null=null;
 private prepare:(text:string)=>Promise<{ok:boolean;audio?:string;cancelled?:boolean}>;
 private makeContext:()=>AudioContext;
 private idleCloseTimer:ReturnType<typeof setTimeout>|null=null;
 constructor(prepare:(text:string)=>Promise<{ok:boolean;audio?:string;cancelled?:boolean}>,makeContext=()=>new AudioContext()){this.prepare=prepare;this.makeContext=makeContext;}

 stop(fade=true){
  this.epoch++;
  const source=this.source,gain=this.gain,context=this.context,finish=this.finish;
  this.source=null;this.gain=null;this.finish=null;
  if(source&&gain&&context){
   const at=context.currentTime,seconds=fade?0.16:0;
   gain.gain.cancelScheduledValues(at);gain.gain.setValueAtTime(gain.gain.value,at);
   gain.gain.linearRampToValueAtTime(0,at+seconds);
   try{source.stop(at+seconds);}catch{}
   setTimeout(()=>{source.disconnect();gain.disconnect();finish?.();},seconds*1000+20);
  }else finish?.();
 }
 async speak(text:string,progress:(completed:string)=>void=()=>{},started:()=>void=()=>{}){
  this.stop(false);if(this.idleCloseTimer){clearTimeout(this.idleCloseTimer);this.idleCloseTimer=null;}const epoch=this.epoch;
  if(!this.context||this.context.state==='closed')this.context=this.makeContext();
  const context=this.context;await context.resume();
  const chunks=splitNarration(text);let completed='',didStart=false;
  if(!chunks.length)return {ok:false};
  const prepare=(chunk:string)=>this.prepare(chunk).catch(()=>({ok:false,audio:undefined}));
  let next=prepare(chunks[0]);
  for(let index=0;index<chunks.length;index++){
   const chunk=chunks[index],rendered=await next;
   if(epoch!==this.epoch)return {ok:false,cancelled:true};
   if(index+1<chunks.length)next=prepare(chunks[index+1]);
   if(!rendered.ok||!rendered.audio)throw Error('ยังสร้างเสียงตอบในเครื่องไม่ได้ค่ะ');
   const bytes=Uint8Array.from(atob(rendered.audio),char=>char.charCodeAt(0));
   const buffer=await context.decodeAudioData(bytes.buffer);
   if(epoch!==this.epoch)return {ok:false,cancelled:true};
   await new Promise<void>(resolve=>{
    const source=context.createBufferSource(),gain=context.createGain();
    source.buffer=buffer;source.connect(gain);gain.connect(context.destination);
    this.source=source;this.gain=gain;this.finish=resolve;
    source.onended=()=>{source.disconnect();gain.disconnect();if(this.source===source){this.source=null;this.gain=null;this.finish=null;}resolve();};
    source.start();
    if(!didStart){didStart=true;try{started();}catch{/* Reporting must not interrupt audio. */}}
   });
   if(epoch!==this.epoch)return {ok:false,cancelled:true};
   completed+=chunk;progress(completed);
  }
  this.idleCloseTimer=setTimeout(()=>{if(!this.source){void this.context?.close();this.context=null;}this.idleCloseTimer=null;},30_000);
  return {ok:true};
 }
 close(){this.stop(false);if(this.idleCloseTimer){clearTimeout(this.idleCloseTimer);this.idleCloseTimer=null;}void this.context?.close();this.context=null;}
}

export function splitNarration(text:string):string[]{
 const segments=new Intl.Segmenter('th',{granularity:'word'}).segment(text.slice(0,3000));
 const result:string[]=[];let current='';
 for(const {segment} of segments){
  if(current.length+segment.length>220&&current){result.push(current);current='';}
  if(segment.length>500){if(current){result.push(current);current='';}for(let i=0;i<segment.length;i+=220)result.push(segment.slice(i,i+220));continue;}
  current+=segment;
  if(current.length>=60&&/[.!?。！？\n]\s*$/.test(current)){result.push(current);current='';}
 }
 if(current.trim())result.push(current);
 return result;
}
