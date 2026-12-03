"""Conservative subject recognition, never silent transcript correction."""
import re

PERIOD_REFERENCE = "https://www.nhs.uk/symptoms/missed-or-late-periods/"


def menstrual_topic(text: str) -> bool:
    return bool(re.search(r"ประจำเดือน|เมนส์|เมนส(?:์)?|menstrua|\b(?:missed|late)\s+period\b|\bperiod\s+(?:is\s+)?(?:late|missing)\b", text, re.I))


def menstrual_clarification(text: str) -> str | None:
    if menstrual_topic(text) or re.search(r"คอม|โปรแกรม|เมนู|main\b|menu\b|โค้ด|code\b", text, re.I):
        return None
    if re.search(r"เม[น็]+(?:\s*)(?:ไม่มา|ขาด|มาช้า)", text):
        return "หมายถึงประจำเดือนไม่มาหรือมาช้าใช่ไหมคะ? ยังไม่แน่ใจความหมาย จึงยังไม่แนะนำวิธีรักษาค่ะ"
    return None
