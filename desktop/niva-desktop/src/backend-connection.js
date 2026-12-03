const fs = require("node:fs");

function isBackendTarget(target, backend) {
  try {
    const url = new URL(target);
    return url.origin === new URL(backend).origin && url.protocol === "http:" &&
      ["127.0.0.1", "localhost", "[::1]"].includes(url.hostname);
  } catch { return false; }
}

function backendHeaders(target, backend, tokenPath, headers = {}) {
  if (!isBackendTarget(target, backend)) return headers;
  let token = process.env.NIVA_API_TOKEN || "";
  if (!token) {
    try { token = fs.readFileSync(tokenPath, "utf8").trim(); } catch { return headers; }
  }
  return { ...headers, "X-NIVA-API-Token": token };
}

function compatibleBackendBuild(payload, protocol, cloudTextEnabled=false, primaryLocalModel, cloudProvider) {
  const modelsMatch = !primaryLocalModel || ['fast', 'smart'].every(
    profile => payload?.local_text_models?.[profile] === primaryLocalModel);
  const providerMatches = !cloudTextEnabled || !cloudProvider || payload?.cloud_text_provider === cloudProvider;
  return providerMatches && modelsMatch && payload?.protocol === protocol && (cloudTextEnabled
    ? payload.local_models_only===false&&payload.desktop_cloud_text_only===true&&payload.voice_local_only===true
    : payload.local_models_only===true);
}

module.exports = { isBackendTarget, backendHeaders, compatibleBackendBuild };
