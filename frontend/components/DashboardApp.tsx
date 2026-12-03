import { DashboardShell } from "@/components/dashboard/DashboardShell";
import { LocalBackendGate } from "@/components/LocalBackendGate";

export function DashboardApp() {
  return <LocalBackendGate><DashboardShell /></LocalBackendGate>;
}
