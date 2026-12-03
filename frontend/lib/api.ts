import type {
  AIOSResult,
  DashboardMemory,
  DashboardSettings,
  DashboardStatus,
  DashboardTools,
  DesktopAppResponse,
  DesktopStateResponse,
  Plan,
  ProductReadiness,
  RuntimeModelHealthResponse,
  RuntimeModelsResponse,
  RuntimeDiagnostics,
  VisionAnalyzeResponse,
  ApprovalItem,
} from "@/lib/types";

import { backendBaseUrl, pairingHeaders, reportBackendStatus } from "@/lib/backend-connection";
import {consumeExecutionStream} from './execution-stream';


export type CanvaConnection = { configured: boolean; connected: boolean; connection_verified: boolean; generation_enabled: boolean; redirect_uri: string };
export type BackgroundTask = { id: string; chat_id: string; command: string; status: string; recovered?: boolean; recovery_acknowledged?: boolean; progress?: { label: string; detail: string }; error?: string; result?: { response?: unknown; ok: boolean; error?: string } | null };
export const listBackgroundTasks = () => request<{ tasks: BackgroundTask[] }>("/os/tasks");
export const secretaryCommand = (text:string) => request<{text:string|null}>('/runtime/secretary/command',{method:'POST',body:JSON.stringify({text})});
export type WorkActivity = { available: boolean; project?: string; file?: string; active_minutes?: number; open_minutes?: number; dirty?: boolean; errors?: number; git_available?: boolean; changed_files?: number | null; ahead?: number | null; focused?: boolean };
export const getWorkActivity = () => request<WorkActivity>("/editor/work-activity");
export const cancelBackgroundTask = (id: string) => request<{ ok: boolean }>(`/os/tasks/${encodeURIComponent(id)}/cancel`, { method: "POST" });
export const startBackgroundTask = (command: string, context: Record<string, unknown>, checkpoint: boolean) => request<BackgroundTask>("/os/tasks", { method: "POST", body: JSON.stringify({ command, context, checkpoint, source: "desktop-background-task" }) });
export const getCanvaConnection = () => request<CanvaConnection>("/integrations/canva/status");
export const connectCanva = () => request<{ url: string }>("/integrations/canva/connect", { method: "POST" });
export const disconnectCanva = () => request<{ connected: boolean }>("/integrations/canva/disconnect", { method: "POST" });
export type CanvaJob = { ok: boolean; job_id: string; status: string; design_created: boolean; error?: string; design?: { id: string; urls?: { edit_url?: string } } | null };
export const getCanvaJob = (id: string, signal?: AbortSignal) => request<CanvaJob>(`/integrations/canva/jobs/${encodeURIComponent(id)}`, { signal });
export type ReviewerSettings = { provider: string; providers: Array<{ provider: string; configured: boolean }>; requires_per_chat_consent: boolean };
export const getReviewerSettings = () => request<ReviewerSettings>("/runtime/reviewer");
export type CloudTextStatus={enabled:boolean;available:boolean;model:string;provider?:string;free_tier?:boolean;voice_local_only:boolean;quota_blocked?:boolean};
export const getCloudTextStatus=()=>request<CloudTextStatus>('/runtime/cloud-text');
export const setCloudTextEnabled=(enabled:boolean)=>request<CloudTextStatus>('/runtime/cloud-text',{method:'POST',body:JSON.stringify({enabled,approved:true})});
export const selectReviewer = (provider: string) => request<ReviewerSettings>("/runtime/reviewer", { method: "POST", body: JSON.stringify({ provider, approved: true }) });

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const backendBase = await backendBaseUrl();
  const response = await fetch(`${backendBase}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...pairingHeaders(backendBase),
      ...(init?.headers || {}),
    },
    redirect: "error",
  });

  if (!response.ok) {
    reportBackendStatus(response.status);
    let detail = `${response.status} ${response.statusText}`;

    try {
      const body = await response.json();
      detail = body.detail || body.error || detail;
    } catch {
      // Keep the HTTP status as the error detail.
    }

    throw new Error(detail);
  }

  return response.json() as Promise<T>;
}

export function getStatus() {
  return request<DashboardStatus>("/dashboard/status");
}

export function getTools() {
  return request<DashboardTools>("/dashboard/tools");
}

export function getMemory() {
  return request<DashboardMemory>("/dashboard/memory");
}

export function updateMemory(id: number, content: string, tags?: string[]) {
  return request<DashboardMemory["long_term"][number]>(`/dashboard/memory/${id}`, {
    method: "PATCH",
    body: JSON.stringify({ content, tags }),
  });
}

export function deleteMemory(id: number) {
  return request<{ ok: boolean; id: number }>(`/dashboard/memory/${id}`, { method: "DELETE" });
}

export function getSettings() {
  return request<DashboardSettings>("/dashboard/settings");
}

export function getRuntimeDiagnostics() {
  return request<RuntimeDiagnostics>("/runtime/diagnostics");
}

export type ProjectWorkspace = {
  name: string;
  path: string;
  git: boolean;
  last_opened_at: string;
};

export type ProjectWorkspacesResponse = {
  current: string | null;
  project?: ProjectWorkspace;
  projects: ProjectWorkspace[];
};

export function getProjectWorkspaces(chatId?: string) {
  return request<ProjectWorkspacesResponse>(`/runtime/projects${chatId ? `?chat_id=${encodeURIComponent(chatId)}` : ""}`);
}

export type ProjectDiscovery = { status: "resolved" | "ambiguous" | "needs_confirmation" | "unavailable"; path: string | null; source: string; candidates: Array<{ path: string; name: string; sources: string[]; strong: boolean }>; limitations: string[] };
export const discoverProjectWorkspace = (chatId: string, context: Record<string, unknown>, bind = true, command = "") => request<ProjectWorkspacesResponse & {discovery: ProjectDiscovery}>("/runtime/projects/discover", {
  method: "POST", body: JSON.stringify({context_task_id: chatId, context, bind, command}),
});

export function selectProjectWorkspace(path: string, chatId?: string) {
  return request<ProjectWorkspacesResponse>(chatId ? "/runtime/projects/bind" : path ? "/runtime/projects/select" : "/runtime/projects/clear", {
    method: "POST",
    body: JSON.stringify({ path, approved: true, context_task_id: chatId || "" }),
  });
}

export function getProductReadiness() {
  return request<ProductReadiness>("/dashboard/readiness");
}

export function previewPlan(command: string) {
  return request<Plan>("/dashboard/planner/preview", {
    method: "POST",
    body: JSON.stringify({ command }),
  });
}

export function runOSCommand(
  command: string,
  checkpoint: boolean,
  context: Record<string, unknown> = {},
  source = "desktop-app",
) {
  return request<AIOSResult>("/os/run", {
    method: "POST",
    body: JSON.stringify({ command, checkpoint, context: { ...context, client_request_id: context.client_request_id || crypto.randomUUID() }, source }),
  });
}

export type ExecutionEvent = {
  event: "started" | "planning" | "progress" | "heartbeat" | "response_reset" | "response_delta" | "verified" | "completed" | "failed" | "cancelled" | "closed";
  text?: string;
  run_id: string;
  step_id?: string;
  label?: string;
  detail?: string;
  status?: "running" | "success" | "failed";
  ok?: boolean;
  pending_client_actions?: boolean;
  error?: string;
  result?: AIOSResult;
};

export async function streamOSCommand(
  command: string,
  checkpoint: boolean,
  context: Record<string, unknown>,
  source: string,
  onEvent: (event: ExecutionEvent) => void,
  signal?: AbortSignal,
) {
  const backendBase = await backendBaseUrl();
  return consumeExecutionStream<ExecutionEvent>(`${backendBase}/os/run/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...pairingHeaders(backendBase) },
    redirect: "error",
    body: JSON.stringify({ command, checkpoint, context, source }),
    signal,
  },onEvent,{onStatus:reportBackendStatus,abandon:runId=>{void fetch(`${backendBase}/os/runs/${encodeURIComponent(runId)}/cancel`,{
    method:'POST',headers:pairingHeaders(backendBase),redirect:'error',signal:AbortSignal.timeout(5000),
  }).catch(()=>undefined);}});
}

