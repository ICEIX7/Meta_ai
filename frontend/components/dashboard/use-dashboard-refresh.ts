"use client";

import { useCallback } from "react";
import {
  getMemory,
  getSettings,
  getStatus,
  getTools,
  previewPlan,
} from "@/lib/api";
import { useDashboardStore } from "@/lib/store";
import { fallbackPlan } from "@/components/dashboard/fallbacks";

export function useDashboardRefresh() {
  const setBackendOnline = useDashboardStore((state) => state.setBackendOnline);
  const setStatus = useDashboardStore((state) => state.setStatus);
  const setTools = useDashboardStore((state) => state.setTools);
  const setMemory = useDashboardStore((state) => state.setMemory);
  const setSettings = useDashboardStore((state) => state.setSettings);
  const setPlan = useDashboardStore((state) => state.setPlan);

  return useCallback(async () => {
    try {
      const [status, tools, memory, settings, plan] = await Promise.all([
        getStatus(),
        getTools(),
        getMemory(),
        getSettings(),
        previewPlan("Open browser and summarize active tab"),
      ]);
      setStatus(status);
      setTools(tools);
      setMemory(memory);
      setSettings(settings);
      setPlan(plan);
      setBackendOnline(true);
    } catch {
      setBackendOnline(false);
      setPlan(fallbackPlan());
    }
  }, [
    setBackendOnline,
    setMemory,
    setPlan,
    setSettings,
    setStatus,
    setTools,
  ]);
}
