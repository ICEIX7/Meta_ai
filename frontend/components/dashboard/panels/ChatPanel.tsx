"use client";

import { ChangeEvent, FormEvent, KeyboardEvent, useEffect, useRef, useState } from "react";
import {
  Check,
  ChevronDown,
  CircleAlert,
  Command,
  Cpu,
  FileText,
  FolderOpen,
  Image as ImageIcon,
  Loader2,
  Mic,
  Plus,
  X,
  RefreshCcw,
  Send,
  ShieldCheck,
  Sparkles,
  SquarePen,
  Volume2,
  VolumeX,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";
import { NivaMark } from "@/components/brand/NivaLogo";
import { quickCommands } from "@/components/dashboard/constants";
import { stringifyResponse } from "@/components/dashboard/fallbacks";
import { analyzeVision, getRuntimeModels, runOSCommand, selectRuntimeModel, selectRuntimeProfile } from "@/lib/api";
import {
  persistRuntimeProfileSelection,
  persistRuntimeProviderSelection,
  readRuntimeSelection,
  restoreRuntimeSelection,
  type RuntimeSelectionKind,
} from "@/lib/runtime-selection";
import { useDashboardStore } from "@/lib/store";
import type { RuntimeModelInfo, RuntimeModelProfile } from "@/lib/types";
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

type UploadAttachment = {
  id: string;
  name: string;
  relativePath: string;
  type: string;
  size: number;
  kind: "image" | "document" | "folder-file" | "file";
  preview?: string;
  text?: string;
  skippedReason?: string;
};

type UserMessageAttachmentPreview = Pick<UploadAttachment, "kind" | "name" | "preview" | "relativePath" | "size" | "type">;

const MAX_TEXT_ATTACHMENT_BYTES = 700_000;
const MAX_TEXT_PREVIEW_CHARS = 12_000;
const MAX_IMAGE_PREVIEW_BYTES = 2_500_000;
const MAX_VISION_IMAGE_SIDE = 1280;
const VISION_IMAGE_QUALITY = 0.82;
const USER_ATTACHMENT_MARKER = "\n\n::niva-user-attachments::";

export function ChatPanel({ refresh }: { refresh: () => Promise<void> }) {
  const messages = useDashboardStore((state) => state.messages);
  const addMessage = useDashboardStore((state) => state.addMessage);
  const backendOnline = useDashboardStore((state) => state.backendOnline);
  const settings = useDashboardStore((state) => state.settings);
  const user = useDashboardStore((state) => state.user);
  const chatSessions = useDashboardStore((state) => state.chatSessions);
  const activeChatId = useDashboardStore((state) => state.activeChatId);
  const newChatSession = useDashboardStore((state) => state.newChatSession);
  const selectChatSession = useDashboardStore((state) => state.selectChatSession);
  const setActiveView = useDashboardStore((state) => state.setActiveView);
  const [command, setCommand] = useState("");
  const [checkpoint, setCheckpoint] = useState(true);
  const [sending, setSending] = useState(false);
  const [listening, setListening] = useState(false);
  const [voiceStatus, setVoiceStatus] = useState("Voice ready");
  const [pickerOpen, setPickerOpen] = useState(false);
  const [modelBusy, setModelBusy] = useState<string | null>(null);
  const [voiceReply, setVoiceReply] = useState(() => (
    typeof window === "undefined" ? true : window.localStorage.getItem("niva:voice-reply") !== "off"
  ));
  const [chatPickerOpen, setChatPickerOpen] = useState(false);
  const [profiles, setProfiles] = useState<RuntimeModelProfile[]>([]);
  const [models, setModels] = useState<RuntimeModelInfo[]>([]);
  const [activeProfile, setActiveProfile] = useState("fast");
  const [currentProvider, setCurrentProvider] = useState("ollama");
  const [runtimeSelectionKind, setRuntimeSelectionKind] = useState<RuntimeSelectionKind>(() => (
    typeof window === "undefined" ? "profile" : readRuntimeSelection().kind
  ));
  const [uploadMenuOpen, setUploadMenuOpen] = useState(false);
  const [attachments, setAttachments] = useState<UploadAttachment[]>([]);
  const speechRef = useRef<SpeechRecognitionInstance | null>(null);
  const pendingVoiceCommandRef = useRef<string | null>(null);
  const voiceStopRequestedRef = useRef(false);
  const voiceSubmitTimerRef = useRef<number | null>(null);
  const formRef = useRef<HTMLFormElement | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const imageInputRef = useRef<HTMLInputElement | null>(null);
  const folderInputRef = useRef<HTMLInputElement | null>(null);
  const chatEndRef = useRef<HTMLDivElement | null>(null);
  const visibleMessages = messages.filter((message) => message.id !== "welcome");
  const hasConversation = visibleMessages.length > 0;
  const activeSession = chatSessions.find((session) => session.id === activeChatId);
  const displayName = user?.name?.split(" ")[0] || "kritsanapol";

  useEffect(() => {
    loadRuntimeModels().catch(() => undefined);

    return () => {
      speechRef.current?.stop();
      window.speechSynthesis?.cancel();
    };
  }, []);

  useEffect(() => {
    window.localStorage.setItem("niva:voice-reply", voiceReply ? "on" : "off");
    if (!voiceReply) {
      window.speechSynthesis?.cancel();
    }
  }, [voiceReply]);

  useEffect(() => {
    if (!hasConversation) {
      return;
    }

    const frame = window.requestAnimationFrame(() => {
      chatEndRef.current?.scrollIntoView({
        behavior: "smooth",
        block: "end",
      });
    });

    return () => window.cancelAnimationFrame(frame);
  }, [activeChatId, hasConversation, sending, visibleMessages.length]);

  async function loadRuntimeModels() {
    const initialResponse = await getRuntimeModels();
    const { kind, response } = await restoreRuntimeSelection(initialResponse);
    setProfiles(response.profiles);
    setModels(response.models);
    setActiveProfile(response.active_profile);
    setCurrentProvider(response.current);
    setRuntimeSelectionKind(kind);
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    await sendCommand();
  }

  async function sendCommand(overrideText?: string) {
    const voiceText = pendingVoiceCommandRef.current;
    pendingVoiceCommandRef.current = null;
    const text = (overrideText || voiceText || command).trim();
    if ((!text && attachments.length === 0) || sending) {
      return;
    }

    let commandWithAttachments = buildCommandWithAttachments(text || "วิเคราะห์ไฟล์ที่แนบ", attachments);
    addMessage({
      id: crypto.randomUUID(),
      role: "user",
      content: buildUserMessagePreview(text || "วิเคราะห์ไฟล์ที่แนบ", attachments),
    });
    setCommand("");
    setAttachments([]);
    setUploadMenuOpen(false);

    const localNavigation = attachments.length === 0 ? parseLocalNavigation(text) : null;
    if (localNavigation) {
      addMessage({
        id: crypto.randomUUID(),
        role: "assistant",
        content: formatLocalNavigationReply(localNavigation),
      });
      window.location.assign(localNavigation.url);
      return;
    }

    setSending(true);

    try {
      const directVisionReply = await buildDirectVisionReply(text, attachments);
      if (directVisionReply) {
        addMessage({
          id: crypto.randomUUID(),
          role: "assistant",
          content: directVisionReply,
        });
        speakAssistantReply(directVisionReply, voiceReply);
        await refresh();
        return;
      }

      commandWithAttachments = await enrichCommandWithVision(commandWithAttachments, attachments);
      const result = await runOSCommand(commandWithAttachments, checkpoint);
      const payload = result.response || result.results || "Command completed.";
      const failed = result.ok === false || hasFailedToolResult(payload);
      const responseText = failed
        ? formatCommandError(result.error || stringifyResponse(payload))
        : formatCommandResponse(payload);
      addMessage({
        id: crypto.randomUUID(),
        role: failed ? "system" : "assistant",
        content: responseText,
      });
      if (!failed) {
        speakAssistantReply(responseText, voiceReply);
      }
      await refresh();
    } catch (error) {
      const errorText = formatCommandError(error instanceof Error ? error.message : "Unknown error");
      addMessage({
        id: crypto.randomUUID(),
        role: "system",
        content: errorText,
      });
    } finally {
      setSending(false);
    }
  }

  function submitOnEnter(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key !== "Enter" || event.shiftKey || event.nativeEvent.isComposing) {
      return;
    }

    event.preventDefault();
    event.currentTarget.form?.requestSubmit();
  }

  async function handleUploadChange(event: ChangeEvent<HTMLInputElement>, mode: "file" | "image" | "folder") {
    const files = Array.from(event.target.files || []);
    event.target.value = "";

    if (files.length === 0) {
      return;
    }

    const next = await Promise.all(files.map((file) => readAttachment(file, mode)));
    setAttachments((current) => [...current, ...next].slice(0, 24));
    setUploadMenuOpen(false);
  }

  function removeAttachment(id: string) {
    setAttachments((current) => current.filter((item) => item.id !== id));
  }

  function startVoice() {
    if (listening) {
      voiceStopRequestedRef.current = true;
      pendingVoiceCommandRef.current = null;
      if (voiceSubmitTimerRef.current !== null) {
        window.clearTimeout(voiceSubmitTimerRef.current);
        voiceSubmitTimerRef.current = null;
      }
      speechRef.current?.stop();
      setListening(false);
      setVoiceStatus("หยุดฟังแล้ว");
      return;
    }

    const SpeechRecognition = (window as SpeechWindow).SpeechRecognition
      || (window as SpeechWindow).webkitSpeechRecognition;

    if (!SpeechRecognition) {
      const message = "Voice input ต้องใช้ Chrome หรือ browser ที่รองรับ Web Speech API ค่ะ";
      setVoiceStatus(message);
      addMessage({ id: crypto.randomUUID(), role: "system", content: message });
      return;
    }

    const recognition = new SpeechRecognition();
    recognition.continuous = false;
    recognition.interimResults = false;
    recognition.lang = "th-TH";
    voiceStopRequestedRef.current = false;
    recognition.onresult = (event) => {
      const text = event.results[0]?.[0]?.transcript?.trim() || "";

      if (text) {
        pendingVoiceCommandRef.current = text;
        setCommand(text);
        if (voiceStopRequestedRef.current) {
          pendingVoiceCommandRef.current = null;
          setVoiceStatus(`ได้ยิน: ${text} · หยุดไว้ ยังไม่ส่ง`);
          return;
        }
        setVoiceStatus(`ได้ยิน: ${text} · กำลังส่งคำสั่ง`);
        if (voiceSubmitTimerRef.current !== null) {
          window.clearTimeout(voiceSubmitTimerRef.current);
        }
        voiceSubmitTimerRef.current = window.setTimeout(() => {
          voiceSubmitTimerRef.current = null;
          if (voiceStopRequestedRef.current) {
            pendingVoiceCommandRef.current = null;
            return;
          }
          void sendCommand(text);
        }, 300);
      }
    };
    recognition.onerror = () => {
      setListening(false);
      setVoiceStatus("ฟังเสียงไม่สำเร็จ ลองเช็ก permission ไมโครโฟนของ browser");
    };
    recognition.onend = () => {
      setListening(false);
      if (voiceStopRequestedRef.current) {
        pendingVoiceCommandRef.current = null;
      }
    };
    speechRef.current = recognition;
    setVoiceStatus("กำลังฟังภาษาไทย...");
    setListening(true);
    recognition.start();
  }

  async function chooseRuntimeProfile(profile: string) {
    setModelBusy(`profile:${profile}`);

    try {
      const response = await selectRuntimeProfile(profile);
      setProfiles(response.profiles);
      setModels(response.models);
      setActiveProfile(response.active_profile);
      setCurrentProvider(response.current);
      setRuntimeSelectionKind("profile");
      persistRuntimeProfileSelection(response);
      setPickerOpen(false);
      await refresh();
    } catch (error) {
      addMessage({
        id: crypto.randomUUID(),
        role: "system",
        content: formatCommandError(error instanceof Error ? error.message : "Could not switch model mode."),
      });
    } finally {
      setModelBusy(null);
    }
  }

  async function chooseRuntimeProvider(provider: string) {
    setModelBusy(`provider:${provider}`);

    try {
      const response = await selectRuntimeModel(provider);
      setProfiles(response.profiles);
      setModels(response.models);
      setActiveProfile(response.active_profile);
      setCurrentProvider(response.current);
      setRuntimeSelectionKind("provider");
      persistRuntimeProviderSelection(response, provider);
      setPickerOpen(false);
      await refresh();
    } catch (error) {
      addMessage({
        id: crypto.randomUUID(),
        role: "system",
        content: formatCommandError(error instanceof Error ? error.message : "Could not switch model provider."),
      });
    } finally {
      setModelBusy(null);
    }
  }

  function openModelSettings() {
    setActiveView("runtime");
    window.history.replaceState(null, "", "#runtime");
  }

  function openChatSession(id: string) {
    selectChatSession(id);
    setChatPickerOpen(false);
  }

  function createChatFromPicker() {
    newChatSession();
    setChatPickerOpen(false);
  }

  const activeProfileInfo = runtimeSelectionKind === "provider"
    ? undefined
    : profiles.find((profile) => profile.current || profile.id === activeProfile);
  const currentModel = models.find((model) => model.current || model.provider === currentProvider);
  const pickerLabel = activeProfileInfo?.label || currentModel?.provider || settings?.llm_provider || "Model";
  const pickerSubLabel = activeProfileInfo
    ? `${activeProfileInfo.provider} · ${activeProfileInfo.model}`
    : `${currentProvider || settings?.llm_provider || "provider"} · ${currentModel?.model || "model"}`;

  return (
    <section className={cn("niva-chat-workspace", hasConversation && "niva-chat-workspace-active")}>
      <header className="niva-chat-topbar">
        <div className="niva-chat-title-menu">
          <button
            aria-expanded={chatPickerOpen}
            className="niva-chat-title-button"
            onClick={() => setChatPickerOpen((open) => !open)}
            type="button"
          >
            <span>{activeSession?.title || "New chat"}</span>
            <ChevronDown className={cn("size-4 transition", chatPickerOpen && "rotate-180")} />
          </button>
          {chatPickerOpen ? (
            <div className="niva-chat-session-menu" role="menu">
              <div className="niva-chat-session-menu-header">
                <span>Chat history</span>
                <button onClick={createChatFromPicker} type="button">New chat</button>
              </div>
              <div className="niva-chat-session-list">
                {chatSessions.map((session) => (
                  <button
                    className={cn("niva-chat-session-option", session.id === activeChatId && "is-active")}
                    key={session.id}
                    onClick={() => openChatSession(session.id)}
                    type="button"
                  >
                    <span>
                      <strong>{session.title || "New chat"}</strong>
                      <small>{session.lastMessage || "No messages yet"}</small>
                    </span>
                    {session.id === activeChatId ? <Check className="size-4" /> : null}
                  </button>
                ))}
              </div>
            </div>
          ) : null}
        </div>
        <div className="niva-chat-topbar-actions">
          <Badge
            variant="outline"
            className={cn(
              "h-8 gap-2 border-primary/20 bg-white/82 px-3 text-xs text-primary",
              !backendOnline && "border-destructive/30 bg-destructive/10 text-destructive",
            )}
          >
            {backendOnline ? <Sparkles className="size-3.5" /> : <CircleAlert className="size-3.5" />}
            {backendOnline ? "Backend online" : "Backend offline"}
          </Badge>
          <Badge variant="outline" className="hidden h-8 gap-2 border-primary/20 bg-white/82 px-3 text-xs text-muted-foreground sm:inline-flex">
            <Cpu className="size-3.5 text-primary" />
            {runtimeSelectionKind === "profile" ? activeProfile : "model"} · {currentProvider || settings?.llm_provider || "provider"}
          </Badge>
          <Button variant="outline" size="icon-sm" onClick={() => void refresh()} type="button" aria-label="Refresh backend state">
            <RefreshCcw className="size-4" />
          </Button>
          <Button variant="outline" size="icon-sm" onClick={newChatSession} type="button" aria-label="New chat">
            <SquarePen className="size-4" />
          </Button>
        </div>
      </header>

      <div className={cn("niva-chat-body", !hasConversation && "niva-chat-body-empty")}>
        {hasConversation ? (
          <ScrollArea className="h-full">
            <div className="mx-auto grid w-full max-w-3xl gap-5 px-4 py-8 md:px-6">
              {visibleMessages.map((message) => (
                <ChatMessageRow key={message.id} role={message.role} content={message.content} />
              ))}
              {sending ? <NivaTypingIndicator /> : null}
              <div ref={chatEndRef} />
            </div>
          </ScrollArea>
        ) : (
          <div className="niva-chat-empty-state">
            <div className="niva-greeting-mark">
              <NivaMark />
            </div>
            <h2>Hello, {displayName}</h2>
            <p>NIVA พร้อมฟังคำสั่ง อ่าน context วางแผน และลงมือผ่าน browser หรือ desktop แบบมี checkpoint.</p>
            <div className="niva-empty-capabilities" aria-label="NIVA capabilities">
              <span><Command className="size-3.5" /> Open apps and websites</span>
              <span><ShieldCheck className="size-3.5" /> Ask before risky actions</span>
              <span><Mic className="size-3.5" /> Voice ready</span>
            </div>
          </div>
        )}
      </div>

      <form
        className={cn("niva-chat-composer", !hasConversation && "niva-chat-composer-floating")}
        onSubmit={submit}
        ref={formRef}
      >
        {pickerOpen ? (
          <div className="niva-model-picker" role="menu">
            <div className="niva-model-picker-section">
              {profiles.map((profile) => (
                <button
                  className="niva-model-picker-option"
                  disabled={modelBusy === `profile:${profile.id}` || !profile.configured}
                  key={profile.id}
                  onClick={() => chooseRuntimeProfile(profile.id)}
                  type="button"
                >
                  <span>
                    <strong>{profile.label}</strong>
                    <small>{profile.intent}</small>
                  </span>
                  <span className="niva-model-picker-meta">
                    {profile.provider}
                    {runtimeSelectionKind === "profile" && (profile.current || activeProfile === profile.id) ? <Check className="size-4 text-primary" /> : null}
                  </span>
                </button>
              ))}
            </div>

            <div className="niva-model-picker-section">
              <div className="niva-model-picker-row">
                <span>Effort</span>
                <button onClick={() => chooseRuntimeProfile(nextEffortProfile(activeProfile))} type="button">
                  {effortLabel(activeProfile)}
                  <ChevronDown className="size-4 -rotate-90" />
                </button>
              </div>
            </div>

            <div className="niva-model-picker-section">
              {models.map((model) => (
                <button
                  className="niva-model-picker-option compact"
                  disabled={modelBusy === `provider:${model.provider}` || !model.configured}
                  key={model.provider}
                  onClick={() => chooseRuntimeProvider(model.provider)}
                  type="button"
                >
                  <span>
                    <strong className="capitalize">{model.provider}</strong>
                    <small>{model.configured ? model.model : "Not configured"}</small>
                  </span>
                  {runtimeSelectionKind === "provider" && (model.current || currentProvider === model.provider) ? <Check className="size-4 text-primary" /> : null}
                </button>
              ))}
              <button className="niva-model-picker-row as-button" onClick={openModelSettings} type="button">
                More models
                <ChevronDown className="size-4 -rotate-90" />
              </button>
            </div>
          </div>
        ) : null}
        <Textarea
          className="niva-chat-input"
          onChange={(event) => setCommand(event.target.value)}
          onKeyDown={submitOnEnter}
          placeholder="Type a command, question, or / for skills"
          value={command}
        />
        {attachments.length > 0 ? (
          <div className="niva-attachments" aria-label="Uploaded files">
            {attachments.map((attachment) => (
              <div className="niva-attachment-chip" key={attachment.id}>
                {attachment.kind === "image" ? <ImageIcon className="size-4" /> : <FileText className="size-4" />}
                <span>
                  <strong>{attachment.name}</strong>
                  <small>{formatBytes(attachment.size)}{attachment.skippedReason ? ` · ${attachment.skippedReason}` : ""}</small>
                </span>
                <button aria-label={`Remove ${attachment.name}`} onClick={() => removeAttachment(attachment.id)} type="button">
                  <X className="size-3.5" />
                </button>
              </div>
            ))}
          </div>
        ) : null}
        <div className="niva-composer-row">
          <div className="niva-composer-tools">
            <div className="niva-upload-control">
              <Button
                aria-expanded={uploadMenuOpen}
                aria-label="Upload files, images, or folders"
                onClick={() => setUploadMenuOpen((open) => !open)}
                size="icon-sm"
                type="button"
                variant="ghost"
              >
                <Plus className="size-4" />
              </Button>
              {uploadMenuOpen ? (
                <div className="niva-upload-menu" role="menu">
                  <button onClick={() => fileInputRef.current?.click()} type="button">
                    <FileText className="size-4" />
                    Files and documents
                  </button>
                  <button onClick={() => imageInputRef.current?.click()} type="button">
                    <ImageIcon className="size-4" />
                    Images
                  </button>
                  <button onClick={() => folderInputRef.current?.click()} type="button">
                    <FolderOpen className="size-4" />
                    Folder
                  </button>
                </div>
              ) : null}
            </div>
            <input
              className="hidden"
              multiple
              onChange={(event) => handleUploadChange(event, "file")}
              ref={fileInputRef}
              type="file"
            />
            <input
              accept="image/*"
              className="hidden"
              multiple
              onChange={(event) => handleUploadChange(event, "image")}
              ref={imageInputRef}
              type="file"
            />
            <input
              className="hidden"
              multiple
              onChange={(event) => handleUploadChange(event, "folder")}
              ref={folderInputRef}
              type="file"
              {...{ webkitdirectory: "", directory: "" }}
            />
            <label className="niva-checkpoint-toggle">
              <Switch checked={checkpoint} onCheckedChange={setCheckpoint} />
              <ShieldCheck className="size-3.5" />
              <span>Checkpoint</span>
            </label>
            <Button
              aria-label={listening ? "Stop voice input" : "Start voice input"}
              className={cn(listening && "border-primary/30 bg-primary/10 text-primary")}
              onClick={startVoice}
              size="sm"
              type="button"
              variant="outline"
            >
              <Mic className={cn("size-3.5", listening && "animate-pulse")} />
              {listening ? "Listening" : "Voice"}
            </Button>
            <Button
              aria-pressed={voiceReply}
              className={cn("niva-composer-voice-toggle", voiceReply && "is-on")}
              onClick={() => setVoiceReply((enabled) => !enabled)}
              size="sm"
              type="button"
              variant="outline"
            >
              {voiceReply ? <Volume2 className="size-3.5" /> : <VolumeX className="size-3.5" />}
              {voiceReply ? "Speak on" : "Speak off"}
            </Button>
          </div>
          <button
            aria-expanded={pickerOpen}
            className="niva-model-trigger"
            onClick={() => setPickerOpen((open) => !open)}
            type="button"
          >
            <span>{pickerLabel}</span>
            <small>{pickerSubLabel}</small>
            <ChevronDown className={cn("size-4 transition", pickerOpen && "rotate-180")} />
          </button>
          <Button className="niva-send-button" disabled={sending} type="submit">
            {sending ? <Loader2 className="size-4 animate-spin" /> : <Send className="size-4" />}
            Send
          </Button>
        </div>
      </form>

      {!hasConversation ? (
        <div className="niva-prompt-chips" aria-label="Suggested commands">
          {quickCommands.map((prompt) => (
            <Button
              key={prompt}
              variant="outline"
              size="sm"
              onClick={() => setCommand(prompt)}
              type="button"
            >
              {prompt}
            </Button>
          ))}
        </div>
      ) : null}
      <div className="niva-voice-status" aria-live="polite">{voiceStatus}</div>
    </section>
  );
}

