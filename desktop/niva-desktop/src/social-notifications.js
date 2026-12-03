const APP_DEFINITIONS = [
  { appName: "Instagram", marker: /^(?:instagram|ig)(?:\s*[•·-]\s*(?:google\s+)?chrome)?$/i },
  { appName: "LINE", marker: /^line(?:\s*[•·-]\s*(?:google\s+)?chrome)?$/i },
  { appName: "Facebook", marker: /^(?:facebook|messenger)(?:\s*[•·-]\s*(?:google\s+)?chrome)?$/i },
];
const CHROME_SUFFIX = /\s*[•·-]\s*(?:google\s+)?chrome\s*$/i;
const NOISE = /^(?:notification center|notifications?|close|show|options?|reply|mark as read|now|ตอนนี้|เมื่อสักครู่|เมื่อครู่|clear|ล้าง|การแจ้งเตือน)$/i;
const TIME_ONLY = /^(?:\d{1,2}:\d{2}(?:\s*[AP]M)?|\d+\s*(?:m|min|mins|minute|minutes|นาที|ชม\.|ชั่วโมง)|today|วันนี้)$/i;

function clean(value) {
  return String(value || "").replace(/\s+/g, " ").trim();
}

function meaningful(line) {
  return line && !NOISE.test(line) && !TIME_ONLY.test(line) && !/^\d+$/.test(line);
}

function appDefinition(line) {
  const normalized = clean(line);
  return APP_DEFINITIONS.find((definition) => definition.marker.test(normalized)) || null;
}

function parseSocialBlock(block, definition) {
  const values = block.map(clean).filter(meaningful);
  const content = values.filter((line) => !definition.marker.test(line));
  if (content.length === 0) return null;

  const thaiHeader = content[0].match(/^(?:ข้อความใหม่|ข้อความ|การแจ้งเตือน)(?:ใหม่)?จาก\s+(.{1,80})$/i);
  if (thaiHeader) {
    return {
      appName: definition.appName,
      sender: clean(thaiHeader[1]),
      text: clean(content[1]) || "ส่งข้อความมา",
    };
  }

  for (const line of content) {
    const colon = line.match(/^([^:：]{1,80})[:：]\s*(.+)$/);
    if (colon) return { appName: definition.appName, sender: clean(colon[1]), text: clean(colon[2]) };
    const sent = line.match(/^(.{1,80}?)\s+(?:sent you (?:a )?message|ส่งข้อความ(?:ถึงคุณ|มาให้คุณ)?)(?:\s*[:：-]\s*(.+))?$/i);
    if (sent) {
      const sender = clean(sent[1]);
      const remaining = clean(sent[2]) || content.find((item) => item !== line && item !== sender) || "ส่งข้อความมา";
      return { appName: definition.appName, sender, text: remaining };
    }
  }

  const sender = content[0].replace(CHROME_SUFFIX, "").trim() || definition.appName;
  const text = content.slice(1).join(" ") || "มีการแจ้งเตือนใหม่";
  return { appName: definition.appName, sender, text };
}

function parseSocialNotifications(lines) {
  const normalized = lines.map(clean).filter(Boolean);
  const notifications = [];
  for (let index = 0; index < normalized.length; index += 1) {
    const definition = appDefinition(normalized[index]);
    if (!definition) continue;
    const block = [normalized[index]];
    for (let cursor = index + 1; cursor < normalized.length && block.length < 8; cursor += 1) {
      if (appDefinition(normalized[cursor])) break;
      block.push(normalized[cursor]);
    }
    const parsed = parseSocialBlock(block, definition);
    if (parsed && parsed.sender && parsed.text) notifications.push(parsed);
  }
  return notifications.filter((item, index, all) => (
    all.findIndex((candidate) => candidate.sender === item.sender && candidate.text === item.text) === index
  ));
}

const parseInstagramNotifications = (lines) => parseSocialNotifications(lines).filter(item => item.appName === "Instagram");
module.exports = { parseInstagramNotifications, parseSocialNotifications };
