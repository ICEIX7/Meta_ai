const ROOT_ID = "ai-os-web-assistant-root";
const MAX_PAGE_TEXT = 1800;
const MAX_SELECTION_TEXT = 800;
const MAX_UPLOAD_ATTACHMENTS = 12;
const MAX_UPLOAD_TEXT_BYTES = 700_000;
const MAX_UPLOAD_TEXT_CHARS = 12_000;
const MAX_UPLOAD_IMAGE_BYTES = 2_500_000;
const CHAT_SESSIONS_KEY = "nivaChatSessions";
const ACTIVE_CHAT_KEY = "nivaActiveChatId";
const POSITION_KEY = "nivaAssistantPosition";
const MUSIC_AUTOPLAY_KEY = "nivaPendingMusicAutoplay";
const MUSIC_PLAYBACK_KEY = "nivaPendingMusicPlayback";
const SEARCH_RESULT_AUTORUN_KEY = "nivaPendingSearchResultAutorun";
const ASSISTANT_FOLLOW_KEY = "nivaPendingAssistantFollow";
const DEFAULT_CHAT_TITLE = "New chat";
const DEFAULT_SYSTEM_MESSAGE = "NIVA พร้อมช่วยบนหน้านี้แล้ว สั่งงานได้เลย";
const CHAT_STATE_BY_CONTAINER = new WeakMap();
const ACTION_TYPES = new Set([
  "navigate_to_url",
  "click_text",
  "click_selector",
  "fill",
  "press",
  "scroll",
  "extract_page",
  "open_tab",
  "close_tab",
  "switch_tab",
  "reload_tab",
  "media_play",
  "media_pause",
  "media_mute",
  "media_unmute",
  "media_volume",
  "media_seek",
]);
const DEFAULT_LOCAL_PREFS = {
  hideLauncherWhenOpen: true,
  voiceReplies: true,
};
const MODEL_VERSION_PRESETS = {
  ollama: [
    "qwen2.5:3b",
    "qwen3:8b",
    "llava",
    "moondream",
    "minicpm-v",
    "qwen2.5vl:7b",
  ],
  openai: [
    "gpt-5",
    "gpt-5-mini",
    "gpt-4.1",
    "gpt-4.1-mini",
    "gpt-4o",
    "gpt-4o-mini",
  ],
  gemini: [
    "gemini-2.5-flash",
    "gemini-2.5-pro",
    "gemini-2.5-flash-lite",
    "gemini-2.0-flash",
    "gemini-2.0-flash-lite",
    "gemini-1.5-pro",
    "gemini-1.5-flash",
  ],
  typhoon: [
    "typhoon-v2.1-12b-instruct",
    "typhoon-v2-8b-instruct",
    "typhoon-v1.5x-70b-instruct",
    "typhoon-v1.5-8b-instruct",
  ],
  compatible: [
    "openai/gpt-oss-20b",
    "anthropic/claude-sonnet-4",
    "google/gemini-2.5-pro",
    "meta-llama/llama-3.3-70b-instruct",
  ],
};
const NIVA_MARK = `
  <svg aria-hidden="true" fill="none" viewBox="0 0 48 48" xmlns="http://www.w3.org/2000/svg">
    <rect fill="#17834f" height="44" rx="14" width="44" x="2" y="2"></rect>
    <path d="M31.8 10.8c.9-.2 1.8.5 1.7 1.4-.4 7.9-3.1 14.4-8 19.4-3.5 3.5-8 5.3-13.6 5.4-.9 0-1.5-.8-1.2-1.7 1.7-5.3 4.4-10 8.1-13.9 3.6-3.9 7.9-7.4 13-10.6Z" fill="#fff"></path>
    <path d="M16 32c3.8-4.2 8.2-7.9 13.2-11.1" stroke="#17834f" stroke-linecap="round" stroke-width="3"></path>
    <circle cx="34" cy="34" fill="#dcfce7" r="4"></circle>
  </svg>
`;

startBackgroundAutomation();

function startBackgroundAutomation() {
  runPendingMusicAutoplay(null);
  runPendingYouTubePlayback(null);
  runMarkedSearchResultAutorun();
  window.addEventListener("load", () => runPendingMusicAutoplay(null), { once: true });
  window.setTimeout(() => runPendingMusicAutoplay(null), 2_000);
  window.setTimeout(runMarkedSearchResultAutorun, 1_400);
  installYouTubeAutoplayWatcher(null);
  installSearchResultAutorunWatcher(null);
}

async function runMarkedSearchResultAutorun() {
  const marker = new URLSearchParams(location.hash.slice(1)).get("niva_open_first") === "1";
  if (!marker) return;
  const target = await waitForFirstSearchResult();
  if (!target) return;
  history.replaceState(null, "", `${location.pathname}${location.search}`);
  activateElement(target);
}