function ChatMessageRow({ role, content }: { role: "user" | "assistant" | "system"; content: string }) {
  if (role === "user") {
    const userMessage = parseUserMessagePreview(content);

    return (
      <div className="niva-user-message">
        {userMessage.text ? <div className="niva-user-message-text">{userMessage.text}</div> : null}
        {userMessage.attachments.length > 0 ? (
          <div className="niva-user-attachment-grid">
            {userMessage.attachments.map((attachment) => (
              <div className="niva-user-attachment-card" key={`${attachment.relativePath}-${attachment.size}`}>
                {attachment.kind === "image" && attachment.preview ? (
                  // eslint-disable-next-line @next/next/no-img-element -- Attachment previews are local data URLs, not optimized remote assets.
                  <img alt={attachment.name} src={attachment.preview} />
                ) : (
                  <div className="niva-user-file-preview">
                    <FileText className="size-5" />
                  </div>
                )}
                <div>
                  <strong>{attachment.name}</strong>
                  <small>{formatBytes(attachment.size)}</small>
                </div>
              </div>
            ))}
          </div>
        ) : null}
      </div>
    );
  }

  if (role === "system") {
    return <div className="niva-system-message">{content}</div>;
  }

  return (
    <div className="niva-assistant-message">
      <div className="niva-assistant-mark">
        <NivaMark />
      </div>
      <div className="whitespace-pre-wrap">{content}</div>
    </div>
  );
}

