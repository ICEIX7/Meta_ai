const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const test = require("node:test");

const { resolveBackendDirectory } = require("./packaged-runtime");

function createReleaseFixture() {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "niva-runtime-"));
  const resources = path.join(root, "Resources");
  const userData = path.join(root, "user-data");
  const projectRoot = path.join(root, "project");
  const backend = path.join(resources, "backend");
  fs.mkdirSync(path.join(backend, "app"), { recursive: true });
  fs.writeFileSync(path.join(backend, "pyproject.toml"), "[project]\nname='niva-test'\n");
  fs.writeFileSync(path.join(backend, "uv.lock"), "");
  fs.writeFileSync(path.join(backend, "README.md"), "test");
  return { root, resources, userData, projectRoot };
}

test("uses bundled release backend even when Electron reports development mode", () => {
  const fixture = createReleaseFixture();
  try {
    const result = resolveBackendDirectory({
      ...fixture,
      isPackaged: false,
      hasSingleInstanceLock: true,
    });
    assert.equal(result, path.join(fixture.userData, "runtime", "backend"));
    assert.equal(fs.existsSync(path.join(result, "pyproject.toml")), true);
  } finally {
    fs.rmSync(fixture.root, { recursive: true, force: true });
  }
});

test("keeps the source backend for an ordinary development run", () => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "niva-runtime-dev-"));
  try {
    const result = resolveBackendDirectory({
      resources: path.join(root, "electron-resources"),
      userData: path.join(root, "user-data"),
      projectRoot: path.join(root, "project"),
      isPackaged: false,
      hasSingleInstanceLock: true,
    });
    assert.equal(result, path.join(root, "project", "backend"));
  } finally {
    fs.rmSync(root, { recursive: true, force: true });
  }
});
