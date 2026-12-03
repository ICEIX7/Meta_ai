export function canApplyCommandResult(origin: { chatId: string; epoch: number }, current: { chatId: string; epoch: number }): boolean {
  return origin.chatId === current.chatId && origin.epoch === current.epoch;
}
