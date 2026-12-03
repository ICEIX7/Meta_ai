export type ContextSelection = { browser: boolean; editor: boolean; activity: boolean; foreground: boolean; inventory: boolean; link: boolean };
export const defaultContextSelection: ContextSelection = { browser: true, editor: true, activity: true, foreground: true, inventory: true, link: false };

export function selectionForChat(selections: Record<string, ContextSelection>, chatId: string): ContextSelection {
  return selections[chatId] || { ...defaultContextSelection };
}
