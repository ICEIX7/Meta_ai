const test = require("node:test");
const assert = require("node:assert/strict");
const { parseBatteryLowPower, createLowPowerController } = require("./low-power");

const output = (battery, ac = 0) => `Battery Power:\n lowpowermode ${battery}\nAC Power:\n lowpowermode ${ac}\n`;

test("battery and charger power settings are kept separate", () => {
  assert.equal(parseBatteryLowPower(output(1, 0)), true);
  assert.equal(parseBatteryLowPower(output(0, 1)), false);
  assert.equal(parseBatteryLowPower("AC Power:\n lowpowermode 1\n"), null);
});

test("already enabled does not request administrator access", async () => {
  const calls = [];
  const controller = createLowPowerController({ platform: "darwin", run: async (file) => {
    calls.push(file); return output(1);
  } });
  const result = await controller.set(true);
  assert.equal(result.alreadyEnabled, true);
  assert.equal(result.verified, true);
  assert.deepEqual(calls, ["/usr/bin/pmset"]);
});

test("change is successful only after readback confirms battery setting", async () => {
  let enabled = 0;
  const controller = createLowPowerController({ platform: "darwin", run: async (file, args) => {
    if (file.endsWith("osascript")) { assert.match(args[1], /pmset -b lowpowermode 1/); enabled = 1; return ""; }
    return output(enabled);
  } });
  const result = await controller.set(true);
  assert.equal(result.ok, true);
  assert.equal(result.verified, true);
  assert.equal(result.unchanged, false);
});

test("successful command with unchanged setting is not reported as enabled", async () => {
  const controller = createLowPowerController({ platform: "darwin", run: async () => output(0) });
  assert.equal((await controller.set(true)).ok, false);
});

test("permission cancellation fails without reporting success", async () => {
  const controller = createLowPowerController({ platform: "darwin", run: async (file) => {
    if (file.endsWith("osascript")) throw new Error("User canceled");
    return output(0);
  } });
  const result = await controller.set(true);
  assert.equal(result.ok, false);
  assert.match(result.error, /canceled/);
});

test("simultaneous requests serialize and do not request privileges twice", async () => {
  let enabled = 0, writes = 0;
  const controller = createLowPowerController({ platform: "darwin", run: async (file) => {
    if (file.endsWith("osascript")) { writes++; enabled = 1; }
    return output(enabled);
  } });
  const results = await Promise.all([controller.set(true), controller.set(true)]);
  assert.equal(writes, 1);
  assert.equal(results[1].alreadyEnabled, true);
});

test("unavailable state and invalid input never cause a write", async () => {
  const calls = [];
  const controller = createLowPowerController({ platform: "darwin", run: async (file) => { calls.push(file); return "unknown"; } });
  assert.equal((await controller.set(true)).ok, false);
  assert.equal((await controller.set("1")).ok, false);
  assert.deepEqual(calls, ["/usr/bin/pmset"]);
});