type LocalNavigation = {
  url: string;
  kind?: "map" | "music" | "site";
  query?: string;
};

function parseLocalNavigation(command: string): LocalNavigation | null {
  const normalized = normalizeSpokenCommand(command);
  const mapUrl = parseMapNavigation(normalized);
  if (mapUrl) {
    return mapUrl;
  }

  const musicUrl = parseMusicNavigation(normalized);
  if (musicUrl) {
    return {
      url: musicUrl,
      kind: "music",
    };
  }

  const directMatch = normalized.match(/^(navigate to|go to|ไปที่|เปิด|เข้า|ไป|open)\s*(.+)$/i);
  const embeddedMatch = normalized.match(/(?:navigate to|go to|ไปที่|เปิด|เข้า|open)\s+(.+?)(?:\s*(?:ให้ได้ไหม|ได้ไหม|ให้หน่อย|หน่อย|ที|ด้วย|ครับ|ค่ะ|คับ|จ้า))?$/i);
  const casualSite = extractKnownSiteFromSentence(normalized);
  const target = cleanNavigationTarget(directMatch?.[2] || embeddedMatch?.[1] || casualSite || "");

  if (!target) {
    return null;
  }

  return {
    url: normalizeUrl(target),
    kind: "site",
  };
}

function formatLocalNavigationReply(navigation: LocalNavigation) {
  if (navigation.kind === "map") {
    return `เปิด Google Maps ให้แล้วค่ะ: ${navigation.url}\nMaps จะใช้ตำแหน่งเครื่อง/เบราว์เซอร์ของคุณเพื่อเรียงสถานที่ใกล้สุดให้ก่อน ถ้าเบราว์เซอร์ถาม location ให้กดอนุญาตนะคะ`;
  }

  return `เปิดสำเร็จแล้ว: ${navigation.url}`;
}

