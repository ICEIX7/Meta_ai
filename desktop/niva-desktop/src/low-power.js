function parseBatteryLowPower(output) {
  const section = String(output).split(/Battery Power:/i)[1]?.split(/\n\S[^\n]*Power:/)[0];
  const match = section?.match(/^\s*lowpowermode\s+([01])\s*$/m);
  return match ? match[1] === "1" : null;
}

function createLowPowerController({ platform, run }) {
  let pending = Promise.resolve();
  async function read() {
    if (platform !== "darwin") return { available: false, error: "รองรับโหมดประหยัดพลังงานบน macOS เท่านั้น" };
    try {
      const enabled = parseBatteryLowPower(await run("/usr/bin/pmset", ["-g", "custom"]));
      return enabled === null ? { available: false, error: "อ่านสถานะโหมดประหยัดพลังงานไม่ได้" }
        : { available: true, enabled, scope: "battery" };
    } catch (error) { return { available: false, error: error.message }; }
  }
  async function change(enabled) {
    if (typeof enabled !== "boolean") return { ok: false, error: "ต้องระบุเปิดหรือปิดให้ชัดเจน" };
    const before = await read();
    if (!before.available) return { ok: false, error: before.error };
    if (before.enabled === enabled) return { ok: true, enabled, alreadyEnabled: enabled, unchanged: true, verified: true };
    try {
      const command = `/usr/bin/pmset -b lowpowermode ${enabled ? 1 : 0}`;
      await run("/usr/bin/osascript", ["-e", `do shell script ${JSON.stringify(command)} with administrator privileges`]);
      const after = await read();
      if (!after.available || after.enabled !== enabled) return { ok: false, error: after.error || "ค่าหลังเปลี่ยนไม่ตรงกับที่ร้องขอ", verified: false };
      return { ok: true, enabled, alreadyEnabled: false, unchanged: false, verified: true };
    } catch (error) { return { ok: false, error: error.message, verified: false }; }
  }
  function set(enabled) {
    const result = pending.then(() => change(enabled));
    pending = result.catch(() => {});
    return result;
  }
  return { read, set };
}

module.exports = { parseBatteryLowPower, createLowPowerController };