export function cancelOSCommand(runId: string) {
  return request<{ ok: boolean }>(`/os/runs/${encodeURIComponent(runId)}/cancel`, { method: "POST" });
}

export function getEditorContext() {
  return request<{available: boolean; id?: string; workspace?: string; path?: string; language?: string; dirty?: boolean}>("/editor/current");
}

export function getRuntimeModels() {
  return request<RuntimeModelsResponse>("/runtime/models");
}

export function getRuntimeModelHealth() {
  return request<RuntimeModelHealthResponse>("/runtime/models/health");
}

export function selectRuntimeModel(provider: string, model?: string) {
  return request<RuntimeModelsResponse>("/runtime/models/select", {
    method: "POST",
    body: JSON.stringify({ provider, model }),
  });
}

export function selectRuntimeProfile(profile: string) {
  return request<RuntimeModelsResponse>("/runtime/models/profile", {
    method: "POST",
    body: JSON.stringify({ profile }),
  });
}

export function getDesktopState() {
  return request<DesktopStateResponse>("/runtime/desktop");
}

export function openDesktopApp(app: string, approved: boolean) {
  return request<DesktopAppResponse>("/runtime/desktop/open", {
    method: "POST",
    body: JSON.stringify({ app, approved }),
  });
}

export function closeDesktopApp(app: string, approved: boolean) {
  return request<DesktopAppResponse>("/runtime/desktop/close", {
    method: "POST",
    body: JSON.stringify({ app, approved }),
  });
}

export function runVoiceCommand(transcript: string, checkpoint: boolean) {
  return request<AIOSResult>("/runtime/voice/command", {
    method: "POST",
    body: JSON.stringify({ transcript, checkpoint, source: "web-dashboard" }),
  });
}

