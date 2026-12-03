function composeWeatherSpeech({
  updatedTime,
  location,
  conditions = [],
  rainText,
  cloudMotionText,
  risks = [],
  advice,
  rainExpected = false,
  severe = false,
  variant = 0,
  temperature = null,
  provider = "Windy Point Forecast",
}) {
  const place = String(location || "บริเวณนี้").trim();
  const conditionText = conditions.length ? conditions.join(" ") : "ยังไม่มีค่าอุณหภูมิล่าสุด";
  const riskText = risks.length ? ` ระวัง${risks.join(" และ")}` : "";
  const cloudText = cloudMotionText ? ` ${cloudMotionText}.` : "";
  const detail = `${rainText || "ยังไม่มีข้อมูลฝนที่เพียงพอ"}.${cloudText}${riskText} ${advice || ""}`.replace(/\s+/g, " ").trim();
  const stamp = `ข้อมูลแบบจำลอง ${provider} ตรวจเมื่อ ${updatedTime} น. ไม่ใช่ผลตรวจอากาศสด ณ จุดที่อยู่ค่ะ`;
  const heat = typeof temperature === "number" && Number.isFinite(temperature) && temperature >= 35
    ? "อุณหภูมิที่คาดการณ์ค่อนข้างสูงค่ะ ถ้าออกไปข้างนอกเตรียมน้ำและหาที่พักร่มด้วยนะคะ" : "";
  const index = Number.isFinite(Number(variant)) ? Math.abs(Math.trunc(Number(variant))) : 0;

  if (severe) {
    const warnings = ["ขอเน้นเรื่องสภาพอากาศก่อนค่ะ", "รอบนี้มีจุดที่ควรระวังค่ะ",
      "อัปเดตความเสี่ยงอากาศค่ะ", "วางแผนออกเดินทางเผื่อสภาพอากาศด้วยนะคะ"];
    return `เตือนอากาศรอบ ${updatedTime} น. ${place} ${warnings[index % warnings.length]}${riskText} ${conditionText} ${detail} ${heat} ${stamp}`.replace(/\s+/g, " ").trim();
  }

  const rainy = [
    `เช็กฟ้าให้แล้วตอน ${updatedTime} น. ${place} ${conditionText} ${detail}`,
    `${place}รอบนี้ ${conditionText} ${detail}`,
    `ก่อนออกไปข้างนอกฟังนีว่านิดหนึ่งค่ะ ${place} ${conditionText} ${detail}`,
    `สภาพอากาศเวลา ${updatedTime} น. ${place} ${conditionText} ${detail}`,
    `อัปเดตเรื่องฝนของ${place}ค่ะ ${detail} อุณหภูมิและสภาพฟ้า ${conditionText}`,
    `เผื่อกำลังวางแผนเดินทางค่ะ ${place} ${detail} รอบนี้ ${conditionText}`,
    `นีว่าเช็กแนวโน้มฝนให้แล้วค่ะ ${place} ${conditionText} ${detail}`,
    `สรุปฟ้าฝนของ${place}รอบนี้นะคะ ${detail} ส่วนสภาพอากาศ ${conditionText}`,
  ];
  const dry = [
    `รอบ ${updatedTime} น. ${place} ${conditionText} ${detail}`,
    `ตอนนี้${place} ${conditionText} ${detail}`,
    `เช็กอากาศรอบนี้แล้วค่ะ ${place} ${conditionText} ${detail}`,
    `สภาพฟ้าล่าสุดของ${place} ${conditionText} ${detail}`,
    `อัปเดตสำหรับวางแผนวันนี้ค่ะ ${place} ${detail} สภาพอากาศที่คาดการณ์ ${conditionText}`,
    `นีว่าเช็กข้อมูลอากาศให้แล้วค่ะ ${place} ${conditionText} ${detail}`,
    `สรุปแนวโน้มอากาศของ${place}นะคะ ${detail} รอบนี้ ${conditionText}`,
    `แวะมาอัปเดตอากาศค่ะ ${place} ${conditionText} ${detail}`,
  ];
  const choices = rainExpected ? rainy : dry;
  return `${choices[index % choices.length]} ${heat} ${stamp}`.replace(/\s+/g, " ").trim();
}

module.exports = { composeWeatherSpeech };
