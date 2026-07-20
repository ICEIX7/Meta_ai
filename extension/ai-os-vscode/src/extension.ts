import * as vscode from "vscode";

type AIOSResult = {
  ok?: boolean;
  response?: unknown;
  error?: string | null;
  intent?: Record<string, unknown> | null;
  actions?: Array<Record<string, unknown>>;
};

const DEFAULT_BACKEND_URL = "http://127.0.0.1:8000";

export function activate(context: vscode.ExtensionContext) {
  context.subscriptions.push(
    vscode.commands.registerCommand("niva.runCommand", runNivaCommand),
    vscode.commands.registerCommand("niva.analyzeActiveFile", analyzeActiveFile),
    vscode.commands.registerCommand("niva.modelHealth", showModelHealth),
    vscode.commands.registerCommand("niva.setBackendUrl", setBackendUrl),
  );
}

export function deactivate() {}

async function runNivaCommand() {
  const command = await vscode.window.showInputBox({
    title: "NIVA command",
    prompt: "Ask NIVA to inspect, explain, plan, or run an approved command.",
    placeHolder: "อธิบายไฟล์นี้ / วิเคราะห์ error / เปิด youtube",
  });

  if (!command?.trim()) {
    return;
  }

  const context = collectVSCodeContext();
  const result = await postAIOSCommand(command, context);
  await showResult("NIVA", result);
}

async function analyzeActiveFile() {
  const editor = vscode.window.activeTextEditor;

  if (!editor) {
    vscode.window.showWarningMessage("Open a file first.");
    return;
  }

  const document = editor.document;
  const selection = editor.selection && !editor.selection.isEmpty
    ? document.getText(editor.selection)
    : "";
  const text = selection || document.getText().slice(0, 8000);
  const command = [
    "Analyze the active VSCode file. Answer in Thai unless code needs English identifiers.",
    `File: ${document.fileName}`,
    `Language: ${document.languageId}`,
    "",
    text,
  ].join("\n");

  const result = await postAIOSCommand(command, collectVSCodeContext());
  await showResult("NIVA file analysis", result);
}

async function showModelHealth() {
  try {
    const response = await fetch(`${backendUrl().replace(/\/$/, "")}/runtime/models/health`);
    const body = await response.json() as Record<string, unknown>;
    const message = String(body.message || "No model health message.");
    vscode.window.showInformationMessage(message);
  } catch (error) {
    vscode.window.showErrorMessage(error instanceof Error ? error.message : "Could not reach NIVA backend.");
  }
}

async function setBackendUrl() {
  const current = backendUrl();
  const next = await vscode.window.showInputBox({
    title: "NIVA backend URL",
    value: current,
    placeHolder: DEFAULT_BACKEND_URL,
  });

  if (!next?.trim()) {
    return;
  }

  await vscode.workspace.getConfiguration("niva").update(
    "backendUrl",
    next.trim(),
    vscode.ConfigurationTarget.Global,
  );
  vscode.window.showInformationMessage(`NIVA backend URL set to ${next.trim()}`);
}

function backendUrl() {
  return vscode.workspace.getConfiguration("niva").get<string>("backendUrl") || DEFAULT_BACKEND_URL;
}

async function postAIOSCommand(command: string, context: Record<string, unknown>): Promise<AIOSResult> {
  const response = await fetch(`${backendUrl().replace(/\/$/, "")}/os/run`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      command,
      checkpoint: true,
      context,
      source: "vscode-extension",
    }),
  });

  if (!response.ok) {
    throw new Error(`NIVA backend returned ${response.status}`);
  }

  return response.json() as Promise<AIOSResult>;
}

function collectVSCodeContext() {
  const editor = vscode.window.activeTextEditor;
  const workspaceFolders = vscode.workspace.workspaceFolders || [];
  const diagnostics = editor ? vscode.languages.getDiagnostics(editor.document.uri) : [];

  return {
    editor: editor
      ? {
          fileName: editor.document.fileName,
          languageId: editor.document.languageId,
          selection: editor.selection && !editor.selection.isEmpty
            ? editor.document.getText(editor.selection).slice(0, 4000)
            : "",
          visibleText: editor.document.getText().slice(0, 8000),
          diagnostics: diagnostics.slice(0, 20).map((diagnostic) => ({
            message: diagnostic.message,
            severity: diagnostic.severity,
            line: diagnostic.range.start.line + 1,
          })),
        }
      : null,
    workspace: workspaceFolders.map((folder) => folder.uri.fsPath),
  };
}

async function showResult(title: string, result: AIOSResult) {
  const panel = vscode.window.createWebviewPanel(
    "nivaResult",
    title,
    vscode.ViewColumn.Beside,
    {
      enableScripts: false,
    },
  );

  panel.webview.html = renderResultHtml(result);
}

function renderResultHtml(result: AIOSResult) {
  const content = typeof result.response === "string"
    ? result.response
    : JSON.stringify(result.response || result, null, 2);
  const intent = result.intent ? JSON.stringify(result.intent, null, 2) : "";
  const actions = result.actions?.length ? JSON.stringify(result.actions, null, 2) : "";

  return `<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <style>
    body {
      margin: 0;
      padding: 24px;
      background: #f6fff9;
      color: #092719;
      font-family: ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      line-height: 1.6;
    }
    main {
      max-width: 920px;
      margin: 0 auto;
      display: grid;
      gap: 16px;
    }
    section {
      border: 1px solid rgba(23, 131, 79, 0.18);
      border-radius: 14px;
      background: #ffffff;
      padding: 16px;
    }
    h1 {
      margin: 0;
      font-size: 24px;
    }
    h2 {
      margin: 0 0 8px;
      font-size: 14px;
      color: #17834f;
    }
    pre {
      white-space: pre-wrap;
      word-break: break-word;
      margin: 0;
      font: inherit;
    }
  </style>
</head>
<body>
  <main>
    <h1>NIVA</h1>
    <section><h2>Response</h2><pre>${escapeHtml(content)}</pre></section>
    ${intent ? `<section><h2>Intent</h2><pre>${escapeHtml(intent)}</pre></section>` : ""}
    ${actions ? `<section><h2>Actions</h2><pre>${escapeHtml(actions)}</pre></section>` : ""}
  </main>
</body>
</html>`;
}

function escapeHtml(value: string) {
  return value
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}