function normalizeSpokenCommand(command: string) {
  return command
    .trim()
    .replace(/[!?？]+$/g, "")
    .replace(/^(ช่วย|รบกวน|please|เอาจี้|นิวา|niva)\s*/i, "")
    .replace(/\s*(หน่อย|ให้หน่อย|ด้วย|ครับ|ค่ะ|คับ|จ้า|please|ให้ได้ไหม|ได้ไหม)$/i, "")
    .trim();
}

function parseMapNavigation(command: string): LocalNavigation | null {
  if (!/(map|maps|google map|google maps|แผนที่|แมพ|ใกล้|ใกล้ๆ|ใกล้สุด|near me|nearby|nearest|แถวนี้)/i.test(command)) {
    return null;
  }

  if (!/(หา|ค้นหา|เปิด|ไป|show|find|search|nearest|nearby|near me)/i.test(command)) {
    return null;
  }

  const query = cleanMapQuery(command);
  if (!query) {
    return null;
  }

  const encoded = encodeURIComponent(query).replace(/%20/g, "+");
  return {
    url: `https://www.google.com/maps/search/?api=1&query=${encoded}`,
    kind: "map",
    query,
  };
}

function cleanMapQuery(command: string) {
  const lowered = command.toLowerCase();
  const placeTerms = [
    { pattern: /(โรงพยาบาล|hospital)/i, value: "โรงพยาบาล" },
    { pattern: /(คลินิก|clinic)/i, value: "คลินิก" },
    { pattern: /(ร้านยา|pharmacy|drugstore)/i, value: "ร้านยา" },
    { pattern: /(ปั๊มน้ำมัน|gas station|petrol station)/i, value: "ปั๊มน้ำมัน" },
    { pattern: /(ร้านอาหาร|restaurant)/i, value: "ร้านอาหาร" },
    { pattern: /(คาเฟ่|cafe|coffee)/i, value: "คาเฟ่" },
    { pattern: /(ธนาคาร|bank)/i, value: "ธนาคาร" },
    { pattern: /(atm|เอทีเอ็ม)/i, value: "ATM" },
    { pattern: /(โรงแรม|hotel)/i, value: "โรงแรม" },
    { pattern: /(ฟิตเนส|fitness|gym)/i, value: "ฟิตเนส" },
  ];

  const matchedTerms = placeTerms
    .filter((term) => term.pattern.test(command))
    .map((term) => term.value);

  if (matchedTerms.length > 0) {
    return `${Array.from(new Set(matchedTerms)).join(" ")} ใกล้ฉัน`;
  }

  return lowered
    .replace(/^(ช่วย|รบกวน|please|เอาจี้|นิวา|niva)\s*/i, "")
    .replace(/(ช่วย)?\s*(หา|ค้นหา|เปิด|ไป|show|find|search)\s*/gi, " ")
    .replace(/(google maps|google map|maps|map|แผนที่|แมพ)/gi, " ")
    .replace(/(ให้หน่อย|หน่อย|ด้วย|ครับ|ค่ะ|คับ|จ้า|please|ให้ได้ไหม|ได้ไหม|ก็ได้|แล้วก็)\s*/gi, " ")
    .replace(/(ใกล้ๆ|ใกล้สุด|ใกล้|แถวนี้|near me|nearby|nearest)/gi, " ใกล้ฉัน ")
    .replace(/\s+/g, " ")
    .trim();
}

