type Turn = { role: string; content: string };

// Preserve the latest source answer instead of clipping every turn to the same
// tiny size. The total remains bounded and excludes unsolicited system notices.
export function conversationHistory(messages: Turn[], clean: (text: string) => string = text => text): Turn[] {
  const turns = messages.filter(item => item.role === "user" || item.role === "assistant").slice(-24);
  let budget = 18000;
  const result: Turn[] = [];
  for (let index = turns.length - 1; index >= 0 && budget > 0; index--) {
    const turn = turns[index];
    const text = clean(turn.content).trim();
    if (!text) continue;
    const limit = Math.min(budget, index >= turns.length - 2 ? 8000 : 1000);
    const content = text.length <= limit ? text : limit <= 520 ? text.slice(0, limit)
      : text.slice(0, limit - 520) + "\n[ข้อความบางส่วนถูกตัด]\n" + text.slice(-480);
    result.unshift({ role: turn.role, content });
    budget -= content.length;
  }
  return result;
}
