const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("nivaDesktop", {
  platform: process.platform,
  shell: "electron",
  backendUrl: () => ipcRenderer.invoke("niva:backend-url"),
  pingBackend: () => ipcRenderer.invoke("niva:ping-backend"),
  modelHealth: () => ipcRenderer.invoke("niva:model-health"),
  desktopState: () => ipcRenderer.invoke("niva:desktop-state"),
  getModels: () => ipcRenderer.invoke("niva:get-models"),
  selectModel: (payload) => ipcRenderer.invoke("niva:select-model", payload),
  selectProfile: (payload) => ipcRenderer.invoke("niva:select-profile", payload),
  pickFiles: () => ipcRenderer.invoke("niva:pick-files"),
  pickImages: () => ipcRenderer.invoke("niva:pick-images"),
  pickFolder: () => ipcRenderer.invoke("niva:pick-folder"),
  runCommand: (payload) => ipcRenderer.invoke("niva:run-command", payload),
  listApprovals: () => ipcRenderer.invoke("niva:list-approvals"),
  decideApproval: (payload) => ipcRenderer.invoke("niva:decide-approval", payload),
  openExternal: (url) => ipcRenderer.invoke("niva:open-external", url),
});