function injectAssistant() {
  const root = document.createElement("div");
  root.id = ROOT_ID;
  root.innerHTML = `
    <button class="aios-launcher" type="button" title="NIVA Assistant" aria-label="Open NIVA Assistant">
      <span class="aios-launcher-avatar" aria-hidden="true">
        <span class="aios-launcher-antenna"></span>
        <span class="aios-launcher-head">
          <i class="aios-launcher-eye aios-launcher-eye-left"></i>
          <i class="aios-launcher-eye aios-launcher-eye-right"></i>
          <b class="aios-launcher-mouth"></b>
          <em class="aios-launcher-cheek"></em>
        </span>
        <span class="aios-launcher-body">
          <i></i>
          <i></i>
        </span>
      </span>
    </button>
    <section class="aios-panel" aria-label="NIVA Assistant">
      <div class="aios-aura" aria-hidden="true"></div>
      <header class="aios-header">
        <div class="aios-brand">
          ${NIVA_MARK}
          <div>
            <strong>NIVA</strong>
            <span>Browser command layer</span>
          </div>
        </div>
        <div class="aios-live-pill">
          <span class="aios-live-dot"></span>
          <span class="aios-status">Checking backend...</span>
        </div>
        <div class="aios-header-actions">
          <button class="aios-collapse" type="button" aria-label="Collapse NIVA Assistant" title="Collapse NIVA">▾</button>
          <button class="aios-settings-button" type="button" aria-label="Open NIVA settings">⚙</button>
          <button class="aios-close" type="button" aria-label="Close NIVA Assistant">×</button>
        </div>
      </header>
      <div class="aios-chatbar" aria-label="NIVA chat sessions">
        <select class="aios-chat-select" aria-label="Open chat history"></select>
        <input class="aios-chat-title-input" aria-label="Chat title" value="New chat" />
        <button class="aios-chat-new" type="button" aria-label="New chat">＋</button>
        <button class="aios-chat-save" type="button" aria-label="Save chat title">Save</button>
      </div>
      <section class="aios-orchestrator" aria-label="NIVA command intelligence">
        <div>
          <span class="aios-orchestrator-kicker">Active page intelligence</span>
          <strong>Ask, approve, run.</strong>
        </div>
        <div class="aios-orbit-stack" aria-hidden="true">
          <span></span>
          <span></span>
          <span></span>
        </div>
      </section>
      <section class="aios-settings-panel" aria-label="NIVA settings">
        <div class="aios-settings-heading">
          <div>
            <strong>Settings</strong>
            <span>เลือกโมเดล เชื่อม backend และตั้งค่าการตอบเสียง</span>
          </div>
          <button class="aios-settings-close" type="button">Done</button>
        </div>
        <label>
          Backend URL
          <input class="aios-backend-url" type="url" value="http://127.0.0.1:8000" />
        </label>
        <label>
          Runtime profile
          <select class="aios-profile-select">
            <option value="">Loading profiles...</option>
          </select>
        </label>
        <label>
          Model provider
          <select class="aios-model-select">
            <option value="">Loading models...</option>
          </select>
        </label>
        <div class="aios-model-health">Model health unavailable</div>
        <label class="aios-toggle-row">
          <input class="aios-hide-launcher" type="checkbox" />
          <span>Hide launcher while chat is open</span>
        </label>
        <label class="aios-toggle-row">
          <input class="aios-voice-replies" type="checkbox" checked />
          <span>Speak AI replies</span>
        </label>
        <div class="aios-camera-panel">
          <div>
            <strong>Camera access</strong>
            <span class="aios-camera-status">Camera off</span>
          </div>
          <button class="aios-camera-button" type="button">Enable camera</button>
          <video class="aios-camera-preview" muted playsinline></video>
        </div>
        <div class="aios-settings-actions">
          <button class="aios-save-settings" type="button">Save</button>
          <button class="aios-ping" type="button">Ping</button>
        </div>
      </section>
      <div class="aios-messages" role="log" aria-live="polite">
        <div class="aios-mascot-row" aria-hidden="true">
          <div class="aios-mascot">
            <span class="aios-mascot-face">
              <i class="aios-mascot-hair"></i>
              <i class="aios-mascot-eye aios-left-eye"></i>
              <i class="aios-mascot-eye aios-right-eye"></i>
              <b class="aios-mascot-mouth"></b>
              <em class="aios-mascot-cheek"></em>
            </span>
            <span class="aios-mascot-body"></span>
          </div>
          <div class="aios-mascot-bubble">นีว่าพร้อมแล้วค่ะ</div>
        </div>
        <div class="aios-message aios-system">NIVA พร้อมช่วยบนหน้านี้แล้ว สั่งงานได้เลย</div>
      </div>
      <form class="aios-form">
        <input class="aios-file-input" type="file" multiple hidden />
        <input class="aios-image-input" type="file" accept="image/*" multiple hidden />
        <input class="aios-folder-input" type="file" multiple webkitdirectory directory hidden />
        <div class="aios-input-shell">
          <textarea class="aios-input" rows="2" placeholder="พิมพ์คำสั่ง หรือถามนีว่า..."></textarea>
        </div>
        <div class="aios-attachments" aria-live="polite"></div>
        <div class="aios-form-footer">
          <label class="aios-check">
            <input class="aios-checkpoint" type="checkbox" checked />
            <span>Checkpoint approval</span>
          </label>
          <div class="aios-command-actions">
            <div class="aios-upload-control">
              <button class="aios-upload-toggle" type="button" aria-label="Attach files">+</button>
              <div class="aios-upload-menu" role="menu">
                <button type="button" data-upload-kind="file">Files</button>
                <button type="button" data-upload-kind="image">Images</button>
                <button type="button" data-upload-kind="folder">Folder</button>
              </div>
            </div>
            <button class="aios-voice" type="button" aria-label="Speak to NIVA">Voice</button>
            <button class="aios-send" type="submit">Send <span>↗</span></button>
          </div>
        </div>
      </form>
    </section>
  `;

  document.documentElement.appendChild(root);

  const launcher = root.querySelector(".aios-launcher");
  const panel = root.querySelector(".aios-panel");
  const close = root.querySelector(".aios-close");
  const collapse = root.querySelector(".aios-collapse");
  const chatSelect = root.querySelector(".aios-chat-select");
  const chatTitleInput = root.querySelector(".aios-chat-title-input");
  const chatNewButton = root.querySelector(".aios-chat-new");
  const chatSaveButton = root.querySelector(".aios-chat-save");
  const settingsButton = root.querySelector(".aios-settings-button");
  const settingsPanel = root.querySelector(".aios-settings-panel");
  const settingsClose = root.querySelector(".aios-settings-close");
  const backendUrlInput = root.querySelector(".aios-backend-url");
  const modelSelect = root.querySelector(".aios-model-select");
  const profileSelect = root.querySelector(".aios-profile-select");
  const modelHealth = root.querySelector(".aios-model-health");
  const hideLauncherInput = root.querySelector(".aios-hide-launcher");
  const voiceRepliesInput = root.querySelector(".aios-voice-replies");
  const cameraButton = root.querySelector(".aios-camera-button");
  const cameraStatus = root.querySelector(".aios-camera-status");
  const cameraPreview = root.querySelector(".aios-camera-preview");
  const saveSettings = root.querySelector(".aios-save-settings");
  const pingButton = root.querySelector(".aios-ping");
  const status = root.querySelector(".aios-status");
  const form = root.querySelector(".aios-form");
  const input = root.querySelector(".aios-input");
  const inputShell = root.querySelector(".aios-input-shell");
  const fileInput = root.querySelector(".aios-file-input");
  const imageInput = root.querySelector(".aios-image-input");
  const folderInput = root.querySelector(".aios-folder-input");
  const uploadToggle = root.querySelector(".aios-upload-toggle");
  const uploadMenu = root.querySelector(".aios-upload-menu");
  const attachmentList = root.querySelector(".aios-attachments");
  const voiceButton = root.querySelector(".aios-voice");
  const checkpoint = root.querySelector(".aios-checkpoint");
  const messages = root.querySelector(".aios-messages");
  let cameraStream = null;
  let recognition = null;
  let listening = false;
  let voiceShouldSubmit = false;
  let voiceStoppedManually = false;
  let voiceSubmitTimer = null;
  let attachments = [];
  let dragState = null;
  let suppressLauncherClick = false;

  function setAssistantPosition(targetRoot, left, top) {
    targetRoot.style.left = `${Math.round(left)}px`;
    targetRoot.style.top = `${Math.round(top)}px`;
    targetRoot.style.right = "auto";
    targetRoot.style.bottom = "auto";
  }

  function saveAssistantPosition(left, top) {
    try {
      localStorage.setItem(
        POSITION_KEY,
        JSON.stringify({
          left: Math.round(left),
          top: Math.round(top),
        }),
      );
    } catch {
      // Position memory is a convenience only. Ignore storage failures.
    }
  }

  function clampAssistantCoordinates(left, top, targetRoot, targetPanel) {
    const margin = 8;
    const rootRect = targetRoot.getBoundingClientRect();
    const panelIsVisible =
      targetPanel.classList.contains("aios-open") &&
      !targetPanel.classList.contains("aios-collapsed");
    const panelWidth = panelIsVisible ? targetPanel.offsetWidth || 390 : rootRect.width;
    const panelHeight = panelIsVisible ? targetPanel.offsetHeight || 520 : rootRect.height;
    const panelGap = 70;

    const minLeft = panelIsVisible ? panelWidth - rootRect.width + margin : margin;
    const minTop = panelIsVisible ? panelHeight + panelGap + margin : margin;
    const maxLeft = Math.max(minLeft, window.innerWidth - rootRect.width - margin);
    const maxTop = Math.max(minTop, window.innerHeight - rootRect.height - margin);

    return {
      left: Math.min(Math.max(left, minLeft), maxLeft),
      top: Math.min(Math.max(top, minTop), maxTop),
    };
  }

  function clampAssistantPosition(targetRoot, targetPanel) {
    const rect = targetRoot.getBoundingClientRect();
    const next = clampAssistantCoordinates(rect.left, rect.top, targetRoot, targetPanel);
    setAssistantPosition(targetRoot, next.left, next.top);
    saveAssistantPosition(next.left, next.top);
  }

  function restoreAssistantPosition(targetRoot) {
    try {
      const saved = JSON.parse(localStorage.getItem(POSITION_KEY) || "null");
      if (!saved || !Number.isFinite(saved.left) || !Number.isFinite(saved.top)) {
        return;
      }
      const next = clampAssistantCoordinates(saved.left, saved.top, targetRoot, panel);
      setAssistantPosition(targetRoot, next.left, next.top);
    } catch {
      // Keep the default bottom-right placement if saved data is invalid.
    }
  }

  function startAssistantDrag(event, targetRoot, targetPanel, source) {
    if (event.button !== 0) {
      return;
    }

    const rect = targetRoot.getBoundingClientRect();
    dragState = {
      source,
      startX: event.clientX,
      startY: event.clientY,
      originLeft: rect.left,
      originTop: rect.top,
      moved: false,
    };
    targetRoot.classList.add("aios-drag-ready");

    if (event.currentTarget?.setPointerCapture && event.pointerId != null) {
      try {
        event.currentTarget.setPointerCapture(event.pointerId);
      } catch {
        // Some pages detach nodes during pointer events. Drag still works via document listeners.
      }
    }
  }

  function closeAssistantPanel() {
    panel.classList.remove("aios-open");
    panel.classList.remove("aios-collapsed");
    setSettingsOpen(root, settingsPanel, false);
    uploadMenu.classList.remove("aios-upload-menu-open");
    collapse.textContent = "▾";
    collapse.setAttribute("aria-label", "Collapse NIVA Assistant");
    collapse.setAttribute("title", "Collapse NIVA");
    root.classList.remove("aios-panel-open");
    stopCamera(cameraStream, cameraPreview, cameraButton, cameraStatus);
    cameraStream = null;
  }

  function openAssistantPanel({ focusInput = true } = {}) {
    panel.classList.add("aios-open");
    panel.classList.remove("aios-collapsed");
    collapse.textContent = "▾";
    collapse.setAttribute("aria-label", "Collapse NIVA Assistant");
    collapse.setAttribute("title", "Collapse NIVA");
    root.classList.add("aios-panel-open");
    clampAssistantPosition(root, panel);
    if (focusInput) {
      input.focus();
    }
    refreshSettings(backendUrlInput, status, modelSelect, profileSelect, modelHealth);
  }

  removeLeakedInternalMessages(messages);
  initChatPersistence({
    messages,
    select: chatSelect,
    titleInput: chatTitleInput,
    newButton: chatNewButton,
    saveButton: chatSaveButton,
  });
  restoreAssistantPosition(root);
  runPendingMusicAutoplay(messages);
  runPendingYouTubePlayback(messages);
  window.addEventListener("load", () => runPendingMusicAutoplay(messages), { once: true });
  window.setTimeout(() => runPendingMusicAutoplay(messages), 2_000);
  installYouTubeAutoplayWatcher(messages);
  installSearchResultAutorunWatcher(messages);
  restorePendingAssistantFollow(openAssistantPanel, messages);

  launcher.addEventListener("click", () => {
    if (suppressLauncherClick) {
      suppressLauncherClick = false;
      return;
    }

    if (panel.classList.contains("aios-open")) {
      closeAssistantPanel();
      return;
    }

    openAssistantPanel();
  });

  collapse.addEventListener("click", () => {
    const collapsed = panel.classList.toggle("aios-collapsed");
    setSettingsOpen(root, settingsPanel, false);
    collapse.textContent = collapsed ? "▴" : "▾";
    collapse.setAttribute("aria-label", collapsed ? "Expand NIVA Assistant" : "Collapse NIVA Assistant");
    collapse.setAttribute("title", collapsed ? "Expand NIVA" : "Collapse NIVA");
    if (!collapsed) {
      input.focus();
    }
  });

  close.addEventListener("click", () => {
    closeAssistantPanel();
  });

  document.addEventListener("pointerdown", (event) => {
    if (!panel.classList.contains("aios-open")) {
      return;
    }

    if (root.contains(event.target)) {
      return;
    }

    closeAssistantPanel();
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && panel.classList.contains("aios-open")) {
      closeAssistantPanel();
    }
  });

  launcher.addEventListener("pointerdown", (event) => {
    startAssistantDrag(event, root, panel, "launcher");
  });

  panel.querySelector(".aios-header")?.addEventListener("pointerdown", (event) => {
    if (event.target.closest("button, input, select, textarea, a")) {
      return;
    }

    startAssistantDrag(event, root, panel, "panel");
  });

  document.addEventListener("pointermove", (event) => {
    if (!dragState) {
      return;
    }

    const movedX = event.clientX - dragState.startX;
    const movedY = event.clientY - dragState.startY;
    if (Math.abs(movedX) + Math.abs(movedY) > 5) {
      dragState.moved = true;
      root.classList.add("aios-dragging");
    }

    const next = clampAssistantCoordinates(
      dragState.originLeft + movedX,
      dragState.originTop + movedY,
      root,
      panel,
    );
    setAssistantPosition(root, next.left, next.top);
    event.preventDefault();
  });

  function finishAssistantDrag() {
    if (!dragState) {
      return;
    }

    root.classList.remove("aios-dragging");
    root.classList.remove("aios-drag-ready");
    const rect = root.getBoundingClientRect();
    saveAssistantPosition(rect.left, rect.top);
    suppressLauncherClick = dragState.source === "launcher" && dragState.moved;
    dragState = null;
  }

  document.addEventListener("pointerup", finishAssistantDrag);
  document.addEventListener("pointercancel", finishAssistantDrag);
  window.addEventListener("resize", () => {
    clampAssistantPosition(root, panel);
  });

  settingsButton.addEventListener("click", () => {
    const open = !settingsPanel.classList.contains("aios-settings-open");
    setSettingsOpen(root, settingsPanel, open);
    if (open) {
      refreshSettings(backendUrlInput, status, modelSelect, profileSelect, modelHealth);
    }
  });

  settingsClose.addEventListener("click", () => {
    setSettingsOpen(root, settingsPanel, false);
  });

  saveSettings.addEventListener("click", async () => {
    const response = await chrome.runtime.sendMessage({
      type: "AI_OS_SET_SETTINGS",
      payload: {
        backendUrl: backendUrlInput.value,
      },
    });
    appendMessage(messages, response?.ok ? "บันทึก backend URL แล้ว" : "บันทึก settings ไม่สำเร็จ", response?.ok ? "system" : "error");
    refreshBackendStatus(status);
  });

  pingButton.addEventListener("click", () => {
    refreshBackendStatus(status, messages);
  });

  modelSelect.addEventListener("change", async () => {
    if (!modelSelect.value) {
      return;
    }

    const selected = parseModelValue(modelSelect.value);
    if (!selected) {
      appendMessage(messages, "Model selection is invalid", "error");
      return;
    }

    try {
      const response = await chrome.runtime.sendMessage({
        type: "AI_OS_SELECT_MODEL",
        payload: {
          provider: selected.provider,
          model: selected.model,
        },
      });
      if (!response?.ok) {
        appendMessage(messages, response?.error || "เปลี่ยน model ไม่สำเร็จ", "error");
        return;
      }
      populateModelControls(modelSelect, profileSelect, response);
      appendMessage(messages, `เปลี่ยน model เป็น ${selected.provider} · ${selected.model} แล้ว`, "system");
      refreshModelHealth(modelHealth);
    } catch (error) {
      appendMessage(messages, error instanceof Error ? error.message : "Model switch failed", "error");
    }
  });

  profileSelect.addEventListener("change", async () => {
    if (!profileSelect.value) {
      return;
    }

    try {
      const response = await chrome.runtime.sendMessage({
        type: "AI_OS_SELECT_PROFILE",
        payload: {
          profile: profileSelect.value,
        },
      });
      if (!response?.ok) {
        appendMessage(messages, response?.error || "เปลี่ยน profile ไม่สำเร็จ", "error");
        return;
      }
      populateModelControls(modelSelect, profileSelect, response);
      appendMessage(messages, `เปลี่ยน runtime profile เป็น ${response.active_profile} แล้ว`, "system");
      refreshModelHealth(modelHealth);
    } catch (error) {
      appendMessage(messages, error instanceof Error ? error.message : "Profile switch failed", "error");
    }
  });

  hideLauncherInput.addEventListener("change", async () => {
    const prefs = {
      hideLauncherWhenOpen: hideLauncherInput.checked,
      voiceReplies: voiceRepliesInput.checked,
    };
    applyLocalPrefs(root, prefs);
    await chrome.runtime.sendMessage({
      type: "AI_OS_SET_LOCAL_PREFS",
      payload: prefs,
    });
  });

  voiceRepliesInput.addEventListener("change", async () => {
    if (!voiceRepliesInput.checked && "speechSynthesis" in window) {
      window.speechSynthesis.cancel();
      setPixelAvatarSpeaking(false);
    }

    await chrome.runtime.sendMessage({
      type: "AI_OS_SET_LOCAL_PREFS",
      payload: {
        hideLauncherWhenOpen: hideLauncherInput.checked,
        voiceReplies: voiceRepliesInput.checked,
      },
    });
  });

  cameraButton.addEventListener("click", async () => {
    if (cameraStream) {
      stopCamera(cameraStream, cameraPreview, cameraButton, cameraStatus);
      cameraStream = null;
      return;
    }

    try {
      if (!navigator.mediaDevices?.getUserMedia) {
        throw new Error("Camera is not available on this page or browser context.");
      }

      cameraStream = await navigator.mediaDevices.getUserMedia({
        video: true,
        audio: false,
      });
      cameraPreview.srcObject = cameraStream;
      cameraPreview.classList.add("aios-camera-preview-open");
      await cameraPreview.play();
      cameraButton.textContent = "Stop camera";
      cameraStatus.textContent = "Camera ready";
      appendMessage(messages, "เปิดกล้องแล้ว พร้อมต่อยอดเป็น gesture command ใน phase ถัดไป", "system");
    } catch (error) {
      cameraStatus.textContent = "Camera blocked";
      appendMessage(messages, error instanceof Error ? error.message : "Cannot access camera", "error");
    }
  });

  voiceButton.addEventListener("click", () => {
    if (listening && recognition) {
      voiceStoppedManually = true;
      voiceShouldSubmit = false;
      window.clearTimeout(voiceSubmitTimer);
      recognition.stop();
      return;
    }

    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) {
      appendMessage(messages, "เบราว์เซอร์นี้ยังไม่รองรับ voice recognition ใน popup", "error");
      return;
    }

    recognition = new SpeechRecognition();
    recognition.lang = "th-TH";
    recognition.interimResults = false;
    recognition.continuous = false;
    recognition.onstart = () => {
      listening = true;
      voiceStoppedManually = false;
      voiceShouldSubmit = false;
      voiceButton.classList.add("aios-voice-listening");
      voiceButton.textContent = "Listening";
    };
    recognition.onend = () => {
      listening = false;
      voiceButton.classList.remove("aios-voice-listening");
      voiceButton.textContent = "Voice";
      if (voiceStoppedManually) {
        voiceStoppedManually = false;
        voiceShouldSubmit = false;
        window.clearTimeout(voiceSubmitTimer);
        return;
      }
      if (voiceShouldSubmit && input.value.trim()) {
        voiceShouldSubmit = false;
        window.clearTimeout(voiceSubmitTimer);
        voiceSubmitTimer = window.setTimeout(() => form.requestSubmit(), 60);
      }
    };
    recognition.onerror = (event) => {
      appendMessage(messages, `Voice error: ${event.error || "unknown"}`, "error");
    };
    recognition.onresult = (event) => {
      const transcript = Array.from(event.results)
        .map((result) => result[0]?.transcript || "")
        .join(" ")
        .trim();
      input.value = transcript;
      input.focus();
      if (transcript && !voiceStoppedManually) {
        voiceShouldSubmit = true;
        window.clearTimeout(voiceSubmitTimer);
        voiceSubmitTimer = window.setTimeout(() => {
          if (voiceShouldSubmit && input.value.trim()) {
            voiceShouldSubmit = false;
            form.requestSubmit();
          }
        }, 250);
      }
    };
    recognition.start();
  });

  uploadToggle.addEventListener("click", () => {
    uploadMenu.classList.toggle("aios-upload-open");
  });

  uploadMenu.addEventListener("click", (event) => {
    const target = event.target instanceof Element ? event.target : null;
    const button = target?.closest("[data-upload-kind]");
    if (!button) {
      return;
    }

    uploadMenu.classList.remove("aios-upload-open");
    const kind = button.getAttribute("data-upload-kind");
    if (kind === "image") {
      imageInput.click();
    } else if (kind === "folder") {
      folderInput.click();
    } else {
      fileInput.click();
    }
  });

  document.addEventListener("click", (event) => {
    if (!root.contains(event.target)) {
      uploadMenu.classList.remove("aios-upload-open");
    }
  });

  const handleFiles = async (files, kind) => {
    const incoming = Array.from(files || []);
    if (incoming.length === 0) {
      return;
    }

    const slots = Math.max(0, MAX_UPLOAD_ATTACHMENTS - attachments.length);
    const selected = incoming.slice(0, slots);
    const skipped = incoming.length - selected.length;
    const pending = appendPendingMessage(messages, "Reading uploads", `${selected.length} file(s)`);

    try {
      const next = [];
      for (const file of selected) {
        next.push(await readAttachment(file, kind));
      }
      attachments = [...attachments, ...next];
      rerenderAttachments();
      if (skipped > 0) {
        appendMessage(messages, `แนบได้สูงสุด ${MAX_UPLOAD_ATTACHMENTS} รายการ เลยข้ามไป ${skipped} รายการ`, "system");
      }
    } catch (error) {
      appendMessage(messages, error instanceof Error ? error.message : "อ่านไฟล์ไม่สำเร็จ", "error");
    } finally {
      pending.remove();
      fileInput.value = "";
      imageInput.value = "";
      folderInput.value = "";
    }
  };

  const rerenderAttachments = () => {
    renderAttachments(attachmentList, attachments, (id) => {
      attachments = attachments.filter((item) => item.id !== id);
      rerenderAttachments();
    });
  };

  fileInput.addEventListener("change", () => handleFiles(fileInput.files, "file"));
  imageInput.addEventListener("change", () => handleFiles(imageInput.files, "image"));
  folderInput.addEventListener("change", () => handleFiles(folderInput.files, "folder"));

  inputShell.addEventListener("click", () => {
    input.focus();
  });

  input.addEventListener("keydown", (event) => {
    if (event.key !== "Enter" || event.shiftKey || event.isComposing) {
      return;
    }

    event.preventDefault();
    removeLeakedInternalMessages(messages);
    form.requestSubmit();
  });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const command = input.value.trim();
    if (!command && attachments.length === 0) {
      return;
    }

    input.value = "";
    const selectedAttachments = attachments;
    attachments = [];
    rerenderAttachments();
    appendMessage(messages, buildUserMessagePreview(command || "วิเคราะห์ไฟล์ที่แนบ", selectedAttachments), "user");

    const localActions = selectedAttachments.length === 0 ? parseLocalActions(command) : [];
    if (localActions.length > 0) {
      const searchChoice = localActions.find((action) => action.type === "choose_search_platform");
      if (searchChoice) {
        appendSearchChoice(messages, searchChoice);
        return;
      }

      const canAutoRun = localActions.every((action) => action.type === "navigate_to_url" || action.autoRun === true);
      if (canAutoRun) {
        appendMessage(messages, formatPlannedNavigation(localActions), "assistant");
        persistContainerMessagesNow(messages);
        const timeline = appendExecutionTimeline(messages, localActions);
        try {
          const results = await executeActions(localActions, timeline);
          const reply = formatActionResults(results);
          appendMessage(messages, reply, "assistant");
          speakReply(reply, voiceRepliesInput.checked);
        } catch (error) {
          markTimelineFailed(timeline, error instanceof Error ? error.message : "Web navigation failed");
          appendMessage(messages, error instanceof Error ? error.message : "Web navigation failed", "error");
        }
        return;
      }
      appendApproval(messages, localActions);
      return;
    }

    const pending = appendPendingMessage(messages, selectedAttachments.length > 0 ? "Analyzing uploads" : "Reading page context", "Composing response");

    try {
      const pageContext = collectPageContext();
      const localPageAnalysis = selectedAttachments.length === 0 && isPageAnalysisCommand(command)
        ? formatLocalPageAnalysis(pageContext)
        : "";
      if (localPageAnalysis) {
        pending.remove();
        appendMessage(messages, localPageAnalysis, "assistant");
        speakReply(localPageAnalysis, voiceRepliesInput.checked);
        return;
      }

      const casualReply = selectedAttachments.length === 0 ? getLocalSmallTalkReply(command) : "";
      if (casualReply) {
        pending.remove();
        appendMessage(messages, casualReply, "assistant");
        speakReply(casualReply, voiceRepliesInput.checked);
        return;
      }

      const inferredBeforeLlm = selectedAttachments.length === 0 ? inferPageActionsFromCommand(command, pageContext) : [];
      if (inferredBeforeLlm.length > 0) {
        pending.remove();
        appendMessage(messages, "นีว่าเจอ action ที่ตรงกับหน้าปัจจุบันแล้ว ตรวจสอบก่อนให้รันค่ะ", "assistant");
        appendApproval(messages, inferredBeforeLlm);
        return;
      }

      const commandWithAttachments = await buildCommandWithAttachments(command || "วิเคราะห์ไฟล์ที่แนบ", selectedAttachments);
      const useAutomationPrompt = selectedAttachments.length === 0 && shouldUseWebAutomation(command);
      const commandForBackend = useAutomationPrompt
        ? buildWebAutomationCommand(commandWithAttachments, pageContext)
        : commandWithAttachments;
      const response = await chrome.runtime.sendMessage({
        type: "AI_OS_RUN_COMMAND",
        payload: {
          command: commandForBackend,
          checkpoint: checkpoint.checked,
          context: pageContext,
          history: collectConversationHistory(messages),
        },
      });

      pending.remove();

      if (!response?.ok) {
        if (localPageAnalysis) {
          appendMessage(messages, localPageAnalysis, "assistant");
          speakReply(localPageAnalysis, voiceRepliesInput.checked);
          return;
        }
        appendMessage(messages, response?.error || "NIVA backend error", "error");
        return;
      }

      if (response.result?.ok === false) {
        const fallbackActions = inferPageActionsFromCommand(command, pageContext);
        if (fallbackActions.length > 0) {
          appendMessage(messages, "backend ยังทำคำสั่งนี้ไม่สำเร็จ แต่นีว่าเจอปุ่ม/ลิงก์บนหน้าปัจจุบันแล้ว ตรวจสอบก่อนให้กดค่ะ", "assistant");
          appendApproval(messages, fallbackActions);
          return;
        }

        if (localPageAnalysis) {
          appendMessage(messages, localPageAnalysis, "assistant");
          speakReply(localPageAnalysis, voiceRepliesInput.checked);
          return;
        }

        appendMessage(messages, formatAIOSResult(response.result), "error");
        return;
      }

      const actions = useAutomationPrompt ? parseAIOSActions(response.result) : [];
      const safeActions = filterActionsForCommand(actions, command, pageContext);
      if (safeActions.length > 0) {
        appendMessage(messages, `นีว่าเตรียม action บนหน้านี้ ${safeActions.length} รายการ ตรวจดูก่อนให้รันค่ะ`, "assistant");
        appendApproval(messages, safeActions, command);
      } else if (actions.length > 0) {
        appendMessage(
          messages,
          "นีว่ายังไม่มั่นใจว่า action ที่โมเดลเลือกตรงกับคำสั่ง เพราะ selector คลุมเครือเกินไป ลองสั่งให้ชัดขึ้น เช่น `กดปุ่ม Try NIVA` หรือ `เข้าหน้า Roadmap` ค่ะ",
          "assistant",
        );
      } else {
        const inferredActions = inferPageActionsFromCommand(command, pageContext);
        if (inferredActions.length > 0) {
          appendMessage(messages, "นีว่าเจอปุ่ม/ลิงก์ที่น่าจะตรงกับคำสั่งบนหน้านี้แล้ว ตรวจสอบก่อนให้กดค่ะ", "assistant");
          appendApproval(messages, inferredActions);
          return;
        }
        const reply = formatAIOSResult(response.result);
        appendMessage(messages, reply, "assistant");
        speakReply(reply, voiceRepliesInput.checked);
      }
    } catch (error) {
      pending.remove();
      appendMessage(
        messages,
        error instanceof Error ? error.message : "Cannot connect to NIVA extension bridge",
        "error",
      );
    }
  });

  loadLocalPrefs(root, hideLauncherInput, voiceRepliesInput);
  refreshSettings(backendUrlInput, status, modelSelect, profileSelect, modelHealth);
}

function speakReply(text, enabled) {
  if (!enabled || !("speechSynthesis" in window)) {
    return;
  }

  const cleanText = humanizeSpeechText(text).slice(0, 1100);

  if (!cleanText.trim()) {
    return;
  }

  window.speechSynthesis.cancel();
  const lang = /[\u0E00-\u0E7F]/.test(cleanText) ? "th-TH" : "en-US";
  const voices = window.speechSynthesis.getVoices();
  if (voices.length === 0) {
    window.speechSynthesis.onvoiceschanged = () => speakReply(text, enabled);
    return;
  }
  const voice = pickNaturalVoice(voices, lang);
  setPixelAvatarSpeaking(true);
  speakChunksSequentially(splitSpeechIntoChunks(cleanText), lang, voice);
}

async function speakReplyFromPrefs(text) {
  try {
    const response = await chrome.runtime.sendMessage({
      type: "AI_OS_GET_LOCAL_PREFS",
    });
    speakReply(text, response?.prefs?.voiceReplies !== false);
  } catch {
    speakReply(text, DEFAULT_LOCAL_PREFS.voiceReplies);
  }
}

function splitSpeechIntoChunks(text) {
  const sentences = text
    .replace(/\s+/g, " ")
    .split(/(?<=[.!?。！？])\s+|(?<=ครับ|ค่ะ|นะคะ|นะ|เลย|แล้ว|จ้า)\s+/)
    .map((item) => item.trim())
    .filter(Boolean);
  const chunks = [];
  let current = "";
  for (const sentence of sentences) {
    if (`${current} ${sentence}`.trim().length > 135 && current) {
      chunks.push(current);
      current = sentence;
    } else {
      current = `${current} ${sentence}`.trim();
    }
  }
  if (current) {
    chunks.push(current);
  }
  return chunks.length > 0 ? chunks : [text];
}

function speakChunksSequentially(chunks, lang, voice) {
  const [chunk, ...rest] = chunks;
  if (!chunk) {
    setPixelAvatarSpeaking(false);
    return;
  }

  const utterance = new SpeechSynthesisUtterance(chunk);
  utterance.lang = lang;
  utterance.rate = lang === "th-TH" ? 1.08 : 1.04;
  utterance.pitch = lang === "th-TH" ? 1.12 : 1.08;
  utterance.volume = 1;
  if (voice) {
    utterance.voice = voice;
  }
  utterance.onend = () => {
    window.setTimeout(() => speakChunksSequentially(rest, lang, voice), speechPauseFor(chunk));
  };
  utterance.onerror = () => setPixelAvatarSpeaking(false);
  window.speechSynthesis.speak(utterance);
}

