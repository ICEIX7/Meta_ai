const fallbackBase = process.env.NEXT_PUBLIC_BACKEND_URL || "http://127.0.0.1:8000";

export const backendUnauthorizedEvent = "niva:backend-unauthorized";

export function reportBackendStatus(status: number): void {
  if (status === 401 && typeof window !== "undefined") {
    window.dispatchEvent(new Event(backendUnauthorizedEvent));
  }
}

export async function backendBaseUrl(): Promise<string> {
  const bridge = typeof window === "undefined" ? undefined :
    (window as Window & { nivaDesktop?: { backendUrl?: () => Promise<string> } }).nivaDesktop;
  const base = bridge?.backendUrl ? await bridge.backendUrl() : fallbackBase;
  const target = new URL(base);
  if (target.protocol !== "http:" || !["127.0.0.1", "localhost", "[::1]"].includes(target.hostname)) {
    throw new Error("NIVA requires a local loopback backend");
  }
  return target.origin;
}

export function pairingHeaders(base: string): Record<string, string> {
  if (typeof window === "undefined") return {};
  const target = new URL(base);
  if (target.protocol !== "http:" || !["127.0.0.1", "localhost", "[::1]"].includes(target.hostname)) return {};
  const token = window.sessionStorage.getItem("niva:api-token");
  return token ? { "X-NIVA-API-Token": token } : {};
}
