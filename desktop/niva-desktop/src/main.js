const { app, BrowserWindow, dialog, ipcMain, shell } = require("electron");
const path = require("node:path");

const dashboardUrl = process.env.NIVA_DASHBOARD_URL || "http://localhost:3000";
const backendUrl = process.env.NIVA_BACKEND_URL || "http://127.0.0.1:8000";

function createWindow() {
  const win = new BrowserWindow({
    width: 1280,
    height: 860,
    minWidth: 960,
    minHeight: 680,
    title: "NIVA Local AI",
    backgroundColor: "#f5fbf7",
    titleBarStyle: "hiddenInset",
    webPreferences: {
      preload: path.join(__dirname, "preload.js"),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
    },
  });

  win.webContents.setWindowOpenHandler(({ url }) => {
    shell.openExternal(url);
    return { action: "deny" };
  });

  win.loadURL(dashboardUrl);
}

app.whenReady().then(() => {
  ipcMain.handle("niva:backend-url", () => backendUrl);

  ipcMain.handle("niva:ping-backend", async () => {
    try {
      const response = await fetch(`${backendUrl.replace(/\/$/, "")}/health`);
      return {
        ok: response.ok,
        status: response.status,
      };
    } catch (error) {
      return {
        ok: false,
        error: error instanceof Error ? error.message : "Backend unavailable",
      };
    }
  });

  ipcMain.handle("niva:model-health", async () => {
    try {
      const response = await fetch(`${backendUrl.replace(/\/$/, "")}/runtime/models/health`);
      return await response.json();
    } catch (error) {
      return {
        ok: false,
        error: error instanceof Error ? error.message : "Model health unavailable",
      };
    }
  });

  ipcMain.handle("niva:desktop-state", async () => {
    try {
      const response = await fetch(`${backendUrl.replace(/\/$/, "")}/runtime/desktop`);
      if (!response.ok) {
        throw new Error(`NIVA backend returned ${response.status}`);
      }
      return response.json();
    } catch (error) {
      return {
        focused_app: null,
        running_apps: [],
        error: error instanceof Error ? error.message : "Desktop state unavailable",
      };
    }
  });

  ipcMain.handle("niva:get-models", async () => {
    const response = await fetch(`${backendUrl.replace(/\/$/, "")}/runtime/models`);
    if (!response.ok) {
      throw new Error(`NIVA backend returned ${response.status}`);
    }
    return response.json();
  });

  ipcMain.handle("niva:select-model", async (_event, payload) => {
    const provider = String(payload?.provider || "").trim();
    const model = String(payload?.model || "").trim();

    if (!provider) {
      throw new Error("Model provider is required");
    }

    const response = await fetch(`${backendUrl.replace(/\/$/, "")}/runtime/models/select`, {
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

    return response.json();
  });

  ipcMain.handle("niva:select-profile", async (_event, payload) => {
    const profile = String(payload?.profile || "").trim();

    if (!profile) {
      throw new Error("Runtime profile is required");
    }

    const response = await fetch(`${backendUrl.replace(/\/$/, "")}/runtime/models/profile`, {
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

    return response.json();
  });

  ipcMain.handle("niva:pick-files", async () => {
    const result = await dialog.showOpenDialog({
      title: "Attach files to NIVA",
      properties: ["openFile", "multiSelections"],
      filters: [
        { name: "Supported files", extensions: ["txt", "md", "csv", "json", "png", "jpg", "jpeg", "webp", "gif", "pdf", "docx"] },
        { name: "All files", extensions: ["*"] },
      ],
    });

    return {
      ok: !result.canceled,
      paths: result.filePaths,
    };
  });

  ipcMain.handle("niva:pick-images", async () => {
    const result = await dialog.showOpenDialog({
      title: "Attach images to NIVA",
      properties: ["openFile", "multiSelections"],
      filters: [
        { name: "Images", extensions: ["png", "jpg", "jpeg", "webp", "gif"] },
      ],
    });

    return {
      ok: !result.canceled,
      paths: result.filePaths,
    };
  });

  ipcMain.handle("niva:pick-folder", async () => {
    const result = await dialog.showOpenDialog({
      title: "Attach folder to NIVA",
      properties: ["openDirectory"],
    });

    return {
      ok: !result.canceled,
      paths: result.filePaths,
    };
  });

  ipcMain.handle("niva:run-command", async (_event, payload) => {
    const command = String(payload?.command || "").trim();
    if (!command) {
      throw new Error("Command is required");
    }

    const response = await fetch(`${backendUrl.replace(/\/$/, "")}/os/run`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        command,
        checkpoint: Boolean(payload?.checkpoint),
        context: payload?.context || {},
        source: "desktop-app",
      }),
    });

    if (!response.ok) {
      throw new Error(`NIVA backend returned ${response.status}`);
    }

    return response.json();
  });

  ipcMain.handle("niva:list-approvals", async () => {
    const response = await fetch(`${backendUrl.replace(/\/$/, "")}/approvals`);
    if (!response.ok) {
      throw new Error(`NIVA backend returned ${response.status}`);
    }
    return response.json();
  });

  ipcMain.handle("niva:decide-approval", async (_event, payload) => {
    const approvalId = String(payload?.id || "").trim();
    if (!approvalId) {
      throw new Error("Approval id is required");
    }

    const response = await fetch(`${backendUrl.replace(/\/$/, "")}/approvals/${approvalId}/decision`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        approved: Boolean(payload?.approved),
      }),
    });

    if (!response.ok) {
      throw new Error(`NIVA backend returned ${response.status}`);
    }

    return response.json();
  });

  ipcMain.handle("niva:open-external", async (_event, url) => {
    const target = String(url || "").trim();
    if (!target || !/^https?:\/\//i.test(target)) {
      throw new Error("A valid http(s) URL is required");
    }
    await shell.openExternal(target);
    return {
      ok: true,
      url: target,
    };
  });

  createWindow();

  app.on("activate", () => {
    if (BrowserWindow.getAllWindows().length === 0) {
      createWindow();
    }
  });
});

app.on("window-all-closed", () => {
  if (process.platform !== "darwin") {
    app.quit();
  }
});
