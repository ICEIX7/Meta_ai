const fs=require('node:fs');
function createFishSpeech({profile,readConfig,local,diagnostic=()=>{},fetcher=globalThis.fetch}){
 let controller=null,epoch=0;
 function stop(){epoch++;controller?.abort();controller=null;local.stop();}
 async function render(text){
  stop();const generation=epoch;
  if(typeof text!=='string'||!text.trim()||text.length>500)return {ok:false,error:'invalid_speech_chunk'};
  let config;try{config=readConfig?readConfig():JSON.parse(fs.readFileSync(profile,'utf8'));}catch{}
  if(config?.enabled!==true||!config.api_key||!config.reference_id)return local.render(text);
  const abort=new AbortController();controller=abort;
  const timer=setTimeout(()=>abort.abort(),15000);
  try{
   const response=await fetcher('https://api.fish.audio/v1/tts',{
    method:'POST',redirect:'error',signal:abort.signal,
    headers:{Authorization:`Bearer ${config.api_key}`,'Content-Type':'application/json',model:config.model||'s2-pro'},
    body:JSON.stringify({text,reference_id:config.reference_id,format:'wav',sample_rate:24000}),
   });
   if(!response.ok){diagnostic(`Fish HTTP ${response.status}; using local fallback`);throw Error('fish_unavailable');}
   const reader=response.body.getReader();const chunks=[];let size=0;
   for(;;){const {done,value}=await reader.read();if(done)break;size+=value.length;if(size>6000000){await reader.cancel();throw Error('audio_too_large');}chunks.push(Buffer.from(value));}
   const data=Buffer.concat(chunks);
   if(data.toString('ascii',0,4)!=='RIFF'||data.toString('ascii',8,12)!=='WAVE')throw Error('invalid_audio');
   diagnostic('Fish audio received');
   return generation===epoch?{ok:true,audio:data.toString('base64')}:{ok:false,cancelled:true};
  }catch{
   if(generation!==epoch)return {ok:false,cancelled:true};
   return local.render(text);
  }finally{clearTimeout(timer);if(controller===abort)controller=null;}
 }
 return {render,stop};
}
module.exports={createFishSpeech};
