"use client";
import { useEffect, useRef, useState } from "react";
import { RefreshCcw, X, Maximize2, MapPin, Play, Pause } from "lucide-react";
import { RadarImageViewport } from "@/components/dashboard/RadarImageViewport";
import { latestRadar, radarHistory, radarViewport, trafficDocument, type LiveEnvironment } from "@/lib/live-environment";
import { ENVIRONMENT_CONTROL_EVENT, forecastMapUrl, type EnvironmentControl } from "@/lib/environment-command";

export function LiveEnvironmentView({ location, messageId }: { location: LiveEnvironment; messageId?: string }) {
  const [open, setOpen] = useState(false);
  const [revision, setRevision] = useState(0);
  const [frame, setFrame] = useState<ReturnType<typeof latestRadar>>();
  const [frames, setFrames] = useState<Array<ReturnType<typeof latestRadar>>>([]);
  const [playing, setPlaying] = useState(false);
  const [baseMap, setBaseMap] = useState(true);
  const loadedRadar = useRef(new Set<string>());
  const [error, setError] = useState("");
  const [loaded, setLoaded] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const [forecast, setForecast] = useState(false);
  const [view, setView] = useState({ latitude: location.latitude, longitude: location.longitude, label: location.locationLabel, zoom: 7 });
  const dialog = useRef<HTMLDialogElement>(null);
  const appliedControl = useRef<string | null>(null);
  const section = useRef<HTMLElement>(null);
  useEffect(() => {
    const handle = (event: Event) => {
      const detail = (event as CustomEvent<{ messageId: string; control: EnvironmentControl }>).detail;
      if (!messageId || detail?.messageId !== messageId) return;
      const control = detail.control;
      if (!control || appliedControl.current === control.token) return;
      appliedControl.current = control.token;
      const action = control.action;
      if (action === "close") {
        setOpen(false); setExpanded(false); setPlaying(false);
        return;
      }
      setOpen(true);
      if (action === "forecast" && location.kind === "weather") {
        setForecast(true); setExpanded(true);
        return;
      }
      if (action === "open" || action === "play" || action === "expand") setForecast(false);
      if (action === "pause") setPlaying(false);
      else if (action === "play" && location.kind === "weather") { setPlaying(true); setExpanded(true); }
      else if (action === "open" || action === "expand") setExpanded(location.kind === "weather");
      else if (action === "refresh") {
        loadedRadar.current.clear(); setLoaded(false); setFrame(undefined); setError(""); setRevision(value => value + 1);
      } else if (action === "thailand" || action === "bangkok") {
        loadedRadar.current.clear(); setLoaded(false); setError("");
        setView(action === "thailand" ? { latitude: 13, longitude: 101, label: "ประเทศไทย", zoom: 5 }
          : { latitude: 13.7563, longitude: 100.5018, label: "กรุงเทพฯ", zoom: 7 });
        setExpanded(location.kind === "weather");
      }
      section.current?.scrollIntoView({ block: "center", behavior: "instant" });
    };
    window.addEventListener(ENVIRONMENT_CONTROL_EVENT, handle);
    return () => window.removeEventListener(ENVIRONMENT_CONTROL_EVENT, handle);
  }, [messageId, location.kind]);
  useEffect(() => {
    if (expanded) dialog.current?.showModal();
    else dialog.current?.close();
  }, [expanded]);
  const key = process.env.NEXT_PUBLIC_LONGDO_MAP_KEY || "";
  useEffect(() => {
    if (!open || forecast || location.kind !== "weather") return;
    const controller = new AbortController();
    const timeout = setTimeout(() => { setError("แหล่งเรดาร์ตอบกลับช้า กรุณาลองใหม่"); controller.abort(); }, 12000);
    void fetch("https://api.rainviewer.com/public/weather-maps.json", { signal: controller.signal }).then(async response => {
      if (!response.ok) throw Error("ติดต่อแหล่งเรดาร์ไม่ได้");
      const values = radarHistory(await response.json());
      if (!controller.signal.aborted) { loadedRadar.current.clear(); setFrames(values); setFrame(values.at(-1)); }
    }).catch(() => { if (!controller.signal.aborted) setError("โหลดเรดาร์ไม่ได้ ลองรีเฟรชหรือเปิดต้นทาง"); })
      .finally(() => clearTimeout(timeout));
    const timer = setInterval(() => { if (!document.hidden) { setFrame(undefined); setError(""); setLoaded(false); setRevision(value => value + 1); } }, 300000);
    return () => { controller.abort(); clearTimeout(timeout); clearInterval(timer); };
  }, [open, forecast, location.kind, revision]);
  useEffect(() => {
    if (!open || !frame || loaded || error) return;
    const timer = setTimeout(() => setError("โหลดภาพไม่สำเร็จภายในเวลาที่กำหนด"), 15000);
    return () => clearTimeout(timer);
  }, [open, frame, loaded, error]);
  useEffect(() => {
    if (!open || !playing || !loaded || error || frames.length < 2 || document.hidden) return;
    const timer = setTimeout(() => {
      loadedRadar.current.clear();
      setLoaded(false);
      setFrame(current => frames[(frames.findIndex(item => item.path === current?.path) + 1) % frames.length]);
    }, 3000);
    return () => clearTimeout(timer);
  }, [open, playing, loaded, error, frames]);
  const tiles = radarViewport(view.latitude, view.longitude, view.zoom);
  const changeView = (next: typeof view) => { loadedRadar.current.clear(); setView(next); setLoaded(false); setError(""); };
  const map = () => <>
    <div className="flex flex-wrap items-center gap-3 py-2">
      <button type="button" aria-pressed={view.label === "กรุงเทพฯ"} onClick={() => changeView({ latitude: 13.7563, longitude: 100.5018, label: "กรุงเทพฯ", zoom: 7 })}>กรุงเทพฯ</button>
      <button type="button" aria-pressed={view.label === "ประเทศไทย"} onClick={() => changeView({ latitude: 13, longitude: 101, label: "ประเทศไทย", zoom: 5 })}>ประเทศไทย</button>
      <button type="button" title="พื้นที่ตามคำขอ" aria-label="พื้นที่ตามคำขอ" onClick={() => changeView({ latitude: location.latitude, longitude: location.longitude, label: location.locationLabel, zoom: 7 })}><MapPin size={18} /></button>
      <span>{view.label}</span>
      <button type="button" aria-label={expanded ? "ปิดภาพขยาย" : "ขยายภาพ"} title={expanded ? "ปิดภาพขยาย" : "ขยายภาพ"} className="ml-auto" onClick={() => setExpanded(!expanded)}>{expanded ? <X size={20} /> : <Maximize2 size={20} />}</button>
    </div>
    <div className="flex flex-wrap items-center gap-3 pb-2">
      <button type="button" aria-label={playing ? "หยุดภาพย้อนหลัง" : "เล่นภาพย้อนหลัง"} title={playing ? "หยุดภาพย้อนหลัง" : "เล่นภาพย้อนหลัง"} disabled={frames.length < 2} onClick={() => setPlaying(!playing)}>{playing ? <Pause size={18} /> : <Play size={18} />}</button>
      <input type="range" aria-label="เวลาเรดาร์ย้อนหลัง" min={0} max={Math.max(0, frames.length - 1)} value={Math.max(0, frames.findIndex(item => item.path === frame?.path))} onChange={event => { setPlaying(false); loadedRadar.current.clear(); setLoaded(false); setFrame(frames[Number(event.target.value)]); }} className="min-w-0 flex-1" />
      <label className="flex items-center gap-2"><input type="checkbox" checked={baseMap} onChange={event => setBaseMap(event.target.checked)} />แผนที่พื้นหลัง</label>
    </div>
    <p className="pb-2 text-sm">{playing ? "กำลังเล่นภาพตรวจวัดย้อนหลัง" : "ภาพตรวจวัดฝน"} · {frame && new Date(frame.time * 1000).toLocaleTimeString("th-TH", { timeZone: "Asia/Bangkok" })}{!loaded ? " · กำลังโหลดชั้นฝน" : " · โหลดชั้นฝนครบแล้ว"}</p>
    <RadarImageViewport key={`${view.latitude}:${view.longitude}:${view.zoom}`} label={`เรดาร์บริเวณ ${view.label}`} expanded={expanded} onExpand={() => setExpanded(true)}>
      {/* eslint-disable @next/next/no-img-element -- Original attributed provider tiles. */}
      {frame && tiles.map(tile => <div key={`${tile.z}:${tile.x}:${tile.y}`} className="absolute aspect-square" style={{ left: `${tile.left}%`, top: `${tile.top}%`, width: "50%" }}>
        {baseMap && <img alt="" src={`https://tile.openstreetmap.org/${tile.z}/${tile.x}/${tile.y}.png`} className="absolute inset-0 h-full w-full opacity-60" onError={() => setError("โหลดแผนที่พื้นฐานไม่ได้")} />}
        <img alt="" src={`${frame.host}${frame.path}/256/${tile.z}/${tile.x}/${tile.y}/2/1_1.png`} className="absolute inset-0 h-full w-full" onLoad={() => { loadedRadar.current.add(`${tile.z}:${tile.x}:${tile.y}`); if (loadedRadar.current.size >= tiles.length) setLoaded(true); }} onError={() => setError("โหลดภาพเรดาร์บางส่วนไม่ได้")} />
        <img alt="" src={`${frame.host}/v2/coverage/0/256/${tile.z}/${tile.x}/${tile.y}/0/0_0.png`} className="absolute inset-0 h-full w-full" onError={() => setError("ตรวจพื้นที่ครอบคลุมเรดาร์ไม่ได้")} />
      </div>)}
      {/* eslint-enable @next/next/no-img-element */}
      <span aria-hidden="true" className="absolute left-1/2 top-1/2 size-3 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-white bg-red-600 shadow" />
    </RadarImageViewport>
  </>;
  const source = location.kind === "weather" ? "https://www.rainviewer.com/" : "https://traffic.longdo.com/main/";
  return <section ref={section} className="my-3 min-w-0 border-t border-white/15 pt-3">
    <div className="flex flex-wrap items-center gap-3 text-sm">
      <button type="button" onClick={() => { setOpen(value => !value); setFrame(undefined); setError(""); setLoaded(false); }} className="text-emerald-300">{open ? "ซ่อนภาพ" : location.kind === "weather" ? "ดูเรดาร์ล่าสุด" : "ดูแผนที่จราจร"}</button>
      <span>{location.locationLabel}</span>
      {open ? <><button type="button" title="รีเฟรชภาพ" aria-label="รีเฟรชภาพ" onClick={() => { setRevision(value => value + 1); setFrame(undefined); setLoaded(false); setError(""); }}><RefreshCcw size={18} /></button><button type="button" title="ปิดภาพ" aria-label="ปิดภาพ" onClick={() => { setOpen(false); setFrame(undefined); setLoaded(false); setError(""); }}><X size={18} /></button></> : null}
      <a href={source} target="_blank" rel="noreferrer">เปิดต้นทาง</a>
    </div>
    {open ? <div className="mt-3 space-y-2 text-sm">
      <p>เชื่อมต่อผู้ให้บริการภาพภายนอก ไม่ส่งภาพให้โมเดลโดยอัตโนมัติ</p>
      {location.kind === "traffic" ? key ? <iframe key={revision} title="แผนที่จราจร Longdo" sandbox="allow-scripts" srcDoc={trafficDocument(key, location)} className="h-[420px] w-full border-0" /> : <p>ยังไม่ได้ตั้งคีย์ Longdo สำหรับแผนที่ กรุณาเปิดต้นทางเพื่อดูจราจรสด</p> : <>
        {error ? <p role="alert">{error}</p> : !frame ? <p role="status">กำลังโหลดเรดาร์…</p> : <>
          <p>เวลาเฟรม {new Date(frame.time * 1000).toLocaleString("th-TH", { timeZone: "Asia/Bangkok" })} น. (กรุงเทพฯ){frame.stale ? " · ข้อมูลเกิน 30 นาที ไม่ใช่ภาพปัจจุบัน" : ""}</p>
          {!expanded && map()}
          <p>ภาพเรดาร์เป็นข้อมูลฝน ไม่ใช่ภาพเมฆหรือพยากรณ์ล่วงหน้า สีดำคือพื้นที่ไม่มีข้อมูล ไม่ได้หมายถึงไม่มีฝน เวลาเฟรมไม่ใช่เวลาตรวจวัดของทุกจุด</p>
        </>}
        <p><a href="https://www.rainviewer.com/" target="_blank" rel="noreferrer">Weather data by RainViewer</a> · <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">© OpenStreetMap contributors</a></p>
      </>}
    </div> : null}
    <dialog ref={dialog} onClose={() => { setExpanded(false); setForecast(false); }} aria-label={forecast ? "แบบจำลองพยากรณ์อากาศ" : "ภาพเรดาร์ขยาย"} className="m-auto max-h-[95vh] w-[min(94vw,1000px)] overflow-auto border border-white/20 bg-neutral-950 p-4 text-white backdrop:bg-black/80">
      {expanded && forecast ? <>
        <div className="mb-3 flex items-center justify-between gap-3"><strong>แบบจำลองพยากรณ์ · {view.label}</strong><button type="button" title="ปิดภาพขยาย" aria-label="ปิดภาพขยาย" onClick={() => setExpanded(false)}><X size={20} /></button></div>
        <iframe key={`${view.latitude}:${view.longitude}:${revision}`} title="แบบจำลองอากาศ Windy" src={forecastMapUrl(view, view.zoom)} sandbox="allow-scripts allow-same-origin" className="h-[65vh] min-h-[320px] w-full border-0" />
        <p className="mt-2 text-sm">พยากรณ์จากแบบจำลอง ไม่ใช่การตรวจวัดจริง โปรดตรวจเวลาและรุ่นแบบจำลองในแผนที่ · <a href={forecastMapUrl(view, view.zoom)} target="_blank" rel="noreferrer">เปิด Windy ต้นทาง</a></p>
      </> : <>
      {expanded && !frame && !error ? <p role="status">กำลังโหลดเรดาร์…</p> : null}
      {expanded && map()}
      <p role="alert">{error}</p>
      {frame && <p>เวลาเฟรม {new Date(frame.time * 1000).toLocaleString("th-TH", { timeZone: "Asia/Bangkok" })}{frame.stale ? " · ข้อมูลเกิน 30 นาที" : ""}</p>}
      <p>เรดาร์ฝน ไม่ใช่ภาพเมฆหรือพยากรณ์ สีดำคือพื้นที่ไม่มีข้อมูล</p>
      <p><a href="https://www.rainviewer.com/" target="_blank" rel="noreferrer">Weather data by RainViewer</a> · <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">© OpenStreetMap contributors</a></p>
      </>}
    </dialog>
  </section>;
}
