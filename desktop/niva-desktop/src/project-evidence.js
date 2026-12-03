const { fileURLToPath } = require('node:url');

async function collectProjectEvidence(context, run, enabled = () => true) {
  if (!enabled() || !context?.available || context.redacted || context.privateWindow) return [];
  const evidence = [];
  const cwdFor = async (pids, source) => {
    const ids = String(pids).split(/\s+/).filter(id => /^\d+$/.test(id)).slice(0, 16);
    if (!ids.length) return;
    const raw = await run('/usr/sbin/lsof', ['-a', '-p', ids.join(','), '-d', 'cwd', '-Fn']);
    for (const line of String(raw).split('\n')) {
      if (line.startsWith('n/') && !/[\x00-\x1f]/.test(line.slice(1))) evidence.push({source, path: line.slice(1)});
    }
  };
  try {
    if (['Terminal', 'iTerm2'].includes(context.appName)) {
      const script = context.appName === 'Terminal'
        ? 'tell application "Terminal" to return tty of selected tab of front window'
        : 'tell application "iTerm2" to return tty of current session of current window';
      const tty = String(await run('/usr/bin/osascript', ['-e', script])).trim();
      if (/^\/dev\/ttys?[a-zA-Z0-9]+$/.test(tty)) {
        await cwdFor(await run('/usr/sbin/lsof', ['-nP', '-t', tty]), 'terminal_cwd');
      }
    } else if (context.activeBrowserTab) {
      const url = new URL(context.observedUrl || context.activeBrowserTab.url);
      if (['github.com', 'gitlab.com', 'bitbucket.org'].includes(url.hostname) && !url.username && !url.password) {
        const parts = url.pathname.split('/').filter(Boolean);
        if (parts.length >= 2 && parts.slice(0, 2).every(part => /^[a-zA-Z0-9._-]+$/.test(part))) {
          evidence.push({source: 'repository_url', url: url.origin + '/' + parts.slice(0, 2).join('/')});
        }
      }
      if (['localhost', '127.0.0.1', '[::1]'].includes(url.hostname) && url.port && /^\d+$/.test(url.port)) {
        await cwdFor(await run('/usr/sbin/lsof', ['-nP', `-iTCP:${url.port}`, '-sTCP:LISTEN', '-t']), 'localhost_process_cwd');
      }
    } else {
      const app = JSON.stringify(context.appName);
      const raw = String(await run('/usr/bin/osascript', ['-e', `tell application "System Events" to tell process ${app} to return value of attribute "AXDocument" of front window`])).trim();
      if (raw.startsWith('file://')) {
        const url = new URL(raw);
        if (!url.host || url.host === 'localhost') evidence.push({source: 'document_file', path: fileURLToPath(url)});
      }
    }
  } catch { /* Missing connector/OS permission is not evidence of a project. */ }
  if (!enabled()) return [];
  return [...new Map(evidence.slice(0, 12).map(item => [item.source + (item.path || item.url), item])).values()];
}

module.exports = { collectProjectEvidence };
