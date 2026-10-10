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

const backendBase = process.env.NEXT_PUBLIC_BACKEND_URL || "http://127.0.0.1:8000";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${backendBase}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers || {}),
    },
    ...init,
  });

  if (!response.ok) {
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

export function getProjectWorkspaces() {
  return request<ProjectWorkspacesResponse>("/runtime/projects");
}

export function selectProjectWorkspace(path: string) {
  return request<ProjectWorkspacesResponse>(path ? "/runtime/projects/select" : "/runtime/projects/clear", {
    method: "POST",
    body: JSON.stringify({ path, approved: true }),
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
  event: "started" | "planning" | "progress" | "verified" | "completed" | "failed" | "cancelled" | "closed";
  run_id: string;
  step_id?: string;
  label?: string;
  detail?: string;
  status?: "running" | "success" | "failed";
  ok?: boolean;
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
  const response = await fetch(`${backendBase}/os/run/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ command, checkpoint, context, source }),
    signal,
  });
  if (!response.ok || !response.body) throw new Error(`${response.status} ${response.statusText}`);
  const runId = response.headers.get("X-NIVA-Run-Id") || "";
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { done, value } = await reader.read();
    buffer += decoder.decode(value || new Uint8Array(), { stream: !done });
    const lines = buffer.split("\n");
    buffer = lines.pop() || "";
    for (const line of lines) {
      if (line.trim()) onEvent(JSON.parse(line) as ExecutionEvent);
    }
    if (done) break;
  }
  return runId;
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

export async function transcribeVoice(audio: Blob) {
  type VoiceTranscription = {
    text: string;
    model: string;
    provider?: string;
    agreement?: number;
    confidence?: number;
    confidence_kind?: string;
    voice_decision?: "discard" | "repeat" | "accept";
    needs_confirmation?: boolean;
    no_speech?: boolean;
    rejection_reason?: string;
    vad?: { verified?: boolean; speech?: boolean; speech_ms?: number; reason?: string };
    candidates?: Array<{ provider: string; text: string }>;
  };

  const requestTranscription = () => new Promise<VoiceTranscription>((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open("POST", `${backendBase}/runtime/voice/transcribe`);
      xhr.setRequestHeader("Content-Type", audio.type || "audio/wav");
      xhr.responseType = "json";
      xhr.timeout = 45_000;
      xhr.onload = () => {
        if (xhr.status >= 200 && xhr.status < 300) {
          resolve(xhr.response);
          return;
        }
        const error = new Error(`ASR ${xhr.status}`) as Error & { status?: number };
        error.status = xhr.status;
        reject(error);
      };
      xhr.onerror = () => reject(new Error("ASR network request failed"));
      xhr.ontimeout = () => reject(new Error("ASR request timed out"));
      xhr.send(audio);
    });

  try {
    return await requestTranscription();
  } catch (error) {
    const status = (error as Error & { status?: number }).status;
    if (![429, 502, 503, 504].includes(status || 0)) throw error;
    await new Promise((resolve) => window.setTimeout(resolve, 450));
    return requestTranscription();
  }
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

export function listApprovals() {
  return request<ApprovalItem[]>("/approvals");
}

export function decideApproval(id: string, approved: boolean) {
  return request<ApprovalItem>(`/approvals/${encodeURIComponent(id)}/decision`, {
    method: "POST",
    body: JSON.stringify({ approved }),
  });
}
