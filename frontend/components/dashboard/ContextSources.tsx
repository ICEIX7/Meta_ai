"use client";

import { useEffect, useState } from "react";
import { Layers, RefreshCcw, Square, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cancelBackgroundTask, getEditorContext, getWorkActivity, listBackgroundTasks, type BackgroundTask, type WorkActivity } from "@/lib/api";
import type { ContextSelection } from "@/lib/context-selection";
import { inventoryIsFresh, type ContextInventory } from "@/lib/context-inventory";

const labels: Record<keyof ContextSelection, string> = {
  foreground: "หน้าต่างล่าสุด", browser: "เนื้อหาหน้าเว็บ", editor: "ไฟล์ VS Code ที่แชร์",
  activity: "สถานะงาน VS Code", inventory: "รายชื่อโปรแกรมและแท็บ", link: "ผูกเว็บกับ editor ในงานนี้",
};
const statuses: Record<string, string> = { queued: "รอคิว", running: "กำลังทำ", cancelling: "กำลังหยุด", completed: "ตอบกลับแล้ว", needs_attention: "รอคุณตรวจ", failed: "ไม่สำเร็จ", cancelled: "ยกเลิกแล้ว" };

export function ContextSources({ enabled, chatId, selection, onChange, foreground, project, background, onBackground, documentApp, onDocumentApp, inventory }: {
  enabled: boolean; chatId: string; selection: ContextSelection; onChange: (value: ContextSelection) => void;
  foreground: string; project: string; background: boolean; onBackground: (value: boolean) => void;
  documentApp: string; onDocumentApp: (value: string) => void;
  inventory?: ContextInventory | null;
}) {
  const [open, setOpen] = useState(false);
  const [editor, setEditor] = useState("");
  const [tasks, setTasks] = useState<BackgroundTask[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [work, setWork] = useState<WorkActivity | null>(null);
  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    const poll = async () => {
      try {
        const result = await listBackgroundTasks();
        if (!cancelled) { setTasks(result.tasks); setError(""); }
      } catch { if (!cancelled) setError("อ่านรายการงานไม่ได้"); }
      if (enabled && selection.activity) {
        try { const result = await getWorkActivity(); if (!cancelled) setWork(result); }
        catch { if (!cancelled) setWork({ available: false }); }
      }
    };
    void poll();
    const timer = window.setInterval(() => void poll(), 5000);
    return () => { cancelled = true; window.clearInterval(timer); };
  }, [open, chatId, enabled, selection.activity]);
  const current = tasks.filter(task => task.chat_id === chatId);
  const inventoryFresh = inventoryIsFresh(inventory);
  return <div className="min-w-0">
    <Button type="button" variant="outline" size="sm" aria-expanded={open} onClick={() => setOpen(!open)}><Layers className="size-4" />บริบทและงาน</Button>
    {open ? <section aria-label="บริบทและงาน" className="mt-3 flex max-h-[min(20rem,28dvh)] min-w-0 flex-col gap-3 overflow-auto border-y border-border py-3 text-sm [&>*]:shrink-0">
      <div className="flex items-center justify-between gap-2"><strong>แหล่งข้อมูลของแชตนี้</strong><Button type="button" size="icon-sm" variant="ghost" title="ปิด" aria-label="ปิดแหล่งข้อมูล" onClick={() => setOpen(false)}><X className="size-4" /></Button></div>
      <p className="break-words text-muted-foreground">{enabled ? foreground || "ยังไม่มีหน้าต่างที่อ่านได้" : "ปิดรับบริบท"}</p>
      {selection.inventory ? <div className="min-w-0 border-b border-border pb-3">
        <p role="status">{inventoryFresh ? `พบ ${inventory?.applications?.length || 0} โปรแกรม · ${inventory?.tabs?.length || 0} แท็บที่อ่านได้` : "รายการแอปและแท็บยังไม่พร้อม หรือข้อมูลเกิน 30 วินาที"}</p>
        {inventory?.observedAt ? <p className="text-muted-foreground">สำรวจเมื่อ {new Date(inventory.observedAt).toLocaleTimeString("th-TH")}</p> : null}
        {inventoryFresh ? <>
          <details><summary className="cursor-pointer py-2">โปรแกรมและหน้าต่าง</summary>
            <ul className="space-y-2">{inventory?.applications?.map((app, index) => <li className="break-words" key={`${app.appName}-${index}`}>
              {app.appName}{app.windows?.length ? <span className="text-muted-foreground"> · {app.windows.map(window => window.title).join(" · ")}</span> : null}
            </li>)}</ul>
          </details>
          <details><summary className="cursor-pointer py-2">แท็บเบราว์เซอร์</summary>
            <ul className="space-y-2">{inventory?.tabs?.map((tab, index) => <li className="break-words" key={`${tab.browser}-${index}`}>{tab.title || tab.domain}<span className="text-muted-foreground"> · {tab.browser} · {tab.domain}</span></li>)}</ul>
          </details>
        </> : null}
        {inventory?.limitations?.length ? <details><summary className="cursor-pointer py-2">แหล่งข้อมูลที่ยังอ่านไม่ครบ</summary><ul className="space-y-1 text-muted-foreground">{inventory.limitations.map((item, index) => <li key={index} className="break-words">{item}</li>)}</ul></details> : null}
      </div> : null}
      {selection.activity ? <div className="min-w-0 border-b border-border pb-3">
        <strong>หลักฐานงานจาก Editor Bridge</strong>
        {work?.available ? <>
          <p className="break-words">{work.project} · {work.file}</p>
          <p>เปิด {work.open_minutes} นาที · ทำงานที่ตรวจพบ {work.active_minutes} นาที · {work.dirty ? "ยังไม่บันทึก" : "บันทึกแล้ว"}</p>
          <p>ข้อผิดพลาดไฟล์ปัจจุบัน {work.errors ?? "ไม่ทราบ"}{work.git_available ? ` · ไฟล์เปลี่ยน ${work.changed_files ?? "ไม่ทราบ"} · commit รอส่ง ${work.ahead ?? "ไม่ทราบ"}` : " · ยังอ่านสถานะ Git ไม่ได้"}</p>
          <p className="text-muted-foreground">ยังไม่ได้ประเมินความสมบูรณ์ของงานจากเวลาเปิดหรือจำนวนไฟล์</p>
        </> : <p className="text-muted-foreground">ยังไม่มีหลักฐานงานปัจจุบันจาก Editor Bridge</p>}
      </div> : null}
      {project ? <p className="break-all">{project}</p> : null}
      <div className="grid gap-2 sm:grid-cols-2">{(Object.keys(labels) as Array<keyof ContextSelection>).map(key => <label key={key} className="flex items-center gap-2">
        <input type="checkbox" checked={selection[key]} disabled={!enabled} onChange={event => onChange({ ...selection, [key]: event.target.checked })} />{labels[key]}
      </label>)}</div>
      <label className="flex flex-wrap items-center gap-2">เอกสารจากโปรแกรมอื่น
        <select aria-label="โปรแกรมเอกสาร" disabled={!enabled} value={documentApp} onChange={event => onDocumentApp(event.target.value)} className="min-w-0 rounded border border-border bg-background p-2">
          <option value="">ไม่แชร์</option><option value="auto">โปรแกรมที่ใช้อยู่ล่าสุด</option>{['TextEdit', 'Notes', 'Pages', 'Numbers', 'Keynote', 'Preview'].map(app => <option key={app}>{app}</option>)}
        </select>
      </label>
      <div className="flex items-center gap-2"><Button type="button" size="icon-sm" variant="outline" title="ตรวจ editor ที่แชร์" aria-label="ตรวจ editor ที่แชร์" disabled={busy || !enabled || !selection.editor} onClick={async () => {
        setBusy(true);
        try { const result = await getEditorContext(); setEditor(result.available ? `${result.path} · ${result.dirty ? "ยังไม่บันทึก" : "บันทึกแล้ว"}` : "ยังไม่มี editor ที่แชร์ หรือหมดอายุแล้ว"); }
        catch { setEditor("เชื่อมต่อ Editor Bridge ไม่ได้"); }
        finally { setBusy(false); }
      }}><RefreshCcw className="size-4" /></Button><span className="break-words" role="status">{editor}</span></div>
      <label className="flex items-center gap-2"><input type="checkbox" checked={background} onChange={event => onBackground(event.target.checked)} />ส่งคำสั่งถัดไปเป็นงานเบื้องหลัง</label>
      <strong>งานของแชตนี้</strong>
      {current.length ? current.map(task => <div key={task.id} className="flex min-w-0 items-start justify-between gap-2 border-b border-border py-2">
        <div className="min-w-0"><p className="break-words">{task.command}</p><span className="text-muted-foreground">{statuses[task.status] || task.status}</span>
          {task.progress && ["queued", "running"].includes(task.status) ? <p className="mt-1 break-words text-muted-foreground">{task.progress.label} · {task.progress.detail}</p> : null}
          {task.result?.response ? <p className="mt-2 whitespace-pre-wrap break-words">{String(task.result.response)}</p> : null}
          {task.error ? <p role="alert">{task.error}</p> : null}</div>
        {["queued", "running"].includes(task.status) ? <Button type="button" variant="outline" size="icon-sm" title="ยกเลิกงาน" aria-label="ยกเลิกงาน" onClick={async () => { try { await cancelBackgroundTask(task.id); setTasks((await listBackgroundTasks()).tasks); } catch { setError("ยกเลิกงานไม่สำเร็จ"); } }}><Square className="size-4" /></Button> : null}
      </div>) : <p className="text-muted-foreground">ยังไม่มีงานเบื้องหลังในแชตนี้</p>}
      {error ? <p role="alert">{error}</p> : null}
    </section> : null}
  </div>;
}
