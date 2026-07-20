"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";
import {
  Camera,
  CheckCircle2,
  ChevronDown,
  Loader2,
  Mic,
  MonitorCog,
  Power,
  PowerOff,
  Radar,
  RefreshCcw,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import {
  analyzeVision,
  closeDesktopApp,
  getDesktopState,
  getRuntimeModelHealth,
  getRuntimeModels,
  openDesktopApp,
  runVoiceCommand,
  selectRuntimeModel,
  selectRuntimeProfile,
} from "@/lib/api";
import {
  persistRuntimeProfileSelection,
  persistRuntimeProviderSelection,
  restoreRuntimeSelection,
} from "@/lib/runtime-selection";
import type {
  DesktopStateResponse,
  RuntimeModelHealthResponse,
  RuntimeModelInfo,
  RuntimeModelProfile,
  VisionAnalyzeResponse,
} from "@/lib/types";
import { cn } from "@/lib/utils";

type SpeechRecognitionConstructor = new () => SpeechRecognitionInstance;

type SpeechRecognitionInstance = {
  continuous: boolean;
  interimResults: boolean;
  lang: string;
  onresult: ((event: SpeechRecognitionEventLike) => void) | null;
  onend: (() => void) | null;
  onerror: (() => void) | null;
  start: () => void;
  stop: () => void;
};

type SpeechRecognitionEventLike = {
  results: ArrayLike<{
    0: {
      transcript: string;
    };
  }>;
};

type SpeechWindow = Window & {
  SpeechRecognition?: SpeechRecognitionConstructor;
  webkitSpeechRecognition?: SpeechRecognitionConstructor;
};

const GEMINI_MODEL_PRESETS = [
  "gemini-2.5-flash",
  "gemini-2.5-pro",
  "gemini-2.5-flash-lite",
  "gemini-2.0-flash",
  "gemini-2.0-flash-lite",
  "gemini-1.5-pro",
  "gemini-1.5-flash",
];

const OLLAMA_MODEL_PRESETS = [
  "qwen2.5:3b",
  "qwen3:8b",
  "llava",
  "moondream",
  "minicpm-v",
  "qwen2.5vl:7b",
];

const OPENAI_MODEL_PRESETS = [
  "gpt-5",
  "gpt-5-mini",
  "gpt-4.1",
  "gpt-4.1-mini",
  "gpt-4o",
  "gpt-4o-mini",
];

const TYPHOON_MODEL_PRESETS = [
  "typhoon-v2.1-12b-instruct",
  "typhoon-v2-8b-instruct",
  "typhoon-v1.5x-70b-instruct",
  "typhoon-v1.5-8b-instruct",
];

const COMPATIBLE_MODEL_PRESETS = [
  "openai/gpt-oss-20b",
  "anthropic/claude-sonnet-4",
  "google/gemini-2.5-pro",
  "meta-llama/llama-3.3-70b-instruct",
];

export function ControlCenterPanel({ refresh }: { refresh: () => Promise<void> }) {
  const [models, setModels] = useState<RuntimeModelInfo[]>([]);
  const [modelHealth, setModelHealth] = useState<RuntimeModelHealthResponse | null>(null);
  const [profiles, setProfiles] = useState<RuntimeModelProfile[]>([]);
  const [activeProfile, setActiveProfile] = useState("fast");
  const [currentModel, setCurrentModel] = useState("-");
  const [customProvider, setCustomProvider] = useState("ollama");
  const [customModel, setCustomModel] = useState("");
  const [desktopState, setDesktopState] = useState<DesktopStateResponse | null>(null);
  const [appName, setAppName] = useState("Safari");
  const [approved, setApproved] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);
  const [status, setStatus] = useState("Runtime controls are ready.");
  const [listening, setListening] = useState(false);
  const [transcript, setTranscript] = useState("");
  const [cameraOn, setCameraOn] = useState(false);
  const [gestureHint, setGestureHint] = useState("idle");
  const [vision, setVision] = useState<VisionAnalyzeResponse | null>(null);
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const speechRef = useRef<SpeechRecognitionInstance | null>(null);

  useEffect(() => {
    loadRuntime().catch((error) => setStatus(error instanceof Error ? error.message : "Runtime load failed"));

    return () => {
      stopCamera();
      speechRef.current?.stop();
    };
  }, []);

  async function loadRuntime() {
    const [initialModelResponse, stateResponse] = await Promise.all([
      getRuntimeModels(),
      getDesktopState().catch(() => null),
    ]);
    const { response: modelResponse } = await restoreRuntimeSelection(initialModelResponse);
    const healthResponse = await getRuntimeModelHealth().catch(() => null);

    setModels(modelResponse.models);
    setProfiles(modelResponse.profiles);
    setActiveProfile(modelResponse.active_profile);
    setCurrentModel(modelResponse.current);
    const current = modelResponse.models.find((model) => model.current || model.provider === modelResponse.current);
    setCustomProvider(current?.provider || modelResponse.current || "ollama");
    setCustomModel(current?.model || "");

    if (stateResponse) {
      setDesktopState(stateResponse);
    }
    setModelHealth(healthResponse);
  }

  async function chooseModel(provider: string, model?: string) {
    const normalizedModel = model?.trim();
    setBusy(`model:${provider}`);

    try {
      const response = await selectRuntimeModel(provider, normalizedModel);
      persistRuntimeProviderSelection(response, provider, normalizedModel || undefined);
      setModels(response.models);
      setProfiles(response.profiles);
      setActiveProfile(response.active_profile);
      setCurrentModel(response.current);
      setCustomProvider(provider);
      if (normalizedModel) {
        setCustomModel(normalizedModel);
      }
      setStatus(`Model switched to ${provider}${normalizedModel ? ` · ${normalizedModel}` : ""}.`);
      await refresh();
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Could not switch model.");
    } finally {
      setBusy(null);
    }
  }

  async function chooseSelectedModel(value: string) {
    const parsed = parseModelValue(value);

    if (!parsed) {
      return;
    }

    await chooseModel(parsed.provider, parsed.model);
  }

  async function chooseCustomModel() {
    const provider = customProvider.trim();
    const model = customModel.trim();

    if (!provider || !model) {
      setStatus("เลือก provider และใส่ชื่อ model ก่อนครับ");
      return;
    }

    await chooseModel(provider, model);
  }

  async function chooseProfile(profile: string) {
    setBusy(`profile:${profile}`);

    try {
      const response = await selectRuntimeProfile(profile);
      persistRuntimeProfileSelection(response);
      setModels(response.models);
      setProfiles(response.profiles);
      setActiveProfile(response.active_profile);
      setCurrentModel(response.current);
      const current = response.models.find((model) => model.current || model.provider === response.current);
      setCustomProvider(current?.provider || response.current);
      setCustomModel(current?.model || "");
      setStatus(`Runtime profile switched to ${profile}.`);
      await refresh();
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Could not switch runtime profile.");
    } finally {
      setBusy(null);
    }
  }

  async function controlDesktop(action: "open" | "close") {
    const name = appName.trim();

    if (!name) {
      setStatus("Enter an app name first.");
      return;
    }

    setBusy(`desktop:${action}`);

    try {
      const response = action === "open"
        ? await openDesktopApp(name, approved)
        : await closeDesktopApp(name, approved);

      setStatus(response.message);
      setDesktopState(await getDesktopState().catch(() => desktopState));
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Desktop command failed.");
    } finally {
      setBusy(null);
    }
  }

  function startVoice() {
    const SpeechRecognition = (window as SpeechWindow).SpeechRecognition
      || (window as SpeechWindow).webkitSpeechRecognition;

    if (!SpeechRecognition) {
      setStatus("Voice input needs Chrome or another browser with Web Speech API support.");
      return;
    }

    const recognition = new SpeechRecognition();
    recognition.continuous = false;
    recognition.interimResults = false;
    recognition.lang = "th-TH";
    recognition.onresult = (event) => {
      const text = event.results[0]?.[0]?.transcript || "";
      setTranscript(text);
      setStatus(`Voice captured: ${text}. Sending to NIVA...`);
      void submitVoiceText(text);
    };
    recognition.onerror = () => {
      setListening(false);
      setStatus("Voice capture stopped. Check microphone permission.");
    };
    recognition.onend = () => setListening(false);
    speechRef.current = recognition;
    setListening(true);
    recognition.start();
  }

  async function submitVoice() {
    const text = transcript.trim();

    if (!text) {
      setStatus("Capture or type a voice transcript first.");
      return;
    }

    await submitVoiceText(text);
  }

  async function submitVoiceText(text: string) {
    setBusy("voice");

    try {
      const result = await runVoiceCommand(text, true);
      setStatus(result.ok === false ? result.error || "Voice command failed." : "Voice command sent to NIVA.");
      await refresh();
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Voice command failed.");
    } finally {
      setBusy(null);
    }
  }

  async function startCamera() {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: {
          facingMode: "user",
          width: { ideal: 640 },
          height: { ideal: 480 },
        },
        audio: false,
      });
      streamRef.current = stream;

      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        await videoRef.current.play();
      }

      setCameraOn(true);
      setGestureHint("camera ready");
      setStatus("Camera is live locally. Snapshot analysis runs only when you press Analyze.");
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Camera permission failed.");
    }
  }

  function stopCamera() {
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
    setCameraOn(false);

    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }
  }

  async function analyzeCamera() {
    const imageData = captureFrame();
    setBusy("vision");

    try {
      const response = await analyzeVision(imageData, gestureHint);
      setVision(response);
      setStatus(response.summary);
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Vision analysis failed.");
    } finally {
      setBusy(null);
    }
  }

  function captureFrame() {
    const video = videoRef.current;
    const canvas = canvasRef.current;

    if (!video || !canvas || !cameraOn) {
      return null;
    }

    const width = video.videoWidth || 640;
    const height = video.videoHeight || 480;
    canvas.width = width;
    canvas.height = height;
    const context = canvas.getContext("2d");

    if (!context) {
      return null;
    }

    context.drawImage(video, 0, 0, width, height);
    return canvas.toDataURL("image/png");
  }

  return (
    <Card id="runtime" className="border-primary/15 bg-card/90">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Sparkles className="size-5 text-primary" />
          Control Center
        </CardTitle>
        <CardDescription>
          Connect models, voice, camera gestures, and desktop controls behind visible approval.
        </CardDescription>
        <CardAction>
          <Button variant="outline" size="sm" onClick={loadRuntime} type="button">
            <RefreshCcw className="size-4" />
            Reload
          </Button>
        </CardAction>
      </CardHeader>
      <CardContent className="grid gap-4">
        {modelHealth ? (
          <div
            className={cn(
              "grid gap-2 rounded-lg border p-4 md:grid-cols-[1fr_auto]",
              modelHealth.ok
                ? "border-primary/20 bg-primary/5"
                : "border-destructive/25 bg-destructive/5",
            )}
          >
            <div>
              <div className="flex items-center gap-2 font-semibold">
                {modelHealth.ok ? (
                  <CheckCircle2 className="size-4 text-primary" />
                ) : (
                  <ShieldCheck className="size-4 text-destructive" />
                )}
                Model health
              </div>
              <p className="mt-1 text-sm leading-6 text-muted-foreground">{modelHealth.message}</p>
            </div>
            <Badge variant="outline" className="w-max self-start">
              {modelHealth.provider} · {modelHealth.model}
              {modelHealth.latency_ms !== null && modelHealth.latency_ms !== undefined
                ? ` · ${modelHealth.latency_ms}ms`
                : ""}
            </Badge>
          </div>
        ) : null}

        <div className="grid gap-4 rounded-lg border border-primary/15 bg-background/70 p-4">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <div className="font-semibold">Model routing</div>
              <p className="mt-1 text-sm leading-6 text-muted-foreground">
                เลือก mode หรือ provider/model version จาก dropdown เดียว รุ่นที่ยังไม่ได้ตั้ง API key จะเลือกไม่ได้.
              </p>
            </div>
            <Badge variant="outline">{currentModel}</Badge>
          </div>

          <div className="grid gap-3 xl:grid-cols-[minmax(0,0.8fr)_minmax(0,1.2fr)]">
            <NivaSelect
              disabled={busy?.startsWith("profile:")}
              label="Runtime mode"
              onChange={(value) => chooseProfile(value)}
              value={activeProfile}
            >
              {profiles.map((profile) => (
                <option disabled={!profile.configured} key={profile.id} value={profile.id}>
                  {profile.label} · {profile.provider} · {profile.model}{profile.configured ? "" : " · setup needed"}
                </option>
              ))}
            </NivaSelect>

            <NivaSelect
              disabled={busy?.startsWith("model:")}
              label="Provider / model version"
              onChange={(value) => void chooseSelectedModel(value)}
              value={selectedModelValue(models, currentModel)}
            >
              {buildModelOptions(models).map((option) => (
                <option disabled={option.disabled} key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </NivaSelect>
          </div>

          <div className="grid gap-2 rounded-lg border border-border bg-card/70 p-3 md:grid-cols-[180px_minmax(0,1fr)_auto]">
            <NivaSelect
              label="Custom provider"
              onChange={setCustomProvider}
              value={customProvider}
            >
              {models.map((model) => (
                <option disabled={!model.configured} key={model.provider} value={model.provider}>
                  {capitalize(model.provider)}{model.configured ? "" : " · setup needed"}
                </option>
              ))}
            </NivaSelect>
            <label className="grid gap-1.5">
              <span className="text-xs font-semibold text-muted-foreground">Custom model name</span>
              <Input
                className="h-11"
                value={customModel}
                onChange={(event) => setCustomModel(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === "Enter") {
                    void chooseCustomModel();
                  }
                }}
                placeholder="พิมพ์ชื่อรุ่นเอง เช่น llava, gemini-2.5-flash, typhoon-v2..."
              />
            </label>
            <Button
              className="self-end"
              disabled={busy?.startsWith("model:")}
              onClick={() => chooseCustomModel()}
              type="button"
            >
              {busy?.startsWith("model:") ? <Loader2 className="size-4 animate-spin" /> : <Sparkles className="size-4" />}
              Use model
            </Button>
          </div>

          <div className="grid gap-2 sm:grid-cols-2 xl:grid-cols-5">
            {models.map((model) => (
              <div
                className={cn(
                  "rounded-lg border bg-card/70 p-3",
                  model.current && "border-primary/40 bg-primary/10",
                )}
                key={model.provider}
              >
                <div className="flex items-center justify-between gap-2">
                  <strong className="capitalize">{model.provider}</strong>
                  <Badge variant={model.current ? "default" : "outline"}>
                    {model.current ? "Active" : model.configured ? "Ready" : "Missing key"}
                  </Badge>
                </div>
                <div className="mt-2 text-sm text-muted-foreground">{model.model}</div>
              </div>
            ))}
          </div>
          <p className="text-xs leading-5 text-muted-foreground">
            Vision tasks ต้องใช้ Gemini/OpenAI vision หรือ Ollama vision model เช่น `llava`, `moondream`, `minicpm-v`, `qwen2.5vl`.
          </p>
        </div>

        <div className="grid gap-4 xl:grid-cols-[minmax(0,0.9fr)_minmax(0,1.1fr)]">
          <div className="grid gap-3 rounded-lg border border-border bg-background/60 p-4">
            <div className="flex items-center justify-between gap-3">
              <div className="flex items-center gap-2 font-semibold">
                <MonitorCog className="size-4 text-primary" />
                Desktop apps
              </div>
              <Badge variant="outline" className="gap-1">
                <ShieldCheck className="size-3.5" />
                Approval
              </Badge>
            </div>
            <Input value={appName} onChange={(event) => setAppName(event.target.value)} placeholder="Safari, Notes, VS Code" />
            <div className="flex flex-wrap items-center gap-2">
              <Button disabled={busy === "desktop:open"} onClick={() => controlDesktop("open")} type="button">
                {busy === "desktop:open" ? <Loader2 className="size-4 animate-spin" /> : <Power className="size-4" />}
                Open
              </Button>
              <Button disabled={busy === "desktop:close"} variant="outline" onClick={() => controlDesktop("close")} type="button">
                {busy === "desktop:close" ? <Loader2 className="size-4 animate-spin" /> : <PowerOff className="size-4" />}
                Close
              </Button>
              <label className="ml-auto flex items-center gap-2 rounded-lg border border-border bg-card px-3 py-2 text-sm text-muted-foreground">
                <Switch checked={approved} onCheckedChange={setApproved} />
                Approved
              </label>
            </div>
            <div className="rounded-lg border border-border bg-card p-3 text-sm">
              <div className="text-muted-foreground">Focused app</div>
              <strong>{desktopState?.focused_app || "Unknown"}</strong>
            </div>
          </div>

          <div className="grid gap-3 rounded-lg border border-border bg-background/60 p-4">
            <div className="flex items-center justify-between gap-3">
              <div className="flex items-center gap-2 font-semibold">
                <Mic className="size-4 text-primary" />
                Voice command
              </div>
              <Badge variant={listening ? "default" : "outline"}>{listening ? "Listening" : "Standby"}</Badge>
            </div>
            <Input value={transcript} onChange={(event) => setTranscript(event.target.value)} placeholder="พูดหรือพิมพ์คำสั่ง..." />
            <div className="flex flex-wrap gap-2">
              <Button variant="outline" onClick={startVoice} type="button">
                <Mic className="size-4" />
                Listen Thai
              </Button>
              <Button disabled={busy === "voice"} onClick={submitVoice} type="button">
                {busy === "voice" ? <Loader2 className="size-4 animate-spin" /> : <CheckCircle2 className="size-4" />}
                Send to NIVA
              </Button>
            </div>
          </div>
        </div>

        <div className="grid gap-4 xl:grid-cols-[minmax(280px,0.85fr)_minmax(0,1.15fr)]">
          <div className="overflow-hidden rounded-lg border border-border bg-[#061d14]">
            <video
              ref={videoRef}
              className="aspect-video w-full bg-[#061d14] object-cover"
              muted
              playsInline
            />
            <canvas ref={canvasRef} className="hidden" />
          </div>
          <div className="grid gap-3 rounded-lg border border-border bg-background/60 p-4">
            <div className="flex items-center gap-2 font-semibold">
              <Camera className="size-4 text-primary" />
              Camera gesture layer
            </div>
            <Input value={gestureHint} onChange={(event) => setGestureHint(event.target.value)} placeholder="wave, open palm, thumbs up" />
            <div className="flex flex-wrap gap-2">
              <Button variant="outline" onClick={cameraOn ? stopCamera : startCamera} type="button">
                <Camera className="size-4" />
                {cameraOn ? "Stop camera" : "Start camera"}
              </Button>
              <Button disabled={busy === "vision"} onClick={analyzeCamera} type="button">
                {busy === "vision" ? <Loader2 className="size-4 animate-spin" /> : <Radar className="size-4" />}
                Analyze snapshot
              </Button>
            </div>
            <div className="rounded-lg border border-border bg-card p-3 text-sm leading-6 text-muted-foreground">
              {vision ? (
                <>
                  <strong className="block text-foreground">Gesture: {vision.gesture}</strong>
                  {vision.summary}
                  <span className="mt-2 block">{vision.safety}</span>
                </>
              ) : (
                "Camera stays local until you analyze a snapshot. Use this first for gesture commands, then connect approved actions."
              )}
            </div>
          </div>
        </div>

        <div className="rounded-lg border border-primary/20 bg-primary/5 p-3 text-sm text-[#173b2b]">
          <strong className="mr-2">Runtime:</strong>
          {status} Current model: {currentModel}.
        </div>
      </CardContent>
    </Card>
  );
}

function NivaSelect({
  children,
  disabled,
  label,
  onChange,
  value,
}: {
  children: ReactNode;
  disabled?: boolean;
  label: string;
  onChange: (value: string) => void;
  value: string;
}) {
  return (
    <label className="grid gap-1.5">
      <span className="text-xs font-semibold text-muted-foreground">{label}</span>
      <span className="relative block">
        <select
          className={cn(
            "h-11 w-full appearance-none rounded-lg border border-border bg-background px-3 pr-10 text-sm font-semibold text-foreground outline-none transition",
            "focus-visible:border-primary/50 focus-visible:ring-3 focus-visible:ring-primary/15",
            "disabled:cursor-not-allowed disabled:opacity-60",
          )}
          disabled={disabled}
          onChange={(event) => onChange(event.target.value)}
          value={value}
        >
          {children}
        </select>
        <ChevronDown className="pointer-events-none absolute right-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
      </span>
    </label>
  );
}

function buildModelOptions(models: RuntimeModelInfo[]) {
  const options = models.flatMap((model) => (
    modelVersions(model).map((version) => ({
      value: modelValue(model.provider, version),
      label: `${capitalize(model.provider)} · ${version}${model.configured ? "" : " · setup needed"}`,
      disabled: !model.configured,
    }))
  ));
  const seen = new Set<string>();

  return options.filter((option) => {
    if (seen.has(option.value)) {
      return false;
    }

    seen.add(option.value);
    return true;
  });
}

function modelVersions(model: RuntimeModelInfo) {
  if (model.provider === "ollama") {
    return unique([model.model, ...OLLAMA_MODEL_PRESETS]);
  }

  if (model.provider === "openai") {
    return unique([model.model, ...OPENAI_MODEL_PRESETS]);
  }

  if (model.provider === "gemini") {
    return unique([model.model, ...GEMINI_MODEL_PRESETS]);
  }

  if (model.provider === "typhoon") {
    return unique([model.model, ...TYPHOON_MODEL_PRESETS]);
  }

  if (model.provider === "compatible") {
    return unique([model.model, ...COMPATIBLE_MODEL_PRESETS]);
  }

  return [model.model];
}

function selectedModelValue(models: RuntimeModelInfo[], currentProvider: string) {
  const current = models.find((model) => model.current || model.provider === currentProvider);

  if (!current) {
    return "";
  }

  return modelValue(current.provider, current.model);
}

function modelValue(provider: string, model: string) {
  return `${provider}|||${model}`;
}

function parseModelValue(value: string) {
  const [provider, ...modelParts] = value.split("|||");
  const model = modelParts.join("|||");

  if (!provider || !model) {
    return null;
  }

  return {
    provider,
    model,
  };
}

function unique(values: string[]) {
  return values.filter((value, index, source) => value && source.indexOf(value) === index);
}

function capitalize(value: string) {
  return value.slice(0, 1).toUpperCase() + value.slice(1);
}
