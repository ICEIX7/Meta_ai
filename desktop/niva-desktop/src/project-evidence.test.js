const test = require('node:test');
const assert = require('node:assert/strict');
const {collectProjectEvidence} = require('./project-evidence');

test('redacted and disabled observations never query OS paths', async () => {
  const fail = () => assert.fail('unexpected access');
  assert.deepEqual(await collectProjectEvidence({available: true, redacted: true}, fail), []);
  assert.deepEqual(await collectProjectEvidence({available: true}, fail, () => false), []);
});

test('terminal reads tty and process cwd, never terminal text or shell commands', async () => {
  const result = await collectProjectEvidence({available: true, appName: 'Terminal'}, async (file, args) => {
    if (file.endsWith('osascript')) { assert.match(args[1], /tty of selected tab/); return '/dev/ttys001'; }
    if (args.includes('-d')) return 'p42\nn/Users/owner/project\n';
    return '42\n';
  });
  assert.deepEqual(result, [{source: 'terminal_cwd', path: '/Users/owner/project'}]);
});

test('localhost resolves listener cwd without fetching website content', async () => {
  const result = await collectProjectEvidence({available: true, appName: 'Google Chrome', activeBrowserTab: {url: 'http://localhost:3000'}}, async (file, args) => {
    assert.equal(file, '/usr/sbin/lsof');
    return args.includes('-d') ? 'n/Users/owner/project\n' : '42';
  });
  assert.equal(result[0].source, 'localhost_process_cwd');
});

test('document AX file URL is decoded; nonlocal and nonfile URLs are not paths', async () => {
  const context = {available: true, appName: 'Pages'};
  const result = await collectProjectEvidence(context, async () => 'file:///Users/owner/My%20Project/report.pages');
  assert.equal(result[0].path, '/Users/owner/My Project/report.pages');
  assert.deepEqual(await collectProjectEvidence(context, async () => 'https://example.com/project'), []);
  assert.deepEqual(await collectProjectEvidence(context, async () => 'file://remote/share/project'), []);
});

test('public websites never trigger listener lookup and revocation discards paths', async () => {
  assert.deepEqual(await collectProjectEvidence({available: true, activeBrowserTab: {url: 'https://example.com'}}, () => assert.fail('lookup')), []);
  let enabled = true;
  const result = await collectProjectEvidence({available: true, appName: 'Pages'}, async () => {enabled = false; return 'file:///tmp/project';}, () => enabled);
  assert.deepEqual(result, []);
});

test('repository evidence strips queries and non-repository URL suffixes', async () => {
  const result = await collectProjectEvidence({available: true, activeBrowserTab: {url: 'https://github.com'}, observedUrl: 'https://github.com/owner/repo/issues/4?token=secret'}, () => assert.fail('No OS lookup needed'));
  assert.deepEqual(result, [{source: 'repository_url', url: 'https://github.com/owner/repo'}]);
  assert.equal(JSON.stringify(result).includes('secret'), false);
});