function parseMusicNavigation(command: string) {
  if (!/(เปิด|เล่น|ฟัง|หา|search|play|open)/i.test(command)) {
    return "";
  }

  if (!/(เพลง|music|song|track|artist|ศิลปิน)/i.test(command)) {
    return "";
  }

  const platform = getMusicPlatform(command);
  const query = cleanMusicQuery(command);
  const encoded = encodeURIComponent(query || "music").replace(/%20/g, "+");

  if (platform === "youtube_music") {
    return `https://music.youtube.com/search?q=${encoded}`;
  }

  if (platform === "spotify") {
    return `https://open.spotify.com/search/${encoded}`;
  }

  if (platform === "apple_music") {
    return `https://music.apple.com/search?term=${encoded}`;
  }

  if (platform === "soundcloud") {
    return `https://soundcloud.com/search?q=${encoded}`;
  }

  return `https://www.youtube.com/results?search_query=${encoded}`;
}

function getMusicPlatform(command: string) {
  const lowered = command.toLowerCase();
  const compact = lowered.replace(/\s+/g, "");

  if (compact.includes("youtubemusic") || compact.includes("ยูทูปมิวสิค")) {
    return "youtube_music";
  }

  if (compact.includes("spotify") || compact.includes("สปอติฟาย")) {
    return "spotify";
  }

  if (compact.includes("applemusic") || lowered.includes("apple music")) {
    return "apple_music";
  }

  if (compact.includes("soundcloud")) {
    return "soundcloud";
  }

  return "youtube";
}

function cleanMusicQuery(command: string) {
  return command
    .replace(/^(ช่วย|รบกวน|please|เอาจี้|นิวา|niva)\s*/i, "")
    .replace(/เปิด\s*เพลง\s*(ของ|ขอ)?\s*/gi, "")
    .replace(/(เล่น|ฟัง)\s*เพลง\s*(ของ|ขอ)?\s*/gi, "")
    .replace(/(เอา\s*สัก\s*เพลง|สัก\s*เพลง|อะไรก็ได้เลย|อะไรก็ได้)\s*/gi, " ")
    .replace(/(เปิด|เล่น|ฟัง|หา|search|play|open)\s*/gi, "")
    .replace(/(เพลง|music|song|track|artist|ศิลปิน)\s*/gi, "")
    .replace(/(ให้หน่อย|หน่อย|ด้วย|ครับ|ค่ะ|คับ|จ้า|please|เอา\s*สัก|สัก)\s*/gi, " ")
    .replace(/\b(on|in|บน|ใน)\s*(youtube music|youtubemusic|youtube|yt|spotify|apple music|applemusic|soundcloud)\b/gi, "")
    .replace(/(บน|ใน)\s*(ยูทูปมิวสิค|ยูทูป|สปอติฟาย)/gi, "")
    .replace(/^\s*(ขอ|ของ|หา|search for)\s*/i, "")
    .trim();
}

function extractKnownSiteFromSentence(command: string) {
  if (!/(เปิด|เข้า|open|go|navigate)/i.test(command)) {
    return "";
  }

  const compact = command.toLowerCase().replace(/\s+/g, "");
  const siteAliases: Record<string, string> = {
    youtube: "youtube",
    youtubemusic: "youtube music",
    yt: "yt",
    ยูทูป: "ยูทูป",
    facebook: "facebook",
    fb: "fb",
    เฟสบุ๊ค: "เฟสบุ๊ค",
    เฟส: "เฟส",
    google: "google",
    "googlemaps": "google maps",
    maps: "maps",
    map: "maps",
    กูเกิล: "กูเกิล",
    gmail: "gmail",
    discord: "discord",
  };

  for (const [alias, target] of Object.entries(siteAliases)) {
    if (compact.includes(alias)) {
      return target;
    }
  }

  return "";
}

