function parsePowermetricsTemperature(output = "") {
  const sensors = [];
  const seen = new Set();
  const temperaturePattern = /^\s*([^:\n]*temperature[^:\n]*):\s*(-?\d+(?:\.\d+)?)\s*(?:C|°C)\b/gim;
  let match;
  while ((match = temperaturePattern.exec(String(output)))) {
    const name = match[1].trim().replace(/\s+/g, " ");
    const celsius = Number(match[2]);
    const key = name.toLowerCase();
    if (!Number.isFinite(celsius) || celsius < -20 || celsius > 150 || seen.has(key)) continue;
    seen.add(key);
    sensors.push({ name, celsius });
  }

  const findSensor = (pattern) => sensors.find((sensor) => pattern.test(sensor.name))?.celsius ?? null;
  const pressureMatch = String(output).match(/(?:Current pressure level|Thermal pressure)\s*:\s*([^\r\n*]+)/i);
  return {
    sensors,
    cpuCelsius: findSensor(/cpu|processor|soc|die/i),
    gpuCelsius: findSensor(/gpu|graphics/i),
    batteryCelsius: findSensor(/battery/i),
    thermalPressure: pressureMatch?.[1]?.trim() || null,
  };
}

function parseMacmonTemperature(output = "") {
  const lines = String(output).split(/\r?\n/).map((line) => line.trim()).filter(Boolean);
  for (const line of lines) {
    try {
      const payload = JSON.parse(line);
      const cpuCelsius = Number(payload?.temp?.cpu_temp_avg);
      const gpuCelsius = Number(payload?.temp?.gpu_temp_avg);
      const sensors = [];
      if (Number.isFinite(cpuCelsius)) sensors.push({ name: "CPU temperature", celsius: cpuCelsius });
      if (Number.isFinite(gpuCelsius)) sensors.push({ name: "GPU temperature", celsius: gpuCelsius });
      if (sensors.length) {
        return {
          cpuCelsius: Number.isFinite(cpuCelsius) ? cpuCelsius : null,
          gpuCelsius: Number.isFinite(gpuCelsius) ? gpuCelsius : null,
          batteryCelsius: null,
          sensors,
          thermalPressure: null,
          cpuActiveRatio: Number.isFinite(Number(payload.cpu_active_ratio)) ? Number(payload.cpu_active_ratio) : null,
          memoryUsage: Number.isFinite(Number(payload?.memory?.ram_usage)) ? Number(payload.memory.ram_usage) : null,
        };
      }
    } catch {
      // macmon may print a short startup line before its first JSON sample.
    }
  }
  return null;
}

function assessTemperature(celsius) {
  if (!Number.isFinite(celsius)) return null;
  if (celsius < 60) return { level: "normal", thai: "อยู่ในช่วงปกติ" };
  if (celsius < 80) return { level: "warm", thai: "ค่อนข้างอุ่น เพราะเครื่องอาจกำลังทำงานหนัก" };
  if (celsius < 95) return { level: "hot", thai: "ค่อนข้างร้อน ควรลดงานหนักและให้อากาศถ่ายเท" };
  return { level: "critical", thai: "ร้อนมาก ควรหยุดงานหนักและตรวจระบบระบายความร้อน" };
}

module.exports = { assessTemperature, parseMacmonTemperature, parsePowermetricsTemperature };