function humanizeSpeechText(text) {
  return String(text || "")
    .replace(/```[\s\S]*?```/g, "ส่งโค้ดไว้ให้แล้ว")
    .replace(/`([^`]+)`/g, "$1")
    .replace(/https?:\/\/\S+/g, "ลิงก์นี้")
    .replace(/\*\*([^*]+)\*\*/g, "$1")
    .replace(/[*_~>#-]+/g, " ")
    .replace(/[\u{1F000}-\u{1FAFF}\u{2600}-\u{27BF}\u{FE0F}]/gu, "")
    .replace(/[\u200D\u20E3]/g, "")
    .replace(/^[\s*-]+/gm, "")
    .replace(/\bNIVA\b/g, "นีว่า")
    .replace(/\bAI-OS\b/g, "เอไอโอเอส")
    .replace(/\bAPI\b/g, "เอพีไอ")
    .replace(/\bURL\b/g, "ยูอาร์แอล")
    .replace(/\bLLM\b/g, "แอลแอลเอ็ม")
    .replace(/([ก-๙])(?:\s+\1){2,}/g, "$1")
    .replace(/([ก-๙])\1{2,}/g, "$1")
    .replace(/(โอ้ย|โอย|ว้าว|เย่|เฮ้ย|อ้าว|เอ้า)[ยวเ้๊๋์ๆ\s]{2,}/gi, "$1 ")
    .replace(/([!?！？]){2,}/g, "$1")
    .replace(/…+/g, ". ")
    .replace(/([.!?。！？])\s*/g, "$1 ")
    .replace(/\s+/g, " ")
    .trim();
}

function speechPauseFor(chunk) {
  if (/[!?！？]$/.test(chunk.trim())) {
    return 180;
  }
  if (/[.。]$/.test(chunk.trim())) {
    return 130;
  }
  return 80;
}

function pickNaturalVoice(voices, lang) {
  const language = lang.slice(0, 2).toLowerCase();
  const sameLang = voices.filter((voice) => voice.lang.toLowerCase().startsWith(language));
  const ranked = [
    /(kanya|narisa|female|woman|samantha|victoria|zira|susan|google.*female)/i,
    /(premium|enhanced|natural).*(kanya|narisa|female|woman|thai|ไทย|th)/i,
    /google.*(ไทย|thai|th)/i,
    /(apple|siri).*(ไทย|thai|th)/i,
    /(kanya|narisa|premium|natural|enhanced)/i,
    /google|apple|siri|premium|natural/i,
  ];

  for (const pattern of ranked) {
    const match = sameLang.find((voice) => pattern.test(`${voice.name} ${voice.lang}`));
    if (match) {
      return match;
    }
  }

  return sameLang.find((voice) => !voice.localService)
    || sameLang[0]
    || voices.find((voice) => voice.default)
    || null;
}

async function readAttachment(file, kind) {
  const id = `${Date.now()}-${Math.random().toString(16).slice(2)}`;
  const path = file.webkitRelativePath || file.name;
  const base = {
    id,
    name: file.name,
    path,
    size: file.size,
    type: file.type || "application/octet-stream",
    kind,
  };

  if (file.type.startsWith("image/")) {
    if (file.size > MAX_UPLOAD_IMAGE_BYTES) {
      return {
        ...base,
        kind: "image",
        skippedReason: `Image is larger than ${formatBytes(MAX_UPLOAD_IMAGE_BYTES)}. Included as metadata only.`,
      };
    }

    return {
      ...base,
      kind: "image",
      imageData: await readAsDataURL(file),
    };
  }

  if (!isReadableTextFile(file)) {
    return {
      ...base,
      skippedReason: "Binary/document parsing is not enabled in the extension yet, so metadata was attached.",
    };
  }

  if (file.size > MAX_UPLOAD_TEXT_BYTES) {
    return {
      ...base,
      skippedReason: `Text file is larger than ${formatBytes(MAX_UPLOAD_TEXT_BYTES)}. Included as metadata only.`,
    };
  }

  const text = await file.text();
  return {
    ...base,
    text: text.slice(0, MAX_UPLOAD_TEXT_CHARS),
    truncated: text.length > MAX_UPLOAD_TEXT_CHARS,
  };
}

function readAsDataURL(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result || ""));
    reader.onerror = () => reject(reader.error || new Error("Cannot read image file"));
    reader.readAsDataURL(file);
  });
}

function isReadableTextFile(file) {
  const name = file.name.toLowerCase();
  if (file.type.startsWith("text/")) {
    return true;
  }

  return /\.(txt|md|markdown|csv|tsv|json|jsonl|yaml|yml|xml|html|css|js|jsx|ts|tsx|py|rb|go|rs|java|c|cpp|h|hpp|sql|log|env)$/i.test(name);
}

async function buildCommandWithAttachments(command, attachments) {
  if (!attachments.length) {
    return command;
  }

  const lines = [
    command,
    "",
    "Attached upload context:",
  ];

  for (const attachment of attachments) {
    lines.push(`- ${attachment.path} (${attachment.type}, ${formatBytes(attachment.size)})`);
    if (attachment.text) {
      lines.push("```");
      lines.push(attachment.text);
      lines.push(attachment.truncated ? "\n...[truncated]" : "");
      lines.push("```");
    } else if (attachment.imageData) {
      const analysis = await analyzeAttachmentImage(attachment);
      lines.push(`Image analysis: ${analysis}`);
    } else if (attachment.skippedReason) {
      lines.push(`Note: ${attachment.skippedReason}`);
    }
  }

  return lines.join("\n");
}

async function analyzeAttachmentImage(attachment) {
  try {
    const response = await chrome.runtime.sendMessage({
      type: "AI_OS_ANALYZE_VISION",
      payload: {
        imageData: attachment.imageData,
        gestureHint: `Analyze uploaded image ${attachment.path}`,
      },
    });

    if (!response?.ok) {
      return response?.error || "Vision analysis failed.";
    }

    const result = response.result;
    if (typeof result?.summary === "string") {
      return result.summary;
    }
    if (typeof result?.response === "string") {
      return result.response;
    }
    return JSON.stringify(result);
  } catch (error) {
    return error instanceof Error ? error.message : "Vision analysis failed.";
  }
}

function buildUserMessagePreview(command, attachments) {
  if (!attachments.length) {
    return command;
  }

  const names = attachments
    .map((attachment) => `- ${attachment.path} (${formatBytes(attachment.size)})`)
    .join("\n");
  return `${command}\n\nแนบไฟล์:\n${names}`;
}

function renderAttachments(container, attachments, onRemove) {
  if (!container) {
    return;
  }

  if (!attachments.length) {
    container.innerHTML = "";
    container.classList.remove("aios-attachments-open");
    return;
  }

  container.classList.add("aios-attachments-open");
  container.innerHTML = attachments
    .map((attachment) => {
      const label = attachment.kind === "image" ? "Image" : attachment.kind === "folder" ? "Folder" : "File";
      return `
        <div class="aios-attachment-chip" data-id="${escapeHtml(attachment.id)}">
          <span>${escapeHtml(label)}</span>
          <strong>${escapeHtml(attachment.path)}</strong>
          <small>${escapeHtml(formatBytes(attachment.size))}</small>
          <button type="button" aria-label="Remove ${escapeHtml(attachment.name)}">×</button>
        </div>
      `;
    })
    .join("");

  container.querySelectorAll("button").forEach((button) => {
    button.addEventListener("click", () => {
      const chip = button.closest(".aios-attachment-chip");
      onRemove(chip?.getAttribute("data-id"));
    });
  });
}

function formatBytes(bytes) {
  const value = Number(bytes) || 0;
  if (value < 1024) {
    return `${value} B`;
  }
  if (value < 1024 * 1024) {
    return `${(value / 1024).toFixed(1)} KB`;
  }
  return `${(value / 1024 / 1024).toFixed(1)} MB`;
}

function setSettingsOpen(root, settingsPanel, open) {
  root.classList.toggle("aios-settings-mode", Boolean(open));
  settingsPanel.classList.toggle("aios-settings-open", Boolean(open));
}

async function refreshSettings(input, statusNode, modelSelect, profileSelect, modelHealth) {
  try {
    const response = await chrome.runtime.sendMessage({
      type: "AI_OS_GET_SETTINGS",
    });
    if (response?.backendUrl) {
      input.value = response.backendUrl;
    }
  } catch {
    // Keep default URL in the input.
  }

  refreshBackendStatus(statusNode);
  refreshModels(modelSelect, profileSelect);
  refreshModelHealth(modelHealth);
}

async function loadLocalPrefs(root, hideLauncherInput, voiceRepliesInput) {
  try {
    const response = await chrome.runtime.sendMessage({
      type: "AI_OS_GET_LOCAL_PREFS",
    });
    const prefs = {
      ...DEFAULT_LOCAL_PREFS,
      ...(response?.prefs || {}),
    };
    hideLauncherInput.checked = Boolean(prefs.hideLauncherWhenOpen);
    if (voiceRepliesInput) {
      voiceRepliesInput.checked = Boolean(prefs.voiceReplies);
    }
    applyLocalPrefs(root, prefs);
  } catch {
    hideLauncherInput.checked = DEFAULT_LOCAL_PREFS.hideLauncherWhenOpen;
    if (voiceRepliesInput) {
      voiceRepliesInput.checked = DEFAULT_LOCAL_PREFS.voiceReplies;
    }
    applyLocalPrefs(root, DEFAULT_LOCAL_PREFS);
  }
}

function applyLocalPrefs(root, prefs) {
  root.classList.toggle("aios-hide-launcher-open", Boolean(prefs.hideLauncherWhenOpen));
}

async function refreshModels(modelSelect, profileSelect) {
  if (!modelSelect) {
    return;
  }

  try {
    const response = await chrome.runtime.sendMessage({
      type: "AI_OS_GET_MODELS",
    });
    if (!response?.ok) {
      modelSelect.innerHTML = `<option value="">Models unavailable</option>`;
      if (profileSelect) {
        profileSelect.innerHTML = `<option value="">Profiles unavailable</option>`;
      }
      return;
    }
    populateModelControls(modelSelect, profileSelect, response);
  } catch {
    modelSelect.innerHTML = `<option value="">Models unavailable</option>`;
    if (profileSelect) {
      profileSelect.innerHTML = `<option value="">Profiles unavailable</option>`;
    }
  }
}

function populateModelControls(modelSelect, profileSelect, response) {
  populateModelSelect(modelSelect, response);
  populateProfileSelect(profileSelect, response);
}

function populateProfileSelect(profileSelect, response) {
  if (!profileSelect) {
    return;
  }

  const profiles = Array.isArray(response?.profiles) ? response.profiles : [];
  if (profiles.length === 0) {
    profileSelect.innerHTML = `<option value="">No profiles found</option>`;
    return;
  }

  profileSelect.innerHTML = profiles
    .map((profile) => {
      const label = `${profile.label} · ${profile.provider} · ${profile.model}`;
      const current = profile.current || response?.active_profile === profile.id;
      return `<option value="${escapeHtml(profile.id)}" ${current ? "selected" : ""}>${escapeHtml(label)}</option>`;
    })
    .join("");
}

function populateModelSelect(modelSelect, response) {
  const models = Array.isArray(response?.models) ? response.models : [];
  if (models.length === 0) {
    modelSelect.innerHTML = `<option value="">No models found</option>`;
    return;
  }

  modelSelect.innerHTML = models
    .flatMap((model) => modelVersions(model).map((version) => {
      const label = `${model.provider} · ${version}${model.configured ? "" : " · setup needed"}`;
      const selected = model.current && version === model.model;
      const disabled = model.configured ? "" : "disabled";
      return `<option value="${escapeHtml(modelValue(model.provider, version))}" ${selected ? "selected" : ""} ${disabled}>${escapeHtml(label)}</option>`;
    }))
    .join("");
}

function modelVersions(model) {
  const presets = MODEL_VERSION_PRESETS[model.provider] || [];
  return unique([model.model, ...presets]);
}

function modelValue(provider, model) {
  return `${provider}|||${model}`;
}

function parseModelValue(value) {
  const [provider, ...modelParts] = String(value || "").split("|||");
  const model = modelParts.join("|||");

  if (!provider || !model) {
    return null;
  }

  return {
    provider,
    model,
  };
}

function unique(values) {
  return values.filter((value, index, source) => value && source.indexOf(value) === index);
}

async function refreshModelHealth(modelHealth) {
  if (!modelHealth) {
    return;
  }

  try {
    const response = await chrome.runtime.sendMessage({
      type: "AI_OS_GET_MODEL_HEALTH",
    });
    if (!response?.ok) {
      modelHealth.textContent = `Model health unavailable: ${response?.status || ""}`;
      modelHealth.classList.add("aios-model-health-error");
      return;
    }

    const health = response.health;
    modelHealth.textContent = health?.message || "Model health ready";
    modelHealth.classList.toggle("aios-model-health-error", !health?.ok);
  } catch (error) {
    modelHealth.textContent = error instanceof Error ? error.message : "Model health unavailable";
    modelHealth.classList.add("aios-model-health-error");
  }
}

function stopCamera(stream, preview, button, status) {
  if (stream) {
    stream.getTracks().forEach((track) => track.stop());
  }

  if (preview) {
    preview.pause();
    preview.srcObject = null;
    preview.classList.remove("aios-camera-preview-open");
  }

  if (button) {
    button.textContent = "Enable camera";
  }

  if (status) {
    status.textContent = "Camera off";
  }
}

async function refreshBackendStatus(statusNode, messages) {
  statusNode.textContent = "Checking backend...";

  try {
    const response = await chrome.runtime.sendMessage({
      type: "AI_OS_PING",
    });
    statusNode.textContent = response?.ok ? "Backend online" : "Backend offline";
    statusNode.classList.toggle("aios-online", Boolean(response?.ok));
    statusNode.closest(".aios-live-pill")?.classList.toggle("aios-offline", !response?.ok);
    if (messages) {
      appendMessage(messages, response?.ok ? "Backend online" : `Backend offline: ${response?.status || ""}`, response?.ok ? "system" : "error");
    }
  } catch (error) {
    statusNode.textContent = "Backend offline";
    statusNode.classList.remove("aios-online");
    statusNode.closest(".aios-live-pill")?.classList.add("aios-offline");
    if (messages) {
      appendMessage(messages, error instanceof Error ? error.message : "Backend ping failed", "error");
    }
  }
}

function parseLocalActions(command) {
  const browserControlActions = parseBrowserControlActions(command);
  if (browserControlActions.length > 0) {
    return browserControlActions;
  }

  const compoundActions = parseCompoundNavigationActions(command);
  if (compoundActions.length > 0) {
    return compoundActions;
  }

  const mapActions = parseMapNavigation(command);
  if (mapActions.length > 0) {
    return mapActions;
  }

  const searchActions = parseSearchNavigation(command);
  if (searchActions.length > 0) {
    return searchActions;
  }

  const manualActions = parseManualActions(command);

  if (manualActions.length > 0) {
    return manualActions;
  }

  const navigationActions = parseNaturalNavigation(command);
  if (navigationActions.length > 0) {
    return navigationActions;
  }

  return [];
}

function getLocalSmallTalkReply(command) {
  const text = normalizeIntentText(command)
    .replace(/[.!?。！？]+$/g, "")
    .trim();

  if (!text) {
    return "";
  }

  const greetingOnly = /^(สวัสดี|หวัดดี|ดีครับ|ดีค่ะ|hello|hi|hey|yo|ฮัลโหล|ทัก)$/i.test(text);
  if (greetingOnly) {
    return "สวัสดีค่ะ นีว่าอยู่ตรงนี้แล้ว สั่งเปิดเว็บ กดปุ่มบนหน้านี้ หรือถามอะไรก็ได้เลยค่ะ";
  }

  const askName = /(ชื่ออะไร|เป็นใคร|who are you|your name)/i.test(text);
  if (askName) {
    return "นีว่าค่ะ เป็น AI ผู้ช่วยบนเครื่องของคุณ คุยได้ สั่งเปิดเว็บได้ และช่วยกดงานบนหน้าเว็บผ่าน approval ได้ค่ะ";
  }

  return "";
}

function shouldUseWebAutomation(command) {
  const text = normalizeIntentText(command);
  if (!text) {
    return false;
  }

  return /(^|\s|\/)(กด|คลิก|click|tap|กรอก|พิมพ์|ใส่|fill|type|press|scroll|เลื่อน|ค้นหา|search|find|อ่านข้อความ|สรุปหน้านี้|วิเคราะห์หน้านี้|page context|extract)(\s|$)/i.test(text)
    || /(เข้าหน้า|ไปหน้า|เปิดหน้า|สมัคร|ลงทะเบียน|เข้าสู่ระบบ|ล็อกอิน|login|sign in|signup|register|get started)/i.test(text);
}

function shouldClickFirstSearchResult(command) {
  const text = normalizeIntentText(command);
  if (!text) {
    return false;
  }

  return /(กด|เปิด|เล่น|เลือก|เอา|click|open|play|choose).*(อันแรก|ผลลัพธ์แรก|รายการแรก|เพลงแรก|คลิปแรก|first result|first one|top result)/i.test(text)
    || /(เอาสักเพลง|อะไรก็ได้|เพลงอะไรก็ได้|สักเพลง)/i.test(text);
}

function isPageAnalysisCommand(command) {
  const text = normalizeIntentText(command);
  if (!text) {
    return false;
  }

  return /(วิเคราะห์|สรุป|อ่าน|ดู|inspect|analyze|summarize|extract|page context).*(หน้า|เว็บ|เพจ|page|tab|context)/i.test(text)
    || /(หน้านี้|เว็บนี้|เพจนี้|this page|current page|active tab)/i.test(text);
}

function formatLocalPageAnalysis(pageContext) {
  const title = sanitizeContextLine(pageContext.title) || "ไม่มีชื่อหน้า";
  const url = formatDisplayUrl(pageContext.url);
  const highlights = extractReadablePageHighlights(pageContext.pageText);
  const controls = extractReadableControls(pageContext);

  return [
    "อ่านหน้าเว็บนี้ให้แล้วค่ะ",
    "",
    `หน้า: ${title}`,
    `URL: ${url}`,
    "",
    "สิ่งที่เห็นตอนนี้:",
    ...(highlights.length > 0 ? highlights.map((item) => `- ${item}`) : ["- ยังอ่านข้อความเด่นบนหน้าเว็บได้น้อย อาจเป็นหน้าเว็บที่โหลดแบบ dynamic หรือซ่อนข้อความไว้ใน canvas/iframe"]),
    "",
    "สั่งต่อได้เลย เช่น ให้ค้นหา กดปุ่ม กรอกช่อง หรือสรุปเฉพาะส่วนที่สนใจค่ะ",
    ...(controls.length > 0 ? ["", "ปุ่ม/ช่องที่เห็น:", ...controls.map((item) => `- ${item}`)] : []),
  ].join("\n");
}

function extractReadablePageHighlights(pageText) {
  const cleaned = sanitizeContextLine(pageText)
    .replace(/Web automation context:.*$/i, "")
    .replace(/Visible clickable elements:.*$/i, "")
    .replace(/Visible inputs:.*$/i, "");
  if (!cleaned) {
    return [];
  }

  const sentences = cleaned
    .split(/(?<=[.!?。！？])\s+|\s{2,}|(?<=ครับ|ค่ะ|นะคะ|แล้ว)\s+/)
    .map((item) => item.trim())
    .filter((item) => item.length >= 18 && !containsInternalPromptLeak(item));
  const source = sentences.length > 0 ? sentences : cleaned.match(/.{1,150}(\s|$)/g) || [];

  return source
    .map((item) => truncateText(sanitizeContextLine(item), 170))
    .filter(Boolean)
    .slice(0, 5);
}

function extractReadableControls(pageContext) {
  const clickable = Array.isArray(pageContext.interactiveElements) ? pageContext.interactiveElements : [];
  const inputs = Array.isArray(pageContext.inputs) ? pageContext.inputs : [];
  const labels = [
    ...inputs.map((input) => input.label || input.placeholder || input.name),
    ...clickable.map((item) => item.label || item.href),
  ];
  const seen = new Set();
  return labels
    .map(sanitizeContextLine)
    .filter((item) => item && item.length <= 80 && !containsInternalPromptLeak(item))
    .filter((item) => {
      const key = item.toLowerCase();
      if (seen.has(key)) {
        return false;
      }
      seen.add(key);
      return true;
    })
    .slice(0, 6);
}

function sanitizeContextLine(value) {
  return String(value || "")
    .replace(/\s+/g, " ")
    .trim();
}

function truncateText(value, maxLength) {
  const text = String(value || "").trim();
  if (text.length <= maxLength) {
    return text;
  }
  return `${text.slice(0, Math.max(0, maxLength - 1)).trim()}…`;
}

