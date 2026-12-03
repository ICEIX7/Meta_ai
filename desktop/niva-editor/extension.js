const vscode = require('vscode');
const path = require('node:path');
const fs = require('node:fs/promises');

function activate(context) {
  require('./work-coach').installWorkCoach(vscode, context, async (activity) => {
    const base = new URL(context.globalState?.get('niva-paired-backend-url') || vscode.workspace.getConfiguration('niva').get('backendUrl'));
    if (base.protocol !== 'http:' || !['127.0.0.1', 'localhost', '[::1]'].includes(base.hostname) || base.username || base.password) throw new Error('Local backend required');
    const token = await context.secrets.get('niva-editor-token');
    if (!token) return;
    const response = await fetch(new URL('/editor/work-activity', base), { method: 'POST', redirect: 'error',
      headers: { 'Content-Type': 'application/json', 'X-NIVA-Editor-Token': token },
      body: JSON.stringify({ activity }), signal: AbortSignal.timeout(3000) });
    if (!response.ok) throw new Error('Work activity rejected');
  });
  const selectionKey = (selection) => JSON.stringify([selection.active.line, selection.active.character, selection.start.line, selection.start.character, selection.end.line, selection.end.character]);
  let sharedDocument;
  let sessionId;
  let pending = Promise.resolve();
  let pairedBackendUrl = context.globalState?.get('niva-paired-backend-url');
  function send(payload, endpoint = '/editor/context') {
    const next = pending.then(() => transmit(payload, endpoint));
    pending = next.catch(() => {});
    return next;
  }
  async function transmit(payload, endpoint) {
    const base = new URL(pairedBackendUrl || vscode.workspace.getConfiguration('niva').get('backendUrl'));
    if (base.protocol !== 'http:' || !['127.0.0.1', 'localhost', '[::1]'].includes(base.hostname) || base.username || base.password) throw new Error('NIVA editor bridge only accepts loopback HTTP');
    const token = await context.secrets.get('niva-editor-token');
    if (!token) throw new Error('Run NIVA: Pair Local Backend first');
    if (!sessionId) {
      if (endpoint !== '/editor/context' || payload.metadata_only) throw new Error('Share the current editor again to reconnect');
      const paired = await fetch(new URL('/editor/session', base), { method: 'POST', redirect: 'error', headers: { 'X-NIVA-Editor-Token': token }, signal: AbortSignal.timeout(3000) });
      if (!paired.ok) throw new Error('Editor session pairing failed');
      sessionId = (await paired.json()).session_id;
      if (!sessionId) throw new Error('Backend did not return an editor session');
    }
    const response = await fetch(new URL(endpoint, base), { method: 'POST', redirect: 'error',
      headers: { 'Content-Type': 'application/json', 'X-NIVA-Editor-Token': token }, body: JSON.stringify({...payload, session_id: sessionId}), signal: AbortSignal.timeout(3000) });
    if (!response.ok) {
      if (response.status === 409) sessionId = undefined;
      throw new Error(`NIVA rejected editor context (${response.status}); share again`);
    }
  }
  function basePayload(document) {
    const folder = vscode.workspace.getWorkspaceFolder(document.uri);
    if (!folder || document.uri.scheme !== 'file') throw new Error('Open a local project file first');
    const relative = path.relative(folder.uri.fsPath, document.uri.fsPath);
    if (relative.startsWith('..') || path.isAbsolute(relative) || /(?:^|[\\/])(?:\.env(?:\..*)?|\.git|secrets\.json|credentials\.json)(?:$|[\\/])/i.test(relative)) throw new Error('Secret or outside-workspace file');
    return { workspace: folder.uri.fsPath, path: relative, version: document.version, dirty: document.isDirty, language: document.languageId };
  }
  async function invalidate(document) {
    if (sharedDocument !== document.uri.toString()) return;
    try { await send({ ...basePayload(document), metadata_only: true }); }
    catch { vscode.window.showWarningMessage('NIVA editor status could not be refreshed. Pause NIVA edits until reconnected.'); }
  }
  context.subscriptions.push(vscode.commands.registerCommand('niva.pairEditor', async () => {
    const token = await vscode.window.showInputBox({ password: true, ignoreFocusOut: true, prompt: 'Local backend/data/editor-token (never paste an API key)' });
    if (token) {
      await context.secrets.store('niva-editor-token', token.trim());
      sessionId = undefined;
      pairedBackendUrl = undefined;
      await context.globalState?.update('niva-paired-backend-url', undefined);
    }
  }));
  context.subscriptions.push(vscode.commands.registerCommand('niva.pairEditorFile', async () => {
    try {
      const files = await vscode.window.showOpenDialog({canSelectMany: false, canSelectFolders: false, openLabel: 'Pair NIVA', title: 'Select NIVA backend/data/editor-token'});
      if (!files?.length) return;
      const info = await fs.stat(files[0].fsPath);
      if (!info.isFile() || info.size > 1024) throw new Error('Invalid pairing token file');
      const token = (await fs.readFile(files[0].fsPath, 'utf8')).trim();
      if (!/^[A-Za-z0-9_-]{32,128}$/.test(token)) throw new Error('This is not a NIVA pairing token');
      let detectedUrl;
      try {
        const descriptor = path.join(path.dirname(files[0].fsPath), 'editor-connection.json');
        if ((await fs.stat(descriptor)).size > 1024) throw new Error('Connection descriptor is too large');
        const value = new URL(JSON.parse(await fs.readFile(descriptor, 'utf8')).backendUrl);
        if (value.protocol !== 'http:' || !['127.0.0.1', 'localhost', '[::1]'].includes(value.hostname) || value.username || value.password) throw new Error('Connection descriptor must point to local NIVA');
        detectedUrl = value.origin;
      } catch (error) { if (error.code !== 'ENOENT') throw error; }
      await context.secrets.store('niva-editor-token', token);
      pairedBackendUrl = detectedUrl;
      await context.globalState?.update('niva-paired-backend-url', detectedUrl);
      sessionId = undefined;
      vscode.window.showInformationMessage('NIVA pairing token stored securely. Run Share Current Editor to connect.');
    } catch (error) { vscode.window.showErrorMessage(String(error.message || error)); }
  }));
  context.subscriptions.push(vscode.commands.registerCommand('niva.shareEditor', async () => {
    try {
      const editor = vscode.window.activeTextEditor;
      if (!editor || !vscode.workspace.isTrusted) throw new Error('Open a trusted local project first');
      const document = editor.document;
      const version = document.version;
      const selection = editor.selection;
      const selectedRange = selectionKey(selection);
      const base = basePayload(document);
      if (Buffer.byteLength(document.getText()) > 128000) throw new Error('Active buffer exceeds 128 KB');
      const consent = await vscode.window.showWarningMessage(`Share ${base.path}, including unsaved code and language diagnostics, with local NIVA for 2 minutes? Cloud model sharing still needs separate approval in NIVA.`, { modal: true }, 'Share');
      if (consent !== 'Share') return;
      const safeLocation = (item) => {
        const uri = item.targetUri || item.uri;
        const range = item.targetSelectionRange || item.range;
        if (!uri || uri.scheme !== 'file') return null;
        const relative = path.relative(base.workspace, uri.fsPath);
        return relative.startsWith('..') || path.isAbsolute(relative) ? null : { path: relative, line: range.start.line + 1, character: range.start.character };
      };
      const bounded = (promise) => Promise.race([promise.catch(() => []), new Promise((resolve) => setTimeout(() => resolve([]), 1500))]);
      const [symbols, definitions, references, hovers] = await Promise.all([
        bounded(vscode.commands.executeCommand('vscode.executeDocumentSymbolProvider', document.uri)),
        bounded(vscode.commands.executeCommand('vscode.executeDefinitionProvider', document.uri, selection.active)),
        bounded(vscode.commands.executeCommand('vscode.executeReferenceProvider', document.uri, selection.active)),
        bounded(vscode.commands.executeCommand('vscode.executeHoverProvider', document.uri, selection.active)),
      ]);
      if (document.version !== version || vscode.window.activeTextEditor !== editor || selectionKey(editor.selection) !== selectedRange) throw new Error('Editor changed while gathering context; share again');
      sharedDocument = document.uri.toString();
      await send({ ...base, content: document.getText(), cursor: { line: editor.selection.active.line + 1, character: editor.selection.active.character },
        types: (hovers || []).slice(0, 10).flatMap((item) => (item.contents || []).map((value) => String(value.value || value).slice(0, 2000))).slice(0, 10),
        selection: { start: editor.selection.start, end: editor.selection.end },
        symbols: (symbols || []).slice(0, 100).map((item) => ({ name: item.name, kind: item.kind, line: (item.range || item.location?.range)?.start.line + 1 })),
        definitions: (definitions || []).map(safeLocation).filter(Boolean).slice(0, 100),
        references: (references || []).map(safeLocation).filter(Boolean).slice(0, 100),
        diagnostics: vscode.languages.getDiagnostics(document.uri).slice(0, 100).map((item) => ({ message: item.message, severity: item.severity, line: item.range.start.line + 1, source: item.source })) });
      if (document.version !== version || vscode.window.activeTextEditor !== editor || selectionKey(editor.selection) !== selectedRange) {
        await invalidate(document);
        throw new Error('Editor changed during sharing; share again');
      }
      vscode.window.showInformationMessage('NIVA received the current editor. Approve its use when sending your next command.');
    } catch (error) { vscode.window.showErrorMessage(String(error.message || error)); }
  }));
  context.subscriptions.push(vscode.workspace.onDidChangeTextDocument((event) => void invalidate(event.document)));
  context.subscriptions.push(vscode.workspace.onDidSaveTextDocument((document) => void invalidate(document)));
  context.subscriptions.push(vscode.window.onDidChangeActiveTextEditor((editor) => {
    if (sharedDocument && editor?.document.uri.toString() !== sharedDocument) {
      const document = vscode.workspace.textDocuments.find((item) => item.uri.toString() === sharedDocument);
      if (document) void invalidate(document);
    }
  }));
  context.subscriptions.push(vscode.workspace.onDidCloseTextDocument((document) => {
    if (sharedDocument === document.uri.toString() && sessionId) void send({}, '/editor/revoke').catch(() => {});
  }));
  context.subscriptions.push(vscode.window.onDidChangeTextEditorSelection((event) => {
    if (sharedDocument === event.textEditor.document.uri.toString()) void invalidate(event.textEditor.document);
  }));
  const heartbeat = setInterval(() => {
    if (sessionId) void send({}, '/editor/heartbeat').catch(() => {});
    void publishWorkspace().catch(() => {});
  }, 3000);
  let workspaceBusy = false;
  async function publishWorkspace() {
    if (workspaceBusy || !vscode.workspace.isTrusted) return;
    const document = vscode.window.activeTextEditor?.document;
    const folder = document?.uri?.scheme === 'file'
      ? vscode.workspace.getWorkspaceFolder(document.uri)
      : vscode.workspace.workspaceFolders?.[0];
    if (!folder) return;
    const token = await context.secrets.get('niva-editor-token');
    if (!token) return;
    const base = new URL(pairedBackendUrl || vscode.workspace.getConfiguration('niva').get('backendUrl'));
    if (base.protocol !== 'http:' || !['127.0.0.1', 'localhost', '[::1]'].includes(base.hostname) || base.username || base.password) return;
    workspaceBusy = true;
    try {
      await fetch(new URL('/editor/workspace', base), { method: 'POST', redirect: 'error',
        headers: {'Content-Type': 'application/json', 'X-NIVA-Editor-Token': token},
        body: JSON.stringify({workspace: folder.uri.fsPath}), signal: AbortSignal.timeout(2500) });
    } finally { workspaceBusy = false; }
  }
  context.subscriptions.push({dispose() {clearInterval(heartbeat);}});
}

module.exports = { activate, deactivate() {} };
