const { spawn } = require("node:child_process");
const fs = require("node:fs");
const http = require("node:http");
const path = require("node:path");

const desktopRoot = path.resolve(__dirname, "..");
const projectRoot = path.resolve(desktopRoot, "../..");
const frontendRoot = path.join(projectRoot, "frontend");
let electron = null;
let restarting = false;
let closing = false;

function run(command, args, options = {}) {
  return spawn(command, args, { stdio: "inherit", ...options });
}

const frontend = run("npm", ["run", "dev", "--", "--hostname", "127.0.0.1", "--port", "3000"], {
  cwd: frontendRoot,
});

function dashboardReady() {
  return new Promise((resolve) => {
    const request = http.get("http://127.0.0.1:3000", (response) => {
      response.resume();
      resolve(response.statusCode < 500);
    });
    request.setTimeout(750, () => { request.destroy(); resolve(false); });
    request.on("error", () => resolve(false));
  });
}

async function waitForDashboard() {
  for (let attempt = 0; attempt < 80; attempt += 1) {
    if (await dashboardReady()) return;
    await new Promise((resolve) => setTimeout(resolve, 250));
  }
  throw new Error("NIVA frontend did not start on port 3000");
}

function startElectron() {
  electron = run(path.join(desktopRoot, "node_modules", ".bin", "electron"), ["."], {
    cwd: desktopRoot,
    env: {
      ...process.env,
      NIVA_DASHBOARD_URL: "http://127.0.0.1:3000",
      NIVA_BACKEND_RELOAD: "1",
      NIVA_DESKTOP_DEBUG: "1",
    },
  });
  electron.on("exit", () => {
    electron = null;
    if (!closing && !restarting) shutdown(1);
  });
}

function restartElectron() {
  if (closing || restarting) return;
  restarting = true;
  const previous = electron;
  if (previous) previous.kill("SIGTERM");
  setTimeout(() => {
    restarting = false;
    startElectron();
  }, 700);
}

let restartTimer = null;
for (const directory of [path.join(desktopRoot, "src")]) {
  fs.watch(directory, { recursive: true }, (_event, filename) => {
    if (!filename || !/\.(?:js|json)$/.test(filename)) return;
    clearTimeout(restartTimer);
    restartTimer = setTimeout(restartElectron, 250);
  });
}

function shutdown(code = 0) {
  if (closing) return;
  closing = true;
  electron?.kill("SIGTERM");
  frontend.kill("SIGTERM");
  setTimeout(() => process.exit(code), 500);
}

process.on("SIGINT", () => shutdown());
process.on("SIGTERM", () => shutdown());
frontend.on("exit", (code) => { if (!closing) shutdown(code || 1); });

waitForDashboard().then(startElectron).catch((error) => {
  console.error(error.message);
  shutdown(1);
});
