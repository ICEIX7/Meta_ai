const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const { isBackendTarget, backendHeaders, compatibleBackendBuild } = require("./backend-connection");

test('desktop refuses old or cloud-capable backends even if their protocol matches',()=>{
 assert.equal(compatibleBackendBuild({protocol:'current',local_models_only:true},'current'),true);
 for(const payload of [null,{}, {protocol:'old',local_models_only:true}, {protocol:'current'},
   {protocol:'current',local_models_only:false}, {protocol:'current',local_models_only:'true'}]){
  assert.equal(compatibleBackendBuild(payload,'current'),false);
 }
});

test('reuse requires both local text profiles to match the requested primary model',()=>{
 const payload={protocol:'v63',local_models_only:true,local_text_models:{fast:'qwen3:8b',smart:'qwen3:8b'}};
 assert.equal(compatibleBackendBuild(payload,'v63',false,'qwen3:8b'),true);
 for(const models of [undefined,{fast:'qwen2.5:3b',smart:'qwen3:8b'},{fast:'qwen3:8b',smart:'qwen2.5:3b'}]){
  assert.equal(compatibleBackendBuild({...payload,local_text_models:models},'v63',false,'qwen3:8b'),false);
 }
});

test("backend pairing credentials are limited to the exact loopback origin", () => {
  const base = "http://127.0.0.1:8000";
  assert.equal(isBackendTarget(`${base}/approvals`, base), true);
  for (const url of ["http://127.0.0.1:8001/", "http://127.0.0.1.evil.example:8000/", "https://evil.example/", "file:///tmp/token"]) {
    assert.equal(isBackendTarget(url, base), false);
    assert.deepEqual(backendHeaders(url, base, "/nonexistent", { Accept: "json" }), { Accept: "json" });
  }
});

test("local calls receive a token without exposing its value to unrelated requests", () => {
  const directory = fs.mkdtempSync(path.join(os.tmpdir(), "niva-pairing-"));
  const tokenPath = path.join(directory, "api-token");
  try {
    fs.writeFileSync(tokenPath, "test-token", { mode: 0o600 });
    const headers = backendHeaders("http://localhost:8000/runtime/models", "http://localhost:8000", tokenPath);
    assert.equal(headers["X-NIVA-API-Token"], process.env.NIVA_API_TOKEN || "test-token");
  } finally { fs.rmSync(directory, { recursive: true, force: true }); }
});
