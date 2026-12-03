"use client";

import {useCallback,useEffect,useRef,useState} from 'react';
import {RefreshCcw,Trash2,Save,Loader2} from 'lucide-react';
import {Dialog,DialogContent,DialogTitle,DialogDescription} from '@/components/ui/dialog';
import {Button} from '@/components/ui/button';
import {acknowledgeTaskRecovery,listBackgroundTasks} from '@/lib/api';
import {inspectTable,prepareTable,listPreparedBatches,deletePreparedBatch,tableUpload,type TableUpload,type TableInspection,type PreparedBatch} from '@/lib/automation';

const field='min-w-0 w-full rounded-md border border-input bg-background px-3 py-2 text-sm';
type RecoveredJob={id:string;command:string;error?:string};

export function AutomationWorkbench({chatId,onClose}:{chatId:string;onClose:()=>void}) {
  const [upload,setUpload]=useState<TableUpload|null>(null);
  const [table,setTable]=useState<TableInspection|null>(null);
  const [mapping,setMapping]=useState<Record<string,string>>({});
  const [keyColumn,setKeyColumn]=useState('');
  const [name,setName]=useState('');
  const [target,setTarget]=useState('');
  const [batches,setBatches]=useState<PreparedBatch[]>([]);
  const [selected,setSelected]=useState<PreparedBatch|null>(null);
  const [jobs,setJobs]=useState<RecoveredJob[]>([]);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const [notice,setNotice]=useState('');
  const alive=useRef(true);
  const generation=useRef(0);
  useEffect(()=>{alive.current=true;return()=>{alive.current=false;};},[]);

  const refresh=useCallback(async()=> {
    const data=await listPreparedBatches(chatId);
    if(alive.current)setBatches(data.batches);
    const background=await listBackgroundTasks();
    if(alive.current)setJobs(background.tasks.filter(job=>job.chat_id===chatId&&job.recovered===true));
  },[chatId]);
  useEffect(()=>{void refresh().catch(exc=>{if(alive.current)setError(String(exc.message||exc));});},[refresh]);

  async function action(work:()=>Promise<void>) {
    if(busy)return;
    setBusy(true);setError('');setNotice('');
    try {await work();}catch(exc){if(alive.current)setError(exc instanceof Error?exc.message:'ทำรายการไม่ได้ค่ะ');}
    finally {if(alive.current)setBusy(false);}
  }
  async function inspect(data:TableUpload) {
    const ticket=++generation.current;
    setTable(null);setSelected(null);
    const result=await inspectTable(data);
    if(!alive.current||ticket!==generation.current)return;
    setUpload({...data,sheet:result.sheet});setTable(result);setMapping({});setKeyColumn(result.headers[0]);
  }

  return <Dialog open onOpenChange={open=>{if(!open)onClose();}}>
    <DialogContent overlayClassName="z-[200]" className="dark z-[201] sm:max-w-4xl max-h-[88dvh] overflow-y-auto rounded-lg">
      <DialogTitle className="pr-8">งานอัตโนมัติ</DialogTitle>
      <DialogDescription>เตรียมข้อมูล · ยังไม่ได้กรอกปลายทาง</DialogDescription>
      <div className="flex items-center justify-between gap-3 border-b pb-3">
        <label className="min-w-0 flex-1 text-sm">ไฟล์ CSV / Excel
          <input aria-label="ไฟล์ CSV / Excel" className={`${field} mt-1`} type="file" accept=".csv,.xlsx" disabled={busy} onChange={event=>{
            const file=event.target.files?.[0];
            if(file)void action(async()=>{setUpload(null);setTable(null);const data=await tableUpload(file);if(alive.current)await inspect(data);});
          }}/>
        </label>
        <Button size="icon-sm" variant="outline" title="โหลดแผนและงานค้างใหม่" aria-label="โหลดแผนและงานค้างใหม่" disabled={busy} onClick={()=>void action(refresh)}><RefreshCcw className="size-4"/></Button>
      </div>
      {busy?<p role="status" className="flex items-center gap-2"><Loader2 className="size-4 animate-spin"/>กำลังตรวจข้อมูล</p>:null}
      {error?<p role="alert" className="break-words text-red-400">{error}</p>:null}
      {notice?<p role="status" className="text-emerald-400">{notice}</p>:null}
      {table&&upload?<section className="space-y-4">
        <div className="grid gap-3 sm:grid-cols-2">
          {table.sheets.length?<label>ชีต<select className={field} value={table.sheet} disabled={busy} onChange={event=>void action(()=>inspect({...upload,sheet:event.target.value}))}>{table.sheets.map(sheet=><option key={sheet}>{sheet}</option>)}</select></label>:null}
          <label>ชื่อแผน<input className={field} maxLength={120} value={name} onChange={event=>setName(event.target.value)}/></label>
          <label>เว็บไซต์หรือโปรแกรมปลายทาง<input className={field} maxLength={500} value={target} onChange={event=>setTarget(event.target.value)}/></label>
          <label>คอลัมน์รหัสรายการ<select className={field} value={keyColumn} onChange={event=>setKeyColumn(event.target.value)}>{table.headers.map(header=><option key={header}>{header}</option>)}</select></label>
        </div>
        <h3 className="font-medium">จับคู่คอลัมน์ · {table.row_count} รายการ</h3>
        <div className="space-y-2">{table.headers.map(header=><div key={header} className="grid items-center gap-2 sm:grid-cols-2">
          <label className="flex min-w-0 items-center gap-2 break-all"><input type="checkbox" checked={header in mapping} onChange={event=>setMapping(previous=>{const next={...previous};if(event.target.checked)next[header]=header;else delete next[header];return next;})}/>{header}</label>
          {header in mapping?<input aria-label={`ช่องปลายทางสำหรับ ${header}`} className={field} value={mapping[header]} maxLength={120} onChange={event=>setMapping(previous=>({...previous,[header]:event.target.value}))}/>:<span className="text-muted-foreground">ไม่เก็บคอลัมน์นี้</span>}
        </div>)}</div>
        <div className="max-h-52 overflow-auto border-y"><table className="w-full text-left text-xs"><caption className="py-2 text-left">ตัวอย่างข้อมูล {table.sample.length} รายการแรก</caption><thead><tr>{table.headers.map(header=><th className="p-2" key={header}>{header}</th>)}</tr></thead><tbody>{table.sample.map((row,index)=><tr className="border-t" key={index}>{table.headers.map(header=><td className="max-w-64 break-words p-2" key={header}>{row[header]}</td>)}</tr>)}</tbody></table></div>
        <Button disabled={busy||!name.trim()||!target.trim()||!Object.keys(mapping).length} onClick={()=>void action(async()=>{
          const batch=await prepareTable({...upload,chat_id:chatId,name,target,key_column:keyColumn,mapping});
          if(!alive.current)return;
          setSelected(batch);setNotice('บันทึกแผนแล้ว ยังไม่ได้กรอกหรือส่งข้อมูลปลายทาง');await refresh();
        })}><Save className="size-4"/>ตรวจและบันทึกแผน</Button>
      </section>:null}
      <section className="space-y-2 border-t pt-3"><h3 className="font-medium">แผนในแชตนี้</h3>
        {!batches.length?<p className="text-muted-foreground">ยังไม่มีแผนที่บันทึก</p>:batches.map(batch=><div key={batch.id} className="flex items-start gap-2 border-b py-2">
          <button className="min-w-0 flex-1 text-left hover:underline" onClick={()=>setSelected(batch)}><span className="block break-words font-medium">{batch.name}</span><span className="block break-all text-xs text-muted-foreground">{batch.target} · {batch.counts.total} รายการ · ต้องตรวจ {batch.counts.needs_attention}</span></button>
          <Button size="icon-sm" variant="ghost" disabled={busy} aria-label={`ลบแผน ${batch.name}`} title="ลบแผน" onClick={()=>{if(window.confirm(`ลบแผน ${batch.name} และข้อมูลที่เก็บไว้?`))void action(async()=>{await deletePreparedBatch(chatId,batch.id);if(alive.current){setSelected(null);await refresh();}});}}><Trash2 className="size-4"/></Button>
        </div>)}
      </section>
      {selected?<section className="min-w-0 space-y-2 border-t pt-3"><h3 className="break-words font-medium">{selected.name} · ยังไม่ได้กรอก</h3><p className="text-sm text-amber-300">รอตัวเชื่อมปลายทางและการอนุมัติ · สำเร็จ 0 รายการ</p><div className="max-h-64 overflow-auto"><table className="w-full text-left text-xs"><thead><tr><th className="p-2">รหัส</th><th className="p-2">ข้อมูลปลายทาง</th><th className="p-2">ผลตรวจ</th></tr></thead><tbody>{selected.rows.map(row=><tr key={row.number} className="border-t align-top"><td className="max-w-40 break-all p-2">{row.key||'ไม่มีรหัส'}</td><td className="max-w-96 break-all p-2">{Object.entries(row.fields).map(([label,value])=><div key={label}>{label}: {value}</div>)}</td><td className="min-w-28 p-2">{row.errors.length?row.errors.join(' · '):'พร้อมเตรียม'}</td></tr>)}</tbody></table></div></section>:null}
      {jobs.length?<section className="space-y-2 border-t pt-3"><h3 className="font-medium">งานค้างจากครั้งก่อน · ไม่เริ่มซ้ำ</h3>{jobs.map(job=><div key={job.id} className="space-y-2 border-b py-2"><p className="break-words">{job.command}</p><p className="text-amber-300">{job.error}</p><Button variant="outline" disabled={busy} onClick={()=>{if(window.confirm('ตรวจผลที่ปลายทางแล้วใช่ไหม? รับทราบเท่านั้น ไม่ถือว่างานสำเร็จและไม่รันซ้ำ'))void action(async()=>{await acknowledgeTaskRecovery(job.id,chatId);await refresh();});}}>รับทราบหลังตรวจผล</Button></div>)}</section>:null}
    </DialogContent>
  </Dialog>;
}