function normalizeUrl(value: string) {
  const text = value.trim();

  if (!text) {
    return "";
  }

  if (/^https?:\/\//i.test(text)) {
    return text;
  }

  const compact = text.toLowerCase().replace(/\s+/g, "");
  const known: Record<string, string> = {
    yt: "https://www.youtube.com",
    ytb: "https://www.youtube.com",
    youtube: "https://www.youtube.com",
    "youtube.com": "https://www.youtube.com",
    "www.youtube.com": "https://www.youtube.com",
    "ยูทูป": "https://www.youtube.com",
    "ยูทูป.com": "https://www.youtube.com",
    youtubemusic: "https://music.youtube.com",
    "youtube-music": "https://music.youtube.com",
    spotify: "https://open.spotify.com",
    "สปอติฟาย": "https://open.spotify.com",
    applemusic: "https://music.apple.com",
    "apple-music": "https://music.apple.com",
    soundcloud: "https://soundcloud.com",
    google: "https://www.google.com",
    googlemaps: "https://www.google.com/maps",
    maps: "https://www.google.com/maps",
    map: "https://www.google.com/maps",
    "กูเกิล": "https://www.google.com",
    gmail: "https://mail.google.com",
    fb: "https://www.facebook.com",
    facebook: "https://www.facebook.com",
    "facebook.com": "https://www.facebook.com",
    "เฟสบุ๊ค": "https://www.facebook.com",
    "เฟส": "https://www.facebook.com",
    discord: "https://discord.com/app",
  };

  if (known[compact]) {
    return known[compact];
  }

  if (/^[a-z0-9.-]+\.[a-z]{2,}([/?#].*)?$/i.test(text)) {
    return `https://${text}`;
  }

  if (compact.includes("youtube") || compact.includes("ยูทูป")) {
    return "https://www.youtube.com";
  }

  return known[compact] || `https://www.google.com/search?q=${encodeURIComponent(text)}`;
}

function cleanNavigationTarget(value: string) {
  return value
    .trim()
    .replace(/^(เว็บ|เว็ป|website|site|app|แอป|แอพ)\s*/i, "")
    .replace(/\s*(ใน\s*(tab|แท็บ)\s*ใหม่|แท็บใหม่|tab ใหม่|new tab)$/i, "")
    .replace(/\s*(เว็บ|เว็ป|website|site|app|แอป|แอพ)$/i, "")
    .trim();
}

async function readAttachment(file: File, mode: "file" | "image" | "folder"): Promise<UploadAttachment> {
  const relativePath = getRelativePath(file);
  const isImage = file.type.startsWith("image/");
  const isTextReadable = isReadableTextFile(file);
  const base: UploadAttachment = {
    id: crypto.randomUUID(),
    name: file.name,
    relativePath,
    type: file.type || "application/octet-stream",
    size: file.size,
    kind: isImage ? "image" : mode === "folder" ? "folder-file" : isDocumentFile(file) ? "document" : "file",
  };

  if (isImage) {
    return {
      ...base,
      preview: await createVisionPreview(file).catch(() => readAsDataURL(file)),
      skippedReason: file.size > MAX_IMAGE_PREVIEW_BYTES ? "compressed for upload" : undefined,
    };
  }

  if (isTextReadable && file.size <= MAX_TEXT_ATTACHMENT_BYTES) {
    return {
      ...base,
      text: (await file.text()).slice(0, MAX_TEXT_PREVIEW_CHARS),
    };
  }

  if (isTextReadable) {
    return {
      ...base,
      skippedReason: "too large for inline reading",
    };
  }

  return {
    ...base,
    skippedReason: isImage ? "image preview too large" : "binary preview only",
  };
}

function readAsDataURL(file: File) {
  return new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result || ""));
    reader.onerror = () => reject(reader.error || new Error("Could not read file"));
    reader.readAsDataURL(file);
  });
}

async function createVisionPreview(file: File) {
  const objectUrl = URL.createObjectURL(file);

  try {
    const image = await loadImage(objectUrl);
    const scale = Math.min(1, MAX_VISION_IMAGE_SIDE / Math.max(image.naturalWidth, image.naturalHeight));
    const width = Math.max(1, Math.round(image.naturalWidth * scale));
    const height = Math.max(1, Math.round(image.naturalHeight * scale));
    const canvas = document.createElement("canvas");
    canvas.width = width;
    canvas.height = height;

    const context = canvas.getContext("2d");
    if (!context) {
      return await readAsDataURL(file);
    }

    context.drawImage(image, 0, 0, width, height);
    return canvas.toDataURL("image/jpeg", VISION_IMAGE_QUALITY);
  } finally {
    URL.revokeObjectURL(objectUrl);
  }
}

function loadImage(src: string) {
  return new Promise<HTMLImageElement>((resolve, reject) => {
    const image = new Image();
    image.onload = () => resolve(image);
    image.onerror = () => reject(new Error("Could not prepare image preview"));
    image.src = src;
  });
}

function getRelativePath(file: File) {
  const withPath = file as File & { webkitRelativePath?: string };
  return withPath.webkitRelativePath || file.name;
}

function isReadableTextFile(file: File) {
  const name = file.name.toLowerCase();
  return (
    file.type.startsWith("text/")
    || [
      ".md",
      ".txt",
      ".csv",
      ".json",
      ".xml",
      ".yaml",
      ".yml",
      ".log",
      ".html",
      ".css",
      ".js",
      ".jsx",
      ".ts",
      ".tsx",
      ".py",
      ".sql",
      ".env",
    ].some((extension) => name.endsWith(extension))
  );
}

function isDocumentFile(file: File) {
  const name = file.name.toLowerCase();
  return [".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".md", ".txt", ".csv"].some(
    (extension) => name.endsWith(extension),
  );
}

function buildCommandWithAttachments(command: string, attachments: UploadAttachment[]) {
  if (attachments.length === 0) {
    return command;
  }

  const attachmentContext = attachments.map((attachment, index) => {
    const lines = [
      `Attachment ${index + 1}: ${attachment.relativePath}`,
      `- name: ${attachment.name}`,
      `- type: ${attachment.type}`,
      `- size: ${formatBytes(attachment.size)}`,
      `- kind: ${attachment.kind}`,
    ];

    if (attachment.text) {
      lines.push("", "Content preview:", attachment.text);
    } else if (attachment.preview) {
      lines.push("", "Image attached. Vision summary will be added before sending.");
    } else {
      lines.push("", `Preview unavailable: ${attachment.skippedReason || "binary file"}`);
    }

    return lines.join("\n");
  });

  return [
    command,
    "",
    "Uploaded file context:",
    attachmentContext.join("\n\n---\n\n"),
    "",
    "Use the uploaded context when answering. If a file is binary or too large, explain what metadata is available and what additional parser is needed.",
  ].join("\n");
}

