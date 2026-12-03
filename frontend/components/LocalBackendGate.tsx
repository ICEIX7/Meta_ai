"use client";

import { useEffect, useState, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { backendBaseUrl, backendUnauthorizedEvent, pairingHeaders } from "@/lib/backend-connection";

export function LocalBackendGate({ children }: { children: ReactNode }) {
  const [required, setRequired] = useState(false);
  const [ready, setReady] = useState(false);
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    let retry: ReturnType<typeof setTimeout>;
    const unauthorized = () => { setRequired(true); setReady(false); };
    const check = async () => {
      try {
        const base = await backendBaseUrl();
        const response = await fetch(`${base}/runtime/models`, { redirect: "error",
          signal: AbortSignal.any([controller.signal, AbortSignal.timeout(5000)]), headers: pairingHeaders(base) });
        if (controller.signal.aborted) return;
        setRequired(response.status === 401);
        setReady(response.ok);
        if (response.ok || response.status === 401) return;
        setStatus("ระบบยังไม่พร้อม กำลังเชื่อมต่อใหม่");
      } catch {
        if (controller.signal.aborted) return;
        setStatus("ยังเชื่อมต่อระบบไม่ได้ กำลังลองใหม่");
      }
      retry = setTimeout(() => void check(), 3000);
    };
    window.addEventListener(backendUnauthorizedEvent, unauthorized);
    void check();
    return () => { controller.abort(); clearTimeout(retry); window.removeEventListener(backendUnauthorizedEvent, unauthorized); };
  }, []);

  if (ready && !required) return children;
  if (!required) return <main className="flex min-h-screen items-center justify-center px-6">
    <p role="status">{status || "กำลังเชื่อมต่อ NIVA…"}</p>
  </main>;
  return <main className="mx-auto flex min-h-screen max-w-lg flex-col justify-center gap-5 px-6">
    <h1 className="text-2xl font-semibold">เชื่อมต่อ NIVA</h1>
    <label className="flex flex-col gap-2 text-sm">
      ไฟล์รหัสเชื่อมต่อ
      <input type="file" disabled={busy} className="max-w-full rounded-md border border-border p-3" onChange={async (event) => {
        const file = event.target.files?.[0];
        if (!file) return;
        setBusy(true);
        setStatus("");
        try {
          const base = await backendBaseUrl();
          const target = new URL(base);
          if (target.protocol !== "http:" || !["127.0.0.1", "localhost", "[::1]"].includes(target.hostname)) throw new Error("รองรับการเชื่อมต่อ backend ในเครื่องเท่านั้น");
          if (file.size > 512) throw new Error("ไฟล์รหัสเชื่อมต่อไม่ถูกต้อง");
          const token = (await file.text()).trim();
          const response = await fetch(`${base}/runtime/models`, { redirect: "error", signal: AbortSignal.timeout(5000), headers: { "X-NIVA-API-Token": token } });
          if (!response.ok) throw new Error("รหัสเชื่อมต่อไม่ถูกต้อง หรือ backend ยังไม่พร้อม");
          window.sessionStorage.setItem("niva:api-token", token);
          window.location.reload();
        } catch (error) { setStatus(error instanceof Error ? error.message : "เชื่อมต่อไม่สำเร็จ"); }
        finally { setBusy(false); }
      }} />
    </label>
    <p className="break-all text-sm text-muted-foreground">backend/data/api-token</p>
    <p role="status" className="text-sm">{busy ? "กำลังเชื่อมต่อ…" : status}</p>
    <Button variant="outline" disabled={busy} onClick={() => window.location.reload()}>ตรวจการเชื่อมต่ออีกครั้ง</Button>
  </main>;
}
