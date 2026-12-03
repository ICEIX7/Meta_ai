const path = require('node:path');

class WorkClock {
  constructor(now = Date.now()) { this.last = now; this.activeMs = 0; this.blockMs = 0; this.lastActivity = now; this.breakUntil = 0; }
  activity(now) { this.lastActivity = now; }
  tick(now, focused) {
    const delta = now - this.last;
    if (delta > 0 && delta <= 30000 && focused && now - this.lastActivity < 5 * 60000 && now >= this.breakUntil) {
      this.activeMs += delta; this.blockMs += delta;
    }
    this.last = now;
    return this.blockMs >= 50 * 60000;
  }
  rest(now) { this.breakUntil = now + 10 * 60000; this.blockMs = 0; }
}

function installWorkCoach(vscode, context, publish = async () => {}) {
  let clock, startedAt, workspace, lastPrompt = 0, lastGitPrompt = 0, busy = false;
  const disposable = handler => context.subscriptions.push(handler);
  async function snapshot() {
    const editor = vscode.window.activeTextEditor;
    const folder = editor && vscode.workspace.getWorkspaceFolder(editor.document.uri);
    if (!clock || !folder || folder.uri.fsPath !== workspace) return null;
    const relative = path.relative(workspace, editor.document.uri.fsPath);
    if (relative.startsWith('..') || path.isAbsolute(relative) || /(?:^|[\\/])(?:\.env(?:\..*)?|\.git|secrets\.json|credentials\.json)(?:$|[\\/])/i.test(relative)) return null;
    const git = vscode.extensions?.getExtension('vscode.git');
    const api = git?.isActive ? git.exports.getAPI(1) : undefined;
    const repo = api?.repositories.find(item => item.rootUri.fsPath === workspace);
    const state = repo?.state;
    return { project: path.basename(workspace), file: relative, started_at: startedAt,
      active_minutes: Math.floor(clock.activeMs / 60000), open_minutes: Math.floor((Date.now() - startedAt) / 60000),
      focused: Boolean(vscode.window.state?.focused), break_until: clock.breakUntil,
      dirty: editor.document.isDirty,
      errors: vscode.languages.getDiagnostics(editor.document.uri).filter(item => item.severity === 0).length,
      git_available: Boolean(state), changed_files: state ? (state.workingTreeChanges.length + state.indexChanges.length + (state.untrackedChanges?.length || 0)) : null,
      ahead: Number.isInteger(state?.HEAD?.ahead) ? state.HEAD.ahead : null,
      git_has_upstream: Boolean(state?.HEAD?.upstream) };
  }
  disposable(vscode.commands.registerCommand('niva.startWorkCoach', async () => {
    if (!vscode.workspace.isTrusted) return;
    const editor = vscode.window.activeTextEditor;
    const folder = editor && vscode.workspace.getWorkspaceFolder(editor.document.uri);
    if (!folder) return vscode.window.showWarningMessage('เปิดไฟล์ในโปรเจกต์ก่อนค่ะ');
    const consent = await vscode.window.showWarningMessage('เปิด NIVA เตือนงานโปรเจกต์นี้? แชร์เฉพาะชื่อโปรเจกต์ ไฟล์ เวลา จำนวนข้อผิดพลาดและสถานะ Git ไปยัง NIVA ในเครื่อง ไม่ส่งเนื้อหาโค้ดและไม่ push เอง', { modal: true }, 'เปิด');
    if (consent !== 'เปิด') return;
    workspace = folder.uri.fsPath; startedAt = Date.now(); clock = new WorkClock(startedAt); lastPrompt = lastGitPrompt = startedAt;
    vscode.window.showInformationMessage('NIVA เริ่มจับเวลางาน: ทำงาน 50 นาที พัก 10 นาที');
  }));
  disposable(vscode.commands.registerCommand('niva.stopWorkCoach', () => { clock = undefined; void publish(null).catch(() => {}); }));
  disposable(vscode.commands.registerCommand('niva.workStatus', async () => {
    const value = await snapshot();
    if (!value) return vscode.window.showInformationMessage('ยังไม่มีช่วงงาน NIVA ที่กำลังติดตาม');
    vscode.window.showInformationMessage(`NIVA: ${value.project} · ${value.file} · เปิด ${value.open_minutes} นาที · ทำงานที่ตรวจพบ ${value.active_minutes} นาที · ข้อผิดพลาดไฟล์นี้ ${value.errors} · ยังไม่ได้ประเมินความสมบูรณ์โปรเจกต์`);
  }));
  const mark = () => clock?.activity(Date.now());
  disposable(vscode.workspace.onDidChangeTextDocument(mark));
  disposable(vscode.window.onDidChangeTextEditorSelection(mark));
  const timer = setInterval(async () => {
    if (!clock || busy) return;
    busy = true;
    try {
      const now = Date.now();
      const currentClock = clock;
      const value = await snapshot();
      if (!clock || clock !== currentClock) return;
      const due = clock.tick(now, Boolean(value?.focused));
      if (!value) { await publish(null); return; }
      value.active_minutes = Math.floor(clock.activeMs / 60000);
      await publish(value).catch(() => {});
      if (due && now - lastPrompt >= 5 * 60000) {
        lastPrompt = now;
        const rest = await vscode.window.showInformationMessage(`NIVA: ทำงานกับ ${value.project} ครบช่วงแล้ว พักจากหน้าจอ 10 นาทีไหมคะ?`, 'พัก 10 นาที', 'เตือนอีก 5 นาที');
        if (rest === 'พัก 10 นาที' && clock === currentClock) clock.rest(Date.now());
      }
      if (value.focused && value.git_available && now - lastGitPrompt >= 30 * 60000) {
        lastGitPrompt = now;
        if (value.changed_files > 0) vscode.window.showInformationMessage('NIVA: มีไฟล์เปลี่ยนแปลง ลองตรวจ diff และทดสอบก่อน commit นะคะ ยังไม่ได้อัป GitHub');
        else if (value.ahead > 0 && value.git_has_upstream) vscode.window.showInformationMessage(`NIVA: มี ${value.ahead} commit นำหน้า upstream ลองตรวจปลายทางก่อน push นะคะ ยังไม่ได้ส่งข้อมูลออก`);
      }
    } catch { /* Missing Git/closed editors must not stop the reminder timer. */ }
    finally { busy = false; }
  }, 10000);
  disposable({ dispose() { clearInterval(timer); clock = undefined; void publish(null).catch(() => {}); } });
}

module.exports = { WorkClock, installWorkCoach };
