"use client";

import { useEffect, useMemo, useState } from "react";
import { CheckCircle2, ChevronDown, Loader2, SlidersHorizontal, Terminal, TriangleAlert } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { getRuntimeModels, selectRuntimeModel, selectRuntimeProfile } from "@/lib/api";
import {
  persistRuntimeProfileSelection,
  persistRuntimeProviderSelection,
  restoreRuntimeSelection,
} from "@/lib/runtime-selection";
import { useDashboardStore } from "@/lib/store";
import type { RuntimeModelInfo, RuntimeModelProfile } from "@/lib/types";
import { cn } from "@/lib/utils";

const GEMINI_MODEL_OPTIONS = [
  "gemini-2.5-flash",
  "gemini-2.5-pro",
  "gemini-2.5-flash-lite",
  "gemini-2.0-flash",
  "gemini-2.0-flash-lite",
  "gemini-1.5-pro",
  "gemini-1.5-flash",
];

const OLLAMA_MODEL_OPTIONS = [
  "qwen2.5:3b",
  "qwen3:8b",
  "llava",
  "moondream",
  "minicpm-v",
  "qwen2.5vl:7b",
];

const TYPHOON_MODEL_OPTIONS = [
  "typhoon-v2.1-12b-instruct",
  "typhoon-v2-8b-instruct",
  "typhoon-v1.5x-70b-instruct",
  "typhoon-v1.5-8b-instruct",
];

