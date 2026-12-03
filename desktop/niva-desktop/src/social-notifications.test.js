const test = require("node:test");
const assert = require("node:assert/strict");
const { parseInstagramNotifications, parseSocialNotifications } = require("./social-notifications");

test("parses sender and Instagram message body", () => {
  assert.deepEqual(
    parseInstagramNotifications(["Instagram", "ice.dev", "ส่งงานให้แล้วนะ", "ตอนนี้"]),
    [{ appName: "Instagram", sender: "ice.dev", text: "ส่งงานให้แล้วนะ" }],
  );
});

test("parses colon-form Instagram notifications without losing commas", () => {
  assert.deepEqual(
    parseInstagramNotifications(["Instagram • Google Chrome", "mint: ถึงแล้วนะ, รอหน้าร้าน"]),
    [{ appName: "Instagram", sender: "mint", text: "ถึงแล้วนะ, รอหน้าร้าน" }],
  );
});

test("keeps rapid notifications as separate announcements", () => {
  assert.deepEqual(
    parseInstagramNotifications(["Instagram", "a", "ประโยคแรก", "Instagram", "b", "ประโยคที่สอง"]),
    [
      { appName: "Instagram", sender: "a", text: "ประโยคแรก" },
      { appName: "Instagram", sender: "b", text: "ประโยคที่สอง" },
    ],
  );
});

test("parses Thai Instagram notification headers", () => {
  assert.deepEqual(
    parseInstagramNotifications(["Instagram", "ข้อความใหม่จาก mint", "ถึงบ้านแล้วบอกด้วย", "ตอนนี้"]),
    [{ appName: "Instagram", sender: "mint", text: "ถึงบ้านแล้วบอกด้วย" }],
  );
});

test("parses LINE sender and message without merging the next app", () => {
  assert.deepEqual(
    parseSocialNotifications(["LINE", "Ice", "ถึงบ้านแล้วนะ", "Facebook", "Mint", "ส่งรูปภาพ"]),
    [
      { appName: "LINE", sender: "Ice", text: "ถึงบ้านแล้วนะ" },
      { appName: "Facebook", sender: "Mint", text: "ส่งรูปภาพ" },
    ],
  );
});

test("parses Facebook and Messenger browser notifications", () => {
  assert.deepEqual(
    parseSocialNotifications(["Facebook • Google Chrome", "Som: นัดพรุ่งนี้ 09:30", "Messenger", "May", "โทรกลับด้วย"]),
    [
      { appName: "Facebook", sender: "Som", text: "นัดพรุ่งนี้ 09:30" },
      { appName: "Facebook", sender: "May", text: "โทรกลับด้วย" },
    ],
  );
});

test("ignores unrelated apps and content containing the word line", () => {
  assert.deepEqual(parseSocialNotifications(["Discord", "new line in code", "Telegram", "hello"]), []);
});
