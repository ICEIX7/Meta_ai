"use client";

import { useEffect, useState } from "react";
import {
  Activity,
  CheckCircle2,
  ChevronDown,
  CircleAlert,
  Database,
  History,
  LogOut,
  MessageSquarePlus,
  PanelLeftClose,
  PanelLeftOpen,
  Pencil,
  RefreshCcw,
  Settings,
  ShieldCheck,
  Trash2,
  UserRound,
  Wrench,
} from "lucide-react";
import { NivaLogo } from "@/components/brand/NivaLogo";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { navSections } from "@/components/dashboard/constants";
import { SummaryCard } from "@/components/dashboard/shared";
import { useDashboardRefresh } from "@/components/dashboard/use-dashboard-refresh";
import { ChatPanel } from "@/components/dashboard/panels/ChatPanel";
import { ControlCenterPanel } from "@/components/dashboard/panels/ControlCenterPanel";
import { MemoryPanel } from "@/components/dashboard/panels/MemoryPanel";
import { PlannerPanel } from "@/components/dashboard/panels/PlannerPanel";
import { ProductPanel } from "@/components/dashboard/panels/ProductPanel";
import { SettingsPanel } from "@/components/dashboard/panels/SettingsPanel";
import { TaskGraphPanel } from "@/components/dashboard/panels/TaskGraphPanel";
import { ToolsPanel } from "@/components/dashboard/panels/ToolsPanel";
import { signout } from "@/lib/api";
import { useDashboardStore } from "@/lib/store";
import { cn } from "@/lib/utils";
import type { ViewKey } from "@/lib/types";

const viewCopy: Record<ViewKey, { eyebrow: string; title: string; description: string }> = {
  chat: {
    eyebrow: "Command channel",
    title: "Chat",
    description: "Ask NIVA, keep context, and run approved commands from one focused surface.",
  },
  product: {
    eyebrow: "Launch Center",
    title: "Product",
    description: "Check setup, model capability, reliability, permissions, browser automation, and desktop readiness.",
  },
  runtime: {
    eyebrow: "Runtime",
    title: "Control Center",
    description: "Switch models, control desktop apps, capture voice, and test camera gestures.",
  },
  planner: {
    eyebrow: "Planning",
    title: "Planner",
    description: "Preview how NIVA breaks a request into tasks before execution.",
  },
  graph: {
    eyebrow: "Execution map",
    title: "Task Graph",
    description: "Inspect dependencies and execution flow without crowding the chat page.",
  },
  tools: {
    eyebrow: "Capabilities",
    title: "Tools",
    description: "Review registered browser, desktop, filesystem, terminal, VSCode, and LLM tools.",
  },
  memory: {
    eyebrow: "Memory",
    title: "Memory",
    description: "Inspect short-term and long-term memory separately from active commands.",
  },
  settings: {
    eyebrow: "Runtime settings",
    title: "Settings",
    description: "Check backend URL and model provider configuration.",
  },
};

const SIDEBAR_COLLAPSED_KEY = "niva-sidebar-collapsed";

