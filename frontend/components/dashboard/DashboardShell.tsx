"use client";

import { useEffect } from "react";
import { ChatPanel } from "@/components/dashboard/panels/ChatPanel";
import { useDashboardRefresh } from "@/components/dashboard/use-dashboard-refresh";
import { useDashboardStore } from "@/lib/store";

export function DashboardShell() {
  const loadChatHistory = useDashboardStore((state) => state.loadChatHistory);
  const refresh = useDashboardRefresh();

  useEffect(() => {
    loadChatHistory();
    refresh();
  }, [loadChatHistory, refresh]);

  return (
    <main className="niva-focus-shell dark">
      <ChatPanel refresh={refresh} />
    </main>
  );
}
