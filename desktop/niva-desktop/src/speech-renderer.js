const {spawn}=require('node:child_process');
const fs=require('node:fs/promises');
const os=require('node:os');
const path=require('node:path');

function createSpeechRenderer({start=spawn,files=fs,tempRoot=os.tmpdir()}={}){
 let active=null,epoch=0;
 function stop(){epoch++;if(active){active.kill();active=null;}}
 async function render(text){
  if(typeof text!=='string'||!text.trim()||text.length>500||text.includes('\0'))return {ok:false,error:'invalid_speech_chunk'};
  stop();const generation=epoch;
  const folder=await files.mkdtemp(path.join(tempRoot,'niva-speech-'));
  try{
   if(generation!==epoch)return {ok:false,cancelled:true};
   const file=path.join(folder,'speech.wav');
   const ok=await new Promise(resolve=>{
    const child=start('/usr/bin/say',['-v',/[ก-๙]/.test(text)?'Kanya':'Samantha','-r','165','--file-format=WAVE','--data-format=LEI16@22050','-o',file,'--',text],{stdio:'ignore',shell:false});
    active=child;const timer=setTimeout(()=>{child.kill();resolve(false);},20000);
    const finish=value=>{clearTimeout(timer);if(active===child)active=null;resolve(value);};
    child.once('close',code=>finish(code===0));child.once('error',()=>finish(false));
   });
   if(generation!==epoch)return {ok:false,cancelled:true};
   if(!ok)return {ok:false,error:'speech_render_failed'};
   const data=await files.readFile(file);
   if(data.length>4*1024*1024||data.toString('ascii',0,4)!=='RIFF')return {ok:false,error:'invalid_speech_audio'};
   return {ok:true,audio:data.toString('base64')};
  }finally{await files.rm(folder,{recursive:true,force:true});}
 }
 return {render,stop};
}
module.exports={createSpeechRenderer};
