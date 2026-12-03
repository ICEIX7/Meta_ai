const fs = require("node:fs");
const path = require("node:path");
const os = require("node:os");
const { createHash } = require("node:crypto");

function prepareRuntime(resources, userData) {
  const source = path.join(resources, "backend");
  const runtime = path.join(userData, "runtime", "backend");
  fs.mkdirSync(runtime, { recursive: true });
  for (const entry of ["app", "pyproject.toml", "uv.lock", "README.md"]) {
    fs.cpSync(path.join(source, entry), path.join(runtime, entry), { recursive: true, force: true });
  }
  const localVoice = path.join(source, "local-voice.json");
  if (fs.existsSync(localVoice)) fs.copyFileSync(localVoice, path.join(runtime, "local-voice.json"));
  const localWhisper = path.join(source, 'local-whisper.json');
  if (fs.existsSync(localWhisper)) fs.copyFileSync(localWhisper, path.join(runtime, 'local-whisper.json'));
  for (const name of ['local-dual-asr.json', 'local-native-audio.json', 'local-hermes.json']) {
    const manifest = path.join(source, name);
    if (fs.existsSync(manifest)) fs.copyFileSync(manifest, path.join(runtime, name));
  }
  const model = path.join(source, "models", "silero_vad.onnx");
  const destination = path.join(runtime, "data", "models", "silero_vad.onnx");
  if (fs.existsSync(model) && !fs.existsSync(destination)) {
    fs.mkdirSync(path.dirname(destination), { recursive: true });
    fs.copyFileSync(model, destination);
  }
  for (const name of ["pyannote-segmentation-3.0.onnx", "pyannote-MIT.txt"]) {
    const bundled = path.join(source, "models", name);
    const installed = path.join(runtime, "data", "models", name);
    if (!fs.existsSync(bundled)) continue;
    const bytes = fs.readFileSync(bundled);
    const digest = (value) => createHash("sha256").update(value).digest("hex");
    if (name.endsWith(".onnx") && digest(bytes) !== "057ee564753071c0b09b5b611648b50ac188d50846bff5f01e9f7bbf1591ea25") {
      throw new Error("Bundled overlap model checksum mismatch");
    }
    if (!fs.existsSync(installed) || digest(fs.readFileSync(installed)) !== digest(bytes)) {
      fs.mkdirSync(path.dirname(installed), { recursive: true });
      fs.writeFileSync(installed + ".tmp", bytes);
      fs.renameSync(installed + ".tmp", installed);
    }
  }
  const env = path.join(runtime, ".env");
  if (!fs.existsSync(env)) fs.writeFileSync(env,
    "llm_provider=ollama\nllm_profile=fast\nfast_provider=ollama\nsmart_provider=ollama\n", { mode: 0o600, flag: "wx" });
  return runtime;
}

function resolveBackendDirectory({ resources, userData, projectRoot, isPackaged, hasSingleInstanceLock }) {
  const bundledBackend = path.join(resources, "backend");
  const runtimeBackend = path.join(userData, "runtime", "backend");

  // A locally assembled Electron .app can still report isPackaged=false even
  // though its Resources directory contains the release backend. Detect the
  // actual release asset instead of relying on that Electron flag alone.
  if (fs.existsSync(path.join(bundledBackend, "pyproject.toml"))) {
    return hasSingleInstanceLock ? prepareRuntime(resources, userData) : runtimeBackend;
  }
  if (isPackaged) return hasSingleInstanceLock ? prepareRuntime(resources, userData) : runtimeBackend;
  return path.join(projectRoot, "backend");
}

function uvExecutable() {
  for (const candidate of [path.join(os.homedir(), ".local", "bin", "uv"), "/opt/homebrew/bin/uv", "/usr/local/bin/uv"]) {
    try { fs.accessSync(candidate, fs.constants.X_OK); return candidate; } catch {}
  }
  return "uv";
}

module.exports = { prepareRuntime, resolveBackendDirectory, uvExecutable };
