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
}) {
  const place = String(location || "บริเวณนี้").trim();
  const conditionText = conditions.length ? conditions.join(" ") : "ยังไม่มีค่าอุณหภูมิล่าสุด";
  const riskText = risks.length ? ` ระวัง${risks.join(" และ")}` : "";
  const cloudText = cloudMotionText ? ` ${cloudMotionText}.` : "";
  const detail = `${rainText}.${cloudText}${riskText} ${advice}`.replace(/\s+/g, " ").trim();

  if (severe) {
    return `เตือนอากาศรอบ ${updatedTime} น. ${place} ${conditionText} ${detail}`;
  }

  const rainy = [
    `เช็กฟ้าให้แล้วตอน ${updatedTime} น. ${place} ${conditionText} ${detail}`,
    `${place}รอบนี้ ${conditionText} ${detail}`,
    `ก่อนออกไปข้างนอกฟังนีว่านิดหนึ่งค่ะ ${place} ${conditionText} ${detail}`,
    `สภาพอากาศเวลา ${updatedTime} น. ${place} ${conditionText} ${detail}`,
  ];
  const dry = [
    `รอบ ${updatedTime} น. ${place} ${conditionText} ${detail}`,
    `ตอนนี้${place} ${conditionText} ${detail}`,
    `เช็กอากาศรอบนี้แล้วค่ะ ${place} ${conditionText} ${detail}`,
    `สภาพฟ้าล่าสุดของ${place} ${conditionText} ${detail}`,
  ];
  const choices = rainExpected ? rainy : dry;
  return choices[Math.abs(Number(variant) || 0) % choices.length];
}

module.exports = { composeWeatherSpeech };
