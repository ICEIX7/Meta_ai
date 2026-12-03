export type EnvironmentAction = "open" | "expand" | "close" | "play" | "pause" | "refresh" | "thailand" | "bangkok" | "forecast";
export type EnvironmentControl = { token: string; action: EnvironmentAction };
export const ENVIRONMENT_CONTROL_EVENT = "niva:environment-view-control";
export type EnvironmentCommand = { action: EnvironmentAction; kind?: "weather" | "traffic" };

export function parseEnvironmentCommand(input: string): EnvironmentCommand | null {
  const text = input.trim().replace(/^(?:(?:นีว่า|นี่ว่า|niva|ช่วย|รบกวน)\s*)+/i, "")
    .replace(/(?:ให้หน่อย|หน่อย|ด้วย|ครับ|ค่ะ|คะ|นะ)[.!?\s]*$/i, "").trim();
  if (!/^(?:เปิด|ดู|ขยาย|เล่น|หยุด|พัก|ปิด|ซ่อน|รีเฟรช|อัปเดต|แสดง|เปลี่ยน|กลับไป)/.test(text)) return null;
  if (/เพลง|ยูทูป|youtube|กล้อง|โปรแกรม|แอป|ไฟล์/i.test(text)) return null;
  if (/เส้นทาง|นำทาง|แผนที่ไป/.test(text)) return null;
  if (!/เรดาร์|แผนที่(?:อากาศ)?|(?:ข้อมูล|ภาพ)(?:จำลอง)?สภาพอากาศ|แบบจำลอง.*อากาศ|(?<!ส)ภาพอากาศ|จราจร|ภาพนี้|รูปนี้|ภาพที่.*ส่ง|รูปที่.*ส่ง|ภาพย้อนหลัง|ทั้งประเทศไทย/.test(text)) return null;
  const kind = /จราจร/.test(text) ? "traffic" : /อากาศ|เรดาร์|ฝน/.test(text) ? "weather" : undefined;
  let action: EnvironmentAction = "open";
  if (/^(?:ปิด|ซ่อน)/.test(text)) action = "close";
  else if (/^(?:หยุด|พัก)/.test(text)) action = "pause";
  else if (/^(?:รีเฟรช|อัปเดต)/.test(text)) action = "refresh";
  else if (/ทั้งประเทศ|ประเทศไทย/.test(text)) action = "thailand";
  else if (/กรุงเทพ/.test(text)) action = "bangkok";
  else if (/^ขยาย|เต็มจอ/.test(text)) action = "expand";
  else if (/จำลอง|พยากรณ์ล่วงหน้า/.test(text)) action = "forecast";
  else if (/^เล่น|เคลื่อนไหว/.test(text)) action = "play";
  return { action, kind };
}

export function forecastMapUrl(location: { latitude: number; longitude: number }, zoom = 7): string {
  if (!Number.isFinite(location.latitude) || !Number.isFinite(location.longitude) || Math.abs(location.latitude) > 85 || Math.abs(location.longitude) > 180) throw Error("พิกัดไม่ถูกต้อง");
  const url = new URL("https://embed.windy.com/embed.html");
  url.search = new URLSearchParams({ type: "map", location: "coordinates", lat: String(location.latitude), lon: String(location.longitude),
    zoom: String(Math.max(3, Math.min(7, zoom))), overlay: "rain", product: "ecmwf", level: "surface", metricTemp: "default", metricRain: "default", metricWind: "default" }).toString();
  return url.toString();
}

export function latestEnvironmentMessage<T extends { id: string; role: string; liveEnvironment?: { kind: string } }>(messages: T[], kind?: string): T | undefined {
  return messages.slice().reverse().find(message => message.role === "assistant" && message.liveEnvironment && (!kind || message.liveEnvironment.kind === kind));
}
