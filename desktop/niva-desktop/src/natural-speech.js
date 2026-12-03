const MONTHS = ["มกราคม", "กุมภาพันธ์", "มีนาคม", "เมษายน", "พฤษภาคม", "มิถุนายน", "กรกฎาคม", "สิงหาคม", "กันยายน", "ตุลาคม", "พฤศจิกายน", "ธันวาคม"];
const SHORT = ["ม.ค.", "ก.พ.", "มี.ค.", "เม.ย.", "พ.ค.", "มิ.ย.", "ก.ค.", "ส.ค.", "ก.ย.", "ต.ค.", "พ.ย.", "ธ.ค."];
const DIGITS = ["ศูนย์", "หนึ่ง", "สอง", "สาม", "สี่", "ห้า", "หก", "เจ็ด", "แปด", "เก้า"];

function thaiNumber(value) {
  const [whole, decimal] = String(value).replaceAll(",", "").split(".");
  const n = Number(whole);
  if (!Number.isSafeInteger(n) || n < 0) return String(value);
  function integer(number) {
    if (!number) return "ศูนย์";
    if (number >= 1000000) return integer(Math.floor(number / 1000000)) + "ล้าน" + (number % 1000000 ? integer(number % 1000000) : "");
    const places = ["", "สิบ", "ร้อย", "พัน", "หมื่น", "แสน"];
    const digits = String(number);
    return [...digits].map((d, i) => {
      const position = digits.length - i - 1, digit = Number(d);
      if (!digit) return "";
      if (position === 1) return (digit === 1 ? "" : digit === 2 ? "ยี่" : DIGITS[digit]) + "สิบ";
      if (position === 0 && digit === 1 && number > 10) return "เอ็ด";
      return DIGITS[digit] + places[position];
    }).join("");
  }
  return integer(n) + (decimal ? "จุด" + [...decimal].map(d => DIGITS[Number(d)]).join("") : "");
}

function thaiTime(hour, minute, second) {
  const h = Number(hour), m = Number(minute), s = Number(second || 0);
  if (h > 23 || m > 59 || s > 59) return null;
  const base = h === 0 ? "เที่ยงคืน" : h < 6 ? "ตี" + thaiNumber(h)
    : h < 12 ? thaiNumber(h) + "โมงเช้า" : h === 12 ? "เที่ยง"
    : h < 16 ? "บ่าย" + (h === 13 ? "โมง" : thaiNumber(h - 12) + "โมง")
    : h < 19 ? thaiNumber(h - 12) + "โมงเย็น" : thaiNumber(h - 18) + "ทุ่ม";
  return base + (m === 30 && !s ? "ครึ่ง" : m ? " " + thaiNumber(m) + "นาที" : "") + (s ? " " + thaiNumber(s) + "วินาที" : "");
}

function naturalizeSpeechText(text) {
  // Protect URLs, paths and code spans from date/time replacements.
  const protectedParts = [];
  let result = String(text || "").replace(/https?:\/\/\S+|`[^`]*`|\/(?:[\w.-]+\/)+[\w.:-]+/g, value => {
    protectedParts.push(value); return `\uE000${protectedParts.length - 1}\uE001`;
  });
  result = result.replace(/[๐-๙]/g, digit => String(digit.charCodeAt(0) - 0x0e50));
  SHORT.forEach((month, i) => { result = result.replaceAll(month, MONTHS[i]); });
  result = result.replace(/(?<![\d/.-])(\d{4})-(\d{2})-(\d{2})(?![\dT/.-])/g, (original, year, month, day) => {
    const date = new Date(Date.UTC(Number(year), Number(month) - 1, Number(day)));
    if (date.getUTCMonth() !== Number(month) - 1 || date.getUTCDate() !== Number(day)) return original;
    return `${thaiNumber(day)} ${MONTHS[Number(month) - 1]} ${thaiNumber(year)}`;
  });
  const months = MONTHS.join("|");
  result = result.replace(new RegExp(`(\\d{1,2})\\s*(${months})(?:\\s*((?:พ\\.ศ\\.|ค\\.ศ\\.)?\\s*\\d{4}))?`, "g"), (original, day, month, year) => {
    if (Number(day) < 1 || Number(day) > 31) return original;
    return `${thaiNumber(day)} ${month}${year ? " " + year.trim().replace(/\d{4}/, thaiNumber) : ""}`;
  });
  result = result.replace(/(?<![\d.:])(?:เวลา\s*)?(\d{1,2}):(\d{2})(?::(\d{2}))?(?:\s*น\.)?(?![\d.:])/g,
    (original, h, m, s) => thaiTime(h, m, s) || original);
  result = result.replace(/(?<![\w.\d])([0-9]+(?:,[0-9]{3})*(?:\.[0-9]+)?)\s*(เปอร์เซ็นต์|%|บาท|นาที|ชั่วโมง|วินาที|คน|ครั้ง)(?![A-Za-z])/g,
    (_, value, unit) => thaiNumber(value) + " " + (unit === "%" ? "เปอร์เซ็นต์" : unit));
  result = result.replace(/(^|[^\d])5{2,}(?!\d)/g, (match, prefix) => prefix + Array(match.length - prefix.length).fill("ห้า").join(" "));
  return result.replace(/\uE000(\d+)\uE001/g, (_, index) => protectedParts[Number(index)]);
}

module.exports = { naturalizeSpeechText, thaiNumber, thaiTime };
