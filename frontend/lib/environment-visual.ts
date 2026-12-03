import type { LiveEnvironment } from "./live-environment";
export type EnvironmentVisual = { title: string; source: string; time: string; rows: string[]; link?: string; live: LiveEnvironment };
type Data = Record<string, unknown>;
const object = (value: unknown): Data => value && typeof value === "object" && !Array.isArray(value) ? value as Data : {};
const values = (value: unknown): unknown[] => Array.isArray(value) ? value : [];
const number = (value: unknown) => typeof value === "number" && Number.isFinite(value) ? String(Math.round(value * 10) / 10) : "—";

export function environmentVisual(value: unknown): EnvironmentVisual | undefined {
  const data = object(value);
  if (data.available === false || data.error) return;
  const time = typeof data.fetched_at === "string" ? data.fetched_at : "ไม่ทราบเวลาที่ดึงข้อมูล";
  const location = object(data.location);
  const hasCoordinates = typeof location.latitude === "number" && typeof location.longitude === "number" && Number.isFinite(location.latitude) && Number.isFinite(location.longitude) && Math.abs(location.latitude) <= 85 && Math.abs(location.longitude) <= 180;
  const coordinates = { latitude: hasCoordinates ? location.latitude as number : 13.7563, longitude: hasCoordinates ? location.longitude as number : 100.5018, locationLabel: hasCoordinates ? `${location.latitude}, ${location.longitude}` : "กรุงเทพฯ (พื้นที่เริ่มต้น ไม่ใช่ตำแหน่งของคุณ)" };
  if (Array.isArray(data.events) || data.mode === "interactive_map") {
    const labels: Record<string, string> = { accident: "อุบัติเหตุ", flood: "น้ำท่วม", congestion: "รถติด", roadwork: "ก่อสร้าง", rain: "ฝนตก", closure: "ปิดถนน", other: "เหตุการณ์" };
    return { title: "สรุปเหตุการณ์จราจร", source: String(data.source || "Longdo Traffic"), time,
      live: { kind: "traffic", ...coordinates },
      rows: values(data.events).slice(0, 8).map(item => { const event = object(item); return `${labels[String(event.category)] || labels.other}: ${String(event.title || "ไม่ระบุรายละเอียด")}`; }),
      link: "https://traffic.longdo.com/main/" };
  }
  const current = object(data.current), hourly = object(data.hourly);
  if (Object.keys(current).length || Object.keys(hourly).length || data.provider === "Windy Point Forecast") {
    const rows = Object.keys(hourly).length
      ? values(hourly.time).slice(0, 8).map((time, i) => `${String(time)} | ${number(values(hourly.temperature_2m)[i])} °C | โอกาสฝน ${number(values(hourly.precipitation_probability)[i])}%`)
      : [`อุณหภูมิ ${number(current.temperature_2m ?? data.currentTemperature)} °C`, `ความชื้น ${number(current.relative_humidity_2m ?? data.currentHumidity)}%`, `ลม ${number(current.wind_speed_10m)} km/h`];
    return { title: "สรุปพยากรณ์อากาศ", source: String(data.provider || data.source || "Open-Meteo"), time, rows, live: { kind: "weather", ...coordinates } };
  }
}

export async function renderEnvironmentImage(visual: EnvironmentVisual): Promise<string | undefined> {
  await document.fonts.ready;
  const canvas = document.createElement("canvas");
  canvas.width = 1100;
  canvas.height = 240 + Math.max(1, visual.rows.length) * 76;
  const ctx = canvas.getContext("2d");
  if (!ctx) return;
  ctx.fillStyle = "#18191c"; ctx.fillRect(0, 0, canvas.width, canvas.height);
  ctx.fillStyle = "#80dcb3"; ctx.font = "bold 32px sans-serif";
  ctx.fillText(visual.title, 36, 60, 1020);
  ctx.fillStyle = "#c3c6cd"; ctx.font = "22px sans-serif";
  ctx.fillText(`${visual.source} · ${visual.time}`, 36, 105, 1020);
  visual.rows.forEach((row, index) => {
    ctx.fillStyle = index % 2 ? "#24262c" : "#202329";
    ctx.fillRect(24, 132 + index * 76, 1052, 68);
    ctx.fillStyle = "#f1f3f5"; ctx.font = "24px sans-serif";
    ctx.fillText(row, 36, 175 + index * 76, 1020);
  });
  ctx.fillStyle = "#c3c6cd"; ctx.font = "20px sans-serif";
  ctx.fillText(visual.rows.length ? "ภาพสรุปข้อมูล ไม่ใช่เรดาร์หรือแผนที่สด" : "ไม่พบเหตุการณ์ในผลที่ได้รับ ไม่ได้ยืนยันว่าถนนโล่ง", 36, canvas.height - 38, 1020);
  return canvas.toDataURL("image/png");
}
