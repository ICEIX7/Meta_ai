export type ViewKey =
  | "chat"
  | "product"
  | "runtime"
  | "planner"
  | "graph"
  | "tools"
  | "memory"
  | "settings";

export type ExecutorResult = {
  status: "success" | "failed";
  output?: unknown;
  error?: string | null;
  verification?: { passed?: boolean; evidence_level?: string; action?: string; [key: string]: unknown };
};

export type AIOSResult = {
  command: string;
  ok: boolean;
  response?: unknown;
  results: ExecutorResult[];
  error?: string | null;
  checkpoint_id?: string | null;
  context: Record<string, unknown>;
  intent?: Record<string, unknown> | null;
  actions?: Array<{
    type?: string;
    input?: Record<string, unknown>;
    [key: string]: unknown;
  }>;
  learning?: {
    occurrences?: number;
    should_suggest?: boolean;
    message?: string | null;
  } | null;
  verification?: {
    status?: string;
    verification_scope?: string;
    objective_complete?: boolean;
    passed?: boolean;
    requires_review?: boolean;
    checks?: Array<{ name: string; passed: boolean }>;
  } | null;
  intelligence?: {
    route?: { provider?: string; model?: string; profile?: string; reason?: string };
    retrieval?: { memories?: unknown[]; entities?: unknown[] };
    plan?: Array<{ step: number; action: string; requires_approval?: boolean; status?: string }>;
    confidence?: number;
    needs_clarification?: boolean;
  } | null;
};

export type ExecutionTraceStep = {
  id: string;
  label: string;
  detail?: string;
  status: "running" | "success" | "failed";
};

export type ExecutionTrace = {
  startedAt: string;
  durationMs?: number;
  status: "running" | "success" | "failed";
  steps: ExecutionTraceStep[];
};

export type DashboardStatus = {
  phase: string;
  backend: string;
  health: {
    status: string;
    metrics: {
      counters: Record<string, number>;
      last_event_at?: string | null;
    };
  };
  tools: number;
  memory: {
    short_term: number;
    long_term: number;
  };
};

export type ToolInfo = {
  name: string;
  capability: string;
  description: string;
  input_schema?: Record<string, unknown> | null;
  output_schema?: Record<string, unknown> | null;
  examples?: Record<string, unknown>[] | null;
};

export type DashboardTools = {
  tools: ToolInfo[];
  capabilities: Record<string, string[]>;
};

export type MemoryMessage = {
  role: string;
  content: string;
};

export type LongTermMemory = {
  id: number;
  content: string;
  tags: string[];
  metadata: Record<string, unknown>;
};

export type DashboardMemory = {
  history: MemoryMessage[];
  recent: MemoryMessage[];
  long_term: LongTermMemory[];
};

export type DashboardSettings = {
  llm_provider: string;
  llm_profile?: string;
  ollama: {
    base_url: string;
    model: string;
    fast_model?: string;
    smart_model?: string;
  };
  openai: {
    model: string;
    configured: boolean;
  };
  gemini: {
    model: string;
    configured: boolean;
  };
  typhoon?: {
    base_url: string;
    model: string;
    configured: boolean;
  };
  compatible?: {
    provider_name: string;
    base_url: string;
    model: string;
    configured: boolean;
  };
};

export type ProductReadinessCheck = {
  key: string;
  label: string;
  status: "ready" | "partial" | "blocked" | string;
  detail: string;
  next_step: string;
};

export type ProductReadiness = {
  score: number;
  stage: string;
  checks: ProductReadinessCheck[];
  recommendations: string[];
  runtime: {
    provider: string;
    profile: string;
    model: string;
    capabilities: string[];
    vision_ready: boolean;
  };
};

export type PlanAction = {
  type: string;
  input: Record<string, unknown>;
  output?: string | null;
  retry: number;
  timeout?: number | null;
  expected_output?: string | null;
};

export type PlanTask = {
  id: number;
  title: string;
  description: string;
  capability: string;
  depends_on: number[];
  priority: number;
  status: string;
  actions: PlanAction[];
};

export type Plan = {
  goal: string;
  reasoning: string;
  tasks: PlanTask[];
};

export type ChatMessage = {
  liveEnvironment?: import("./live-environment").LiveEnvironment;
  environmentImage?: { src: string; alt: string; link?: string };
  id: string;
  role: "system" | "user" | "assistant";
  content: string;
  createdAt?: string;
  trace?: ExecutionTrace;
};

export type ApprovalItem = {
  id: string;
  title: string;
  description: string;
  actions: Array<{ type?: string; input?: Record<string, unknown> }>;
  source: string;
  status: "pending" | "approved" | "rejected";
  results?: ExecutorResult[];
};

export type ChatSessionSummary = {
  id: string;
  title: string;
  lastMessage: string;
  updatedAt: string;
  messages: ChatMessage[];
};

export type RuntimeModelInfo = {
  provider: "ollama" | "openai" | "gemini" | "typhoon" | "compatible" | string;
  model: string;
  current: boolean;
  configured: boolean;
  local: boolean;
  notes?: string | null;
  capabilities: string[];
  vision: boolean;
  recommended_for: string[];
};

export type RuntimeModelProfile = {
  id: "fast" | "smart" | string;
  label: string;
  provider: "ollama" | "openai" | "gemini" | "typhoon" | "compatible" | string;
  model: string;
  current: boolean;
  configured: boolean;
  intent: string;
  notes?: string | null;
  capabilities: string[];
};

export type RuntimeModelsResponse = {
  current: string;
  models: RuntimeModelInfo[];
  active_profile: string;
  profiles: RuntimeModelProfile[];
};

export type RuntimeModelHealthResponse = {
  ok: boolean;
  provider: string;
  model: string;
  reachable: boolean;
  installed?: boolean | null;
  latency_ms?: number | null;
  message: string;
  recommended_profile: string;
  capabilities: string[];
  vision_ready: boolean;
};

export type RuntimeDiagnostics = {
  ok: boolean;
  summary: string;
  configured_providers: string[];
  tool_count: number;
  recommendations: string[];
};

export type DesktopStateResponse = {
  focused_app?: string | null;
  running_apps: string[];
};

export type DesktopAppResponse = {
  ok: boolean;
  action: string;
  app: string;
  message: string;
};

export type VisionAnalyzeResponse = {
  ok: boolean;
  source: string;
  gesture: string;
  summary: string;
  analysis?: string | null;
  provider?: string | null;
  model?: string | null;
  safety: string;
  frame: Record<string, unknown>;
  suggestions: string[];
};
