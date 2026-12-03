const fs = require('node:fs');
const path = require('node:path');

const IGNORED_APPS = /^(?:NIVA|NIVA Desktop|Electron|loginwindow|Window Server)$/i;

class RoutineMemory {
  constructor(filePath, options = {}) {
    this.filePath = filePath;
    this.now = options.now || (() => Date.now());
    this.timeZone = options.timeZone || 'Asia/Bangkok';
    this.retentionDays = options.retentionDays || 45;
  }

  dateKey(at) {
    return new Date(at).toLocaleDateString('en-CA', { timeZone: this.timeZone });
  }

  read() {
    try {
      const value = JSON.parse(fs.readFileSync(this.filePath, 'utf8'));
      return value && typeof value === 'object' ? value : { days: [] };
    } catch {
      return { days: [] };
    }
  }

  write(data) {
    fs.mkdirSync(path.dirname(this.filePath), { recursive: true, mode: 0o700 });
    const temporary = `${this.filePath}.tmp`;
    fs.writeFileSync(temporary, JSON.stringify(data, null, 2), { mode: 0o600 });
    fs.chmodSync(temporary, 0o600);
    fs.renameSync(temporary, this.filePath);
  }

  observe(appName, at = this.now()) {
    const name = String(appName || '').trim().slice(0, 100);
    const data = this.read();
    const current = data.current || {};
    const elapsed = current.appName && current.startedAt && at > current.startedAt
      ? Math.min(at - current.startedAt, 5 * 60_000)
      : 0;
    if (elapsed && !IGNORED_APPS.test(current.appName)) {
      const day = this.dateKey(current.startedAt);
      const entry = (data.days || []).find(item => item.date === day) || { date: day, totals: {} };
      entry.totals[current.appName] = Number(entry.totals[current.appName] || 0) + elapsed;
      if (!(data.days || []).some(item => item.date === day)) (data.days ||= []).push(entry);
    }
    data.current = { appName: name, startedAt: at };
    data.days = (data.days || []).sort((a, b) => a.date.localeCompare(b.date)).slice(-this.retentionDays);
    this.write(data);
  }

  summary(at = this.now()) {
    const data = this.read();
    const totals = new Map();
    const activeDays = new Map();
    for (const day of data.days || []) {
      for (const [appName, duration] of Object.entries(day.totals || {})) {
        if (IGNORED_APPS.test(appName) || Number(duration) < 2 * 60_000) continue;
        totals.set(appName, (totals.get(appName) || 0) + Number(duration));
        if (!activeDays.has(appName)) activeDays.set(appName, new Set());
        activeDays.get(appName).add(day.date);
      }
    }
    const frequentApps = [...totals.entries()]
      .map(([appName, totalMs]) => ({ appName, totalMs, activeDays: activeDays.get(appName)?.size || 0 }))
      .filter(item => item.activeDays >= 2 || item.totalMs >= 2 * 60 * 60_000)
      .sort((a, b) => b.totalMs - a.totalMs)
      .slice(0, 6);
    return {
      observedDays: (data.days || []).length,
      frequentApps,
      currentApp: data.current?.appName || '',
      observedAt: new Date(at).toISOString(),
      basis: 'เวลาแอปที่อยู่ด้านหน้าบนเครื่อง ไม่ยืนยันว่าไอซ์กำลังทำกิจกรรมนั้นตลอดเวลา',
    };
  }

  clear() {
    this.write({ days: [], current: { appName: '', startedAt: this.now() } });
    return this.summary();
  }
}

module.exports = { RoutineMemory };
