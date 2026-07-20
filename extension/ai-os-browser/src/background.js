const DEFAULT_BACKEND_URL = "http://127.0.0.1:8000";
const DEFAULT_LOCAL_PREFS = {
  hideLauncherWhenOpen: true,
  voiceReplies: true,
};

chrome.runtime.onInstalled.addListener(async () => {
  const existing = await chrome.storage.sync.get(["backendUrl"]);
  if (!existing.backendUrl) {
    await chrome.storage.sync.set({
      backendUrl: DEFAULT_BACKEND_URL,
    });
  }
});

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (message?.type === "AI_OS_RUN_COMMAND") {
    runCommand(message.payload, sender)
      .then((result) => {
        sendResponse({
          ok: true,
          result,
        });
      })
      .catch((error) => {
        sendResponse({
          ok: false,
          error: error instanceof Error ? error.message : "Unknown error",
        });
      });

    return true;
  }

  if (message?.type === "AI_OS_GET_SETTINGS") {
    getSettings().then(sendResponse);
    return true;
  }

  if (message?.type === "AI_OS_SET_SETTINGS") {
    setSettings(message.payload).then(sendResponse);
    return true;
  }

  if (message?.type === "AI_OS_PING") {
    pingBackend().then(sendResponse);
    return true;
  }

  if (message?.type === "AI_OS_GET_LOCAL_PREFS") {
    getLocalPrefs().then(sendResponse);
    return true;
  }

  if (message?.type === "AI_OS_SET_LOCAL_PREFS") {
    setLocalPrefs(message.payload).then(sendResponse);
    return true;
  }

  if (message?.type === "AI_OS_GET_MODELS") {
    getRuntimeModels().then(sendResponse);
    return true;
  }

  if (message?.type === "AI_OS_GET_MODEL_HEALTH") {
    getModelHealth().then(sendResponse);
    return true;
  }

  if (message?.type === "AI_OS_ANALYZE_VISION") {
    analyzeVision(message.payload)
      .then(sendResponse)
      .catch((error) => {
        sendResponse({
          ok: false,
          error: error instanceof Error ? error.message : "Vision analysis failed",
        });
      });
    return true;
  }

  if (message?.type === "AI_OS_SELECT_PROFILE") {
    selectRuntimeProfile(message.payload)
      .then(sendResponse)
      .catch((error) => {
        sendResponse({
          ok: false,
          error: error instanceof Error ? error.message : "Profile switch failed",
        });
      });
    return true;
  }

  if (message?.type === "AI_OS_SELECT_MODEL") {
    selectRuntimeModel(message.payload)
      .then(sendResponse)
      .catch((error) => {
        sendResponse({
          ok: false,
          error: error instanceof Error ? error.message : "Model switch failed",
        });
      });
    return true;
  }

  return false;
});

async function getSettings() {
  const { backendUrl } = await chrome.storage.sync.get(["backendUrl"]);
  return {
    ok: true,
    backendUrl: backendUrl || DEFAULT_BACKEND_URL,
  };
}

async function setSettings(payload) {
  const backendUrl = String(payload?.backendUrl || DEFAULT_BACKEND_URL).trim();
  await chrome.storage.sync.set({
    backendUrl,
  });
  return {
    ok: true,
    backendUrl,
  };
}

async function pingBackend() {
  const { backendUrl } = await chrome.storage.sync.get(["backendUrl"]);
  const baseUrl = backendUrl || DEFAULT_BACKEND_URL;

  try {
    const response = await fetch(`${baseUrl.replace(/\/$/, "")}/health`, {
      method: "GET",
    });
    return {
      ok: response.ok,
      status: response.ok ? "online" : `HTTP ${response.status}`,
    };
  } catch (error) {
    return {
      ok: false,
      status: error instanceof Error ? error.message : "offline",
    };
  }
}

async function getLocalPrefs() {
  const stored = await chrome.storage.local.get(["nivaPrefs"]);
  return {
    ok: true,
    prefs: {
      ...DEFAULT_LOCAL_PREFS,
      ...(stored.nivaPrefs || {}),
    },
  };
}

async function setLocalPrefs(payload) {
  const stored = await chrome.storage.local.get(["nivaPrefs"]);
  const prefs = {
    ...DEFAULT_LOCAL_PREFS,
    ...(stored.nivaPrefs || {}),
    hideLauncherWhenOpen: Boolean(payload?.hideLauncherWhenOpen),
    voiceReplies: payload?.voiceReplies === undefined
      ? Boolean((stored.nivaPrefs || {}).voiceReplies ?? DEFAULT_LOCAL_PREFS.voiceReplies)
      : Boolean(payload.voiceReplies),
  };
  await chrome.storage.local.set({
    nivaPrefs: prefs,
  });
  return {
    ok: true,
    prefs,
  };
}

