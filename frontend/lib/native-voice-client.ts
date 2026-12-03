import { backendBaseUrl, pairingHeaders } from "./backend-connection.ts";

export function voiceTranscript(reply: {transcript?: string}, heardText = ""): string {
  return typeof reply.transcript === "string" ? reply.transcript.trim().slice(0, 2000) : heardText.trim();
}

export type NativeVoiceReply = { status: string; transcript?: string; kind?: "chat" | "command" | "wake" | "draft"; text?: string; command?: string; proposal?: Record<string, unknown>; question?: string; requires_dispatch?: boolean; audio_base64?: string; reason?: string };

export class NativeVoiceClient {
  private session: string | null = null;
  private epoch = 0;
  private available: boolean | null = null;
  private controller: AbortController | null = null;
  private closing: Promise<unknown> = Promise.resolve();
  private pending: Promise<unknown> = Promise.resolve();

  private serialize<T>(work: () => Promise<T>) {
    const epoch = this.epoch;
    const result = this.pending.catch(() => {}).then(() => {
      if (epoch !== this.epoch) throw new Error("ยกเลิกเสียงแล้ว");
      return work();
    });
    this.pending = result.catch(() => {});
    return result;
  }

  private async call<T>(path: string, init?: RequestInit): Promise<T> {
    const base = await backendBaseUrl();
    const response = await fetch(`${base}/runtime/native-chat${path}`, {
      ...init, signal: init?.signal || AbortSignal.timeout(10_000), redirect: "error", headers: { ...pairingHeaders(base), ...init?.headers },
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "ระบบเสียงยังไม่พร้อมค่ะ");
    return data;
  }

  async turn(audio: Blob, context: string, wakeRequired = false, draftOnly = false, allowStop = false): Promise<NativeVoiceReply | null> {
    return this.serialize(() => this.receiveTurn(audio, context, wakeRequired, draftOnly, allowStop));
  }

  private async receiveTurn(audio: Blob, context: string, wakeRequired: boolean, draftOnly: boolean, allowStop: boolean): Promise<NativeVoiceReply | null> {
    const epoch = this.epoch;
    await this.closing;
    if (this.available !== true) this.available = (await this.call<{ available: boolean }>("/status")).available;
    if (epoch !== this.epoch) throw new Error("ยกเลิกเสียงแล้ว");
    if (!this.available) return null;
    const controller = new AbortController(); this.controller = controller;
    let timedOut = false;
    const deadline = setTimeout(() => { timedOut = true; controller.abort(); }, 190_000);
    try {
    if (!this.session) {
      const started = await this.call<{ session: string }>("/start", { method: "POST", signal: controller.signal });
      if (epoch !== this.epoch) {
        await this.call(`/${started.session}/stop`, { method: "POST" });
        throw new Error("ยกเลิกเสียงแล้ว");
      }
      this.session = started.session;
    }
    const bytes = new Uint8Array(await audio.arrayBuffer());
    let binary = "";
    for (let offset = 0; offset < bytes.length; offset += 8192) binary += String.fromCharCode(...bytes.subarray(offset, offset + 8192));
      const result = await this.call<NativeVoiceReply>(`/${this.session}/turn`, { method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ audio_base64: btoa(binary), context: context.slice(-2000), wake_required: wakeRequired, draft_only: draftOnly, allow_stop: allowStop }), signal: controller.signal });
      if (epoch !== this.epoch) throw new Error("ยกเลิกเสียงแล้ว");
      if (result.status === "expired") this.session = null;
      return result;
    } catch (error) {
      if (epoch === this.epoch) await this.close();
      if (timedOut) throw new Error("ประมวลผลเสียงนานเกินไปค่ะ ยกเลิกแล้ว ลองกดพูดใหม่หรือพิมพ์คำสั่งได้ค่ะ");
      throw error;
    } finally {
      clearTimeout(deadline);
      if (this.controller === controller) this.controller = null;
    }
  }

  async render(text: string): Promise<NativeVoiceReply> {
    return this.serialize(() => this.renderText(text));
  }

  private async renderText(text: string): Promise<NativeVoiceReply> {
    const epoch = this.epoch;
    await this.closing;
    if (epoch !== this.epoch) throw new Error("ยกเลิกเสียงแล้ว");
    const controller = new AbortController(); this.controller = controller;
    let timedOut = false;
    const deadline = setTimeout(() => { timedOut = true; controller.abort(); }, 190_000);
    try {
    if (!this.session) {
      const started = await this.call<{session: string}>("/start", {method: "POST", signal: controller.signal});
      if (epoch !== this.epoch) {
        await this.call(`/${started.session}/stop`, {method: "POST"});
        throw new Error("ยกเลิกเสียงแล้ว");
      }
      this.session = started.session;
    }
    const result = await this.call<NativeVoiceReply>(`/${this.session}/render`, {
      method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({text}), signal: controller.signal,
    });
    if (epoch !== this.epoch || result.status !== "ok" || result.text !== text || !result.audio_base64) throw new Error("ยังยืนยันเสียงตอบไม่ได้ค่ะ");
    return result;
    } catch (error) {
      if (epoch === this.epoch) await this.close();
      if (timedOut) throw new Error("สร้างเสียงนานเกินไปค่ะ ยกเลิกแล้ว ข้อความยังอยู่ในแชตค่ะ");
      throw error;
    } finally {
      clearTimeout(deadline);
      if (this.controller === controller) this.controller = null;
    }
  }

  async close() {
    this.epoch++;
    this.controller?.abort(); this.controller = null;
    const session = this.session; this.session = null;
    if (session) this.closing = this.closing.then(() => this.call(`/${session}/stop`, { method: "POST", keepalive: true }).catch(() => {}));
    await this.closing;
  }
}
