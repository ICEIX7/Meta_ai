const test = require("node:test");
const assert = require("node:assert/strict");
const { assessTemperature, parseMacmonTemperature, parsePowermetricsTemperature } = require("./system-temperature");

test("parses CPU, GPU, battery, and thermal pressure", () => {
  const result = parsePowermetricsTemperature(`
CPU die temperature: 57.25 C
GPU die temperature: 48.5 C
Battery temperature: 34 C
Current pressure level: Nominal
`);
  assert.equal(result.cpuCelsius, 57.25);
  assert.equal(result.gpuCelsius, 48.5);
  assert.equal(result.batteryCelsius, 34);
  assert.equal(result.thermalPressure, "Nominal");
  assert.equal(result.sensors.length, 3);
});

test("ignores implausible readings and duplicate sensors", () => {
  const result = parsePowermetricsTemperature("CPU temperature: 999 C\nCPU temperature: 55 C");
  assert.equal(result.cpuCelsius, 55);
  assert.equal(result.sensors.length, 1);
});

test("assesses temperature bands", () => {
  assert.equal(assessTemperature(45).level, "normal");
  assert.equal(assessTemperature(70).level, "warm");
  assert.equal(assessTemperature(85).level, "hot");
  assert.equal(assessTemperature(98).level, "critical");
});

test("parses a macmon JSON sample", () => {
  const result = parseMacmonTemperature(JSON.stringify({
    temp: { cpu_temp_avg: 47.25, gpu_temp_avg: 41.5 },
    memory: { ram_usage: 8_589_934_592 },
    cpu_active_ratio: 0.12,
  }));
  assert.equal(result.cpuCelsius, 47.25);
  assert.equal(result.gpuCelsius, 41.5);
  assert.equal(result.sensors.length, 2);
  assert.equal(result.cpuActiveRatio, 0.12);
});

test("thermal pressure stops at carriage returns", () => {
  const result = parsePowermetricsTemperature("Current pressure level: Nominal\r**** GPU usage ****");
  assert.equal(result.thermalPressure, "Nominal");
});