export function saveVoiceCorrection(heard: string, correct: string) {
  return request<{ ok: boolean; id: number }>("/runtime/voice/corrections", {
    method: "POST", body: JSON.stringify({ heard, correct, approved: true }),
  });
}

export async function previewVoice(audio: Blob, utteranceId: string, signal?: AbortSignal): Promise<{text:string;draft_only:true;available:boolean;voice_decision:'discard'}> {
  const base = await backendBaseUrl();
  const response = await fetch(`${base}/runtime/voice/preview?utterance_id=${encodeURIComponent(utteranceId)}`, {
    method:'POST', body:audio, signal:signal?AbortSignal.any([signal,AbortSignal.timeout(6000)]):AbortSignal.timeout(6000),
    redirect:'error', headers:{...pairingHeaders(base),'Content-Type':'audio/wav'},
  });
  if (!response.ok) throw new Error('Voice preview unavailable');
  return response.json();
}

export async function transcribeVoice(audio: Blob, signal?: AbortSignal) {
  const backendBase = await backendBaseUrl();
  type VoiceTranscription = {
    voice_context_id?: string;
    audio_quality?: { available: boolean; warnings: string[]; delivery_cues: string[]; clipping_ratio?: number; speech_rms_dbfs?: number; peak_dbfs?: number; vocal_mode?: "speech" | "melodic_vocalization" | "uncertain"; vocal_mode_confidence?: number; affective_delivery?: { label: string; confidence: number; evidence: string[] } };
    dictionary_suggestions?: Array<{ heard: string; correct: string }>;
    text: string;
    model: string;
    provider?: string;
    agreement?: number;
    confidence?: number;
    confidence_kind?: string;
    raw_text?: string;
    suggested_text?: string | null;
    uncertain_spans?: Array<{ start: number; end: number; text: string; alternative: string; provider: string }>;
    word_confidence_available?: boolean;
    voice_decision?: "discard" | "repeat" | "accept";
    overlap?: { verified?: boolean; detected?: boolean | null; reason?: string; review_passed?: boolean };
    needs_confirmation?: boolean;
    no_speech?: boolean;
    rejection_reason?: string;
    melodic_input?: boolean;
    vad?: { verified?: boolean; speech?: boolean; speech_ms?: number; reason?: string; peak_probability?: number };
    candidates?: Array<{ provider: string; text: string }>;
  };

  const requestTranscription = () => new Promise<VoiceTranscription>((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      if (signal?.aborted) { reject(new DOMException("Voice cancelled", "AbortError")); return; }
      const abort = () => xhr.abort();
      signal?.addEventListener("abort", abort, {once:true});
      xhr.onloadend = () => signal?.removeEventListener("abort", abort);
      xhr.onabort = () => reject(new DOMException("Voice cancelled", "AbortError"));
      xhr.open("POST", `${backendBase}/runtime/voice/transcribe`);
      xhr.setRequestHeader("Content-Type", audio.type || "audio/wav");
      for (const [name, value] of Object.entries(pairingHeaders(backendBase))) xhr.setRequestHeader(name, value);
      xhr.responseType = "json";
      xhr.timeout = 45_000;
      xhr.onload = () => {
        if (xhr.status >= 200 && xhr.status < 300) {
          resolve(xhr.response);
          return;
        }
        reportBackendStatus(xhr.status);
        const detail = typeof xhr.response?.detail === "string" ? xhr.response.detail : "";
        const error = new Error(detail || `ASR ${xhr.status}`) as Error & { status?: number };
        error.status = xhr.status;
        reject(error);
      };
      xhr.onerror = () => reject(new Error("ASR network request failed"));
      xhr.ontimeout = () => reject(new Error("ASR request timed out"));
      xhr.send(audio);
    });

  // A retry can cold-load the same model again and double an already long wait.
  // Let the user explicitly start another recording after a visible failure.
  return requestTranscription();
}

export function analyzeVision(
  imageData: string | null,
  gestureHint: string | null,
  options: { localOnly?: boolean; source?: string } = {},
) {
  return request<VisionAnalyzeResponse>("/runtime/vision/analyze", {
    method: "POST",
    body: JSON.stringify({
      image_data: imageData,
      gesture_hint: gestureHint,
      source: options.source || "desktop-camera",
      local_only: options.localOnly || false,
    }),
  });
}

export function health() {
  return request("/health");
}

export function requestAutomation<T>(path:string,method='GET',data?:unknown) {
  return request<T>(`/automation${path}`,{method,signal:AbortSignal.timeout(20_000),...(data===undefined?{}:{body:JSON.stringify(data)})});
}

export const acknowledgeTaskRecovery = (id:string,chat_id:string) => request(`/os/tasks/${encodeURIComponent(id)}/acknowledge-recovery`,{method:'POST',body:JSON.stringify({chat_id,acknowledged:true})});

export function listApprovals() {
  return request<ApprovalItem[]>("/approvals");
}

export function decideApproval(id: string, approved: boolean) {
  return request<ApprovalItem>(`/approvals/${encodeURIComponent(id)}/decision`, {
    method: "POST",
    body: JSON.stringify({ approved }),
  });
}
