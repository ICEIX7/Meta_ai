export type VoiceTask = { id: string; text: string; scope: string; at: number; proposal?: Record<string, unknown>; voiceContextId?: string };
type QueueOptions = {
  scope: () => string;
  busy: () => boolean;
  execute: (text: string, task?: VoiceTask) => Promise<void>;
  status: (message: string) => void;
  now?: () => number;
};

// Playback interruption does not cancel a tool that may already have side effects.
export class ConversationWorkQueue {
  private pending: VoiceTask[] = [];
  private ids = new Set<string>();
  private running = false;
  private generation = 0;
  private disposed = false;
  private timer?: ReturnType<typeof setTimeout>;
  private wake?: () => void;
  private options: QueueOptions;
  constructor(options: QueueOptions) { this.options = options; }

  enqueue(task: VoiceTask): "accepted" | "duplicate" | "full" | "stale" {
    if (this.disposed || task.scope !== this.options.scope() || !task.text.trim() || this.now() - task.at > 30000) return "stale";
    if (this.ids.has(task.id)) return "duplicate";
    if (this.pending.length >= 3) return "full";
    this.ids.add(task.id);
    if (this.ids.size > 512) this.ids.delete(this.ids.values().next().value!);
    this.pending.push(task);
    if (this.running || this.options.busy()) this.options.status("รับคำสั่งแล้ว · รอให้งานก่อนหน้าจบก่อน");
    void this.pump();
    return "accepted";
  }

  clear() {
    this.generation++;
    this.pending = [];
    this.ids.clear();
    clearTimeout(this.timer); this.wake?.(); this.wake = undefined;
  }
  dispose() { this.disposed = true; this.clear(); }
  private now() { return this.options.now?.() ?? Date.now(); }
  private async pump() {
    if (this.running || this.disposed) return;
    this.running = true;
    const generation = this.generation;
    try {
      while (!this.disposed && generation === this.generation && this.pending.length) {
        const task = this.pending[0];
        if (task.scope !== this.options.scope() || this.now() - task.at > 30000) {
          this.pending.shift();
          if (task.scope === this.options.scope()) this.options.status("คำสั่งที่รอหมดเวลาแล้ว · พูดใหม่ได้เลย");
          continue;
        }
        if (this.options.busy()) {
          await new Promise<void>(resolve => { this.wake = resolve; this.timer = setTimeout(resolve, 100); });
          this.wake = undefined;
          continue;
        }
        this.pending.shift();
        try { await this.options.execute(task.text, task); }
        catch { if (task.scope === this.options.scope() && generation === this.generation) this.options.status("งานไม่สำเร็จ · ยังไม่มีผลยืนยัน"); }
      }
    } finally {
      this.running = false;
      if (!this.disposed && this.pending.length) void this.pump();
    }
  }
}

export function canInterruptReply(input: {
  accepted: boolean; verifiedSpeech: boolean; overlapping: boolean;
  echo: boolean; addressed: boolean; stopRequested: boolean;
  sameScope: boolean; samePlayback: boolean;
  engaged?:boolean; correction?:boolean;
}) {
  return input.accepted && input.verifiedSpeech && !input.overlapping && !input.echo &&
    input.sameScope && input.samePlayback && (input.addressed || input.stopRequested || input.engaged===true&&input.correction===true);
}
