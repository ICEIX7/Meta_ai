const aliases: Record<string, string> = {
  youtube: "youtube", yt: "youtube", youtubemusic: "youtube music", ยูทูป: "youtube",
  facebook: "facebook", fb: "facebook", เฟสบุ๊ค: "facebook", เฟส: "facebook",
  google: "google", googlemaps: "google maps", maps: "maps", map: "maps", กูเกิล: "google",
  gmail: "gmail", discord: "discord", cloudflare: "cloudflare", github: "github",
  chatgpt: "chatgpt", claude: "claude", notion: "notion", instagram: "instagram", ig: "instagram",
  reddit: "reddit", roblox: "roblox", โรบล็อก: "roblox", โรบล็อกซ์: "roblox",
};

export function hasExplicitNavigationRequest(command: string): boolean {
  const text = command.trim().replace(/^(?:(?:นีว่า|niva|ช่วย|รบกวน|please)\s*)+/i, "");
  return /^(?:(?:อยากให้|ขอให้)\s*)?(?:เปิด|เข้า|ไปที่|ไป|หา|ค้นหา)/.test(text)
    || /^(?:(?:can|could|would) you\s+)?(?:open|go to|navigate to|find|search|show|nearest|nearby|near me)(?:\s|$)/i.test(text);
}

export function extractKnownSiteFromSentence(command: string): string {
  const text = command.trim().replace(/^(?:(?:นีว่า|niva|ช่วย|รบกวน|please)\s*)+/i, "")
    .replace(/(?:ให้หน่อย|หน่อย|ด้วย|ครับ|ค่ะ|คับ|จ้า|please)[.!?\s]*$/i, "").trim();
  const match = /^(?:(?:อยากให้|ขอให้)\s*)?(?:เปิด|เข้า|ไปที่)\s*(?:เว็บไซต์|เว็บ)?\s*(.+)$/i.exec(text)
    ?? /^(?:(?:can|could|would) you\s+)?(?:open|go to|navigate to)\s+(?:the\s+)?(.+)$/i.exec(text);
  if (!match) return "";
  // Match the complete destination, not "ig" inside "I got" or "go" in "going".
  return aliases[match[1].toLowerCase().replace(/\s+/g, "")] || "";
}