async function enrichCommandWithVision(command: string, attachments: UploadAttachment[]) {
  const imageAttachments = attachments.filter((attachment) => attachment.kind === "image" && attachment.preview);

  if (imageAttachments.length === 0) {
    return command;
  }

  const analyses = await Promise.all(
    imageAttachments.map(async (attachment) => {
      try {
        const result = await analyzeVision(attachment.preview || null, `uploaded image: ${attachment.relativePath}`);
        return [
          `Image analysis for ${attachment.relativePath}:`,
          result.analysis || result.summary,
          result.provider && result.model ? `- vision model: ${result.provider}:${result.model}` : "",
          `- safety: ${result.safety}`,
        ].filter(Boolean).join("\n");
      } catch (error) {
        return [
          `Image analysis for ${attachment.relativePath}:`,
          `- unavailable: ${error instanceof Error ? error.message : "unknown vision error"}`,
        ].join("\n");
      }
    }),
  );

  return [
    command,
    "",
    "Vision analysis results:",
    analyses.join("\n\n---\n\n"),
  ].join("\n");
}

async function buildDirectVisionReply(command: string, attachments: UploadAttachment[]) {
  const imageAttachments = attachments.filter((attachment) => attachment.kind === "image" && attachment.preview);
  const hasTextAttachments = attachments.some((attachment) => attachment.text);
  const normalizedCommand = command.trim().toLowerCase();
  const asksForImageAnalysis = !normalizedCommand
    || /วิเคราะห์|ดูรูป|ดูภาพ|image|photo|picture|screenshot|แนบไฟล์/.test(normalizedCommand);

  if (imageAttachments.length === 0 || hasTextAttachments || !asksForImageAnalysis) {
    return "";
  }

  const analyses = await analyzeImageAttachments(imageAttachments);
  return [
    "วิเคราะห์รูปภาพที่แนบให้แล้วค่ะ",
    "",
    analyses.join("\n\n"),
  ].join("\n");
}

async function analyzeImageAttachments(attachments: UploadAttachment[]) {
  return Promise.all(
    attachments.map(async (attachment) => {
      try {
        const result = await analyzeVision(attachment.preview || null, `uploaded image: ${attachment.relativePath}`);
        return formatVisionResult(attachment.relativePath, result);
      } catch (error) {
        const detail = error instanceof Error ? error.message : "unknown vision error";
        return [
          `${attachment.relativePath}`,
          "ยังวิเคราะห์ภาพนี้ไม่ได้จาก backend ค่ะ",
          `รายละเอียด: ${detail}`,
          "ลองกด Reload backend status แล้วส่งรูปอีกครั้ง หรือเลือก Gemini/OpenAI vision model ที่ตั้งค่า API key แล้ว",
        ].join("\n");
      }
    }),
  );
}

function formatVisionResult(
  name: string,
  result: {
    ok?: boolean;
    summary?: string;
    analysis?: string | null;
    gesture?: string;
    safety?: string;
    frame?: unknown;
    provider?: string | null;
    model?: string | null;
    suggestions?: string[];
  },
) {
  const lines = [name];
  if (result.analysis || result.summary) {
    lines.push(result.analysis || result.summary || "");
  }
  if (result.provider && result.model) {
    lines.push(`โมเดลที่ใช้มองภาพ: ${result.provider} · ${result.model}`);
  }
  if (!result.ok && result.suggestions?.length) {
    lines.push("วิธีแก้:", ...result.suggestions.map((suggestion) => `- ${suggestion}`));
  }
  return lines.join("\n");
}

function speakAssistantReply(text: string, enabled: boolean) {
  if (!enabled || typeof window === "undefined" || !("speechSynthesis" in window)) {
    return;
  }

  const cleanText = humanizeSpeechText(text).slice(0, 1100);

  if (!cleanText.trim()) {
    return;
  }

  window.speechSynthesis.cancel();
  const lang = /[\u0E00-\u0E7F]/.test(cleanText) ? "th-TH" : "en-US";
  const chunks = splitSpeechIntoChunks(cleanText);
  const voices = window.speechSynthesis.getVoices();
  if (voices.length === 0) {
    window.speechSynthesis.onvoiceschanged = () => speakAssistantReply(text, enabled);
    return;
  }
  const voice = pickNaturalVoice(voices, lang);
  speakChunksSequentially(chunks, lang, voice);
}

function effortLabel(profile: string) {
  if (profile === "pro") {
    return "Pro";
  }
  if (profile === "smart") {
    return "High";
  }
  return "Medium";
}

function nextEffortProfile(profile: string) {
  if (profile === "fast") {
    return "smart";
  }
  if (profile === "smart") {
    return "pro";
  }
  return "fast";
}

function speakChunksSequentially(
  chunks: string[],
  lang: string,
  voice: SpeechSynthesisVoice | null,
) {
  const [chunk, ...rest] = chunks;
  if (!chunk) {
    return;
  }

  const utterance = new SpeechSynthesisUtterance(chunk);
  utterance.lang = lang;
  utterance.rate = lang === "th-TH" ? 1.08 : 1.04;
  utterance.pitch = lang === "th-TH" ? 1.12 : 1.08;
  utterance.volume = 1;
  if (voice) {
    utterance.voice = voice;
  }

  utterance.onend = () => {
    window.setTimeout(() => speakChunksSequentially(rest, lang, voice), speechPauseFor(chunk));
  };

  window.speechSynthesis.speak(utterance);
}