async function getRuntimeModels() {
  const { backendUrl } = await chrome.storage.sync.get(["backendUrl"]);
  const baseUrl = backendUrl || DEFAULT_BACKEND_URL;

  try {
    const response = await fetch(`${baseUrl.replace(/\/$/, "")}/runtime/models`, {
      method: "GET",
    });

    if (!response.ok) {
      return {
        ok: false,
        status: `HTTP ${response.status}`,
      };
    }

    const body = await response.json();
    return {
      ok: true,
      current: body.current,
      models: body.models || [],
      active_profile: body.active_profile,
      profiles: body.profiles || [],
    };
  } catch (error) {
    return {
      ok: false,
      status: error instanceof Error ? error.message : "offline",
    };
  }
}

async function getModelHealth() {
  const { backendUrl } = await chrome.storage.sync.get(["backendUrl"]);
  const baseUrl = backendUrl || DEFAULT_BACKEND_URL;

  try {
    const response = await fetch(`${baseUrl.replace(/\/$/, "")}/runtime/models/health`, {
      method: "GET",
    });

    if (!response.ok) {
      return {
        ok: false,
        status: `HTTP ${response.status}`,
      };
    }

    return {
      ok: true,
      health: await response.json(),
    };
  } catch (error) {
    return {
      ok: false,
      status: error instanceof Error ? error.message : "offline",
    };
  }
}

async function analyzeVision(payload) {
  const { backendUrl } = await chrome.storage.sync.get(["backendUrl"]);
  const baseUrl = backendUrl || DEFAULT_BACKEND_URL;
  const imageData = String(payload?.imageData || "").trim();

  if (!imageData) {
    throw new Error("Image data is required");
  }

  const response = await fetch(`${baseUrl.replace(/\/$/, "")}/runtime/vision/analyze`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      image_data: imageData,
      gesture_hint: payload?.gestureHint || null,
      source: "browser-extension-upload",
    }),
  });

  if (!response.ok) {
    throw new Error(`Vision backend returned ${response.status}`);
  }

  return {
    ok: true,
    result: await response.json(),
  };
}

async function selectRuntimeProfile(payload) {
  const { backendUrl } = await chrome.storage.sync.get(["backendUrl"]);
  const baseUrl = backendUrl || DEFAULT_BACKEND_URL;
  const profile = String(payload?.profile || "").trim();

  if (!profile) {
    throw new Error("Runtime profile is required");
  }

  const response = await fetch(`${baseUrl.replace(/\/$/, "")}/runtime/models/profile`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      profile,
    }),
  });

  if (!response.ok) {
    throw new Error(`NIVA backend returned ${response.status}`);
  }

  const body = await response.json();
  return {
    ok: true,
    current: body.current,
    models: body.models || [],
    active_profile: body.active_profile,
    profiles: body.profiles || [],
  };
}

async function selectRuntimeModel(payload) {
  const { backendUrl } = await chrome.storage.sync.get(["backendUrl"]);
  const baseUrl = backendUrl || DEFAULT_BACKEND_URL;
  const provider = String(payload?.provider || "").trim();
  const model = String(payload?.model || "").trim();

  if (!provider) {
    throw new Error("Model provider is required");
  }

  const response = await fetch(`${baseUrl.replace(/\/$/, "")}/runtime/models/select`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      provider,
      model: model || undefined,
    }),
  });

  if (!response.ok) {
    throw new Error(`NIVA backend returned ${response.status}`);
  }

  const body = await response.json();
  return {
    ok: true,
    current: body.current,
    models: body.models || [],
    active_profile: body.active_profile,
    profiles: body.profiles || [],
  };
}

async function runCommand(payload, sender) {
  const { backendUrl } = await chrome.storage.sync.get(["backendUrl"]);
  const baseUrl = backendUrl || DEFAULT_BACKEND_URL;
  const context = normalizeContext(payload?.context, sender);
  const command = payload?.command || "";

  const response = await fetch(`${baseUrl.replace(/\/$/, "")}/os/run`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      command,
      checkpoint: Boolean(payload?.checkpoint),
      context: {
        ...context,
        history: Array.isArray(payload?.history) ? payload.history.slice(-8) : [],
      },
      source: "browser-extension",
    }),
  });

  if (!response.ok) {
    throw new Error(`NIVA backend returned ${response.status}`);
  }

  const body = await response.json();

  return {
    command: payload?.command || "",
    ok: body.ok !== false,
    response: body.response,
    actions: body.actions || [],
    intent: body.intent || null,
    context,
  };
}

function normalizeContext(context, sender) {
  return {
    title: context?.title || sender?.tab?.title || "",
    url: context?.url || sender?.tab?.url || "",
    selection: context?.selection || "",
    pageText: context?.pageText || "",
    interactiveElements: Array.isArray(context?.interactiveElements)
      ? context.interactiveElements.slice(0, 60)
      : [],
    inputs: Array.isArray(context?.inputs) ? context.inputs.slice(0, 40) : [],
  };
}
