const test = require('node:test');
const assert = require('node:assert/strict');
const { collectContextInventory } = require('./context-inventory');
const { sanitizeForegroundContext } = require('./foreground-context');

test('disabled collection never touches the operating system', async () => {
  const result = await collectContextInventory(() => { throw Error('must not run'); }, () => false);
  assert.equal(result.disabled, true);
});

test('permission failure is unavailable, not a successful empty inventory', async () => {
  const result = await collectContextInventory(async () => { throw Error('denied'); });
  assert.equal(result.available, false);
  assert.ok(result.limitations.some(value => value.includes('permission')));
});

test('unsupported browsers disclose missing tab coverage', async () => {
  const result = await collectContextInventory(async script => script.includes('set rows') ? '' : 'Firefox, Arc');
  assert.equal(result.available, true);
  assert.ok(result.limitations.some(value => value.includes('Firefox: tab connector unavailable')));
  assert.ok(result.limitations.some(value => value.includes('Arc: tab connector unavailable')));
});

test('inventory excludes sensitive apps and strips URL secrets', async () => {
  const scripts = [];
  const result = await collectContextInventory(async script => {
    scripts.push(script);
    if (script.includes('System Events')) return 'Google Chrome, Code, 1Password, Safari';
    return 'Project docs\x1fhttps://example.com/private?token=secret\nLogin\x1fhttps://example.com/login\nOTP\x1fhttps://example.com';
  });
  assert.equal(result.applications.some(app => app.appName === '1Password'), false);
  assert.equal(result.tabs.length, 1);
  assert.equal(result.tabs[0].url, 'https://example.com');
  assert.ok(scripts.some(script => script.includes('mode of w is "normal"')));
  assert.ok(result.limitations.some(line => line.includes('Safari')));
  assert.equal(JSON.stringify(result).includes('token=secret'), false);
});

test('collects non-browser window metadata without exposing sensitive windows', async () => {
  const result = await collectContextInventory(async script => {
    if (script.includes('set rows')) return 'Code\x1fmain.py - Farm\nCode\x1fPassword settings\nSafari\x1fPrivate secret';
    return 'Code, Safari';
  });
  assert.equal(result.applications[0].windows.length, 1);
  assert.equal(result.applications[0].windows[0].title, 'main.py - Farm');
  assert.equal(result.applications[0].contentLevel, 'window_metadata_only');
  assert.deepEqual(result.applications[1].windows, []);
  assert.equal(JSON.stringify(result).includes('Private secret'), false);
});

test('window permission failure retains app coverage and reports the gap', async () => {
  const result = await collectContextInventory(async script => {
    if (script.includes('set rows')) throw Error('denied');
    return 'Code';
  });
  assert.equal(result.applications[0].appName, 'Code');
  assert.ok(result.limitations.some(value => value.includes('Accessibility')));
});

test('revocation during collection discards results', async () => {
  let enabled = true;
  const result = await collectContextInventory(async () => { enabled = false; return 'Code'; }, () => enabled);
  assert.equal(result.disabled, true);
});

test('private windows expose no titles or tab URLs', () => {
  const result = sanitizeForegroundContext({ available: true, privateWindow: true, appName: 'Google Chrome', windowTitle: 'Private', url: 'https://example.com' });
  assert.equal(result.redacted, true);
  assert.equal(result.windowTitle, undefined);
  assert.equal(result.activeBrowserTab, undefined);
});

test('lifecycle metadata marks verified window coverage and stable ids',async()=>{
 const result=await collectContextInventory(async script=>script.includes('set rows')
   ?'Code\x1fmain.py - Farm\x1f42\nCode\x1f__NIVA_WINDOWS_COMPLETE__\n':'Code');
 assert.equal(result.applicationsComplete,true);
 assert.equal(result.applications[0].windowsComplete,true);
 assert.equal(result.applications[0].windows[0].windowId,42);
 const incomplete=await collectContextInventory(async script=>script.includes('set rows')?'':'Code');
 assert.equal(incomplete.applications[0].windowsComplete,false);
});

test('normal browser tabs expose stable identity without URL secrets',async()=>{
 const result=await collectContextInventory(async script=>script.includes('System Events')
   ?script.includes('set rows')?'':'Google Chrome'
   :'Farm\x1fhttp://localhost:3000/private?token=secret\x1f4\x1f5\n');
 assert.deepEqual(result.tabsComplete,['Google Chrome']);
 assert.equal(result.tabs[0].windowId,4);assert.equal(result.tabs[0].tabId,5);
 assert.equal(result.tabs[0].url,'http://localhost:3000');
});

test('app-only questions perform one read and never enumerate windows or tabs',async()=>{
 const calls=[];
 const result=await collectContextInventory(async script=>{calls.push(script);return 'Google Chrome, Code';},()=>true,{kind:'apps'});
 assert.equal(calls.length,1);assert.equal(result.applications.length,2);assert.equal(result.tabs.length,0);
});

test('Chrome-tab questions do not inspect other browser tabs or app windows',async()=>{
 const calls=[];
 const result=await collectContextInventory(async script=>{
  calls.push(script);
  return script.includes('System Events')?'Google Chrome, Microsoft Edge, Code':'Lost Stars\x1fhttps://youtube.com/watch?v=abc\x1f1\x1f2';
 },()=>true,{kind:'tabs',browser:'Google Chrome'});
 assert.equal(calls.length,2);assert.ok(calls[1].includes('tell application "Google Chrome"'));
 assert.equal(result.tabs[0].title,'Lost Stars');assert.equal(result.tabs[0].browser,'Google Chrome');
});