function humanizeSpeechText(text: string) {
  return text
    .replace(/```[\s\S]*?```/g, "ส่งโค้ดไว้ให้แล้ว")
    .replace(/`([^`]+)`/g, "$1")
    .replace(/https?:\/\/\S+/g, "ลิงก์นี้")
    .replace(/\*\*([^*]+)\*\*/g, "$1")
    .replace(/[*_~>#-]+/g, " ")
    .replace(/[\u{1F000}-\u{1FAFF}\u{2600}-\u{27BF}\u{FE0F}]/gu, "")
    .replace(/[\u200D\u20E3]/g, "")
    .replace(/^[\s*-]+/gm, "")
    .replace(/\bNIVA\b/g, "นีว่า")
    .replace(/\bAI-OS\b/g, "เอไอโอเอส")
    .replace(/\bAPI\b/g, "เอพีไอ")
    .replace(/\bURL\b/g, "ยูอาร์แอล")
    .replace(/\bLLM\b/g, "แอลแอลเอ็ม")
    .replace(/([ก-๙])(?:\s+\1){2,}/g, "$1")
    .replace(/([ก-๙])\1{2,}/g, "$1")
    .replace(/(โอ้ย|โอย|ว้าว|เย่|เฮ้ย|อ้าว|เอ้า)[ยวเ้๊๋์ๆ\s]{2,}/gi, "$1 ")
    .replace(/([!?！？]){2,}/g, "$1")
    .replace(/…+/g, ". ")
    .replace(/([.!?。！？])\s*/g, "$1 ")
    .replace(/\s+/g, " ")
    .trim();
}

function speechPauseFor(chunk: string) {
  if (/[!?！？]$/.test(chunk.trim())) {
    return 180;
  }
  if (/[.。]$/.test(chunk.trim())) {
    return 130;
  }
  return 80;
}

function splitSpeechIntoChunks(text: string) {
  const sentences = text
    .replace(/\s+/g, " ")
    .split(/(?<=[.!?。！？])\s+|(?<=ครับ|ค่ะ|นะคะ|นะ|เลย|แล้ว|จ้า)\s+/)
    .map((item) => item.trim())
    .filter(Boolean);

  const chunks: string[] = [];
  let current = "";
  for (const sentence of sentences) {
    if (`${current} ${sentence}`.trim().length > 135 && current) {
      chunks.push(current);
      current = sentence;
    } else {
      current = `${current} ${sentence}`.trim();
    }
  }
  if (current) {
    chunks.push(current);
  }
  return chunks.length > 0 ? chunks : [text];
}

function pickNaturalVoice(voices: SpeechSynthesisVoice[], lang: string) {
  const language = lang.slice(0, 2).toLowerCase();
  const sameLang = voices.filter((voice) => voice.lang.toLowerCase().startsWith(language));
  const ranked = [
    /(kanya|narisa|female|woman|samantha|victoria|zira|susan|google.*female)/i,
    /(premium|enhanced|natural).*(kanya|narisa|female|woman|thai|ไทย|th)/i,
    /google.*(ไทย|thai|th)/i,
    /(apple|siri).*(ไทย|thai|th)/i,
    /(kanya|narisa|premium|natural|enhanced)/i,
    /google|apple|siri|premium|natural/i,
  ];

  for (const pattern of ranked) {
    const match = sameLang.find((voice) => pattern.test(`${voice.name} ${voice.lang}`));
    if (match) {
      return match;
    }
  }

  return sameLang.find((voice) => !voice.localService) || sameLang[0] || voices.find((voice) => voice.default) || null;
}

function buildUserMessagePreview(command: string, attachments: UploadAttachment[]) {
  if (attachments.length === 0) {
    return command;
  }

  const previews: UserMessageAttachmentPreview[] = attachments.map((attachment) => ({
    kind: attachment.kind,
    name: attachment.name,
    preview: attachment.preview,
    relativePath: attachment.relativePath,
    size: attachment.size,
    type: attachment.type,
  }));

  return `${command}${USER_ATTACHMENT_MARKER}${JSON.stringify(previews)}`;
}

function parseUserMessagePreview(content: string): { text: string; attachments: UserMessageAttachmentPreview[] } {
  const markerIndex = content.indexOf(USER_ATTACHMENT_MARKER);

  if (markerIndex === -1) {
    return {
      text: content,
      attachments: [],
    };
  }

  const text = content.slice(0, markerIndex).trim();
  const rawAttachments = content.slice(markerIndex + USER_ATTACHMENT_MARKER.length).trim();

  try {
    const parsed = JSON.parse(rawAttachments) as UserMessageAttachmentPreview[];
    return {
      text,
      attachments: Array.isArray(parsed) ? parsed : [],
    };
  } catch {
    return {
      text: content,
      attachments: [],
    };
  }
}

function formatBytes(bytes: number) {
  if (bytes < 1024) {
    return `${bytes} B`;
  }

  const kb = bytes / 1024;
  if (kb < 1024) {
    return `${kb.toFixed(kb >= 10 ? 0 : 1)} KB`;
  }

  const mb = kb / 1024;
  return `${mb.toFixed(mb >= 10 ? 0 : 1)} MB`;
}

function formatCommandError(error: string) {
  const message = error.trim();

  if (/unknown tool/i.test(message)) {
    const tool = message.match(/unknown tool:\s*([a-z0-9_.-]+)/i)?.[1] || "เครื่องมือที่ backend ยังไม่มี";
    return [
      "คำสั่งนี้ยังไปชน tool ที่ backend ไม่รู้จักค่ะ",
      `tool: ${tool}`,
      "นีว่าแปลงข้อความดิบให้แล้ว: ตอนนี้ต้องเพิ่ม tool ตัวนี้ใน registry หรือให้ extension ทำ action นี้แทน backend",
    ].join("\n");
  }

  if (/selected model was not found/i.test(message) || /ollama returned http 404/i.test(message)) {
    const model = message.match(/(?:not found:|model `)([^.`\s]+(?::[^.`\s]+)?)/i)?.[1] || "โมเดลที่เลือก";
    return [
      "ยังใช้โมเดลนี้ไม่ได้ค่ะ",
      `Ollama ยังไม่มี ${model} ในเครื่อง`,
      `ติดตั้งด้วยคำสั่ง: ollama pull ${model}`,
      "หรือไปที่ Control Center แล้วเลือก Fast/Smart mode ที่ใช้โมเดลซึ่งติดตั้งไว้แล้ว",
    ].join("\n");
  }

  if (/timed out/i.test(message) || /timeout/i.test(message)) {
    return [
      "NIVA ติดต่อโมเดลไม่ทันค่ะ",
      "ลองเช็กว่า Ollama เปิดอยู่, โมเดลที่เลือกโหลดพร้อมใช้งาน, หรือเพิ่มค่า LLM_TIMEOUT_SECONDS ใน backend/.env",
      `รายละเอียด: ${message}`,
    ].join("\n");
  }

  if (/missing .*api key/i.test(message) || /not configured/i.test(message)) {
    return [
      "โมเดลนี้ยังไม่ได้ตั้งค่า API key ค่ะ",
      "เลือกโมเดลที่พร้อมใช้งานใน Control Center หรือใส่ key ใน backend/.env ก่อนใช้งาน",
      `รายละเอียด: ${message}`,
    ].join("\n");
  }

  if (/backend request failed/i.test(message) || /500 internal server error/i.test(message)) {
    return [
      "เออ อันนี้ backend ล้มจริงค่ะ ไม่ใช่คุณพิมพ์ผิด",
      "เดี๋ยวทางแก้เร็วสุดคือดู terminal ฝั่ง backend เพื่อเอา traceback ตัวจริง หรือกด Reload backend status แล้วลองอีกที",
      `รายละเอียดดิบ: ${message}`,
    ].join("\n");
  }

  return message;
}

function formatCommandResponse(payload: unknown) {
  if (Array.isArray(payload)) {
    const failures = payload.filter((item) => item && typeof item === "object" && "status" in item && item.status === "failed");
    if (failures.length > 0) {
      return failures
        .map((item) => formatCommandError(String((item as { error?: unknown }).error || "Command failed")))
        .join("\n\n");
    }
  }

  return stringifyResponse(payload);
}

function hasFailedToolResult(payload: unknown) {
  if (!Array.isArray(payload)) {
    return false;
  }

  return payload.some((item) => item && typeof item === "object" && "status" in item && item.status === "failed");
}

function NivaTypingIndicator() {
  return (
    <div className="niva-thinking-bubble" role="status" aria-label="NIVA is generating a response">
      <div className="niva-thinking-core" aria-hidden="true">
        <span />
        <span />
        <span />
      </div>
      <div>
        <strong>NIVA is thinking</strong>
        <span>Reading context and composing output</span>
      </div>
      <div className="niva-thinking-dots" aria-hidden="true">
        <span />
        <span />
        <span />
      </div>
    </div>
  );
}
