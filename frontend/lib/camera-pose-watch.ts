export type CameraPoseWatch = { pose: string; reply: string };

export function parseCameraPoseWatch(command: string): CameraPoseWatch | null {
  const text = command.trim().replace(/^(?:นีว่า|niva)[,\s]*/i, "").replace(/[.!?？]+$/g, "").trim();
  const match = text.match(/^(?:ถ้า|เมื่อ|คอยดู(?:เฉพาะ)?(?:ตอนที่)?|จับ(?:เฉพาะ)?(?:ตอนที่)?)\s*(?:ไอซ์|ฉัน|เรา)?\s*(.+?)\s*(?:ให้(?:นีว่า)?\s*)?(?:พูด|บอก|ทัก|แจ้ง)(?:ว่า)?\s+(.+)$/i);
  if (!match) return null;
  const pose = match[1].trim().slice(0, 120);
  const reply = match[2].trim().slice(0, 180);
  if (pose.length < 2 || reply.length < 1) return null;
  return { pose, reply };
}

export function cameraPoseWatchMatched(summary: string) {
  return /^WATCH_MATCH:\s*yes\s*$/im.test(summary);
}
