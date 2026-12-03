import test from "node:test";
import assert from "node:assert/strict";
import { humanizeSpeechText, normalizeThaiNumericSpeech } from "../lib/browser-speech.ts";

test("reads Thai dates naturally in Buddhist and Gregorian years", () => {
  assert.equal(normalizeThaiNumericSpeech("วันที่ 3/11/2569"), "วันที่ สาม เดือน พฤศจิกายน ปี สองพันห้าร้อยหกสิบเก้า");
  assert.equal(normalizeThaiNumericSpeech("2026-11-03"), "วันที่ สาม เดือน พฤศจิกายน ปี สองพันยี่สิบหก");
  assert.equal(normalizeThaiNumericSpeech("พ.ศ. 2569"), "พ.ศ. สองพันห้าร้อยหกสิบเก้า");
});

test("reads clock time without treating minutes as a decimal", () => {
  assert.equal(normalizeThaiNumericSpeech("เวลา 14:05 น."), "เวลา สิบสี่ นาฬิกา ห้า นาที");
  assert.equal(normalizeThaiNumericSpeech("ปลุก 08:00"), "ปลุก แปด นาฬิกา ตรง");
  assert.equal(normalizeThaiNumericSpeech("23:59:07"), "ยี่สิบสาม นาฬิกา ห้าสิบเก้า นาที เจ็ด วินาที");
});

test("reads contextual quantities and preserves IDs and phone-like numbers", () => {
  assert.equal(normalizeThaiNumericSpeech("แบต 71% อีก 2 ชั่วโมง"), "แบต เจ็ดสิบเอ็ด เปอร์เซ็นต์ อีก สอง ชั่วโมง");
  assert.equal(normalizeThaiNumericSpeech("รหัส 0012 เบอร์ 0812345678"), "รหัส 0012 เบอร์ 0812345678");
  assert.match(humanizeSpeechText("วันนี้ 3/11/2569 เวลา 14:05"), /พฤศจิกายน.*สิบสี่ นาฬิกา ห้า นาที/);
});
