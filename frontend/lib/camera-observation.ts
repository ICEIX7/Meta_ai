export const ACTIVITY_LABELS = {
  reading: "กำลังอ่านสิ่งที่ถืออยู่", writing: "กำลังเขียน", typing: "กำลังใช้แป้นพิมพ์",
  using_phone: "กำลังใช้โทรศัพท์", handling_object: "กำลังหยิบหรือใช้สิ่งของ",
  sitting: "นั่งอยู่หน้ากล้อง", standing: "ยืนอยู่หน้ากล้อง",
} as const;
export type CameraActivity = keyof typeof ACTIVITY_LABELS;
export type Observation = { activity: CameraActivity; firstObservedAt: number; lastObservedAt: number };
export type ObservationState = { candidate: Observation | null; confirmed: Observation | null; history: Observation[] };
export function emptyObservations(): ObservationState { return { candidate: null, confirmed: null, history: [] }; }

export function observeActivity(state: ObservationState, text: string, at: number): ObservationState {
  const marker = text.match(/^ACTIVITY:\s*([a-z_]+)\s*$/m)?.[1];
  if (!marker || !Object.hasOwn(ACTIVITY_LABELS, marker)) return { ...state, candidate: null };
  const activity = marker as CameraActivity;
  const previous = state.candidate;
  if (!previous || previous.activity !== activity || at - previous.lastObservedAt > 45_000 || at < previous.lastObservedAt) {
    return { ...state, candidate: { activity, firstObservedAt: at, lastObservedAt: at } };
  }
  if (at - previous.firstObservedAt < 5_000) return state;
  const candidate = { ...previous, lastObservedAt: at };
  const same = state.confirmed?.activity === activity && at - state.confirmed.lastObservedAt <= 45_000;
  const confirmed = { ...candidate, firstObservedAt: same ? state.confirmed!.firstObservedAt : candidate.firstObservedAt };
  return { candidate, confirmed, history: same ? state.history : [...state.history, ...(state.confirmed ? [state.confirmed] : [])].slice(-12) };
}

export function describeObservation(observation: Observation, now: number): string {
  const clock = (at: number) => new Date(at).toLocaleTimeString("th-TH", { hour12: false });
  return `${ACTIVITY_LABELS[observation.activity]} · เริ่มพบ ${clock(observation.firstObservedAt)} · พบล่าสุด ${clock(observation.lastObservedAt)}${now - observation.lastObservedAt > 45_000 ? " · ข้อมูลเก่า ไม่ยืนยันกิจกรรมปัจจุบัน" : ""}`;
}
