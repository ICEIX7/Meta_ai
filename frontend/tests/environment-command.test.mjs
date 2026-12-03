import test from 'node:test';
import assert from 'node:assert/strict';
import { parseEnvironmentCommand, latestEnvironmentMessage, forecastMapUrl } from '../lib/environment-command.ts';

test('spoken commands control the weather view without a new search or browser action', () => {
  for (const [text,action,kind] of [
    ['นีว่า เปิดข้อมูลจำลองสภาพอากาศที่ส่งมาให้หน่อย','forecast','weather'],
    ['เปิดเรดาร์ที่ส่งมา','open','weather'],['ขยายภาพนี้','expand',undefined],
    ['ดูเรดาร์ทั้งประเทศไทย','thailand','weather'],['กลับไปดูเรดาร์กรุงเทพ','bangkok','weather'],
    ['หยุดภาพย้อนหลัง','pause',undefined],['ปิดแผนที่อากาศ','close','weather'],
    ['รีเฟรชเรดาร์ฝน','refresh','weather'],['เปิดแผนที่จราจร','open','traffic'],
  ]) assert.deepEqual(parseEnvironmentCommand(text),{action,kind},text);
  for (const text of ['อธิบายสภาพอากาศนี้','เปิดเพลงฝนตก','เปิดโปรแกรมแผนที่','ไม่ต้องเปิดเรดาร์','ตั้งเตือนดูฝน','เปิดแผนที่ไปทำงาน','ดูสภาพอากาศกรุงเทพวันนี้']) assert.equal(parseEnvironmentCommand(text),null,text);
});

test('forecast embed uses a fixed provider and only validated numeric coordinates', () => {
  const url = new URL(forecastMapUrl({latitude:13.7563,longitude:100.5018}));
  assert.equal(url.origin,'https://embed.windy.com');
  assert.equal(url.searchParams.get('lat'),'13.7563');
  assert.equal(url.searchParams.get('overlay'),'rain');
  assert.equal(url.searchParams.get('product'),'ecmwf');
  assert.throws(()=>forecastMapUrl({latitude:NaN,longitude:100}));
});

test('references resolve only to an actual assistant weather item in the supplied chat', () => {
  const weather={id:'w',role:'assistant',liveEnvironment:{kind:'weather'}};
  const traffic={id:'t',role:'assistant',liveEnvironment:{kind:'traffic'}};
  const user={id:'u',role:'user',liveEnvironment:{kind:'weather'}};
  assert.equal(latestEnvironmentMessage([weather,traffic,user],'weather'),weather);
  assert.equal(latestEnvironmentMessage([weather,traffic,user]),traffic);
  assert.equal(latestEnvironmentMessage([], 'weather'),undefined);
});
