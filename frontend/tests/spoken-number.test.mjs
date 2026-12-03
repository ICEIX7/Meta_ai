import test from 'node:test';
import assert from 'node:assert/strict';
import {volumeReplyNumber,parseThaiSpokenNumber,parseEnglishSpokenNumber} from '../lib/spoken-number.ts';

test('volume follow-ups accept exact numbers and spoken Thai or English', () => {
  for (const text of ['30','๓๐','30%','สามสิบ','สามสิบเปอร์เซ็นต์ค่ะ','thirty','thirty percent','นีว่า 30 ครับ']) assert.equal(volumeReplyNumber(text),30,text);
  assert.equal(volumeReplyNumber('0'),0);
  assert.equal(volumeReplyNumber('100'),100);
  for (const text of ['130','-30','30 นาที','เปิดเพลง 30','thirty one two','ไม่เอา']) assert.equal(volumeReplyNumber(text),null,text);
});

test('spoken number readers cover the entire percent range without ignoring extra words', () => {
  assert.equal(parseThaiSpokenNumber('เก้าสิบเก้า'),99);
  assert.equal(parseThaiSpokenNumber('หกสิบห้า'),65);
  assert.equal(parseEnglishSpokenNumber('ninety-nine'),99);
  assert.equal(parseEnglishSpokenNumber('thirty one two'),null);
});
