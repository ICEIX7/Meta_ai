export type LiveEnvironment = { kind: "weather" | "traffic"; latitude: number; longitude: number; locationLabel: string };

export function latestRadar(payload: unknown, now = Date.now()) {
  const data = payload as { host?: string; radar?: { past?: Array<{time: number; path: string}> } };
  if (data?.host !== "https://tilecache.rainviewer.com" || !Array.isArray(data.radar?.past)) throw Error("แหล่งเรดาร์ไม่ถูกต้อง");
  const frames = data.radar.past.filter(frame => Number.isFinite(frame.time) && frame.time * 1000 <= now + 60_000 && /^\/v2\/radar\/[a-f0-9]{1,64}$/.test(frame.path));
  const frame = frames.sort((a, b) => b.time - a.time)[0];
  if (!frame) throw Error("ไม่มีภาพเรดาร์ที่ใช้งานได้");
  return { ...frame, host: data.host, stale: now - frame.time * 1000 > 30 * 60_000 };
}

export function radarHistory(payload: unknown, now = Date.now()) {
  latestRadar(payload, now);
  const data = payload as { host: string; radar: { past: Array<{ time: number; path: string }> } };
  const unique = new Map<string, ReturnType<typeof latestRadar>>();
  for (const item of data.radar.past) {
    try {
      const frame = latestRadar({ host: data.host, radar: { past: [item] } }, now);
      unique.set(frame.path, frame);
    } catch { /* Invalid individual frames do not invalidate other observed frames. */ }
  }
  return [...unique.values()].sort((a, b) => a.time - b.time).slice(-4);
}

export function radarTile(latitude: number, longitude: number, zoom = 7) {
  if (!Number.isFinite(latitude) || !Number.isFinite(longitude) || Math.abs(latitude) > 85 || Math.abs(longitude) > 180) throw Error("พิกัดไม่ถูกต้อง");
  const z = Number.isFinite(zoom) ? Math.max(3, Math.min(7, Math.trunc(zoom))) : 7, n = 2 ** z;
  const radians = latitude * Math.PI / 180;
  return { z, x: Math.min(n - 1, Math.floor((longitude + 180) / 360 * n)), y: Math.floor((1 - Math.asinh(Math.tan(radians)) / Math.PI) / 2 * n) };
}

export function radarViewport(latitude: number, longitude: number, zoom = 7) {
  const tile = radarTile(latitude, longitude, zoom);
  const n = 2 ** tile.z;
  const pixelX = (longitude + 180) / 360 * n * 256;
  const pixelY = (1 - Math.asinh(Math.tan(latitude * Math.PI / 180)) / Math.PI) / 2 * n * 256;
  return Array.from({ length: 9 }, (_, index) => {
    const dx = index % 3 - 1, dy = Math.floor(index / 3) - 1;
    return { z: tile.z, x: (tile.x + dx + n) % n, y: tile.y + dy,
      left: 50 + ((tile.x + dx) * 256 - pixelX) / 512 * 100,
      top: 50 + ((tile.y + dy) * 256 - pixelY) / 512 * 100 };
  }).filter(item => item.y >= 0 && item.y < n);
}

export function trafficDocument(key: string, location: LiveEnvironment) {
  radarTile(location.latitude, location.longitude);
  const url = `https://api.longdo.com/map/?key=${encodeURIComponent(key)}`;
  return `<!doctype html><html lang="th"><meta charset="utf-8"><style>html,body,#map{margin:0;width:100%;height:100%;font-family:sans-serif}#status{position:absolute;z-index:10;background:white;color:#111;padding:8px;bottom:0}</style><div id="map"></div><div id="status">กำลังโหลดแผนที่ · เวลาข้อมูลแต่ละชั้นอาจต่างกัน</div><script src="${url}"></script><script>try{const map=new longdo.Map({placeholder:document.getElementById('map'),layer:[longdo.Layers.NORMAL,longdo.Layers.TRAFFIC],lastView:false,zoom:12});map.location({lat:${location.latitude},lon:${location.longitude}});map.Overlays.load(longdo.Overlays.events);map.Overlays.load(longdo.Overlays.cameras);document.getElementById('status').textContent='Longdo Traffic · ตรวจเวลารายการในแผนที่';}catch(e){document.getElementById('status').textContent='โหลดแผนที่ไม่ได้ กรุณาตรวจคีย์และเปิดเว็บ Longdo';}</script></html>`;
}
