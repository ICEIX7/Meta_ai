"use client";

import { create } from "zustand";
import type {
  AuthUser,
  ChatMessage,
  ChatSessionSummary,
  DashboardMemory,
  DashboardSettings,
  DashboardStatus,
  DashboardTools,
  Plan,
  ViewKey,
} from "@/lib/types";

const CHAT_HISTORY_KEY = "niva-chat-history";
const ACTIVE_CHAT_KEY = "niva-active-chat-id";
const DEFAULT_CHAT_ID = "default";
const welcomeMessage: ChatMessage = {
  id: "welcome",
  role: "system",
  content: "NIVA command channel is ready.",
};

type DashboardState = {
  activeView: ViewKey;
  authReady: boolean;
  token?: string;
  user?: AuthUser;
  backendOnline: boolean;
  status?: DashboardStatus;
  tools?: DashboardTools;
  memory?: DashboardMemory;
  settings?: DashboardSettings;
  plan?: Plan;
  messages: ChatMessage[];
  activeChatId: string;
  chatSessions: ChatSessionSummary[];
  setActiveView: (view: ViewKey) => void;
  setAuthReady: (ready: boolean) => void;
  setSession: (token: string, user: AuthUser) => void;
  clearSession: () => void;
  setBackendOnline: (online: boolean) => void;
  setStatus: (status: DashboardStatus) => void;
  setTools: (tools: DashboardTools) => void;
  setMemory: (memory: DashboardMemory) => void;
  setSettings: (settings: DashboardSettings) => void;
  setPlan: (plan: Plan) => void;
  addMessage: (message: ChatMessage) => void;
  loadChatHistory: () => void;
  selectChatSession: (id: string) => void;
  newChatSession: () => void;
  deleteChatSession: (id: string) => void;
  renameChatSession: (id: string, title: string) => void;
};

function readChatSessions() {
  if (typeof window === "undefined") {
    return [];
  }

  try {
    const parsed = JSON.parse(localStorage.getItem(CHAT_HISTORY_KEY) || "[]");
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

function writeChatSessions(sessions: ChatSessionSummary[]) {
  if (typeof window === "undefined") {
    return;
  }

  localStorage.setItem(CHAT_HISTORY_KEY, JSON.stringify(sessions.slice(0, 24)));
}

function readActiveChatId() {
  if (typeof window === "undefined") {
    return "";
  }

  return localStorage.getItem(ACTIVE_CHAT_KEY) || "";
}

function writeActiveChatId(id: string) {
  if (typeof window === "undefined") {
    return;
  }

  localStorage.setItem(ACTIVE_CHAT_KEY, id);
}

function makeChatSession(id = crypto.randomUUID()): ChatSessionSummary {
  return {
    id,
    title: "New chat",
    lastMessage: "No messages yet",
    updatedAt: new Date().toISOString(),
    messages: [welcomeMessage],
  };
}

function summarizeSession(id: string, messages: ChatMessage[]) {
  const userMessage = messages.find((message) => message.role === "user");
  const lastMeaningful = [...messages].reverse().find((message) => message.role !== "system");
  return {
    id,
    title: userMessage?.content.slice(0, 48) || "New chat",
    lastMessage: lastMeaningful?.content.slice(0, 72) || "No messages yet",
    updatedAt: new Date().toISOString(),
    messages,
  };
}

export const useDashboardStore = create<DashboardState>((set, get) => ({
  activeView: "chat",
  authReady: false,
  backendOnline: false,
  messages: [welcomeMessage],
  activeChatId: DEFAULT_CHAT_ID,
  chatSessions: [],
  setActiveView: (activeView) => set({ activeView }),
  setAuthReady: (authReady) => set({ authReady }),
  setSession: (token, user) => set({ authReady: true, token, user }),
  clearSession: () => set({ authReady: true, token: undefined, user: undefined }),
  setBackendOnline: (backendOnline) => set({ backendOnline }),
  setStatus: (status) => set({ status }),
  setTools: (tools) => set({ tools }),
  setMemory: (memory) => set({ memory }),
  setSettings: (settings) => set({ settings }),
  setPlan: (plan) => set({ plan }),
  addMessage: (message) =>
    set((state) => {
      const messages = [...state.messages, message];
      const session = summarizeSession(state.activeChatId, messages);
      const sessions = [
        session,
        ...state.chatSessions.filter((item) => item.id !== state.activeChatId),
      ].slice(0, 24);
      writeChatSessions(sessions);
      writeActiveChatId(session.id);
      return {
        messages,
        chatSessions: sessions,
      };
    }),
  loadChatHistory: () => {
    const sessions = readChatSessions();
    if (sessions.length === 0) {
      const session = makeChatSession(DEFAULT_CHAT_ID);
      writeChatSessions([session]);
      writeActiveChatId(session.id);
      set({
        activeChatId: session.id,
        chatSessions: [session],
        messages: session.messages,
      });
      return;
    }

    const storedActiveId = readActiveChatId();
    const activeSession = sessions.find((session) => session.id === storedActiveId) || sessions[0];
    set({
      activeChatId: activeSession.id,
      chatSessions: sessions,
      messages: activeSession.messages,
    });
  },
  selectChatSession: (id) => {
    const session = get().chatSessions.find((item) => item.id === id);
    if (!session) {
      return;
    }

    writeActiveChatId(session.id);
    set({
      activeChatId: session.id,
      messages: session.messages,
    });
  },
  newChatSession: () => {
    const session = makeChatSession();
    const sessions = [session, ...get().chatSessions].slice(0, 24);
    writeChatSessions(sessions);
    writeActiveChatId(session.id);
    set({
      activeChatId: session.id,
      chatSessions: sessions,
      messages: session.messages,
    });
  },
  deleteChatSession: (id) => {
    const remaining = get().chatSessions.filter((session) => session.id !== id);

    if (remaining.length === 0) {
      const session = makeChatSession(DEFAULT_CHAT_ID);
      writeChatSessions([session]);
      writeActiveChatId(session.id);
      set({
        activeChatId: session.id,
        chatSessions: [session],
        messages: session.messages,
      });
      return;
    }

    writeChatSessions(remaining);

    if (get().activeChatId === id) {
      writeActiveChatId(remaining[0].id);
      set({
        activeChatId: remaining[0].id,
        chatSessions: remaining,
        messages: remaining[0].messages,
      });
      return;
    }

    set({
      chatSessions: remaining,
    });
  },
  renameChatSession: (id, title) => {
    const normalized = title.trim();

    if (!normalized) {
      return;
    }

    const sessions = get().chatSessions.map((session) => (
      session.id === id
        ? {
            ...session,
            title: normalized.slice(0, 64),
            updatedAt: new Date().toISOString(),
          }
        : session
    ));
    writeChatSessions(sessions);
    set({
      chatSessions: sessions,
    });
  },
}));
