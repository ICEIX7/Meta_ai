const fs = require("node:fs");
const path = require("node:path");
const { execFileSync } = require("node:child_process");

if (process.platform !== "darwin") throw new Error("macOS packaging requires a Mac");
const root = path.resolve(__dirname, "../..");
const electron = path.join(__dirname, "node_modules", "electron", "dist", "Electron.app");
const ui = path.join(root, "frontend", "out");
const model = path.join(root, "backend", "data", "models", "silero_vad.onnx");
const overlapModel = path.join(root, "backend", "data", "models", "pyannote-segmentation-3.0.onnx");
for (const required of [electron, path.join(ui, "index.html"), model, overlapModel]) {
  if (!fs.existsSync(required)) throw new Error(`Required release asset missing: ${required}`);
}
const output = path.join(__dirname, "dist");
fs.mkdirSync(output, { recursive: true });
const target = path.join(output, `NIVA-${Date.now()}.app`);
execFileSync("/usr/bin/ditto", [electron, target]);
const resources = path.join(target, "Contents", "Resources");
const appDirectory = path.join(resources, "app");
fs.mkdirSync(appDirectory, { recursive: true });
fs.writeFileSync(path.join(appDirectory,'source-env.json'),JSON.stringify({path:path.join(root,'backend','.env')}));
fs.copyFileSync(path.join(__dirname, "package.json"), path.join(appDirectory, "package.json"));
fs.cpSync(path.join(__dirname, "src"), path.join(appDirectory, "src"), { recursive: true,
  filter: (file) => !file.endsWith(".test.js") });
fs.cpSync(ui, path.join(resources, "frontend", "out"), { recursive: true });
const backend = path.join(resources, "backend");
fs.mkdirSync(backend, { recursive: true });
fs.cpSync(path.join(root, "backend", "app"), path.join(backend, "app"), { recursive: true,
  filter: (file) => !file.includes("__pycache__") && !file.endsWith(".pyc") && !path.basename(file).startsWith(".") });
for (const file of ["pyproject.toml", "uv.lock", "README.md"]) fs.copyFileSync(path.join(root, "backend", file), path.join(backend, file));
const voiceManifest = path.join(root, "backend", "local-voice.json");
if (fs.existsSync(voiceManifest)) fs.copyFileSync(voiceManifest, path.join(backend, "local-voice.json"));
const dualAsrManifest = path.join(root, "backend", "local-dual-asr.json");
if (fs.existsSync(dualAsrManifest)) fs.copyFileSync(dualAsrManifest, path.join(backend, "local-dual-asr.json"));
const nativeManifest = path.join(root, "backend", "local-native-audio.json");
if (fs.existsSync(nativeManifest)) fs.copyFileSync(nativeManifest, path.join(backend, "local-native-audio.json"));
const whisperManifest = path.join(root, "backend", "local-whisper.json");
if (fs.existsSync(whisperManifest)) fs.copyFileSync(whisperManifest, path.join(backend, "local-whisper.json"));
const hermesManifest = path.join(root, "backend", "local-hermes.json");
if (fs.existsSync(hermesManifest)) fs.copyFileSync(hermesManifest, path.join(backend, "local-hermes.json"));
fs.mkdirSync(path.join(backend, "models"));
fs.copyFileSync(model, path.join(backend, "models", "silero_vad.onnx"));
fs.copyFileSync(overlapModel, path.join(backend, "models", "pyannote-segmentation-3.0.onnx"));
fs.copyFileSync(path.join(root, "docs", "licenses", "pyannote-MIT.txt"), path.join(backend, "models", "pyannote-MIT.txt"));
const plist = path.join(target, "Contents", "Info.plist");
for (const [key, value] of Object.entries({ CFBundleName: "NIVA", CFBundleDisplayName: "NIVA", CFBundleIdentifier: "local.niva.desktop" })) {
  execFileSync("/usr/libexec/PlistBuddy", ["-c", `Set :${key} ${value}`, plist]);
}
execFileSync("/usr/bin/codesign", ["--force", "--deep", "--sign", "-", target], { stdio: "inherit" });
execFileSync("/usr/bin/codesign", ["--verify", "--deep", "--strict", target], { stdio: "inherit" });
fs.writeFileSync(path.join(output, "latest-build.json"), JSON.stringify({ path: target, architecture: process.arch,
  signing: "ad-hoc-local-only", notarized: false, requires: ["uv", "Python dependencies on first launch", "Ollama or configured cloud provider"] }, null, 2));
console.log(target);