function formatPlannedNavigation(actions) {
  const siteSearch = actions.find((action) => action.siteSearch && action.searchQuery);
  if (siteSearch) {
    return `กำลังค้นหา "${siteSearch.searchQuery}" ใน ${siteSearch.siteName || "เว็บนี้"} ให้ค่ะ`;
  }

  return actions
    .map((action) => {
      const url = normalizeUrl(action.url || action.href || action.value);
      if (action.searchQuery) {
        return `กำลังค้นหา "${action.searchQuery}" ใน ${getSearchPlatformLabel(action.searchPlatform)} ให้ค่ะ`;
      }
      if (action.mapQuery) {
        return `กำลังเปิด Google Maps เพื่อหา ${action.mapQuery} ให้ค่ะ`;
      }
      return url ? `กำลังเปิดเว็บให้ค่ะ: ${formatDisplayUrl(url)}` : "กำลังเปิดเว็บให้ค่ะ";
    })
    .join("\n");
}

function buildWebAutomationCommand(command, pageContext) {
  const interactive = Array.isArray(pageContext.interactiveElements)
    ? pageContext.interactiveElements.slice(0, 30)
    : [];
  const inputs = Array.isArray(pageContext.inputs) ? pageContext.inputs.slice(0, 20) : [];

  return [
    command,
    "",
    "Web automation context:",
    `Current URL: ${pageContext.url}`,
    `Page title: ${pageContext.title}`,
    "Visible clickable elements:",
    JSON.stringify(interactive, null, 2),
    "Visible inputs:",
    JSON.stringify(inputs, null, 2),
    "",
    "If the user wants you to operate this web page, respond with only JSON using this schema:",
    '{"actions":[{"type":"click_selector","selector":"..."}]}',
    "Supported action types: navigate_to_url, click_text, click_selector, fill, press, scroll, extract_page.",
    "Prefer click_text when the visible label is clear. Use click_selector only when the selector is stable and tied to an exact visible label.",
    "Do not use positional selectors such as nth-of-type unless there is no alternative and the element label exactly matches the user request.",
    "Do not click navigation/header buttons unless the user explicitly asks for that exact visible label.",
    "Do not execute destructive actions. Ask via normal text if required data is missing.",
  ].join("\n");
}

function inferPageActionsFromCommand(command, pageContext) {
  const text = normalizeIntentText(command);
  if (!text) {
    return [];
  }

  const directClick = inferDirectClickAction(text, pageContext);
  if (directClick.length > 0) {
    return directClick;
  }

  const searchActions = inferSearchActions(text, pageContext);
  if (searchActions.length > 0) {
    return searchActions;
  }

  const intentGroups = [
    {
      matches: ["สมัคร", "ลงทะเบียน", "register", "signup", "sign up", "join", "create account", "get started", "start now"],
      label: "registration",
      targets: ["สมัคร", "ลงทะเบียน", "register", "signup", "sign up", "join", "create account", "get started", "start", "เริ่ม", "เริ่มต้น"],
    },
    {
      matches: ["login", "log in", "signin", "sign in", "เข้าสู่ระบบ", "ล็อกอิน", "เข้าใช้งาน"],
      label: "login",
      targets: ["login", "log in", "signin", "sign in", "เข้าสู่ระบบ", "ล็อกอิน", "เข้าใช้งาน"],
    },
  ];

  const intent = intentGroups.find((group) => group.matches.some((keyword) => text.includes(normalizeIntentText(keyword))));
  if (!intent) {
    return [];
  }

  const elements = Array.isArray(pageContext.interactiveElements) ? pageContext.interactiveElements : [];
  const scored = elements
    .map((element) => ({
      element,
      score: scoreInteractiveCandidate(element, intent.targets),
    }))
    .filter((item) => item.score > 0)
    .sort((a, b) => b.score - a.score);

  const best = scored[0]?.element;
  if (!best) {
    return [];
  }

  return [
    {
      type: best.selector ? "click_selector" : "click_text",
      selector: best.selector,
      text: best.label,
      description: `Open ${intent.label} section via "${best.label}"`,
    },
  ];
}

function inferDirectClickAction(text, pageContext) {
  const match = text.match(/(?:กด|คลิก|click|tap|เข้า|เข้าหน้า|ไปหน้า|เปิดหน้า)\s+(.+?)(?:\s*(?:ให้หน่อย|หน่อย|ด้วย|ครับ|ค่ะ|คับ|จ้า))?$/i);
  const targetText = cleanPageActionTarget(match?.[1] || "");
  if (!targetText) {
    return [];
  }

  const elements = Array.isArray(pageContext.interactiveElements) ? pageContext.interactiveElements : [];
  const scored = elements
    .map((element) => ({
      element,
      score: scoreInteractiveCandidate(element, [targetText]),
    }))
    .filter((item) => item.score > 0)
    .sort((a, b) => b.score - a.score);

  const best = scored[0]?.element;
  if (!best) {
    return [];
  }

  return [
    {
      type: best.selector ? "click_selector" : "click_text",
      selector: best.selector,
      text: best.label,
      description: `Click "${best.label}"`,
    },
  ];
}

function cleanPageActionTarget(value) {
  return normalizeIntentText(value)
    .replace(/^(หน้า|เมนู|ปุ่ม|ลิงก์|แท็บ|tab|page|menu|button|link)\s+/i, "")
    .replace(/\s+(หน้า|เมนู|ปุ่ม|ลิงก์|แท็บ|tab|page|menu|button|link)$/i, "")
    .replace(/^(ไป|เข้า|เปิด|กด|คลิก)\s+/i, "")
    .trim();
}

function inferSearchActions(text, pageContext) {
  const match = text.match(/(?:ค้นหา|search|find)\s+(.+?)(?:\s*(?:ให้หน่อย|หน่อย|ด้วย|ครับ|ค่ะ|คับ|จ้า))?$/i);
  const query = match?.[1]?.trim();
  if (!query) {
    return [];
  }

  const inputs = Array.isArray(pageContext.inputs) ? pageContext.inputs : [];
  const input = inputs
    .map((candidate) => ({
      candidate,
      score: scoreInputCandidate(candidate, ["search", "ค้นหา", "q", "query"]),
    }))
    .filter((item) => item.score > 0)
    .sort((a, b) => b.score - a.score)[0]?.candidate;

  if (!input?.selector) {
    return [];
  }

  const autoClickFirstResult = shouldClickFirstSearchResult(text);

  return [
    {
      type: "fill",
      selector: input.selector,
      value: query,
      description: `Search for "${query}"`,
      searchQuery: query,
      autoClickFirstResult,
    },
    {
      type: "press",
      key: "Enter",
      selector: input.selector,
      description: "Submit search",
      searchQuery: query,
      autoClickFirstResult,
    },
  ];
}

function scoreInputCandidate(input, targets) {
  const label = normalizeIntentText(
    `${input.type || ""} ${input.name || ""} ${input.placeholder || ""} ${input.label || ""}`,
  );
  let score = 0;
  for (const target of targets) {
    const normalizedTarget = normalizeIntentText(target);
    if (label === normalizedTarget) {
      score += 10;
    } else if (label.includes(normalizedTarget)) {
      score += 5;
    }
  }
  if (input.type === "search") {
    score += 5;
  }
  if (input.name === "q") {
    score += 4;
  }
  return score;
}

function scoreInteractiveCandidate(element, targets) {
  const label = normalizeIntentText(`${element.label || ""} ${element.href || ""}`);
  if (!label) {
    return 0;
  }

  let score = 0;
  for (const target of targets) {
    const normalizedTarget = cleanPageActionTarget(target);
    if (normalizedTarget.length < 3) {
      continue;
    }
    if (label === normalizedTarget) {
      score += 10;
    } else if (label.includes(normalizedTarget)) {
      score += 6;
    } else if (normalizedTarget.includes(label) && label.length >= 3) {
      score += 7;
    } else {
      const targetWords = normalizedTarget.split(" ").filter((word) => word.length >= 3);
      if (targetWords.some((word) => label.includes(word))) {
        score += 4;
      }
    }
  }

  if (element.tag === "a") {
    score += 1;
  }
  if (String(element.role || "").includes("button")) {
    score += 1;
  }
  return score;
}

function normalizeIntentText(value) {
  return String(value || "")
    .toLowerCase()
    .replace(/\s+/g, " ")
    .trim();
}

function parseManualActions(command) {
  const trimmed = command.trim();
  if (!trimmed.startsWith("/")) {
    return [];
  }

  const [name, ...rest] = trimmed.slice(1).split(" ");
  const argument = rest.join(" ").trim();

  if (name === "click") {
    return [
      {
        type: "click_text",
        text: argument,
      },
    ];
  }

  if (name === "click-selector") {
    return [
      {
        type: "click_selector",
        selector: argument,
      },
    ];
  }

  if (name === "fill" || name === "type") {
    const [selector, ...valueParts] = argument.split("|");
    return [
      {
        type: "fill",
        selector: selector?.trim(),
        value: valueParts.join("|").trim(),
      },
    ];
  }

  if (name === "press") {
    return [
      {
        type: "press",
        key: argument || "Enter",
      },
    ];
  }

  if (name === "scroll") {
    return [
      {
        type: "scroll",
        direction: argument || "down",
      },
    ];
  }

  if (name === "extract") {
    return [
      {
        type: "extract_page",
      },
    ];
  }

  if (["play", "pause", "mute", "unmute"].includes(name)) {
    return [{ type: `media_${name}`, autoRun: true }];
  }

  if (name === "volume") {
    return [{ type: "media_volume", volume: Math.max(0, Math.min(100, Number(argument))) / 100, autoRun: true }];
  }

  if (name === "seek") {
    return [{ type: "media_seek", seconds: Number(argument || 0), autoRun: true }];
  }

  if (name === "open" || name === "go" || name === "navigate") {
    return [
      {
        type: "navigate_to_url",
        url: argument,
      },
    ];
  }

  return [];
}

function parseBrowserControlActions(command) {
  const text = normalizeIntentText(command);
  if (/^(?:ช่วย)?(?:เปิดเสียง|unmute)/.test(text)) return [{ type: "media_unmute", autoRun: true }];
  if (/^(?:ช่วย)?(?:เล่น|play|resume)(?:วิดีโอ|คลิป|เพลง|video|music)?/.test(text)) return [{ type: "media_play", autoRun: true }];
  if (/^(?:ช่วย)?(?:หยุด|พัก|pause)(?:วิดีโอ|คลิป|เพลง|video|music)?/.test(text)) return [{ type: "media_pause", autoRun: true }];
  if (/^(?:ช่วย)?(?:ปิดเสียง|mute)/.test(text)) return [{ type: "media_mute", autoRun: true }];
  const volume = text.match(/(?:ปรับ|ลด|เพิ่ม|ตั้ง|set)?\s*(?:เสียง|volume)(?:เป็น|ที่|to)?\s*(\d{1,3})\s*%?/i);
  if (volume) return [{ type: "media_volume", volume: Math.max(0, Math.min(100, Number(volume[1]))) / 100, autoRun: true }];
  if (/^(?:ปิดแท็บ|close tab)/i.test(text)) return [{ type: "close_tab", autoRun: true }];
  if (/^(?:โหลดใหม่|รีเฟรช|reload|refresh)/i.test(text)) return [{ type: "reload_tab", autoRun: true }];
  const newTab = text.match(/^(?:เปิดแท็บใหม่|open new tab)(?:\s+(?:ไปที่|to))?\s+(.+)/i);
  if (newTab) return [{ type: "open_tab", url: newTab[1], autoRun: true }];
  return [];
}

function parseNaturalNavigation(command) {
  const normalized = normalizeSpokenNavigationCommand(command);
  const musicAction = parseMusicNavigation(normalized);
  if (musicAction) {
    if (musicAction.choosePlatform) {
      return [
        {
          type: "choose_search_platform",
          query: musicAction.query,
          intent: "music",
          autoPlayFirst: musicAction.autoPlayFirst,
        },
      ];
    }

    return [
      {
        type: "navigate_to_url",
        ...musicAction,
      },
    ];
  }

  const directMatch = normalized.match(/^(navigate to|go to|ไปที่|เปิด|เข้า|ไป|open)\s*(.+)$/i);
  const embeddedMatch = normalized.match(/(?:navigate to|go to|ไปที่|เปิด|เข้า|open)\s+(.+?)(?:\s*(?:ให้ได้ไหม|ได้ไหม|ให้หน่อย|หน่อย|ที|ด้วย|ครับ|ค่ะ|คับ|จ้า))?$/i);
  const casualSite = extractKnownSiteFromSentence(normalized);
  const target = cleanNavigationTarget(directMatch?.[2] || embeddedMatch?.[1] || casualSite || "");

  if (!target) {
    return [];
  }

  return [
    {
      type: "navigate_to_url",
      url: target,
    },
  ];
}

function parseCompoundNavigationActions(command) {
  const normalized = normalizeSpokenNavigationCommand(command);
  const match = normalized.match(/^(?:ช่วย|รบกวน|please|นิวา|niva)?\s*(?:navigate to|go to|ไปที่|เปิด|เข้า|ไป|open)\s+(.+?)\s*(?:แล้วก็|แล้ว|จากนั้น|ต่อด้วย|and then|then)\s+(.+)$/i);
  if (!match?.[1] || !match?.[2]) {
    return [];
  }

  const target = cleanNavigationTarget(match[1]);
  const url = normalizeUrl(target);
  if (!url || isGoogleSearchFallback(url, target)) {
    return [];
  }

  return [
    {
      type: "navigate_to_url",
      url,
      followUpActions: parseFollowUpPageActions(match[2]),
    },
  ];
}

function parseFollowUpPageActions(value) {
  const text = normalizeIntentText(value);
  if (!text) {
    return [];
  }

  const clickMatch = text.match(/(?:กด|คลิก|เปิด|เข้า|ไป|click|tap|open)\s+(.+?)(?:\s*(?:ให้หน่อย|หน่อย|ด้วย|ครับ|ค่ะ|คับ|จ้า))?$/i);
  const target = cleanPageActionTarget(clickMatch?.[1] || text);
  if (!target) {
    return [];
  }

  return [
    {
      type: "click_text",
      text: target,
      alternateTexts: getClickTargetAliases(target),
      description: `Click "${target}" after navigation`,
    },
  ];
}

function getClickTargetAliases(target) {
  const text = normalizeIntentText(target);
  if (/(แชท|chat|message|messenger|ข้อความ|กล่องข้อความ|inbox)/i.test(text)) {
    return ["แชท", "chat", "messenger", "message", "messages", "ข้อความ", "กล่องข้อความ", "inbox"];
  }
  if (/(แจ้งเตือน|notification|notifications)/i.test(text)) {
    return ["แจ้งเตือน", "notification", "notifications"];
  }
  if (/(โปรไฟล์|profile|account|บัญชี)/i.test(text)) {
    return ["โปรไฟล์", "profile", "account", "บัญชี"];
  }
  return [target];
}

function parseMapNavigation(command) {
  const normalized = normalizeSpokenNavigationCommand(command);
  if (!/(map|maps|google map|google maps|แผนที่|แมพ|ใกล้|ใกล้ๆ|ใกล้สุด|near me|nearby|nearest|แถวนี้)/i.test(normalized)) {
    return [];
  }

  if (!/(หา|ค้นหา|เปิด|ไป|show|find|search|nearest|nearby|near me)/i.test(normalized)) {
    return [];
  }

  const query = cleanMapQuery(normalized);
  if (!query) {
    return [];
  }

  const encoded = encodeURIComponent(query).replace(/%20/g, "+");
  return [
    {
      type: "navigate_to_url",
      url: `https://www.google.com/maps/search/?api=1&query=${encoded}`,
      mapQuery: query,
    },
  ];
}

function cleanMapQuery(command) {
  const placeTerms = [
    { pattern: /(โรงพยาบาล|hospital)/i, value: "โรงพยาบาล" },
    { pattern: /(คลินิก|clinic)/i, value: "คลินิก" },
    { pattern: /(ร้านยา|pharmacy|drugstore)/i, value: "ร้านยา" },
    { pattern: /(ปั๊มน้ำมัน|gas station|petrol station)/i, value: "ปั๊มน้ำมัน" },
    { pattern: /(ร้านอาหาร|restaurant)/i, value: "ร้านอาหาร" },
    { pattern: /(คาเฟ่|cafe|coffee)/i, value: "คาเฟ่" },
    { pattern: /(ธนาคาร|bank)/i, value: "ธนาคาร" },
    { pattern: /(atm|เอทีเอ็ม)/i, value: "ATM" },
    { pattern: /(โรงแรม|hotel)/i, value: "โรงแรม" },
    { pattern: /(ฟิตเนส|fitness|gym)/i, value: "ฟิตเนส" },
  ];

  const matchedTerms = placeTerms
    .filter((term) => term.pattern.test(command))
    .map((term) => term.value);

  if (matchedTerms.length > 0) {
    return `${Array.from(new Set(matchedTerms)).join(" ")} ใกล้ฉัน`;
  }

  return String(command || "")
    .replace(/^(ช่วย|รบกวน|please|เอาจี้|นิวา|niva)\s*/i, "")
    .replace(/(ช่วย)?\s*(หา|ค้นหา|เปิด|ไป|show|find|search)\s*/gi, " ")
    .replace(/(google maps|google map|maps|map|แผนที่|แมพ)/gi, " ")
    .replace(/(ให้หน่อย|หน่อย|ด้วย|ครับ|ค่ะ|คับ|จ้า|please|ให้ได้ไหม|ได้ไหม|ก็ได้|แล้วก็)\s*/gi, " ")
    .replace(/(ใกล้ๆ|ใกล้สุด|ใกล้|แถวนี้|near me|nearby|nearest)/gi, " ใกล้ฉัน ")
    .replace(/\s+/g, " ")
    .trim();
}

function parseSearchNavigation(command) {
  const normalized = normalizeSpokenNavigationCommand(command);
  if (!/(ค้นหา|หา|เสิร์ช|search|look up|find)/i.test(normalized)) {
    return [];
  }

  if (/(เพลง|music|song|track|artist|ศิลปิน)/i.test(normalized)) {
    return [];
  }

  const explicitPlatform = getSearchPlatform(normalized);
  const platform = explicitPlatform || getContextualSearchPlatform(normalized);
  const explicitDomain = !explicitPlatform ? extractSearchDomain(normalized) : "";
  const query = cleanSearchQuery(normalized, platform, explicitDomain);
  if (!query) {
    return [];
  }

  if (explicitDomain) {
    return [
      {
        type: "navigate_to_url",
        url: buildGenericSiteSearchUrl(explicitDomain, query),
        searchPlatform: explicitDomain,
        searchQuery: query,
      },
    ];
  }

  if (!explicitPlatform && !explicitDomain) {
    const siteSearch = findCurrentSiteSearchInput();
    if (siteSearch) {
      const autoClickFirstResult = shouldClickFirstSearchResult(command);
      return [
        {
          type: "fill",
          selector: siteSearch.selector,
          value: query,
          autoRun: true,
          siteSearch: true,
          siteName: getCurrentSiteName(),
          searchQuery: query,
          autoClickFirstResult,
        },
        {
          type: "press",
          key: "Enter",
          selector: siteSearch.selector,
          autoRun: true,
          siteSearch: true,
          siteName: getCurrentSiteName(),
          searchQuery: query,
          autoClickFirstResult,
        },
      ];
    }
  }

  if (!platform) {
    return [
      {
        type: "choose_search_platform",
        query,
      },
    ];
  }

  return [
    {
      type: "navigate_to_url",
      url: buildSearchUrl(platform, query),
      searchPlatform: platform,
      searchQuery: query,
      autoClickFirstResult: shouldClickFirstSearchResult(command),
    },
  ];
}

