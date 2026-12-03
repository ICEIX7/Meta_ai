const fs = require("node:fs");
const path = require("node:path");
const { execFile } = require("node:child_process");

const LABEL = "local.niva.desktop";

function xml(value) {
  return String(value).replaceAll("&", "&amp;").replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;").replaceAll('"', "&quot;").replaceAll("'", "&apos;");
}

function launchAgentPath(home) {
  return path.join(home, "Library", "LaunchAgents", `${LABEL}.plist`);
}

function plist(executable) {
  return `<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>Label</key><string>${LABEL}</string>
<key>ProgramArguments</key><array><string>${xml(executable)}</string><string>--background</string></array>
<key>RunAtLoad</key><true/>
<key>KeepAlive</key><dict><key>SuccessfulExit</key><false/></dict>
<key>ThrottleInterval</key><integer>10</integer>
<key>ProcessType</key><string>Interactive</string>
</dict></plist>\n`;
}

function launchctl(args) {
  return new Promise((resolve) => execFile("/bin/launchctl", args, { timeout: 5000 },
    (error, stdout, stderr) => resolve({ ok: !error, output: String(stdout || stderr || error?.message || "") })));
}

async function configureLaunchAgent({ enabled, executable, home, uid }) {
  const target = launchAgentPath(home);
  const domain = `gui/${uid}`;
  await launchctl(["bootout", domain, target]);
  if (!enabled) {
    try { fs.unlinkSync(target); } catch (error) { if (error.code !== "ENOENT") throw error; }
    return { enabled: false, path: target };
  }
  fs.mkdirSync(path.dirname(target), { recursive: true, mode: 0o700 });
  const temporary = `${target}.tmp`;
  fs.writeFileSync(temporary, plist(executable), { encoding: "utf8", mode: 0o600 });
  fs.renameSync(temporary, target);
  const loaded = await launchctl(["bootstrap", domain, target]);
  if (!loaded.ok && !/already loaded|service already loaded/i.test(loaded.output)) {
    throw new Error(loaded.output || "launchctl bootstrap failed");
  }
  return { enabled: true, path: target };
}

module.exports = { LABEL, configureLaunchAgent, launchAgentPath, plist };
