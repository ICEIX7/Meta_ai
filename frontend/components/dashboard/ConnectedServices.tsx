"use client";
import { useEffect, useState } from "react";
import { ExternalLink, RefreshCcw, Unplug } from "lucide-react";
import { Button } from "@/components/ui/button";
import { connectCanva, disconnectCanva, getCanvaConnection, getReviewerSettings, selectReviewer, type ReviewerSettings, type CanvaConnection } from "@/lib/api";
import {getCloudTextStatus,setCloudTextEnabled,type CloudTextStatus} from '@/lib/api';

export function ConnectedServices({ onReviewerChange }: { onReviewerChange: () => void }) {
  const [connection, setConnection] = useState<CanvaConnection | null>(null);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [reviewer, setReviewer] = useState<ReviewerSettings | null>(null);
  const [cloud,setCloud]=useState<CloudTextStatus|null>(null);
  useEffect(() => {
    let active = true;
    const refresh = () => { void getCanvaConnection().then((value) => { if (active) setConnection(value); }).catch(() => {}); };
    refresh();
    void getReviewerSettings().then((value) => { if (active) setReviewer(value); }).catch(() => {});
    void getCloudTextStatus().then(value=>{if(active)setCloud(value);}).catch(()=>{});
    window.addEventListener("focus", refresh);
    return () => { active = false; window.removeEventListener("focus", refresh); };
  }, []);

  async function update(action: "connect" | "disconnect" | "refresh") {
    setBusy(true);
    setMessage("");
    try {
      if (action === "connect") {
        const { url } = await connectCanva();
        const target = new URL(url);
        if (target.origin !== "https://www.canva.com" || target.pathname !== "/api/oauth/authorize") throw new Error("Canva authorization URL is invalid");
        const bridge = (window as Window & { nivaDesktop?: { openExternal: (url: string) => Promise<unknown> } }).nivaDesktop;
        if (bridge) await bridge.openExternal(url);
        else window.open(url, "_blank", "noopener,noreferrer");
        setMessage("รออนุญาตบัญชี Canva");
      } else if (action === "disconnect") {
        if (!window.confirm("ยกเลิกสิทธิ์เชื่อมต่อ Canva ของ NIVA หรือไม่?")) return;
        await disconnectCanva();
      }
      setConnection(await getCanvaConnection());
    } catch (error) { setMessage(error instanceof Error ? error.message : "เชื่อมต่อไม่สำเร็จ"); }
    finally { setBusy(false); }
  }

  return <section className="flex flex-col gap-2 border-t border-border py-3" aria-label="บริการที่เชื่อมต่อ">
    <label className="flex flex-col gap-2 text-sm">สมองหลัก
      <select aria-label="สมองหลัก" className="min-w-0 rounded-md border border-border bg-background p-2" value={cloud?.enabled?'cloud':'local'} disabled={busy||!cloud?.available} onChange={async event=>{
        const enabled=event.target.value==='cloud';
        if(enabled&&!window.confirm(cloud?.free_tier?'ใช้ Typhoon โควตาฟรี โดยส่งข้อความและบริบทที่เลือกออกจากเครื่อง? เสียงดิบยังประมวลผลในเครื่อง และไม่สลับไป API เสียเงิน':'ใช้ GPT ผ่าน OpenAI API โดยส่งข้อความและบริบทที่เลือกออกจากเครื่อง และมีค่า API ตามการใช้งาน? เสียงดิบยังประมวลผลในเครื่อง'))return;
        setBusy(true);setMessage('');
        try{setCloud(await setCloudTextEnabled(enabled));onReviewerChange();}
        catch(error){setMessage(error instanceof Error?error.message:'เปลี่ยนโมเดลไม่สำเร็จ');}
        finally{setBusy(false);}
      }}>
        <option value="local">Qwen · ในเครื่อง</option>
        <option value="cloud">{cloud?.free_tier?'Typhoon · โควตาฟรี':'GPT'} · {cloud?.model||'OpenAI API'} · คลาวด์</option>
      </select>
    </label>
    {cloud?<p className="text-xs text-muted-foreground">{cloud.available?(cloud.enabled?(cloud.free_tier?'Typhoon · โควตาฟรี · ไม่ใช้ API เสียเงิน':'เปิดส่งข้อความและบริบทที่เลือกไป OpenAI · มีค่า API'):'ปิดการส่งข้อความไปคลาวด์'): 'ยังไม่ได้ตั้งค่าสิทธิ์คลาวด์สำหรับแอปนี้'} · เสียงในเครื่อง</p>:null}
    {cloud?.quota_blocked?<p role="status" className="text-sm text-amber-400">{cloud.free_tier?'ถึงขีดจำกัดโควตาฟรีชั่วคราว ลองใหม่ภายหลังหรือเลือก Qwen ในเครื่อง':'เครดิต OpenAI API หมด ยังไม่ได้รับคำตอบจาก GPT'}</p>:null}
    <label className="flex flex-col gap-2 text-sm">โมเดลผู้ตรวจ
      <select className="min-w-0 rounded-md border border-border bg-background p-2" value={reviewer?.provider || ""} disabled={busy || !reviewer} onChange={async (event) => {
        const provider = event.target.value;
        setBusy(true);
        try { setReviewer(await selectReviewer(provider)); onReviewerChange(); }
        catch (error) { setMessage(error instanceof Error ? error.message : "ตั้งค่าไม่สำเร็จ"); }
        finally { setBusy(false); }
      }}>
        <option value="">ไม่ใช้โมเดลผู้ตรวจ</option>
        {reviewer?.providers.map((item) => <option key={item.provider} value={item.provider} disabled={!item.configured}>{item.provider}{item.configured ? "" : " (ยังไม่พร้อม)"}</option>)}
      </select>
    </label>
    <div className="flex flex-wrap items-center justify-between gap-2">
      <strong className="text-sm">Canva</strong>
      <span className="text-xs text-muted-foreground">{connection?.connected ? "อนุญาตบัญชีแล้ว" : connection?.configured ? "ยังไม่เชื่อมบัญชี" : "ยังไม่ได้ตั้งค่า Client ID / Secret"}</span>
    </div>
    <div className="flex flex-wrap gap-2">
      <Button size="sm" variant="outline" disabled={busy || !connection?.configured} onClick={() => void update(connection?.connected ? "disconnect" : "connect")}>
        {connection?.connected ? <Unplug className="size-4" /> : <ExternalLink className="size-4" />}
        {connection?.connected ? "ยกเลิกการเชื่อมต่อ" : "เชื่อมบัญชี Canva"}
      </Button>
      <Button size="icon-sm" variant="outline" disabled={busy} aria-label="ตรวจสถานะ Canva" title="ตรวจสถานะ Canva" onClick={() => void update("refresh")}><RefreshCcw className="size-4" /></Button>
    </div>
    {message ? <p role="status" className="break-words text-sm">{message}</p> : null}
  </section>;
}