function getSearchPlatform(command) {
  const lowered = String(command || "").toLowerCase();
  const compact = lowered.replace(/\s+/g, "");

  if (compact.includes("youtubemusic") || compact.includes("ยูทูปมิวสิค")) {
    return "youtube_music";
  }

  if (compact.includes("youtube") || compact.includes("ยูทูป") || /\byt\b/i.test(lowered)) {
    return "youtube";
  }

  if (compact.includes("spotify") || compact.includes("สปอติฟาย")) {
    return "spotify";
  }

  if (compact.includes("facebook") || compact.includes("fb") || compact.includes("เฟสบุ๊ค") || compact.includes("เฟส")) {
    return wantsFacebookPostSearch(lowered) ? "facebook_posts" : "facebook";
  }

  if (compact.includes("tiktok") || compact.includes("ติ๊กต็อก")) {
    return "tiktok";
  }

  if (compact.includes("instagram") || compact.includes("ig") || compact.includes("อินสตาแกรม")) {
    return "instagram";
  }

  if (compact.includes("twitter") || compact.includes("x.com")) {
    return "x";
  }

  if (compact.includes("shopee") || compact.includes("ช้อปปี้")) {
    return "shopee";
  }

  if (compact.includes("lazada") || compact.includes("ลาซาด้า")) {
    return "lazada";
  }

  if (compact.includes("github") || compact.includes("กิตฮับ")) {
    return "github";
  }

  if (compact.includes("reddit")) {
    return "reddit";
  }

  if (compact.includes("wikipedia") || compact.includes("วิกิพีเดีย")) {
    return "wikipedia";
  }

  if (compact.includes("google") || compact.includes("กูเกิล")) {
    return "google";
  }

  if (compact.includes("roblox") || compact.includes("โรบล็อกซ์") || compact.includes("โรบอก")) {
    return "roblox";
  }

  return "";
}

function getContextualSearchPlatform(command) {
  if (isFacebookPage()) {
    return wantsFacebookPostSearch(command) ? "facebook_posts" : "facebook";
  }

  const host = location.hostname.replace(/^www\./, "");
  if (host === "roblox.com" || host.endsWith(".roblox.com")) {
    return "roblox";
  }
  if (host === "music.youtube.com") {
    return "youtube_music";
  }
  if (host === "youtube.com" || host.endsWith(".youtube.com")) {
    return "youtube";
  }
  if (host === "open.spotify.com") {
    return "spotify";
  }
  if (host === "github.com" || host.endsWith(".github.com")) {
    return "github";
  }
  if (host === "reddit.com" || host.endsWith(".reddit.com")) {
    return "reddit";
  }
  if (host === "x.com" || host === "twitter.com") {
    return "x";
  }
  if (host === "tiktok.com" || host.endsWith(".tiktok.com")) {
    return "tiktok";
  }
  if (host === "shopee.co.th" || host.endsWith(".shopee.co.th") || host === "shopee.com" || host.endsWith(".shopee.com")) {
    return "shopee";
  }
  if (host === "lazada.co.th" || host.endsWith(".lazada.co.th") || host === "lazada.com" || host.endsWith(".lazada.com")) {
    return "lazada";
  }

  return "";
}

function isFacebookPage() {
  return /(^|\.)facebook\.com$/i.test(location.hostname);
}

function wantsFacebookPostSearch(command) {
  return /(โพสต์|โพส|post|posts)/i.test(String(command || ""));
}

function extractSearchDomain(command) {
  const match = String(command || "").match(/(?:บน|ใน|on|in)\s+((?:[a-z0-9-]+\.)+[a-z]{2,})(?:\s|$)/i);
  return match?.[1]?.toLowerCase() || "";
}

