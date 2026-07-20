"use client";

import { useEffect } from "react";
import { Loader2 } from "lucide-react";
import { AuthLanding } from "@/components/auth/AuthLanding";
import { DashboardShell } from "@/components/dashboard/DashboardShell";
import { getCurrentUser } from "@/lib/api";
import { useDashboardStore } from "@/lib/store";

export function DashboardApp() {
  const authReady = useDashboardStore((state) => state.authReady);
  const token = useDashboardStore((state) => state.token);
  const setAuthReady = useDashboardStore((state) => state.setAuthReady);
  const setSession = useDashboardStore((state) => state.setSession);
  const clearSession = useDashboardStore((state) => state.clearSession);

  useEffect(() => {
    const savedToken = localStorage.getItem("ai-os-token");

    if (!savedToken) {
      setAuthReady(true);
      return;
    }

    getCurrentUser(savedToken)
      .then((user) => {
        setSession(savedToken, user);
      })
      .catch(() => {
        localStorage.removeItem("ai-os-token");
        clearSession();
      });
  }, [clearSession, setAuthReady, setSession]);

  if (!authReady) {
    return (
      <main className="grid min-h-dvh place-items-center bg-background text-foreground">
        <Loader2 className="size-6 animate-spin text-primary" />
      </main>
    );
  }

  if (!token) {
    return <AuthLanding />;
  }

  return <DashboardShell />;
}
