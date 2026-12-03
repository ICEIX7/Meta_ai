const PROTECTED = /^(?:NIVA|NIVA Desktop|Electron|Finder|System Settings|SystemUIServer|Window Server|loginwindow|Dock)$/i;

function parseAppNames(raw) {
  return [...new Set(String(raw || '').split(/\r?\n|,\s*/).map(value => value.trim()).filter(Boolean))]
    .filter(name => !PROTECTED.test(name))
    .slice(0, 40);
}

async function closeAllUserApps(runAppleScript) {
  const raw = await runAppleScript('tell application "System Events" to get name of every application process whose background only is false');
  const apps = parseAppNames(raw);
  const requested = [];
  const failed = [];
  for (const app of apps) {
    try {
      await runAppleScript(`tell application ${JSON.stringify(app)} to quit`);
      requested.push(app);
    } catch {
      failed.push(app);
    }
  }
  const remainingRaw = await runAppleScript('tell application "System Events" to get name of every application process whose background only is false');
  const remaining = parseAppNames(remainingRaw).filter(name => apps.includes(name));
  return { apps, requested, failed, remaining, passed: remaining.length === 0 && failed.length === 0 };
}

module.exports = { parseAppNames, closeAllUserApps };