export function DashboardShell() {
  const backendOnline = useDashboardStore((state) => state.backendOnline);
  const status = useDashboardStore((state) => state.status);
  const settings = useDashboardStore((state) => state.settings);
  const activeView = useDashboardStore((state) => state.activeView);
  const setActiveView = useDashboardStore((state) => state.setActiveView);
  const user = useDashboardStore((state) => state.user);
  const token = useDashboardStore((state) => state.token);
  const clearSession = useDashboardStore((state) => state.clearSession);
  const chatSessions = useDashboardStore((state) => state.chatSessions);
  const activeChatId = useDashboardStore((state) => state.activeChatId);
  const loadChatHistory = useDashboardStore((state) => state.loadChatHistory);
  const selectChatSession = useDashboardStore((state) => state.selectChatSession);
  const newChatSession = useDashboardStore((state) => state.newChatSession);
  const deleteChatSession = useDashboardStore((state) => state.deleteChatSession);
  const renameChatSession = useDashboardStore((state) => state.renameChatSession);
  const refresh = useDashboardRefresh();
  const [profileOpen, setProfileOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(() => (
    typeof window !== "undefined" && window.localStorage.getItem(SIDEBAR_COLLAPSED_KEY) === "true"
  ));

  useEffect(() => {
    loadChatHistory();
    refresh();
  }, [loadChatHistory, refresh]);

  useEffect(() => {
    const syncHash = () => {
      const hash = window.location.hash.replace("#", "") as ViewKey;
      const valid = navSections.some((item) => item.id === hash);

      if (valid) {
        setActiveView(hash);
      }
    };

    syncHash();
    window.addEventListener("hashchange", syncHash);

    return () => window.removeEventListener("hashchange", syncHash);
  }, [setActiveView]);

  async function handleSignout() {
    if (token) {
      await signout(token).catch(() => undefined);
    }
    localStorage.removeItem("ai-os-token");
    clearSession();
  }

  function navigate(view: ViewKey) {
    setActiveView(view);
    window.history.replaceState(null, "", `#${view}`);
    window.requestAnimationFrame(() => window.scrollTo({ top: 0, behavior: "smooth" }));
    setProfileOpen(false);
  }

  function openChatSession(id: string) {
    selectChatSession(id);
    navigate("chat");
  }

  function startNewChat() {
    newChatSession();
    navigate("chat");
  }

  function removeChatSession(id: string) {
    deleteChatSession(id);
    navigate("chat");
  }

  function editChatSession(id: string, title: string) {
    const nextTitle = window.prompt("ตั้งชื่อ chat history", title);

    if (nextTitle) {
      renameChatSession(id, nextTitle);
    }
  }

  function toggleSidebar() {
    setSidebarCollapsed((collapsed) => {
      const next = !collapsed;
      localStorage.setItem(SIDEBAR_COLLAPSED_KEY, String(next));
      setProfileOpen(false);
      return next;
    });
  }

  function renderActiveView() {
    if (activeView === "chat") {
      return <ChatPanel refresh={refresh} />;
    }

    if (activeView === "runtime") {
      return <ControlCenterPanel refresh={refresh} />;
    }

    if (activeView === "product") {
      return <ProductPanel refresh={refresh} />;
    }

    if (activeView === "planner") {
      return <PlannerPanel />;
    }

    if (activeView === "graph") {
      return <TaskGraphPanel />;
    }

    if (activeView === "tools") {
      return <ToolsPanel refresh={refresh} />;
    }

    if (activeView === "memory") {
      return <MemoryPanel />;
    }

    return <SettingsPanel refresh={refresh} />;
  }

  const currentView = viewCopy[activeView];

  return (
    <main className="min-h-dvh bg-background text-foreground">
      <div
        className={cn(
          "grid min-h-dvh transition-[grid-template-columns] duration-200 ease-out",
          sidebarCollapsed ? "lg:grid-cols-[84px_minmax(0,1fr)]" : "lg:grid-cols-[280px_minmax(0,1fr)]",
        )}
      >
        <aside
          className={cn(
            "flex border-b border-border bg-white/90 p-4 shadow-sm shadow-emerald-950/5 backdrop-blur transition-[padding] duration-200 lg:sticky lg:top-0 lg:h-dvh lg:flex-col lg:border-b-0 lg:border-r",
            sidebarCollapsed && "lg:px-3",
          )}
        >
          <div className="flex min-h-0 w-full flex-col lg:h-full">
            <div
              className={cn(
                "flex items-center justify-between gap-3",
                sidebarCollapsed && "lg:flex-col lg:justify-start lg:gap-2",
              )}
            >
              <NivaLogo markOnly={sidebarCollapsed} />
              <Tooltip>
                <TooltipTrigger
                  render={
                    <Button
                      aria-label={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
                      variant="outline"
                      size={sidebarCollapsed ? "icon-sm" : "icon"}
                      onClick={toggleSidebar}
                      type="button"
                    >
                      {sidebarCollapsed ? <PanelLeftOpen className="size-4" /> : <PanelLeftClose className="size-4" />}
                    </Button>
                  }
                />
                <TooltipContent>{sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}</TooltipContent>
              </Tooltip>
            </div>

            <div className={cn("mt-7 grid grid-cols-2 gap-2 lg:grid-cols-1", sidebarCollapsed && "lg:gap-3")}>
              {navSections.map((item) => {
                const Icon = item.icon;
                const active = item.id === activeView;
                return (
                  <Tooltip key={item.id}>
                    <TooltipTrigger
                      render={
                        <button
                          aria-label={item.label}
                          className={cn(
                            "flex min-h-10 items-center gap-2 rounded-lg px-3 text-left text-sm font-medium transition",
                            sidebarCollapsed && "lg:justify-center lg:px-0",
                            active
                              ? "bg-primary text-primary-foreground shadow-sm shadow-emerald-950/10"
                              : "text-muted-foreground hover:bg-accent hover:text-accent-foreground",
                          )}
                          onClick={() => navigate(item.id as ViewKey)}
                          type="button"
                        >
                          <Icon className="size-4" />
                          <span className={cn(sidebarCollapsed && "lg:hidden")}>{item.label}</span>
                        </button>
                      }
                    />
                    {sidebarCollapsed ? <TooltipContent side="right">{item.label}</TooltipContent> : null}
                  </Tooltip>
                );
              })}
            </div>

            <section
              className={cn("mt-7 min-h-0 lg:flex-1", sidebarCollapsed && "lg:hidden")}
              aria-label="AI chat history"
            >
              <div className="mb-3 flex items-center justify-between gap-2">
                <div className="flex items-center gap-2 text-sm font-semibold text-foreground">
                  <History className="size-4 text-primary" />
                  Chat history
                </div>
                <Button
                  aria-label="Start new chat"
                  variant="outline"
                  size="icon-sm"
                  onClick={startNewChat}
                  type="button"
                >
                  <MessageSquarePlus className="size-4" />
                </Button>
              </div>
              <div className="grid max-h-72 gap-1 overflow-y-auto pr-1 lg:max-h-none">
                {chatSessions.map((session) => (
                  <div
                    className={cn(
                      "group grid grid-cols-[minmax(0,1fr)_auto_auto] items-center gap-1 rounded-lg border transition",
                      session.id === activeChatId
                        ? "border-primary/25 bg-primary/10 text-foreground"
                        : "border-transparent text-muted-foreground hover:border-border hover:bg-accent hover:text-accent-foreground",
                    )}
                    key={session.id}
                  >
                    <button
                      className="min-w-0 px-3 py-2 text-left"
                      onClick={() => openChatSession(session.id)}
                      type="button"
                    >
                      <div className="truncate text-sm font-medium">{session.title}</div>
                      <div className="mt-0.5 truncate text-xs opacity-80">{session.lastMessage}</div>
                    </button>
                    <Button
                      aria-label={`Rename chat ${session.title}`}
                      className="opacity-70 hover:opacity-100"
                      onClick={() => editChatSession(session.id, session.title)}
                      size="icon-xs"
                      type="button"
                      variant="ghost"
                    >
                      <Pencil className="size-3.5" />
                    </Button>
                    <Button
                      aria-label={`Delete chat ${session.title}`}
                      className="mr-1 opacity-70 hover:opacity-100"
                      onClick={() => removeChatSession(session.id)}
                      size="icon-xs"
                      type="button"
                      variant="ghost"
                    >
                      <Trash2 className="size-3.5" />
                    </Button>
                  </div>
                ))}
              </div>
            </section>

            <div className="relative mt-7 lg:mt-auto lg:pt-4">
              {profileOpen ? (
                <div
                  className={cn(
                    "absolute bottom-[calc(100%+8px)] left-0 right-0 z-20 rounded-xl border border-border bg-white p-2 shadow-lg shadow-emerald-950/10",
                    sidebarCollapsed && "lg:left-0 lg:w-52",
                  )}
                >
                  <button
                    className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-sm text-muted-foreground transition hover:bg-accent hover:text-accent-foreground"
                    onClick={() => navigate("settings")}
                    type="button"
                  >
                    <Settings className="size-4" />
                    Settings
                  </button>
                  <button
                    className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-sm text-muted-foreground transition hover:bg-accent hover:text-accent-foreground"
                    onClick={handleSignout}
                    type="button"
                  >
                    <LogOut className="size-4" />
                    Sign out
                  </button>
                </div>
              ) : null}
              <button
                className={cn(
                  "flex w-full items-center gap-3 rounded-xl border border-border bg-card/70 p-3 text-left transition hover:border-primary/25 hover:bg-accent/70",
                  sidebarCollapsed && "lg:justify-center lg:px-2",
                )}
                aria-expanded={profileOpen}
                aria-haspopup="menu"
                onClick={() => setProfileOpen((open) => !open)}
                type="button"
              >
                <div className="grid size-10 place-items-center rounded-full bg-primary text-primary-foreground shadow-lg shadow-emerald-900/15">
                  {user?.name?.slice(0, 1).toUpperCase() || <UserRound className="size-5" />}
                </div>
                <div className={cn("min-w-0 flex-1", sidebarCollapsed && "lg:hidden")}>
                  <div className="truncate font-medium">{user?.name || "NIVA user"}</div>
                  <div className="text-sm text-muted-foreground">Free plan</div>
                </div>
                <ChevronDown
                  className={cn("size-4 text-muted-foreground transition", profileOpen && "rotate-180", sidebarCollapsed && "lg:hidden")}
                />
              </button>
            </div>
          </div>
        </aside>

        <section
          className={cn(
            "mx-auto w-full space-y-5",
            activeView === "chat" ? "max-w-none p-0" : "max-w-[1500px] p-4 md:p-6 xl:p-8",
          )}
        >
          {activeView !== "chat" ? (
            <>
              <header className="grid gap-5 rounded-2xl border border-primary/15 bg-[radial-gradient(circle_at_86%_6%,rgba(34,197,94,0.18),transparent_30%),linear-gradient(135deg,#ffffff,#eefbf3)] p-5 shadow-sm shadow-emerald-950/5 md:grid-cols-[1fr_auto] md:p-7">
                <div>
                  <Badge variant="outline" className="mb-4 border-primary/30 bg-white/80 text-primary">
                    {currentView.eyebrow} · Private local workspace
                  </Badge>
                  <h1 className="text-balance text-4xl font-black leading-tight text-[#0b2f21] md:text-5xl">
                    {currentView.title}
                  </h1>
                  <p className="mt-3 max-w-3xl text-muted-foreground">
                    {currentView.description}
                  </p>
                </div>
                <div className="flex items-start gap-2">
                  <Badge
                    variant="outline"
                    className={cn(
                      "h-9 gap-2 px-3 text-sm",
                      backendOnline
                        ? "border-emerald-600/30 bg-emerald-500/10 text-emerald-700"
                        : "border-destructive/30 bg-destructive/10 text-destructive",
                    )}
                  >
                    {backendOnline ? <CheckCircle2 className="size-4" /> : <CircleAlert className="size-4" />}
                    {backendOnline ? "Backend online" : "Backend offline"}
                  </Badge>
                  <Button variant="outline" size="icon" onClick={refresh} type="button">
                    <RefreshCcw className="size-4" />
                  </Button>
                </div>
              </header>

              <section className="grid gap-3 md:grid-cols-2 xl:grid-cols-4" aria-label="System summary">
                <SummaryCard
                  icon={Activity}
                  label="Runtime"
                  tone={backendOnline ? "online" : "warning"}
                  value={backendOnline ? "Operational" : "Offline"}
                />
                <SummaryCard icon={Wrench} label="Tools" value={String(status?.tools ?? "-")} />
                <SummaryCard
                  icon={Database}
                  label="Memory"
                  value={`${status?.memory.short_term ?? 0}/${status?.memory.long_term ?? 0}`}
                />
                <SummaryCard icon={ShieldCheck} label="Model" value={settings?.llm_provider || "-"} />
              </section>
            </>
          ) : null}

          <section className="niva-page-view">{renderActiveView()}</section>
        </section>
      </div>
    </main>
  );
}
