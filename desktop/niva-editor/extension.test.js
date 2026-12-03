const test = require('node:test');
const assert = require('node:assert/strict');
const Module = require('node:module');

test('bridge registers explicit pairing/sharing and invalidates edited buffers', () => {
  const commands = new Map();
  const listeners = [];
  const vscode = {
    commands: { registerCommand(name, handler) { commands.set(name, handler); return { dispose() {} }; } },
    workspace: {
      onDidChangeTextDocument(handler) { listeners.push(handler); return { dispose() {} }; },
      onDidSaveTextDocument(handler) { listeners.push(handler); return { dispose() {} }; },
      onDidCloseTextDocument(handler) { listeners.push(handler); return { dispose() {} }; },
    },
    window: { onDidChangeActiveTextEditor(handler) { listeners.push(handler); return { dispose() {} }; }, onDidChangeTextEditorSelection(handler) { listeners.push(handler); return {dispose() {}}; } },
  };
  const original = Module._load;
  Module._load = function(name, ...args) { return name === 'vscode' ? vscode : original.call(this, name, ...args); };
  try {
    const extension = require('./extension');
    const context = { subscriptions: [], secrets: {} };
    extension.activate(context);
    assert.equal(commands.size, 6);
    assert.ok(commands.has('niva.pairEditor'));
    assert.ok(commands.has('niva.shareEditor'));
    assert.equal(listeners.length, 7);
    assert.equal(context.subscriptions.length, 15);
    context.subscriptions.forEach((item) => item.dispose());
  } finally { Module._load = original; }
});

test('explicit sharing opens an authenticated session and editing invalidates its buffer', async () => {
  const commands = new Map();
  const listeners = {};
  const requests = [];
  const errors = [];
  const uri = {scheme: 'file', fsPath: '/project/main.py', toString: () => 'file:///project/main.py'};
  const document = {uri, version: 1, isDirty: true, languageId: 'python', getText: () => 'print(2)'};
  const position = {line: 0, character: 1};
  const editor = {document, selection: {active: position, start: position, end: position}};
  const subscription = () => ({dispose() {}});
  const vscode = {
    commands: {registerCommand(name, handler) {commands.set(name, handler); return subscription();}, executeCommand: async () => []},
    workspace: {
      isTrusted: true, textDocuments: [document],
      getWorkspaceFolder: () => ({uri: {fsPath: '/project'}}),
      getConfiguration: () => ({get: () => 'http://127.0.0.1:8000'}),
      onDidChangeTextDocument(handler) {listeners.change = handler; return subscription();},
      onDidSaveTextDocument: subscription,
      onDidCloseTextDocument(handler) {listeners.close = handler; return subscription();},
    },
    languages: {getDiagnostics: () => []},
    window: {activeTextEditor: editor, onDidChangeActiveTextEditor: subscription, onDidChangeTextEditorSelection: subscription,
      showWarningMessage: async () => 'Share', showInformationMessage() {}, showErrorMessage(message) {errors.push(message);}},
  };
  const originalLoad = Module._load;
  const originalFetch = global.fetch;
  const context = {subscriptions: [], secrets: {get: async () => 'private-token'}};
  Module._load = function(name, ...args) {return name === 'vscode' ? vscode : originalLoad.call(this, name, ...args);};
  global.fetch = async (url, options) => {
    requests.push({url: String(url), options});
    return {ok: true, json: async () => ({session_id: 'fresh-session'})};
  };
  try {
    delete require.cache[require.resolve('./extension')];
    require('./extension').activate(context);
    await commands.get('niva.shareEditor')();
    assert.deepEqual(errors, []);
    assert.equal(requests.length, 2);
    assert.ok(requests[0].url.endsWith('/editor/session'));
    const shared = JSON.parse(requests[1].options.body);
    assert.equal(shared.session_id, 'fresh-session');
    assert.equal(shared.content, 'print(2)');
    assert.equal(requests[1].options.headers['X-NIVA-Editor-Token'], 'private-token');
    document.version = 2;
    listeners.change({document});
    await new Promise((resolve) => setImmediate(resolve));
    const invalidation = JSON.parse(requests[2].options.body);
    assert.equal(invalidation.metadata_only, true);
    assert.equal(invalidation.version, 2);
    assert.equal(invalidation.content, undefined);
    listeners.close(document);
    await new Promise((resolve) => setImmediate(resolve));
    assert.ok(requests[3].url.endsWith('/editor/revoke'));
    assert.equal(JSON.parse(requests[3].options.body).session_id, 'fresh-session');
  } finally {
    Module._load = originalLoad;
    global.fetch = originalFetch;
    delete require.cache[require.resolve('./extension')];
    context.subscriptions.forEach((item) => item.dispose());
  }
});
