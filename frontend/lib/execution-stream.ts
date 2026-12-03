type EventRecord = {event:string;run_id:string};
type Options = {idleMs?:number;totalMs?:number;abandon?:(runId:string)=>void;onStatus?:(status:number)=>void};

// Never retry a POST: its tools may already have produced effects.
export async function consumeExecutionStream<T extends EventRecord>(url:string,init:RequestInit,onEvent:(event:T)=>void,options:Options={}) {
  const controller=new AbortController();
  const upstream=init.signal;
  const cancel=()=>controller.abort(upstream?.reason);
  upstream?.addEventListener('abort',cancel,{once:true});
  if(upstream?.aborted)cancel();
  const message='การเชื่อมต่อค้างหรือเกินเวลาค่ะ หยุดรอแล้ว ยังไม่ยืนยันผล และจะไม่ส่งคำสั่งซ้ำเอง';
  let idle:ReturnType<typeof setTimeout>,runId='',completed=false;
  const touch=()=>{clearTimeout(idle);idle=setTimeout(()=>controller.abort(new Error(message)),options.idleMs??45000);};
  const total=setTimeout(()=>controller.abort(new Error(message)),options.totalMs??300000);
  let reader:ReadableStreamDefaultReader<Uint8Array>|undefined;
  touch();
  try{
    const response=await fetch(url,{...init,signal:controller.signal});
    options.onStatus?.(response.status);
    if(!response.ok||!response.body)throw new Error(`${response.status} ${response.statusText}`);
    runId=response.headers.get('X-NIVA-Run-Id')||'';
    reader=response.body.getReader();
    const decoder=new TextDecoder();let buffer='',bytes=0;
    const deliver=(line:string)=>{
      if(!line.trim())return;
      if(line.length>4*1024*1024)throw new Error('ข้อมูลตอบกลับมีขนาดเกินกำหนด');
      const event=JSON.parse(line) as T;
      if(!event||typeof event.event!=='string'||typeof event.run_id!=='string'||!event.run_id||event.run_id.length>100||runId&&event.run_id!==runId)throw new Error('คำตอบไม่ตรงกับงานที่กำลังรอ');
      runId=event.run_id;
      onEvent(event);
      if(event.event==='completed')completed=true;
      if(event.event==='closed'&&!completed)throw new Error('การเชื่อมต่อจบก่อนยืนยันผลค่ะ ยังไม่ส่งคำสั่งซ้ำเอง');
    };
    while(true){
      const {done,value}=await reader.read();
      if(controller.signal.aborted)throw controller.signal.reason;
      touch();bytes+=value?.byteLength||0;
      if(bytes>8*1024*1024)throw new Error('ข้อมูลตอบกลับมีขนาดเกินกำหนด');
      buffer+=decoder.decode(value||new Uint8Array(),{stream:!done});
      const lines=buffer.split('\n');buffer=lines.pop()||'';
      for(const line of lines){
        deliver(line);
        if(completed)return runId;
      }
      if(buffer.length>4*1024*1024)throw new Error('ข้อมูลตอบกลับมีขนาดเกินกำหนด');
      if(done){if(buffer.trim())deliver(buffer);break;}
    }
    if(!completed)throw new Error('การเชื่อมต่อจบก่อนยืนยันผลค่ะ ยังไม่ส่งคำสั่งซ้ำเอง');
    return runId;
  }catch(error){
    if(runId&&!completed)options.abandon?.(runId);
    throw controller.signal.aborted?controller.signal.reason:error;
  }finally{
    clearTimeout(idle!);clearTimeout(total);upstream?.removeEventListener('abort',cancel);
    if(reader){void reader.cancel().catch(()=>{});reader.releaseLock();}
  }
}