export function SettingsPanel({ refresh }: { refresh: () => Promise<void> }) {
  const settings = useDashboardStore((state) => state.settings);
  const backendUrl = process.env.NEXT_PUBLIC_BACKEND_URL || "http://127.0.0.1:8000";
  const [models, setModels] = useState<RuntimeModelInfo[]>([]);
  const [profiles, setProfiles] = useState<RuntimeModelProfile[]>([]);
  const [activeProfile, setActiveProfile] = useState(settings?.llm_profile || "fast");
  const [currentProvider, setCurrentProvider] = useState(settings?.llm_provider || "ollama");
  const [busy, setBusy] = useState<string | null>(null);
  const [message, setMessage] = useState("");

  useEffect(() => {
    let cancelled = false;

    async function loadModels() {
      try {
        const initialResponse = await getRuntimeModels();
        const { response } = await restoreRuntimeSelection(initialResponse);

        if (cancelled) {
          return;
        }

        setModels(response.models);
        setProfiles(response.profiles);
        setActiveProfile(response.active_profile);
        setCurrentProvider(response.current);
      } catch (error) {
        if (!cancelled) {
          setMessage(error instanceof Error ? error.message : "Could not load runtime models.");
        }
      }
    }

    void loadModels();

    return () => {
      cancelled = true;
    };
  }, []);

  const modelOptions = useMemo(() => buildModelOptions(models), [models]);
  const selectedModelValue = useMemo(() => {
    const current = models.find((model) => model.current || model.provider === currentProvider);
    if (!current) {
      return "";
    }

    return `model:${current.provider}:${current.model}`;
  }, [currentProvider, models]);

  async function refreshRuntimeState() {
    const initialResponse = await getRuntimeModels();
    const { response } = await restoreRuntimeSelection(initialResponse);
    setModels(response.models);
    setProfiles(response.profiles);
    setActiveProfile(response.active_profile);
    setCurrentProvider(response.current);
    await refresh();
  }

  async function handleProfileChange(value: string) {
    setBusy("profile");
    setMessage("");

    try {
      const response = await selectRuntimeProfile(value);
      persistRuntimeProfileSelection(response);
      await refreshRuntimeState();
      setMessage(`Runtime mode switched to ${value}.`);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Could not switch runtime mode.");
    } finally {
      setBusy(null);
    }
  }

  async function handleModelChange(value: string) {
    const [, provider, ...modelParts] = value.split(":");
    const model = modelParts.join(":");

    if (!provider || !model) {
      return;
    }

    setBusy("model");
    setMessage("");

    try {
      const response = await selectRuntimeModel(provider, model);
      persistRuntimeProviderSelection(response, provider, model);
      await refreshRuntimeState();
      setMessage(`Model switched to ${provider} · ${model}.`);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Could not switch model.");
    } finally {
      setBusy(null);
    }
  }

  return (
    <Card id="settings" className="border-border bg-card/80">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <SlidersHorizontal className="size-5 text-primary" />
          Settings
        </CardTitle>
        <CardDescription>Runtime settings loaded from backend environment.</CardDescription>
        <CardAction>
          <Button variant="outline" size="sm" onClick={refresh} type="button">
            Reload
          </Button>
        </CardAction>
      </CardHeader>
      <CardContent className="grid gap-3">
        <div className="grid gap-3 rounded-xl border border-primary/15 bg-primary/5 p-4 md:grid-cols-[minmax(0,0.85fr)_minmax(0,1.15fr)]">
          <div className="space-y-2">
            <div className="text-sm font-semibold text-foreground">Model routing</div>
            <p className="max-w-[58ch] text-sm leading-6 text-muted-foreground">
              เลือกโหมดหรือโมเดลที่ NIVA ใช้ตอบจริงจาก backend. รุ่นที่ยังไม่ได้ใส่ API key จะเลือกไม่ได้.
            </p>
            {message ? (
              <div className="flex items-start gap-2 rounded-lg border border-border bg-background/70 px-3 py-2 text-sm text-muted-foreground">
                {message.includes("not configured") || message.includes("Could not") ? (
                  <TriangleAlert className="mt-0.5 size-4 shrink-0 text-destructive" />
                ) : (
                  <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-primary" />
                )}
                <span>{message}</span>
              </div>
            ) : null}
          </div>

          <div className="grid gap-3">
            <SelectField
              disabled={busy === "profile"}
              label="Mode"
              onChange={handleProfileChange}
              value={activeProfile}
            >
              {profiles.length > 0 ? (
                profiles.map((profile) => (
                  <option disabled={!profile.configured} key={profile.id} value={profile.id}>
                    {profile.label} · {profile.provider} · {profile.model}{profile.configured ? "" : " · setup needed"}
                  </option>
                ))
              ) : (
                <option value={activeProfile}>Loading runtime modes...</option>
              )}
            </SelectField>

            <SelectField
              disabled={busy === "model"}
              label="Provider / model"
              onChange={handleModelChange}
              value={selectedModelValue}
            >
              {modelOptions.length > 0 ? (
                modelOptions.map((option) => (
                  <option disabled={option.disabled} key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))
              ) : (
                <option value="">Loading model list...</option>
              )}
            </SelectField>

            {busy ? (
              <div className="flex items-center gap-2 text-sm text-muted-foreground">
                <Loader2 className="size-4 animate-spin text-primary" />
                Updating runtime model...
              </div>
            ) : null}
          </div>
        </div>

        <SettingRow label="Backend URL" value={backendUrl} />
        <SettingRow label="Provider" value={settings?.llm_provider || "-"} />
        <SettingRow label="Ollama" value={`${settings?.ollama.base_url || "-"} · ${settings?.ollama.model || "-"}`} />
        <SettingRow label="OpenAI" value={`${settings?.openai.model || "-"} · ${settings?.openai.configured ? "configured" : "missing"}`} />
        <SettingRow label="Gemini" value={`${settings?.gemini.model || "-"} · ${settings?.gemini.configured ? "configured" : "missing"}`} />
        <SettingRow label="Typhoon" value={`${settings?.typhoon?.base_url || "-"} · ${settings?.typhoon?.model || "-"} · ${settings?.typhoon?.configured ? "configured" : "missing"}`} />
        <div className="mt-2 rounded-xl border border-border bg-background/50 p-4">
          <div className="mb-3 flex items-center gap-2 font-medium">
            <Terminal className="size-4 text-primary" />
            Next integrations
          </div>
          <div className="grid gap-2 text-sm text-muted-foreground">
            <span>Browser actions: click, type, inspect, approve.</span>
            <span>Desktop app shell: local permissions and window context.</span>
            <span>Voice: speech input and response output.</span>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}

function SelectField({
  children,
  disabled,
  label,
  onChange,
  value,
}: {
  children: React.ReactNode;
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

function SettingRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="grid gap-1 rounded-lg border border-border bg-background/50 p-3">
      <span className="text-xs font-semibold uppercase text-muted-foreground">{label}</span>
      <strong className="break-words text-sm">{value}</strong>
    </div>
  );
}

function buildModelOptions(models: RuntimeModelInfo[]) {
  const options = models.flatMap((model) => {
    const names = modelNamesForProvider(model);

    return names.map((name) => ({
      value: `model:${model.provider}:${name}`,
      label: `${capitalize(model.provider)} · ${name}${model.configured ? "" : " · setup needed"}`,
      disabled: !model.configured,
    }));
  });

  const seen = new Set<string>();
  return options.filter((option) => {
    if (seen.has(option.value)) {
      return false;
    }

    seen.add(option.value);
    return true;
  });
}

function modelNamesForProvider(model: RuntimeModelInfo) {
  if (model.provider === "ollama") {
    return unique([model.model, ...OLLAMA_MODEL_OPTIONS]);
  }

  if (model.provider === "gemini") {
    return unique([model.model, ...GEMINI_MODEL_OPTIONS]);
  }

  if (model.provider === "typhoon") {
    return unique([model.model, ...TYPHOON_MODEL_OPTIONS]);
  }

  return [model.model];
}

function unique(values: string[]) {
  return values.filter((value, index, source) => value && source.indexOf(value) === index);
}

function capitalize(value: string) {
  return value.slice(0, 1).toUpperCase() + value.slice(1);
}
