"""Distinguish repository assessment from permission to implement changes."""
import re

from app.context.focus import work_review_target


def is_project_review(command):
    if re.search(r"(?:แล้ว|และ|พร้อม|จากนั้น)\s*(?:ช่วย)?(?:แก้|เพิ่ม|สร้าง|ลงมือ)|(?:แก้|ปรับ)(?:โค้ด|โปรเจ[คก]ต์?).*ให้(?:เลย|ด้วย|พร้อม)|\b(?:implement|fix it|apply changes)\b", command, re.I):
        return False
    return work_review_target(command) is not None or bool(re.search(
        r"(?:ตรวจ|รีวิว|สำรวจ|ดูภาพรวม)(?:สอบ)?\s*(?:โค้ด|code|โปรเจ[คก]|project)|ภาพรวม.*โปรเจ[คก]|(?:ขาด|เหลือ|ต้องแก้|ควรแก้|ควรทำ).*อะไร", command, re.I))