function buildGenericSiteSearchUrl(domain, query) {
  const safeDomain = String(domain || "").replace(/^https?:\/\//i, "").replace(/\/.*$/, "");
  const encoded = encodeURIComponent(query || "").replace(/%20/g, "+");
  return `https://${safeDomain}/search?q=${encoded}`;
}

function getCurrentSiteName() {
  return location.hostname
    .replace(/^www\./, "")
    .split(".")
    .filter(Boolean)
    .slice(0, 2)
    .join(".");
}

function findCurrentSiteSearchInput() {
  const candidates = Array.from(document.querySelectorAll("input, textarea, [contenteditable='true'], [role='searchbox']"))
    .filter((element) => !element.closest(`#${ROOT_ID}`))
    .filter(isVisibleElement)
    .map((element) => ({
      element,
      selector: getStableSelector(element),
      score: scoreSearchInputCandidate(element),
    }))
    .filter((item) => item.selector && item.score > 0)
    .sort((a, b) => b.score - a.score);

  return candidates[0] || null;
}

function scoreSearchInputCandidate(element) {
  const type = String(element.getAttribute("type") || "").toLowerCase();
  const role = String(element.getAttribute("role") || "").toLowerCase();
  const text = normalizeIntentText([
    type,
    role,
    element.getAttribute("name"),
    element.getAttribute("id"),
    element.getAttribute("placeholder"),
    element.getAttribute("aria-label"),
    element.getAttribute("title"),
    findInputLabel(element),
    element.closest("form")?.getAttribute("role"),
    element.closest("form")?.getAttribute("aria-label"),
  ].filter(Boolean).join(" "));

  let score = 0;
  if (type === "search" || role === "searchbox") {
    score += 12;
  }
  if (/(search|ค้นหา|หา|query|keyword|q\b|searchbox)/i.test(text)) {
    score += 8;
  }
  if (element.closest("form") && /(search|ค้นหา|หา)/i.test(text)) {
    score += 3;
  }
  if (type && !["search", "text", "url", ""].includes(type)) {
    score -= 12;
  }
  if (element.matches("textarea")) {
    score -= 2;
  }

  const rect = element.getBoundingClientRect();
  if (rect.top >= 0 && rect.top < Math.max(360, window.innerHeight * 0.45)) {
    score += 2;
  }

  return score;
}

function cleanSearchQuery(command, platform = "", domain = "") {
  const directedQuery = extractDirectedSearchQuery(command);
  if (directedQuery) {
    return finalizeSearchQuery(stripSearchQueryDecorators(directedQuery, platform));
  }

  let query = String(command || "")
    .replace(/^(ช่วย|รบกวน|please|เอาจี้|นิวา|niva)\s*/i, "")
    .replace(/(ช่วย)?\s*(ค้นหา|หา|เสิร์ช|search|look up|find)\s*(ให้)?\s*/gi, " ")
    .replace(/\b(search for|search on|search in)\b/gi, " ")
    .replace(/(?:บน|ใน|on|in)\s*(เว็บนี้|หน้านี้|this site|this page|current site|current page)\s*/gi, " ")
    .replace(/(?:บน|ใน|on|in)\s*(?:หน้า\s*)?(?:เว็บ|web|website|site)\s*(?:[a-z0-9.-]+|youtube|yt|facebook|fb|roblox|google|spotify|github|ยูทูป|เฟสบุ๊ค|เฟส|โรบล็อกซ์|กูเกิล|สปอติฟาย)?\s*/gi, " ")
    .replace(/(ให้หน่อย|หน่อย|ด้วย|ครับ|ค่ะ|คับ|จ้า|please|ให้ได้ไหม|ได้ไหม)\s*$/gi, " ")
    .trim();

  if (domain) {
    query = query.replace(new RegExp(`(?:บน|ใน|on|in)\\s*${escapeRegExp(domain)}`, "gi"), " ");
  }

  const platformPatterns = {
    youtube_music: [
      /(บน|ใน)\s*(youtube music|youtubemusic)/gi,
      /\b(on|in|บน|ใน)\s*(youtube music|youtubemusic)\b/gi,
      /(บน|ใน)?\s*(ยูทูปมิวสิค)/gi,
      /\b(youtube music|youtubemusic)\b/gi,
    ],
    youtube: [
      /(บน|ใน)\s*(youtube|yt)/gi,
      /\b(on|in|บน|ใน)\s*(youtube|yt)\b/gi,
      /(บน|ใน)?\s*(ยูทูป)/gi,
      /\b(youtube|yt)\b/gi,
    ],
    spotify: [
      /\b(on|in|บน|ใน)\s*spotify\b/gi,
      /(บน|ใน)?\s*(สปอติฟาย)/gi,
      /\bspotify\b/gi,
    ],
    google: [
      /\b(on|in|บน|ใน)\s*google\b/gi,
      /(บน|ใน)?\s*(กูเกิล)/gi,
      /\bgoogle\b/gi,
    ],
    roblox: [
      /\b(on|in|บน|ใน)\s*roblox\b/gi,
      /(บน|ใน)?\s*(roblox|โรบล็อกซ์|โรบอก)/gi,
      /\broblox\b/gi,
    ],
    facebook: [
      /\b(on|in|บน|ใน)\s*(facebook|fb)\b/gi,
      /(บน|ใน)?\s*(facebook|fb|เฟสบุ๊ค|เฟส)/gi,
      /\b(facebook|fb)\b/gi,
    ],
    facebook_posts: [
      /\b(on|in|บน|ใน)\s*(facebook|fb)\b/gi,
      /(บน|ใน)?\s*(facebook|fb|เฟสบุ๊ค|เฟส)/gi,
      /\b(facebook|fb)\b/gi,
      /^(โพสต์|โพส|post|posts)\s*/gi,
    ],
    tiktok: [
      /\b(on|in|บน|ใน)\s*tiktok\b/gi,
      /(บน|ใน)?\s*(tiktok|ติ๊กต็อก)/gi,
      /\btiktok\b/gi,
    ],
    instagram: [
      /\b(on|in|บน|ใน)\s*(instagram|ig)\b/gi,
      /(บน|ใน)?\s*(instagram|ig|อินสตาแกรม)/gi,
      /\b(instagram|ig)\b/gi,
    ],
    x: [
      /\b(on|in|บน|ใน)\s*(twitter|x\.com|x)\b/gi,
      /\b(twitter|x\.com)\b/gi,
    ],
    shopee: [
      /\b(on|in|บน|ใน)\s*shopee\b/gi,
      /(บน|ใน)?\s*(shopee|ช้อปปี้)/gi,
      /\bshopee\b/gi,
    ],
    lazada: [
      /\b(on|in|บน|ใน)\s*lazada\b/gi,
      /(บน|ใน)?\s*(lazada|ลาซาด้า)/gi,
      /\blazada\b/gi,
    ],
    github: [
      /\b(on|in|บน|ใน)\s*github\b/gi,
      /(บน|ใน)?\s*(github|กิตฮับ)/gi,
      /\bgithub\b/gi,
    ],
    reddit: [
      /\b(on|in|บน|ใน)\s*reddit\b/gi,
      /\breddit\b/gi,
    ],
    wikipedia: [
      /\b(on|in|บน|ใน)\s*wikipedia\b/gi,
      /(บน|ใน)?\s*(wikipedia|วิกิพีเดีย)/gi,
      /\bwikipedia\b/gi,
    ],
  };

  for (const pattern of platformPatterns[platform] || Object.values(platformPatterns).flat()) {
    query = query.replace(pattern, " ");
  }

  return finalizeSearchQuery(stripSearchQueryDecorators(query, platform));
}

function finalizeSearchQuery(query) {
  return String(query || "")
    .replace(/\s+/g, " ")
    .replace(/^[:"'“”‘’]+|[:"'“”‘’]+$/g, "")
    .replace(/^(?:เรื่อง|คำว่า|เกี่ยวกับ|about)\s+/i, "")
    .replace(/(ให้หน่อย|หน่อย|ด้วย|ครับ|ค่ะ|คับ|จ้า|please|ให้ได้ไหม|ได้ไหม)\s*$/gi, " ")
    .replace(/\s+/g, " ")
    .trim();
}

function stripSearchQueryDecorators(query, platform = "") {
  let text = String(query || "");
  if (platform === "facebook_posts") {
    text = text.replace(/^(โพสต์|โพส|post|posts)\s+/i, "");
  }
  return text;
}

function extractDirectedSearchQuery(command) {
  const text = String(command || "")
    .replace(/^(ช่วย|รบกวน|please|เอาจี้|นิวา|niva)\s*/i, "")
    .replace(/\s+/g, " ")
    .trim();
  const searchVerb = "(?:ค้นหา|หา|เสิร์ช|search|look up|find)";
  const siteTarget = "(?:บน|ใน|on|in)\\s*(?:หน้า\\s*)?(?:เว็บ|web|website|site)?\\s*(?:[a-z0-9.-]+|youtube|yt|facebook|fb|roblox|google|spotify|tiktok|instagram|ig|shopee|lazada|เว็บนี้|หน้านี้|this site|this page|current site|current page|ยูทูป|เฟสบุ๊ค|เฟส|โรบล็อกซ์|กูเกิล|สปอติฟาย)?";

  const siteThenQuery = text.match(new RegExp(`^${siteTarget}\\s*${searchVerb}\\s+(.+)$`, "i"));
  if (siteThenQuery?.[1]) {
    return siteThenQuery[1];
  }

  const verbSiteThenQuery = text.match(new RegExp(`^${searchVerb}\\s*${siteTarget}\\s+(.+)$`, "i"));
  if (verbSiteThenQuery?.[1]) {
    return verbSiteThenQuery[1];
  }

  const queryThenSite = text.match(new RegExp(`^${searchVerb}\\s+(.+?)\\s+${siteTarget}$`, "i"));
  if (queryThenSite?.[1]) {
    return queryThenSite[1];
  }

  const normalSearch = text.match(new RegExp(`^${searchVerb}\\s+(.+)$`, "i"));
  if (normalSearch?.[1]) {
    return normalSearch[1];
  }

  return "";
}

function escapeRegExp(value) {
  return String(value || "").replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function getSearchPlatformLabel(platform) {
  const labels = {
    youtube: "YouTube",
    google: "Google",
    spotify: "Spotify",
    youtube_music: "YouTube Music",
    apple_music: "Apple Music",
    soundcloud: "SoundCloud",
    roblox: "Roblox",
    facebook: "Facebook",
    facebook_posts: "Facebook posts",
    tiktok: "TikTok",
    instagram: "Instagram",
    x: "X",
    shopee: "Shopee",
    lazada: "Lazada",
    github: "GitHub",
    reddit: "Reddit",
    wikipedia: "Wikipedia",
  };
  return labels[platform] || platform || "เว็บที่เลือก";
}

function buildSearchUrl(platform, query) {
  const encoded = encodeURIComponent(query || "").replace(/%20/g, "+");
  if (platform === "youtube") {
    return `https://www.youtube.com/results?search_query=${encoded}`;
  }
  if (platform === "youtube_music") {
    return `https://music.youtube.com/search?q=${encoded}`;
  }
  if (platform === "spotify") {
    return `https://open.spotify.com/search/${encoded}`;
  }
  if (platform === "apple_music") {
    return `https://music.apple.com/search?term=${encoded}`;
  }
  if (platform === "soundcloud") {
    return `https://soundcloud.com/search?q=${encoded}`;
  }
  if (platform === "facebook") {
    return `https://www.facebook.com/search/top?q=${encoded}`;
  }
  if (platform === "facebook_posts") {
    return `https://www.facebook.com/search/posts?q=${encoded}`;
  }
  if (platform === "tiktok") {
    return `https://www.tiktok.com/search?q=${encoded}`;
  }
  if (platform === "instagram") {
    return `https://www.instagram.com/explore/search/keyword/?q=${encoded}`;
  }
  if (platform === "x") {
    return `https://x.com/search?q=${encoded}`;
  }
  if (platform === "shopee") {
    return `https://shopee.co.th/search?keyword=${encoded}`;
  }
  if (platform === "lazada") {
    return `https://www.lazada.co.th/catalog/?q=${encoded}`;
  }
  if (platform === "github") {
    return `https://github.com/search?q=${encoded}`;
  }
  if (platform === "reddit") {
    return `https://www.reddit.com/search/?q=${encoded}`;
  }
  if (platform === "wikipedia") {
    return `https://en.wikipedia.org/w/index.php?search=${encoded}`;
  }
  if (platform === "roblox") {
    return `https://www.roblox.com/discover/?Keyword=${encoded}`;
  }
  return `https://www.google.com/search?q=${encoded}`;
}

function normalizeSpokenNavigationCommand(command) {
  return String(command || "")
    .trim()
    .replace(/[!?？]+$/g, "")
    .replace(/^(ช่วย|รบกวน|please|เอาจี้|นิวา|niva)\s*/i, "")
    .replace(/\s*(หน่อย|ให้หน่อย|ด้วย|ครับ|ค่ะ|คับ|จ้า|please|ให้ได้ไหม|ได้ไหม)$/i, "")
    .trim();
}

function parseMusicNavigation(command) {
  if (!/(เปิด|เล่น|ฟัง|หา|search|play|open)/i.test(command)) {
    return null;
  }

  if (!/(เพลง|music|song|track|artist|ศิลปิน)/i.test(command)) {
    return null;
  }

  const platform = getMusicPlatform(command);
  const query = cleanMusicQuery(command);
  const encoded = encodeURIComponent(query || "music").replace(/%20/g, "+");
  const shouldAutoPlay = /(เปิด|เล่น|play)/i.test(command) && platform === "youtube";

  if (!platform) {
    return {
      choosePlatform: true,
      query: query || "music",
      autoPlayFirst: /(เปิด|เล่น|play)/i.test(command),
    };
  }

  if (platform === "youtube_music") {
    return { url: `https://music.youtube.com/search?q=${encoded}`, platform, query };
  }

  if (platform === "spotify") {
    return { url: `https://open.spotify.com/search/${encoded}`, platform, query };
  }

  if (platform === "apple_music") {
    return { url: `https://music.apple.com/search?term=${encoded}`, platform, query };
  }

  if (platform === "soundcloud") {
    return { url: `https://soundcloud.com/search?q=${encoded}`, platform, query };
  }

  return {
    url: `https://www.youtube.com/results?search_query=${encoded}${shouldAutoPlay ? "#niva_autoplay=1" : ""}`,
    platform,
    query,
    autoPlayFirst: shouldAutoPlay,
  };
}

function getMusicPlatform(command) {
  const lowered = String(command || "").toLowerCase();
  const compact = lowered.replace(/\s+/g, "");

  if (compact.includes("youtubemusic") || compact.includes("ยูทูปมิวสิค")) {
    return "youtube_music";
  }

  if (compact.includes("spotify") || compact.includes("สปอติฟาย")) {
    return "spotify";
  }

  if (compact.includes("applemusic") || lowered.includes("apple music")) {
    return "apple_music";
  }

  if (compact.includes("soundcloud")) {
    return "soundcloud";
  }

  return "";
}

function cleanMusicQuery(command) {
  return String(command || "")
    .replace(/^(ช่วย|รบกวน|please|เอาจี้|นิวา|niva)\s*/i, "")
    .replace(/เปิด\s*เพลง\s*(ของ|ขอ)?\s*/gi, "")
    .replace(/(เล่น|ฟัง)\s*เพลง\s*(ของ|ขอ)?\s*/gi, "")
    .replace(/(เอา\s*สัก\s*เพลง|สัก\s*เพลง|อะไรก็ได้เลย|อะไรก็ได้)\s*/gi, " ")
    .replace(/(ให้\s*นีว่า\s*)?(เลือก|สุ่ม|pick|choose)\s*/gi, " ")
    .replace(/(เปิด|เล่น|ฟัง|หา|search|play|open)\s*/gi, "")
    .replace(/(เพลง|music|song|track|artist|ศิลปิน)\s*/gi, "")
    .replace(/(ให้หน่อย|หน่อย|ด้วย|ครับ|ค่ะ|คับ|จ้า|please|เอา\s*สัก|สัก)\s*/gi, " ")
    .replace(/\b(on|in|บน|ใน)\s*(youtube music|youtubemusic|youtube|yt|spotify|apple music|applemusic|soundcloud)\b/gi, "")
    .replace(/(บน|ใน)\s*(ยูทูปมิวสิค|ยูทูป|สปอติฟาย)/gi, "")
    .replace(/^\s*(ขอ|ของ|หา|search for)\s*/i, "")
    .trim();
}

function extractKnownSiteFromSentence(command) {
  if (!/(เปิด|เข้า|open|go|navigate)/i.test(command)) {
    return "";
  }

  const compact = command.toLowerCase().replace(/\s+/g, "");
  const siteAliases = {
    youtube: "youtube",
    youtubemusic: "youtube music",
    yt: "yt",
    ยูทูป: "ยูทูป",
    facebook: "facebook",
    fb: "fb",
    เฟสบุ๊ค: "เฟสบุ๊ค",
    เฟส: "เฟส",
    google: "google",
    googlemaps: "google maps",
    maps: "maps",
    map: "maps",
    กูเกิล: "กูเกิล",
    gmail: "gmail",
    discord: "discord",
  };

  for (const [alias, target] of Object.entries(siteAliases)) {
    if (compact.includes(alias)) {
      return target;
    }
  }

  return "";
}

function cleanNavigationTarget(value) {
  return String(value || "")
    .trim()
    .replace(/^(หน้า|เพจ|เว็บ|เว็ป|website|site|app|แอป|แอพ)\s*/i, "")
    .replace(/\s*(ใน\s*(tab|แท็บ)\s*ใหม่|แท็บใหม่|tab ใหม่|new tab)$/i, "")
    .replace(/\s*(หน้า|เพจ|เว็บ|เว็ป|website|site|app|แอป|แอพ)$/i, "")
    .trim();
}

function parseAIOSActions(result) {
  const candidates = [
    result?.response,
    result?.output,
    result,
  ];

  for (const candidate of candidates) {
    const parsed = parseActionPayload(candidate);
    if (parsed.length > 0) {
      return parsed;
    }
  }

  return [];
}

function parseActionPayload(value) {
  if (!value) {
    return [];
  }

  if (typeof value === "object") {
    return normalizeActions(value.web_actions || value.actions || []);
  }

  if (typeof value !== "string") {
    return [];
  }

  const jsonText = extractJson(value);
  if (!jsonText) {
    return [];
  }

  try {
    const parsed = JSON.parse(jsonText);
    return normalizeActions(parsed.web_actions || parsed.actions || []);
  } catch {
    return [];
  }
}

function extractJson(text) {
  const fenced = text.match(/```(?:json)?\s*([\s\S]*?)```/i);
  if (fenced?.[1]) {
    return fenced[1].trim();
  }

  const start = text.indexOf("{");
  const end = text.lastIndexOf("}");
  if (start >= 0 && end > start) {
    return text.slice(start, end + 1);
  }

  return "";
}

function normalizeActions(actions) {
  if (!Array.isArray(actions)) {
    return [];
  }

  return actions
    .map(normalizeAction)
    .filter((action) => action && ACTION_TYPES.has(action.type))
    .map((action) => ({
      ...action,
      description: describeAction(action),
    }));
}

function filterActionsForCommand(actions, command, pageContext) {
  if (!Array.isArray(actions) || actions.length === 0) {
    return [];
  }

  return actions.filter((action) => isActionSafeForCommand(action, command, pageContext));
}

function isActionSafeForCommand(action, command, pageContext) {
  if (!action || !ACTION_TYPES.has(action.type)) {
    return false;
  }

  if (["navigate_to_url", "scroll", "extract_page", "press", "open_tab", "close_tab", "switch_tab", "reload_tab", "media_play", "media_pause", "media_mute", "media_unmute", "media_volume", "media_seek"].includes(action.type)) {
    return true;
  }

  if (action.type === "fill") {
    return Boolean(action.selector && action.value !== undefined);
  }

  if (action.type === "click_text") {
    return Boolean(action.text && commandMentionsLabel(command, action.text));
  }

  if (action.type === "click_selector") {
    const selector = String(action.selector || "");
    if (!selector) {
      return false;
    }

    const elementInfo = findContextElementBySelector(selector, pageContext);
    const label = elementInfo?.label || getElementLabel(safeQuerySelector(selector));
    const positionalSelector = /nth-of-type|nth-child|>\s*[a-z]+$/i.test(selector);

    if (!label) {
      return false;
    }

    if (positionalSelector && !commandMentionsLabel(command, label)) {
      return false;
    }

    return commandMentionsLabel(command, label) || isHighConfidenceIntentLabel(command, label);
  }

  return false;
}

function findContextElementBySelector(selector, pageContext) {
  const elements = Array.isArray(pageContext?.interactiveElements) ? pageContext.interactiveElements : [];
  return elements.find((element) => element.selector === selector) || null;
}

function commandMentionsLabel(command, label) {
  const commandText = normalizeIntentText(command);
  const labelText = normalizeIntentText(label);
  if (!commandText || !labelText) {
    return false;
  }

  if (commandText.includes(labelText) || labelText.includes(commandText)) {
    return true;
  }

  const labelWords = labelText.split(" ").filter((word) => word.length >= 3);
  return labelWords.some((word) => commandText.includes(word));
}

function isHighConfidenceIntentLabel(command, label) {
  const commandText = normalizeIntentText(command);
  const labelText = normalizeIntentText(label);
  const intentMap = [
    {
      triggers: ["สมัคร", "ลงทะเบียน", "register", "signup", "sign up", "join", "create account"],
      labels: ["สมัคร", "ลงทะเบียน", "register", "signup", "sign up", "join", "create account", "get started", "try niva"],
    },
    {
      triggers: ["login", "log in", "signin", "sign in", "เข้าสู่ระบบ", "ล็อกอิน"],
      labels: ["login", "log in", "signin", "sign in", "เข้าสู่ระบบ", "ล็อกอิน"],
    },
    {
      triggers: ["roadmap", "แผน", "แผนงาน"],
      labels: ["roadmap"],
    },
  ];

  return intentMap.some((item) => (
    item.triggers.some((trigger) => commandText.includes(normalizeIntentText(trigger)))
    && item.labels.some((candidate) => labelText.includes(normalizeIntentText(candidate)))
  ));
}

function normalizeAction(action) {
  if (!action) {
    return null;
  }

  const input = action.input && typeof action.input === "object" ? action.input : {};
  const typeMap = {
    "browser.navigate_to_url": "navigate_to_url",
    "browser.click_text": "click_text",
    "browser.click_selector": "click_selector",
    "browser.fill": "fill",
    "browser.press": "press",
    "browser.scroll": "scroll",
    "browser.extract_page": "extract_page",
    "browser.open_tab": "open_tab",
    "browser.close_tab": "close_tab",
    "browser.switch_tab": "switch_tab",
    "browser.reload": "reload_tab",
    "browser.media_play": "media_play",
    "browser.media_pause": "media_pause",
    "browser.media_mute": "media_mute",
    "browser.media_unmute": "media_unmute",
    "browser.media_volume": "media_volume",
    "browser.media_seek": "media_seek",
  };

  return {
    ...action,
    ...input,
    type: typeMap[action.type] || action.type,
  };
}

function appendApproval(container, actions, goal = "") {
  const card = document.createElement("div");
  card.className = "aios-approval";
  card.innerHTML = `
    <strong>ให้ NIVA ทำบนเว็บนี้ไหม?</strong>
    <p>นีว่าจะรัน ${actions.length} ขั้นตอนบนหน้าปัจจุบัน ตรวจดูก่อนกดอนุมัติค่ะ</p>
    <ol>${actions.map((action) => `<li>${escapeHtml(describeAction(action))}</li>`).join("")}</ol>
    <div class="aios-approval-actions">
      <button class="aios-approve" type="button">อนุมัติ</button>
      <button class="aios-reject" type="button">ยกเลิก</button>
    </div>
  `;

  container.appendChild(card);
  container.scrollTop = container.scrollHeight;

  card.querySelector(".aios-approve").addEventListener("click", async () => {
    card.remove();
    announceNavigationSuccess(container, actions);
    const timeline = appendExecutionTimeline(container, actions);

    try {
      const results = await executeActions(actions, timeline, goal);
      const reply = formatActionResults(results);
      appendMessage(container, reply, "assistant");
      speakReplyFromPrefs(reply);
    } catch (error) {
      markTimelineFailed(timeline, error instanceof Error ? error.message : "Web automation failed");
      appendMessage(
        container,
        error instanceof Error ? error.message : "Web automation failed",
        "error",
      );
    }
  });

  card.querySelector(".aios-reject").addEventListener("click", () => {
    card.remove();
    appendMessage(container, "ยกเลิก web automation แล้ว", "system");
  });
}

function appendSearchChoice(container, choice) {
  const query = choice?.query || "";
  const platforms = getSearchChoicePlatforms(choice);
  const card = document.createElement("div");
  card.className = "aios-search-choice";
  card.innerHTML = `
    <strong>จะค้นหาในไหนคะ?</strong>
    <p>เลือกเว็บก่อน แล้วนีว่าจะค้นหา “${escapeHtml(query)}” ให้ทันทีค่ะ</p>
    <div class="aios-search-choice-actions">
      ${platforms.map((platform) => `
        <button type="button" data-platform="${platform}">
          ${escapeHtml(getSearchPlatformLabel(platform))}
        </button>
      `).join("")}
    </div>
  `;

  container.appendChild(card);
  container.scrollTop = container.scrollHeight;

  card.querySelectorAll("button[data-platform]").forEach((button) => {
    button.addEventListener("click", async () => {
      const platform = button.dataset.platform || "google";
      const action = {
        type: "navigate_to_url",
        url: buildSearchUrl(platform, query),
        searchPlatform: platform,
        searchQuery: query,
        autoPlayFirst: Boolean(choice?.autoPlayFirst && platform === "youtube"),
      };
      card.remove();
      appendMessage(container, `ค้นหาใน ${getSearchPlatformLabel(platform)}: ${query}`, "assistant");
      persistContainerMessagesNow(container);
      const timeline = appendExecutionTimeline(container, [action]);
      try {
        const results = await executeActions([action], timeline);
        const reply = formatActionResults(results);
        appendMessage(container, reply, "assistant");
        speakReplyFromPrefs(reply);
      } catch (error) {
        markTimelineFailed(timeline, error instanceof Error ? error.message : "Search navigation failed");
        appendMessage(container, error instanceof Error ? error.message : "Search navigation failed", "error");
      }
    });
  });
}

function getSearchChoicePlatforms(choice) {
  if (choice?.intent === "music") {
    return ["youtube", "youtube_music", "spotify", "soundcloud"];
  }

  if (isFacebookPage()) {
    return ["facebook_posts", "facebook", "google", "youtube"];
  }

  return ["google", "youtube", "facebook", "spotify", "youtube_music"];
}

function announceNavigationSuccess(container, actions) {
  for (const action of actions) {
    if (action.type !== "navigate_to_url") {
      continue;
    }

    const url = normalizeUrl(action.url || action.href || action.value);
    if (url) {
      if (action.mapQuery) {
        appendMessage(
          container,
          `เปิด Google Maps ให้แล้วค่ะ: ${formatDisplayUrl(url)}\nMaps จะใช้ตำแหน่งเครื่อง/เบราว์เซอร์ของคุณเพื่อเรียงสถานที่ใกล้สุดให้ก่อน ถ้าเบราว์เซอร์ถาม location ให้กดอนุญาตนะคะ`,
          "assistant",
        );
        continue;
      }
      appendMessage(container, `เปิดสำเร็จแล้ว: ${formatDisplayUrl(url)}`, "assistant");
    }
  }
}

async function executeActions(actions, timeline = null, goal = "") {
  const results = [];

  for (const [index, action] of actions.entries()) {
    updateTimelineStep(timeline, index, "running");
    try {
      const result = await executeAction(action);
      results.push(result);
      updateTimelineStep(timeline, index, "done");
    } catch (error) {
      updateTimelineStep(timeline, index, "failed");
      throw error;
    }
  }

  if (goal) {
    const observation = await chrome.runtime.sendMessage({
      type: "AI_OS_BROWSER_OBSERVE",
      payload: { goal, context: collectPageContext(), actionsTaken: actions, maxSteps: 8 },
    });
    results.push({
      type: "verification",
      ...(observation?.result || { done: false, reason: observation?.error || "Verification unavailable" }),
    });
  }

  return results;
}

function appendExecutionTimeline(container, actions) {
  const card = document.createElement("div");
  card.className = "aios-execution";
  card.innerHTML = `
    <strong>NIVA browser agent</strong>
    <ol>
      ${actions.map((action, index) => `
        <li data-step="${index}" data-status="queued">
          <span class="aios-step-dot"></span>
          <span>${escapeHtml(describeAction(action))}</span>
          <small>queued</small>
        </li>
      `).join("")}
    </ol>
  `;
  container.appendChild(card);
  container.scrollTop = container.scrollHeight;
  return card;
}

function updateTimelineStep(timeline, index, status) {
  if (!timeline) {
    return;
  }

  const step = timeline.querySelector(`[data-step="${index}"]`);
  if (!step) {
    return;
  }

  step.setAttribute("data-status", status);
  const label = step.querySelector("small");
  if (label) {
    label.textContent = status;
  }
}

function markTimelineFailed(timeline, message) {
  if (!timeline) {
    return;
  }

  const error = document.createElement("p");
  error.className = "aios-execution-error";
  error.textContent = message;
  timeline.appendChild(error);
}

async function executeAction(action) {
  if (["open_tab", "close_tab", "switch_tab", "reload_tab"].includes(action.type)) {
    const controlMap = { open_tab: "open_tab", close_tab: "close_tab", switch_tab: "switch_tab", reload_tab: "reload" };
    const response = await chrome.runtime.sendMessage({
      type: "AI_OS_BROWSER_CONTROL",
      payload: { action: controlMap[action.type], url: action.url, tabId: action.tabId, active: action.active },
    });
    if (!response?.ok) throw new Error(response?.error || "Browser tab action failed");
    return { action: describeAction(action), status: "success", type: action.type, output: response.result };
  }

  if (action.type.startsWith("media_")) {
    const media = findPrimaryMedia();
    if (!media) throw new Error("ไม่พบวิดีโอหรือเสียงที่ควบคุมได้ในหน้านี้");
    if (action.type === "media_play") await media.play();
    if (action.type === "media_pause") media.pause();
    if (action.type === "media_mute") media.muted = true;
    if (action.type === "media_unmute") media.muted = false;
    if (action.type === "media_volume") {
      const volume = Math.max(0, Math.min(1, Number(action.volume ?? action.value ?? 1)));
      media.volume = volume;
      media.muted = volume === 0;
    }
    if (action.type === "media_seek") {
      const seconds = Number(action.seconds ?? action.value ?? 0);
      media.currentTime = Math.max(0, Math.min(Number.isFinite(media.duration) ? media.duration : seconds, seconds));
    }
    return { action: describeAction(action), status: "success", type: action.type, paused: media.paused, muted: media.muted, volume: media.volume, currentTime: media.currentTime };
  }

  if (action.type === "navigate_to_url") {
    const url = normalizeUrl(action.url || action.href || action.value);
    if (!url) {
      throw new Error("Missing URL for navigation");
    }
    await rememberPendingAssistantFollow(action, url);
    if (action.autoPlayFirst) {
      await rememberPendingMusicAutoplay(action);
    }
    if (action.autoClickFirstResult) {
      await rememberPendingSearchResultAutorun(action);
    }
    location.assign(url);
    if (action.autoPlayFirst) {
      window.setTimeout(() => runPendingMusicAutoplayForCurrentUrl(null), 1_200);
    }
    if (action.autoClickFirstResult) {
      window.setTimeout(() => runPendingSearchResultAutorun(null), 1_400);
    }
    return {
      action: describeAction(action),
      status: "success",
      type: action.type,
      url,
      searchPlatform: action.searchPlatform || action.platform || "",
      searchQuery: action.searchQuery || action.query || "",
      autoPlayFirst: Boolean(action.autoPlayFirst),
      autoClickFirstResult: Boolean(action.autoClickFirstResult),
      mapQuery: action.mapQuery || "",
    };
  }

  if (action.type === "click_text") {
    const target = findClickableByText(action.text);
    if (!target) {
      throw new Error(`Cannot find clickable text: ${action.text}`);
    }
    target.scrollIntoView({ block: "center", inline: "center" });
    activateElement(target);
    return {
      action: describeAction(action),
      status: "success",
      type: action.type,
      label: getElementLabel(target),
    };
  }

  if (action.type === "click_selector") {
    const target = safeQuerySelector(action.selector);
    if (!target) {
      throw new Error(`Cannot find selector: ${action.selector}`);
    }
    const label = getElementLabel(target);
    target.scrollIntoView({ block: "center", inline: "center" });
    activateElement(target);
    return {
      action: describeAction(action),
      status: "success",
      type: action.type,
      label,
    };
  }

  if (action.type === "fill") {
    const target = safeQuerySelector(action.selector);
    if (!target) {
      throw new Error(`Cannot find input selector: ${action.selector}`);
    }
    fillElement(target, action.value || "");
    return {
      action: describeAction(action),
      status: "success",
      type: action.type,
      value: action.value || "",
      siteSearch: Boolean(action.siteSearch),
      siteName: action.siteName || "",
    };
  }

  if (action.type === "press") {
    const target = safeQuerySelector(action.selector) || document.activeElement || document.body;
    target.focus?.();
    const eventOptions = {
      key: action.key || "Enter",
      bubbles: true,
      cancelable: true,
    };
    target.dispatchEvent(new KeyboardEvent("keydown", eventOptions));
    target.dispatchEvent(new KeyboardEvent("keypress", eventOptions));
    target.dispatchEvent(new KeyboardEvent("keyup", eventOptions));
    if ((action.key || "Enter") === "Enter") {
      const form = target.closest?.("form");
      if (form?.requestSubmit) {
        form.requestSubmit();
      } else if (form) {
        form.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
      }
      if (action.autoClickFirstResult) {
        await rememberPendingSearchResultAutorun(action);
        window.setTimeout(() => runPendingSearchResultAutorun(null), 1_400);
      }
    }
    return {
      action: describeAction(action),
      status: "success",
      type: action.type,
      key: action.key || "Enter",
      siteSearch: Boolean(action.siteSearch),
      siteName: action.siteName || "",
      searchQuery: action.searchQuery || "",
      autoClickFirstResult: Boolean(action.autoClickFirstResult),
    };
  }

  if (action.type === "scroll") {
    const amount = Number(action.amount || 600);
    const y = action.direction === "up" ? -amount : amount;
    window.scrollBy({
      top: y,
      behavior: "smooth",
    });
    return {
      action: describeAction(action),
      status: "success",
      type: action.type,
      direction: action.direction || "down",
    };
  }

  if (action.type === "extract_page") {
    return {
      action: describeAction(action),
      status: "success",
      output: collectPageContext().pageText,
    };
  }

  throw new Error(`Unsupported action: ${action.type}`);
}

function findPrimaryMedia() {
  const media = Array.from(document.querySelectorAll("video, audio")).filter(isVisibleElement);
  return media.find((item) => !item.paused) || media.sort((a, b) => (b.clientWidth * b.clientHeight) - (a.clientWidth * a.clientHeight))[0] || null;
}

async function rememberPendingAssistantFollow(action, url) {
  try {
    await chrome.storage.local.set({
      [ASSISTANT_FOLLOW_KEY]: {
        createdAt: Date.now(),
        url,
        label: describeAction(action),
        actions: Array.isArray(action.followUpActions) ? action.followUpActions.slice(0, 4) : [],
      },
    });
  } catch {
    // Following the assistant across navigation is best-effort.
  }
}

async function restorePendingAssistantFollow(openAssistantPanel, container) {
  let pending = null;
  try {
    const stored = await chrome.storage.local.get(ASSISTANT_FOLLOW_KEY);
    pending = stored[ASSISTANT_FOLLOW_KEY];
  } catch {
    return;
  }

  if (!pending || Date.now() - Number(pending.createdAt || 0) > 30_000) {
    return;
  }

  const targetUrl = String(pending.url || "");
  if (targetUrl && !isSameNavigationTarget(location.href, targetUrl)) {
    return;
  }

  try {
    await chrome.storage.local.remove(ASSISTANT_FOLLOW_KEY);
  } catch {
    // Storage cleanup is not critical.
  }

  window.setTimeout(() => {
    openAssistantPanel({ focusInput: false });
    runPendingFollowUpActions(container, pending.actions);
  }, 260);
}

async function runPendingFollowUpActions(container, actions) {
  const safeActions = normalizeActions(actions).filter((action) => action.type !== "navigate_to_url");
  if (safeActions.length === 0) {
    appendMessage(container, "นีว่าตามมาหน้านี้แล้วค่ะ สั่งต่อได้เลย", "assistant");
    return;
  }

  try {
    const readyActions = await waitForFollowUpActions(safeActions);
    if (readyActions.length === 0) {
      appendMessage(container, "นีว่าตามมาหน้านี้แล้วค่ะ แต่ยังไม่เจอปุ่มที่ต้องกด ลองบอกชื่อปุ่มบนหน้านี้อีกทีได้เลย", "error");
      return;
    }

    appendMessage(container, "นีว่าตามมาหน้านี้แล้วค่ะ กำลังทำขั้นต่อไปให้เลย", "assistant");
    const timeline = appendExecutionTimeline(container, readyActions);
    const results = await executeActions(readyActions, timeline);
    const reply = formatActionResults(results);
    appendMessage(container, reply, "assistant");
    speakReplyFromPrefs(reply);
  } catch (error) {
    appendMessage(container, error instanceof Error ? error.message : "ทำขั้นต่อไปไม่สำเร็จ", "error");
  }
}

function waitForFollowUpActions(actions) {
  return new Promise((resolve) => {
    const deadline = Date.now() + 12_000;

    const find = () => {
      const ready = actions
        .map((action) => resolveFollowUpAction(action))
        .filter(Boolean);
      if (ready.length > 0 || Date.now() > deadline) {
        resolve(ready);
        return;
      }
      window.setTimeout(find, 450);
    };

    find();
  });
}

function resolveFollowUpAction(action) {
  if (action.type !== "click_text") {
    return action;
  }

  const labels = Array.from(new Set([action.text, ...(Array.isArray(action.alternateTexts) ? action.alternateTexts : [])].filter(Boolean)));
  for (const label of labels) {
    const target = findClickableByText(label);
    if (target) {
      return {
        ...action,
        text: label,
        description: action.description || `Click "${label}"`,
      };
    }
  }

  return null;
}

function isSameNavigationTarget(currentUrl, targetUrl) {
  try {
    const current = new URL(currentUrl);
    const target = new URL(targetUrl);
    return current.hostname.replace(/^www\./, "") === target.hostname.replace(/^www\./, "");
  } catch {
    return false;
  }
}

function findClickableByText(text) {
  const normalizedText = String(text || "").trim().toLowerCase();
  if (!normalizedText) {
    return null;
  }

  const candidates = Array.from(
    document.querySelectorAll(
      "button, a, input[type='button'], input[type='submit'], [role='button'], label",
    ),
  )
    .filter((element) => !element.closest(`#${ROOT_ID}`))
    .filter(isVisibleElement);

  return candidates.find((element) => {
    const label = getElementLabel(element).toLowerCase();
    return label.includes(normalizedText) || normalizedText.includes(label);
  });
}

function activateElement(element) {
  element.focus?.({ preventScroll: true });

  const anchor = element.closest?.("a[href]");
  const href = anchor?.href;

  for (const eventType of ["pointerdown", "mousedown", "mouseup", "click"]) {
    if (eventType.startsWith("pointer") && typeof PointerEvent === "undefined") {
      continue;
    }

    const event = eventType.startsWith("pointer")
      ? new PointerEvent(eventType, {
        bubbles: true,
        cancelable: true,
        pointerType: "mouse",
        isPrimary: true,
      })
      : new MouseEvent(eventType, {
        bubbles: true,
        cancelable: true,
        view: window,
      });
    element.dispatchEvent(event);
  }

  element.click?.();

  if (href && location.href !== href) {
    window.setTimeout(() => {
      if (location.href !== href) {
        location.assign(href);
      }
    }, 120);
  }
}

async function rememberPendingMusicAutoplay(action) {
  try {
    await chrome.storage.local.set({
      [MUSIC_AUTOPLAY_KEY]: {
        createdAt: Date.now(),
        query: action.query || "",
        platform: action.platform || "youtube",
      },
    });
  } catch {
    // Autoplay is best-effort; navigation should continue even if storage fails.
  }
}

async function rememberPendingSearchResultAutorun(action) {
  try {
    await chrome.storage.local.set({
      [SEARCH_RESULT_AUTORUN_KEY]: {
        createdAt: Date.now(),
        query: action.searchQuery || action.query || action.value || "",
        platform: action.searchPlatform || action.platform || getCurrentSiteName(),
      },
    });
  } catch {
    // Search-result autorun is best-effort.
  }
}

async function runPendingMusicAutoplay(container) {
  if (!isYouTubeSearchPage()) {
    return;
  }

  await runPendingMusicAutoplayForCurrentUrl(container);
}

async function runPendingMusicAutoplayForCurrentUrl(container) {
  if (!isYouTubeSearchPage()) {
    return;
  }

  let pending = null;
  try {
    const stored = await chrome.storage.local.get(MUSIC_AUTOPLAY_KEY);
    pending = stored[MUSIC_AUTOPLAY_KEY];
  } catch {
    return;
  }

  const autoplayFromUrl =
    new URLSearchParams(location.search).get("niva_autoplay") === "1" ||
    new URLSearchParams(location.hash.slice(1)).get("niva_autoplay") === "1";
  if ((!pending || Date.now() - Number(pending.createdAt || 0) > 45_000) && autoplayFromUrl) {
    pending = {
      createdAt: Date.now(),
      query: new URLSearchParams(location.search).get("search_query") || "",
      platform: "youtube",
    };
  }

  if (!pending || Date.now() - Number(pending.createdAt || 0) > 45_000) {
    return;
  }

  try {
    const target = await waitForFirstYouTubePlayableResult();
    if (!target) {
      if (container) {
        appendMessage(container, "เปิด YouTube แล้วค่ะ แต่ยังไม่เจอเพลงแรกให้กด ลองกดเองจากผลลัพธ์ที่เห็นได้เลย", "system");
      }
      return;
    }

    if (container) {
      appendMessage(container, "เจอเพลงแล้วค่ะ กำลังกดเพลงแรกให้เลย", "assistant");
    }
    await rememberPendingYouTubePlayback(pending);
    prepareYouTubeAutoplayTarget(target);
    activateElement(target);
  } finally {
    try {
      await chrome.storage.local.remove(MUSIC_AUTOPLAY_KEY);
    } catch {
      // Ignore cleanup failures.
    }
  }
}

async function rememberPendingYouTubePlayback(pending) {
  try {
    await chrome.storage.local.set({
      [MUSIC_PLAYBACK_KEY]: {
        createdAt: Date.now(),
        query: pending?.query || "",
        platform: "youtube",
      },
    });
  } catch {
    // Playback retry is best-effort; the watch URL still carries autoplay=1.
  }
}

function prepareYouTubeAutoplayTarget(target) {
  const anchor = target?.closest?.("a[href]") || target;
  const rawHref = anchor?.href || anchor?.getAttribute?.("href");
  if (!rawHref) return;

  try {
    const url = new URL(rawHref, location.origin);
    url.searchParams.set("autoplay", "1");
    url.searchParams.set("niva_play", "1");
    anchor.href = url.href;
  } catch {
    // Keep the original YouTube result URL when it cannot be normalized.
  }
}

async function runPendingYouTubePlayback(container) {
  if (!isYouTubeWatchPage()) return;

  let pending = null;
  try {
    const stored = await chrome.storage.local.get(MUSIC_PLAYBACK_KEY);
    pending = stored[MUSIC_PLAYBACK_KEY];
  } catch {
    return;
  }

  const requestedByUrl = new URLSearchParams(location.search).get("niva_play") === "1";
  if ((!pending || Date.now() - Number(pending.createdAt || 0) > 60_000) && requestedByUrl) {
    pending = { createdAt: Date.now(), platform: "youtube" };
  }
  if (!pending || Date.now() - Number(pending.createdAt || 0) > 60_000) return;

  const media = await waitForYouTubeMedia();
  if (!media) {
    if (container) appendMessage(container, "เปิดคลิปแล้ว แต่ยังไม่พบตัวเล่นวิดีโอของ YouTube", "system");
    return;
  }

  try {
    await chrome.runtime.sendMessage({
      type: "AI_OS_BROWSER_CONTROL",
      payload: { action: "unmute_tab" },
    });
  } catch {
    // The page-level media controls below still work when tab control is unavailable.
  }

  media.muted = false;
  if (media.volume === 0) media.volume = 0.75;

  try {
    if (media.paused || media.ended) await media.play();
  } catch {
    // The toolbar button toggles play/pause; autoplay may have started while
    // play() was pending. Only use the explicit large Play control if paused.
    const playButton = document.querySelector("button.ytp-large-play-button");
    if (media.paused && playButton) activateElement(playButton);
    try {
      if (media.paused || media.ended) await media.play();
    } catch {
      // A browser-level autoplay policy may still require one physical click.
    }
  }

  if (!media.paused) {
    try {
      await chrome.storage.local.remove(MUSIC_PLAYBACK_KEY);
    } catch {
      // Ignore cleanup failures after playback has started.
    }
    if (container) appendMessage(container, "เปิดคลิปและเริ่มเล่นเพลงให้แล้วค่ะ", "assistant");
  }
}

function waitForYouTubeMedia() {
  return new Promise((resolve) => {
    const deadline = Date.now() + 15_000;
    const find = () => {
      const media = document.querySelector("video.html5-main-video") || findPrimaryMedia();
      if (media || Date.now() > deadline) {
        resolve(media || null);
        return;
      }
      window.setTimeout(find, 400);
    };
    find();
  });
}

async function runPendingSearchResultAutorun(container) {
  let pending = null;
  try {
    const stored = await chrome.storage.local.get(SEARCH_RESULT_AUTORUN_KEY);
    pending = stored[SEARCH_RESULT_AUTORUN_KEY];
  } catch {
    return;
  }

  if (!pending || Date.now() - Number(pending.createdAt || 0) > 45_000) {
    return;
  }

  try {
    const target = await waitForFirstSearchResult();
    if (!target) {
      if (container) {
        appendMessage(container, "ค้นหาให้แล้วค่ะ แต่ยังไม่เจอผลลัพธ์แรกที่ปลอดภัยพอให้กดเอง", "system");
      }
      return;
    }

    if (container) {
      appendMessage(container, "เจอผลลัพธ์แรกแล้วค่ะ กำลังกดเข้าให้เลย", "assistant");
    }
    activateElement(target);
  } finally {
    try {
      await chrome.storage.local.remove(SEARCH_RESULT_AUTORUN_KEY);
    } catch {
      // Ignore cleanup failures.
    }
  }
}

function installYouTubeAutoplayWatcher(container) {
  if (!/(^|\.)youtube\.com$/i.test(location.hostname)) {
    return;
  }

  let lastUrl = location.href;
  window.setInterval(() => {
    if (location.href === lastUrl) {
      return;
    }
    lastUrl = location.href;
    window.setTimeout(() => {
      runPendingMusicAutoplay(container);
      runPendingYouTubePlayback(container);
    }, 700);
  }, 500);
}

function installSearchResultAutorunWatcher(container) {
  let lastUrl = location.href;
  window.setInterval(() => {
    if (location.href === lastUrl) {
      return;
    }
    lastUrl = location.href;
    window.setTimeout(() => {
      runPendingSearchResultAutorun(container);
      runMarkedSearchResultAutorun();
    }, 700);
  }, 600);
}

function isYouTubeSearchPage() {
  return (
    /(^|\.)youtube\.com$/i.test(location.hostname) &&
    location.pathname === "/results" &&
    new URLSearchParams(location.search).has("search_query")
  );
}

function isYouTubeWatchPage() {
  return (
    /(^|\.)youtube\.com$/i.test(location.hostname) &&
    location.pathname === "/watch" &&
    new URLSearchParams(location.search).has("v")
  );
}

function waitForFirstYouTubePlayableResult() {
  return new Promise((resolve) => {
    const deadline = Date.now() + 12_000;

    const find = () => {
      const target = findFirstYouTubePlayableResult();
      if (target || Date.now() > deadline) {
        resolve(target);
        return;
      }
      window.setTimeout(find, 450);
    };

    find();
  });
}

function waitForFirstSearchResult() {
  return new Promise((resolve) => {
    const deadline = Date.now() + 12_000;

    const find = () => {
      const target = findFirstSearchResult();
      if (target || Date.now() > deadline) {
        resolve(target);
        return;
      }
      window.setTimeout(find, 450);
    };

    find();
  });
}

function findFirstYouTubePlayableResult() {
  const selectors = [
    "ytd-video-renderer a#video-title[href^='/watch']",
    "ytd-video-renderer a#video-title[href*='watch?v=']",
    "ytd-video-renderer a[href*='watch?v=']",
    "ytd-rich-item-renderer a#video-title-link[href^='/watch']",
    "ytd-rich-grid-media a#video-title-link[href^='/watch']",
    "ytd-rich-grid-media a[href*='watch?v=']",
    "ytd-compact-video-renderer a[href*='watch?v=']",
    "a#video-title[href^='/watch']",
    "a#video-title-link[href^='/watch']",
    "a[href^='/watch'][aria-label]",
    "a.yt-simple-endpoint[href*='watch?v=']",
    "a[href*='/watch?v=']",
  ];

  for (const selector of selectors) {
    const match = Array.from(document.querySelectorAll(selector)).find((element) => {
      const href = element.getAttribute("href") || "";
      return isYouTubePlayableHref(href) && !element.closest(`#${ROOT_ID}`);
    });
    if (match) {
      return match;
    }
  }

  return null;
}

function findFirstSearchResult() {
  if (isYouTubeSearchPage()) {
    return findFirstYouTubePlayableResult();
  }

  const selectors = [
    "[data-testid='search-result'] a[href]",
    "[data-testid='result'] a[href]",
    "[role='main'] article a[href]",
    "[role='main'] [role='article'] a[href]",
    "[role='main'] a[href]",
    "main article a[href]",
    "main a[href]",
    "[data-testid='game-card'] a[href]",
    "[data-testid='experience-tile'] a[href]",
    "a[href]",
  ];

  for (const selector of selectors) {
    const match = Array.from(document.querySelectorAll(selector)).find((element) => (
      isLikelySearchResultLink(element)
    ));
    if (match) {
      return match;
    }
  }

  return null;
}

function isLikelySearchResultLink(element) {
  if (!element || element.closest(`#${ROOT_ID}`) || !isVisibleElement(element)) {
    return false;
  }

  const href = element.href || element.getAttribute("href") || "";
  if (!href || href.startsWith("#") || /^javascript:/i.test(href)) {
    return false;
  }

  const label = normalizeIntentText(getElementLabel(element));
  const rect = element.getBoundingClientRect();
  if (rect.top < 80 || rect.width < 30 || rect.height < 18) {
    return false;
  }

  const blocked = /(privacy|terms|login|sign in|signup|register|help|settings|notifications|messages|profile|account|menu|home|หน้าแรก|เข้าสู่ระบบ|สมัคร|แจ้งเตือน|ข้อความ)/i;
  if (blocked.test(label) || blocked.test(href)) {
    return false;
  }

  if (/(^|\.)youtube\.com$/i.test(location.hostname)) {
    return isYouTubePlayableHref(href);
  }

  return label.length >= 2 || element.querySelector("img, picture, video");
}

function isYouTubePlayableHref(href) {
  const value = String(href || "");
  if (!value.includes("watch?v=")) {
    return false;
  }
  return !/(list=|\/shorts\/|channel\/|@|playlist)/i.test(value);
}

function fillElement(element, value) {
  element.scrollIntoView({ block: "center", inline: "center" });
  element.focus();

  if ("value" in element) {
    const prototype = Object.getPrototypeOf(element);
    const descriptor = Object.getOwnPropertyDescriptor(prototype, "value");
    if (descriptor?.set) {
      descriptor.set.call(element, value);
    } else {
      element.value = value;
    }
  } else {
    element.textContent = value;
  }

  element.dispatchEvent(new InputEvent("input", { bubbles: true, inputType: "insertText", data: value }));
  element.dispatchEvent(new Event("change", { bubbles: true }));
}

function isVisibleElement(element) {
  const rect = element.getBoundingClientRect();
  const style = window.getComputedStyle(element);
  return rect.width > 0 && rect.height > 0 && style.visibility !== "hidden" && style.display !== "none";
}

function getElementLabel(element) {
  if (!element) {
    return "";
  }

  return (
    element.getAttribute("aria-label") ||
    element.getAttribute("title") ||
    element.value ||
    element.innerText ||
    element.textContent ||
    ""
  ).trim();
}

function describeAction(action) {
  if (action.type === "navigate_to_url") {
    if (action.mapQuery) {
      return `เปิด Google Maps หา "${action.mapQuery}"`;
    }
    if (action.searchQuery) {
      return `ค้นหา "${action.searchQuery}" ใน ${getSearchPlatformLabel(action.searchPlatform)}`;
    }
    return `เปิดเว็บ ${normalizeUrl(action.url || action.href || action.value) || ""}`;
  }
  if (action.type === "click_text") {
    return `กดปุ่ม/ลิงก์ "${action.text || ""}"`;
  }
  if (action.type === "click_selector") {
    const label = getElementLabel(safeQuerySelector(action.selector));
    return label ? `กดปุ่ม/ลิงก์ "${label}"` : `กด element ที่เลือกไว้`;
  }
  if (action.type === "fill") {
    return `กรอก "${action.value || ""}"`;
  }
  if (action.type === "press") {
    return `กดปุ่มคีย์บอร์ด ${action.key || "Enter"}`;
  }
  if (action.type === "scroll") {
    return `เลื่อนหน้า ${action.direction === "up" ? "ขึ้น" : "ลง"}`;
  }
  if (action.type === "extract_page") {
    return "อ่านข้อความที่เห็นบนหน้าเว็บ";
  }
  if (action.type === "open_tab") return `เปิดแท็บใหม่ ${action.url || ""}`;
  if (action.type === "close_tab") return "ปิดแท็บ";
  if (action.type === "switch_tab") return `สลับไปแท็บ ${action.tabId || ""}`;
  if (action.type === "reload_tab") return "โหลดแท็บใหม่";
  if (action.type === "media_play") return "เล่นสื่อ";
  if (action.type === "media_pause") return "หยุดสื่อชั่วคราว";
  if (action.type === "media_mute") return "ปิดเสียงสื่อ";
  if (action.type === "media_unmute") return "เปิดเสียงสื่อ";
  if (action.type === "media_volume") return `ปรับระดับเสียงเป็น ${Math.round(Number(action.volume ?? action.value ?? 1) * 100)}%`;
  if (action.type === "media_seek") return `เลื่อนไปวินาทีที่ ${Number(action.seconds ?? action.value ?? 0)}`;
  return action.type || "Unknown action";
}

function formatActionResults(results) {
  const siteSearch = results.find((result) => result.siteSearch && result.searchQuery);
  if (siteSearch) {
    return `ค้นหา "${siteSearch.searchQuery}" ใน ${siteSearch.siteName || "เว็บนี้"} ให้แล้วค่ะ`;
  }

  const lines = results.map((result) => {
    if (result.type === "navigate_to_url") {
      if (result.mapQuery) {
        return `เปิด Google Maps หา "${result.mapQuery}" ให้แล้วค่ะ ถ้าเบราว์เซอร์ขอตำแหน่งให้กดอนุญาต แล้ว Maps จะเรียงที่ใกล้ที่สุดให้ก่อนค่ะ`;
      }
      if (result.searchQuery) {
        const label = getSearchPlatformLabel(result.searchPlatform);
        const suffix = result.autoPlayFirst && result.searchPlatform === "youtube"
          ? " กำลังรอ YouTube โหลด แล้วจะกดผลลัพธ์แรกให้ค่ะ"
          : result.autoClickFirstResult
            ? " กำลังรอผลลัพธ์โหลด แล้วจะกดอันแรกให้ค่ะ"
            : "";
        return `ค้นหา "${result.searchQuery}" ใน ${label} ให้แล้วค่ะ${suffix}`;
      }
      return `เปิดเว็บเรียบร้อยค่ะ: ${formatDisplayUrl(result.url)}`;
    }
    if (result.type === "click_text" || result.type === "click_selector") {
      return `กด "${result.label || "element"}" ให้แล้วค่ะ`;
    }
    if (result.type === "fill") {
      return "กรอกข้อมูลให้แล้วค่ะ";
    }
    if (result.type === "press") {
      if (result.autoClickFirstResult && result.searchQuery) {
        return `ค้นหา "${result.searchQuery}" แล้วค่ะ กำลังรอผลลัพธ์โหลด แล้วจะกดอันแรกให้`;
      }
      return `กด ${result.key || "Enter"} ให้แล้วค่ะ`;
    }
    if (result.type === "scroll") {
      return `เลื่อนหน้า${result.direction === "up" ? "ขึ้น" : "ลง"}ให้แล้วค่ะ`;
    }
    if (result.type?.startsWith("media_") || ["open_tab", "close_tab", "switch_tab", "reload_tab"].includes(result.type)) {
      return `${result.action}แล้วค่ะ`;
    }
    const output = result.output ? `\n${result.output}` : "";
    return `ทำเสร็จแล้วค่ะ: ${result.action}${output}`;
  });

  return lines.join("\n\n");
}

function collectPageContext() {
  return {
    title: document.title,
    url: location.href,
    selection: String(window.getSelection()?.toString() || "").slice(0, MAX_SELECTION_TEXT),
    pageText: document.body.innerText.replace(/\s+/g, " ").trim().slice(0, MAX_PAGE_TEXT),
    interactiveElements: collectInteractiveElements(),
    inputs: collectVisibleInputs(),
  };
}

function safeQuerySelector(selector) {
  if (!selector) {
    return null;
  }

  try {
    return document.querySelector(selector);
  } catch {
    return null;
  }
}

function collectInteractiveElements() {
  return Array.from(
    document.querySelectorAll(
      "a, button, input[type='button'], input[type='submit'], [role='button'], [role='link'], label",
    ),
  )
    .filter((element) => !element.closest(`#${ROOT_ID}`))
    .filter(isVisibleElement)
    .map((element) => ({
      tag: element.tagName.toLowerCase(),
      role: element.getAttribute("role") || "",
      label: getElementLabel(element).slice(0, 120),
      href: element instanceof HTMLAnchorElement ? element.href : "",
      selector: getStableSelector(element),
    }))
    .filter((item) => item.label || item.href)
    .slice(0, 60);
}

function collectVisibleInputs() {
  return Array.from(document.querySelectorAll("input, textarea, select"))
    .filter((element) => !element.closest(`#${ROOT_ID}`))
    .filter(isVisibleElement)
    .map((element) => ({
      tag: element.tagName.toLowerCase(),
      type: element.getAttribute("type") || "",
      name: element.getAttribute("name") || "",
      placeholder: element.getAttribute("placeholder") || "",
      label: findInputLabel(element),
      selector: getStableSelector(element),
    }))
    .slice(0, 40);
}

function findInputLabel(element) {
  const id = element.getAttribute("id");
  if (id) {
    const label = document.querySelector(attrSelector("label", "for", id));
    if (label?.textContent) {
      return label.textContent.trim().slice(0, 120);
    }
  }

  return (
    element.getAttribute("aria-label") ||
    element.closest("label")?.textContent ||
    ""
  ).trim().slice(0, 120);
}

function getStableSelector(element) {
  if (!(element instanceof Element)) {
    return "";
  }

  const id = element.getAttribute("id");
  if (id && document.querySelectorAll(`#${cssEscape(id)}`).length === 1) {
    return `#${cssEscape(id)}`;
  }

  const testId = element.getAttribute("data-testid") || element.getAttribute("data-test");
  if (testId) {
    const selector = attrSelector("", element.hasAttribute("data-testid") ? "data-testid" : "data-test", testId);
    if (document.querySelectorAll(selector).length === 1) {
      return selector;
    }
  }

  const aria = element.getAttribute("aria-label");
  if (aria) {
    const selector = attrSelector(element.tagName.toLowerCase(), "aria-label", aria);
    if (document.querySelectorAll(selector).length === 1) {
      return selector;
    }
  }

  const parts = [];
  let current = element;
  while (current && current !== document.body && parts.length < 4) {
    const tag = current.tagName.toLowerCase();
    const parent = current.parentElement;
    if (!parent) {
      break;
    }
    const siblings = Array.from(parent.children).filter((child) => child.tagName === current.tagName);
    const index = siblings.indexOf(current) + 1;
    parts.unshift(siblings.length > 1 ? `${tag}:nth-of-type(${index})` : tag);
    current = parent;
  }

  return parts.length ? parts.join(" > ") : element.tagName.toLowerCase();
}

function cssEscape(value) {
  if (window.CSS?.escape) {
    return window.CSS.escape(String(value));
  }

  return String(value).replace(/["\\#.:,[\]>+~*]/g, "\\$&");
}

function attrSelector(tag, attribute, value) {
  return `${tag || ""}[${attribute}=${JSON.stringify(String(value))}]`;
}

function collectConversationHistory(container) {
  return Array.from(container.querySelectorAll(".aios-message"))
    .filter((node) => !node.classList.contains("aios-thinking"))
    .slice(-8)
    .map((node) => ({
      role: node.classList.contains("aios-user")
        ? "user"
        : node.classList.contains("aios-assistant")
          ? "assistant"
          : "system",
      content: node.textContent.replace(/\s+/g, " ").trim().slice(0, 700),
    }))
    .filter((item) => item.content);
}

async function initChatPersistence({ messages, select, titleInput, newButton, saveButton }) {
  const stored = await chrome.storage.local.get([CHAT_SESSIONS_KEY, ACTIVE_CHAT_KEY]);
  let sessions = normalizeStoredSessions(stored[CHAT_SESSIONS_KEY]);
  let activeId = String(stored[ACTIVE_CHAT_KEY] || "");

  if (sessions.length === 0) {
    sessions = [createChatSession(DEFAULT_CHAT_TITLE)];
  }

  if (!sessions.some((session) => session.id === activeId)) {
    activeId = sessions
      .slice()
      .sort((a, b) => b.updatedAt - a.updatedAt)[0]?.id || sessions[0].id;
  }

  const state = {
    sessions,
    activeId,
    persistTimer: null,
  };
  CHAT_STATE_BY_CONTAINER.set(messages, state);

  renderChatPicker(state, select, titleInput);
  renderActiveChat(messages, state);
  await persistChatState(state);

  select.addEventListener("change", async () => {
    persistContainerMessagesNow(messages);
    const nextId = select.value;
    if (!state.sessions.some((session) => session.id === nextId)) {
      return;
    }
    state.activeId = nextId;
    renderChatPicker(state, select, titleInput);
    renderActiveChat(messages, state);
    await persistChatState(state);
  });

  newButton.addEventListener("click", async () => {
    persistContainerMessagesNow(messages);
    const session = createChatSession(DEFAULT_CHAT_TITLE);
    state.sessions.unshift(session);
    state.activeId = session.id;
    renderChatPicker(state, select, titleInput);
    renderActiveChat(messages, state);
    await persistChatState(state);
  });

  saveButton.addEventListener("click", async () => {
    saveChatTitle(state, titleInput.value);
    renderChatPicker(state, select, titleInput);
    await persistChatState(state);
  });

  titleInput.addEventListener("keydown", async (event) => {
    if (event.key !== "Enter" || event.isComposing) {
      return;
    }
    event.preventDefault();
    saveChatTitle(state, titleInput.value);
    renderChatPicker(state, select, titleInput);
    await persistChatState(state);
  });
}

function normalizeStoredSessions(value) {
  if (!Array.isArray(value)) {
    return [];
  }

  return value
    .map((session) => ({
      id: String(session?.id || crypto.randomUUID()),
      title: String(session?.title || DEFAULT_CHAT_TITLE).slice(0, 80),
      updatedAt: Number(session?.updatedAt || Date.now()),
      messages: Array.isArray(session?.messages)
        ? session.messages
          .map((message) => ({
            role: ["user", "assistant", "system", "error"].includes(message?.role)
              ? message.role
              : "system",
            content: String(message?.content || "").slice(0, 4000),
          }))
          .filter((message) => message.content)
          .slice(-80)
        : [],
    }))
    .filter((session) => session.id);
}

function createChatSession(title) {
  return {
    id: crypto.randomUUID(),
    title,
    updatedAt: Date.now(),
    messages: [
      {
        role: "system",
        content: DEFAULT_SYSTEM_MESSAGE,
      },
    ],
  };
}

function renderChatPicker(state, select, titleInput) {
  const active = getActiveChatSession(state);
  select.innerHTML = state.sessions
    .map((session) => `<option value="${escapeHtml(session.id)}">${escapeHtml(session.title || DEFAULT_CHAT_TITLE)}</option>`)
    .join("");
  select.value = state.activeId;
  titleInput.value = active?.title || DEFAULT_CHAT_TITLE;
}

function renderActiveChat(container, state) {
  container
    .querySelectorAll(".aios-message, .aios-approval, .aios-execution")
    .forEach((node) => node.remove());

  const active = getActiveChatSession(state);
  const chatMessages = active?.messages?.length
    ? active.messages
    : [{ role: "system", content: DEFAULT_SYSTEM_MESSAGE }];

  for (const message of chatMessages) {
    appendStoredMessage(container, message.content, message.role);
  }

  scrollMessagesToBottom(container, "smooth");
}

function appendStoredMessage(container, text, role) {
  const node = document.createElement("div");
  node.className = `aios-message aios-${role}`;
  node.textContent = sanitizeAssistantOutput(text);
  container.appendChild(node);
  return node;
}

function getActiveChatSession(state) {
  return state.sessions.find((session) => session.id === state.activeId) || state.sessions[0] || null;
}

function saveChatTitle(state, title) {
  const active = getActiveChatSession(state);
  if (!active) {
    return;
  }
  active.title = String(title || DEFAULT_CHAT_TITLE).trim().slice(0, 80) || DEFAULT_CHAT_TITLE;
  active.updatedAt = Date.now();
}

function persistContainerMessages(container) {
  const state = CHAT_STATE_BY_CONTAINER.get(container);
  if (!state) {
    return;
  }

  window.clearTimeout(state.persistTimer);
  state.persistTimer = window.setTimeout(() => persistContainerMessagesNow(container), 120);
}

function persistContainerMessagesNow(container) {
  const state = CHAT_STATE_BY_CONTAINER.get(container);
  if (!state) {
    return;
  }

  const active = getActiveChatSession(state);
  if (!active) {
    return;
  }

  active.messages = collectPersistableMessages(container);
  active.updatedAt = Date.now();
  if (active.title === DEFAULT_CHAT_TITLE) {
    const firstUser = active.messages.find((message) => message.role === "user");
    if (firstUser?.content) {
      active.title = firstUser.content.replace(/\s+/g, " ").slice(0, 36);
    }
  }

  void persistChatState(state);
}

function collectPersistableMessages(container) {
  const messages = Array.from(container.querySelectorAll(".aios-message"))
    .filter((node) => !node.classList.contains("aios-thinking"))
    .map((node) => ({
      role: node.classList.contains("aios-user")
        ? "user"
        : node.classList.contains("aios-assistant")
          ? "assistant"
          : node.classList.contains("aios-error")
            ? "error"
            : "system",
      content: node.textContent.replace(/\s+/g, " ").trim().slice(0, 4000),
    }))
    .filter((message) => message.content && !containsInternalPromptLeak(message.content));

  return messages.slice(-80);
}

async function persistChatState(state) {
  const sessions = state.sessions
    .slice()
    .sort((a, b) => b.updatedAt - a.updatedAt)
    .slice(0, 30);
  state.sessions = sessions;
  await chrome.storage.local.set({
    [CHAT_SESSIONS_KEY]: sessions,
    [ACTIVE_CHAT_KEY]: state.activeId,
  });
}

function appendMessage(container, text, role) {
  const node = document.createElement("div");
  node.className = `aios-message aios-${role}`;
  const sanitizedText = sanitizeAssistantOutput(text);
  node.textContent = sanitizedText;
  container.appendChild(node);
  scrollMessagesToBottom(container);
  persistContainerMessages(container);
  pulsePixelAvatar(container, role, sanitizedText);
  return node;
}

function removeLeakedInternalMessages(container) {
  Array.from(container.querySelectorAll(".aios-message")).forEach((node) => {
    if (containsInternalPromptLeak(node.textContent || "")) {
      node.remove();
    }
  });
}

function appendPendingMessage(container, title = "NIVA is thinking", detail = "Generating output") {
  setPixelAvatarState(container, "thinking");
  const node = document.createElement("div");
  node.className = "aios-message aios-assistant aios-thinking";
  node.setAttribute("role", "status");
  node.setAttribute("aria-label", `${title}. ${detail}`);
  node.innerHTML = `
    <div class="aios-thinking-core" aria-hidden="true">
      <span></span>
      <span></span>
      <span></span>
    </div>
    <div class="aios-thinking-copy">
      <strong>${escapeHtml(title)}</strong>
      <span>${escapeHtml(detail)}</span>
    </div>
    <div class="aios-thinking-dots" aria-hidden="true">
      <span></span>
      <span></span>
      <span></span>
    </div>
  `;
  container.appendChild(node);
  scrollMessagesToBottom(container);
  return node;
}

function scrollMessagesToBottom(container, behavior = "smooth") {
  if (!container) {
    return;
  }

  const scroll = () => {
    if (typeof container.scrollTo === "function") {
      container.scrollTo({
        top: container.scrollHeight,
        behavior,
      });
      return;
    }

    container.scrollTop = container.scrollHeight;
  };

  scroll();
  window.requestAnimationFrame(scroll);
}

function pulsePixelAvatar(container, role, text = "") {
  if (role === "assistant") {
    setPixelAvatarState(container, "talking");
    const talkDuration = Math.min(4_400, Math.max(1_150, String(text).length * 34));
    window.setTimeout(() => {
      const root = container.closest?.(`#${ROOT_ID}`);
      if (root?.classList.contains("aios-avatar-talking")) {
        setPixelAvatarState(container, "idle");
      }
    }, talkDuration);
    return;
  }

  if (role === "error" || role === "system") {
    setPixelAvatarState(container, "idle");
  }
}

function setPixelAvatarState(container, state) {
  const root = container?.closest?.(`#${ROOT_ID}`);
  if (!root) {
    return;
  }

  root.classList.toggle("aios-avatar-thinking", state === "thinking");
  root.classList.toggle("aios-avatar-talking", state === "talking");
}

function setPixelAvatarSpeaking(active) {
  const root = document.getElementById(ROOT_ID);
  if (!root) {
    return;
  }

  root.classList.toggle("aios-avatar-speaking", active);
  if (active) {
    root.classList.remove("aios-avatar-thinking");
    root.classList.add("aios-avatar-talking");
  } else {
    root.classList.remove("aios-avatar-talking");
  }
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function formatAIOSResult(result) {
  if (typeof result?.response === "string") {
    return sanitizeAssistantOutput(result.response);
  }

  if (Array.isArray(result?.response)) {
    return formatExecutorResults(result.response);
  }

  if (result?.response) {
    return JSON.stringify(result.response, null, 2);
  }

  if (Array.isArray(result?.results)) {
    return formatExecutorResults(result.results);
  }

  return "NIVA command completed.";
}

function formatExecutorResults(results) {
  const failures = results.filter((result) => result?.status === "failed");

  if (failures.length > 0) {
    return failures
      .map((result) => {
        if (String(result.error || "").includes("Unknown tool")) {
          return "คำสั่งนี้ต้องใช้ web action ของ extension แทน backend tool ตอนนี้ลองสั่งใหม่ได้เลย เช่น /open https://youtube.com หรือพิมพ์ว่า เปิด youtube";
        }
        return result.error || "NIVA action failed.";
      })
      .join("\n");
  }

  return results
    .map((result) => sanitizeAssistantOutput(result?.output || result?.error || "Command completed."))
    .join("\n");
}

function sanitizeAssistantOutput(value) {
  const text = String(value || "").trim();
  if (!text) {
    return "นีว่าทำงานเสร็จแล้วค่ะ";
  }

  if (containsInternalPromptLeak(text)) {
    return "เมื่อกี้ context ภายในหลุดออกมาค่ะ นีว่ากันไว้แล้ว ลองสั่งใหม่ได้เลย เช่น “กดปุ่ม Member” หรือ “เปิด YouTube”";
  }

  return text;
}

function containsInternalPromptLeak(text) {
  return [
    "Web automation context:",
    "Visible clickable elements:",
    "Visible inputs:",
    "If the user wants you to operate this web page",
    "Supported action types:",
  ].some((marker) => String(text || "").includes(marker));
}

function normalizeUrl(value) {
  const text = String(value || "").trim();
  if (!text) {
    return "";
  }

  if (/^https?:\/\//i.test(text)) {
    return text;
  }

  if (/^[a-z0-9.-]+\.[a-z]{2,}([/?#].*)?$/i.test(text)) {
    return `https://${text}`;
  }

  const compact = text.toLowerCase().replace(/\s+/g, "");
  if (compact.includes("youtube") || compact.includes("ยูทูป")) {
    return "https://www.youtube.com";
  }

  const known = {
    youtube: "https://www.youtube.com",
    "ยูทูป": "https://www.youtube.com",
    "ยูทูป.com": "https://www.youtube.com",
    youtubemusic: "https://music.youtube.com",
    "youtube music": "https://music.youtube.com",
    spotify: "https://open.spotify.com",
    "สปอติฟาย": "https://open.spotify.com",
    applemusic: "https://music.apple.com",
    "apple music": "https://music.apple.com",
    soundcloud: "https://soundcloud.com",
    google: "https://www.google.com",
    googlemaps: "https://www.google.com/maps",
    maps: "https://www.google.com/maps",
    map: "https://www.google.com/maps",
    "กูเกิล": "https://www.google.com",
    gmail: "https://mail.google.com",
    facebook: "https://www.facebook.com",
    "เฟสบุ๊ค": "https://www.facebook.com",
    "เฟส": "https://www.facebook.com",
    discord: "https://discord.com/app",
  };

  return known[compact] || `https://www.google.com/search?q=${encodeURIComponent(text)}`;
}

function isGoogleSearchFallback(url, target) {
  try {
    const parsed = new URL(url);
    const query = parsed.searchParams.get("q") || "";
    return /(^|\.)google\.com$/i.test(parsed.hostname)
      && parsed.pathname.startsWith("/search")
      && query === String(target || "").trim();
  } catch {
    return false;
  }
}

function formatDisplayUrl(value) {
  const url = String(value || "").trim();
  if (!url) {
    return "";
  }

  try {
    const parsed = new URL(url);
    for (const key of ["q", "query", "search_query"]) {
      const query = parsed.searchParams.get(key);
      if (query) {
        return `${parsed.origin}${parsed.pathname}?${key}=${query}`;
      }
    }
    return decodeURI(url);
  } catch {
    try {
      return decodeURIComponent(url);
    } catch {
      return url;
    }
  }
}
