type Scope = { chat: string; providers: string[]; sources: Record<string, boolean>; workspace?: string; documentApp?: string };
const grants = new Set<string>();

function scopeKey(scope: Scope): string {
  return JSON.stringify({ chat: scope.chat, providers: [...new Set(scope.providers)].sort(),
    sources: Object.entries(scope.sources).sort(([a], [b]) => a.localeCompare(b)),
    workspace: scope.workspace || "", documentApp: scope.documentApp || "" });
}

export function authorizeContextScope(scope: Scope, confirm: () => boolean): boolean {
  const key = scopeKey(scope);
  if (grants.has(key)) return true;
  if (!confirm()) return false;
  grants.add(key);
  return true;
}

export function revokeContextConsent(): void {
  grants.clear();
}
