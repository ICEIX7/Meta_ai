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
  VisionAnalyzeResponse,
} from "@/lib/types";
import type { AuthResponse, AuthUser } from "@/lib/types";

const backendBase = "/backend";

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

async function authRequest<T>(
  path: string,
  token: string,
  init?: RequestInit,
): Promise<T> {
  return request<T>(path, {
    ...init,
    headers: {
      ...(init?.headers || {}),
      Authorization: `Bearer ${token}`,
    },
  });
}

export function signup(email: string, password: string, name?: string) {
  return request<AuthResponse>("/auth/signup", {
    method: "POST",
    body: JSON.stringify({ email, password, name }),
  });
}

export function signin(email: string, password: string) {
  return request<AuthResponse>("/auth/signin", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
}

export function getCurrentUser(token: string) {
  return authRequest<AuthUser>("/auth/me", token);
}

export function signout(token: string) {
  return authRequest<{ message: string }>("/auth/signout", token, {
    method: "POST",
  });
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

export function getSettings() {
  return request<DashboardSettings>("/dashboard/settings");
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

export function runOSCommand(command: string, checkpoint: boolean) {
  return request<AIOSResult>("/os/run", {
    method: "POST",
    body: JSON.stringify({ command, checkpoint }),
  });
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

export function analyzeVision(imageData: string | null, gestureHint: string | null) {
  return request<VisionAnalyzeResponse>("/runtime/vision/analyze", {
    method: "POST",
    body: JSON.stringify({
      image_data: imageData,
      gesture_hint: gestureHint,
      source: "web-dashboard-camera",
    }),
  });
}

export function health() {
  return request("/health");
}
