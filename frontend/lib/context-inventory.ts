export type ContextInventory = {
  available: boolean;
  observedAt?: string;
  applicationsComplete?: boolean;
  tabsComplete?: string[];
  applications?: Array<{ appName: string; windowsComplete?: boolean; windows?: Array<{ title: string; windowId?:number }> }>;
  tabs?: Array<{ browser: string; title: string; url: string; domain: string; windowId?:number; tabId?:number }>;
  limitations?: string[];
};

export function inventoryIsFresh(value: ContextInventory | null | undefined, now = Date.now()): boolean {
  const time = Date.parse(value?.observedAt || "");
  return Boolean(value?.available && Number.isFinite(time) && now >= time && now - time <= 30000);
}
