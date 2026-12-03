import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

test('casual tone needs no toggle or legacy browser preference and lets backend honor tone requests', () => {
  const source = readFileSync(new URL('../components/dashboard/panels/ChatPanel.tsx', import.meta.url), 'utf8');
  assert.doesNotMatch(source, /toggleProfanityMode|PROFANITY_MODE_KEY|niva:profanity-mode/);
  assert.doesNotMatch(source, /label="โหมดคำหยาบ"|aria-label=.*โหมดคำหยาบ/);
  assert.doesNotMatch(source, /profanity_mode:\s*profanityMode/);
});
