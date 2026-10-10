const test = require("node:test");
const assert = require("node:assert/strict");
const { composeWeatherSpeech } = require("./weather-speech");

const base = {
  updatedTime: "20:00",
  location: "กรุงเทพฯ",
  conditions: ["27 องศา", "ความชื้น 84 เปอร์เซ็นต์"],
  rainText: "ฝนมีโอกาสเริ่มประมาณ 22:00 น. ระดับเล็กน้อย",
  advice: "พกร่มติดไว้ก็ดีค่ะ",
  rainExpected: true,
};

test("rotates weather speech wording without dropping facts", () => {
  const first = composeWeatherSpeech({ ...base, variant: 0 });
  const second = composeWeatherSpeech({ ...base, variant: 1 });
  assert.notEqual(first, second);
  assert.match(first, /27 องศา/);
  assert.match(second, /22:00/);
});

test("puts severe warnings first", () => {
  const message = composeWeatherSpeech({ ...base, severe: true, risks: ["พายุฝนฟ้าคะนอง"] });
  assert.match(message, /^เตือนอากาศ/);
  assert.match(message, /พายุฝนฟ้าคะนอง/);
});

test("includes cloud movement and the forecast clock time", () => {
  const message = composeWeatherSpeech({
    ...base,
    cloudMotionText: "เมฆต่ำกำลังเคลื่อนไปทางทิศตะวันออก ด้วยความเร็วประมาณ 18 กิโลเมตรต่อชั่วโมง",
  });
  assert.match(message, /เมฆต่ำกำลังเคลื่อนไปทางทิศตะวันออก/);
  assert.match(message, /22:00/);
});
