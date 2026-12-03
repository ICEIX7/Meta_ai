const { test } = require("node:test");
const assert = require("node:assert/strict");
const { naturalizeSpeechText: speech, thaiNumber } = require("./natural-speech");

test("Thai times use conversational periods without losing minutes or seconds", () => {
  for (const [input, expected] of Object.entries({
    "00:00": "เที่ยงคืน", "01:05": "ตีหนึ่ง ห้านาที", "06:00": "หกโมงเช้า",
    "12:00": "เที่ยง", "13:30": "บ่ายโมงครึ่ง", "16:00": "สี่โมงเย็น",
    "18:00": "หกโมงเย็น", "เวลา 20:30 น.": "สองทุ่มครึ่ง",
    "23:01:02": "ห้าทุ่ม หนึ่งนาที สองวินาที", "24:99": "24:99",
  })) assert.equal(speech(input), expected);
});

test("months and dates expand without inventing an era or duplicating date labels", () => {
  assert.equal(speech("วันที่ 20 ต.ค. 2026"), "วันที่ ยี่สิบ ตุลาคม สองพันยี่สิบหก");
  assert.equal(speech("1 ม.ค. พ.ศ. 2569"), "หนึ่ง มกราคม พ.ศ. สองพันห้าร้อยหกสิบเก้า");
  assert.equal(speech("2026-10-21"), "ยี่สิบเอ็ด ตุลาคม สองพันยี่สิบหก");
  assert.equal(speech("2026-02-31"), "2026-02-31");
  assert.equal(speech("ธ.ค."), "ธันวาคม");
});

test("quantities have explicit Thai pronunciation; identifiers remain untouched", () => {
  assert.equal(speech("1,250.50 บาท 21% อีก ๓๐ นาที"), "หนึ่งพันสองร้อยห้าสิบจุดห้าศูนย์ บาท ยี่สิบเอ็ด เปอร์เซ็นต์ อีก สามสิบ นาที");
  assert.equal(thaiNumber(101), "หนึ่งร้อยเอ็ด");
  const input = "โทร 0812345678 รหัส ABC123 https://example.com/20:30 `20:30` /tmp/20:30";
  assert.equal(speech(input), input);
});
