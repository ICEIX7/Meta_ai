"""Fresh inventory is metadata, not document content or progress evidence."""
from datetime import datetime, UTC
import re


def is_inventory_question(command):
    target = re.search(r"โปรแกรม|แอป|แอพ|แท็บ|เว็บไซต์|หน้าเว็บ|\b(?:apps?|applications?|programs?|tabs?|websites?)\b", command, re.I)
    question = re.search(r"(?:อะไร|ไหน)\s*(?:(?:เอา|ค้าง)?ไว้\s*)?(?:บ้าง|อยู่)|กี่(?:ตัว|แอป|โปรแกรม|แท็บ)|ที่เปิด|เปิดอยู่|กำลังเปิด|ทั้งหมด|ทุก(?:โปรแกรม|แอป|แท็บ)|(?:ดู|เช็ก|เช็ค|ตรวจสอบ|แสดง|รายชื่อ)\s*(?:โปรแกรม|แอป|แอพ|แท็บ|เว็บไซต์)|\b(?:what|which|list|show|running|all open)\b", command, re.I)
    action = re.search(r"(?<!เ)ปิด|(?:ช่วย|สั่ง|ให้|ลอง|อยากให้)\s*(?:เปิด|ปิด)|(?:เปิด|ปิด).*(?:ให้หน่อย|ให้ที|ทีเดียว)|\b(?:launch|close|quit)\b", command, re.I)
    return bool(target and question and not action)


def inventory_reply(command, request):
    value = current_inventory(request.get("context_inventory")) if request.get("context_share_approved") is True else None
    if not value:
        return None
    lines = ["จากข้อมูลโปรแกรมและแท็บล่าสุดที่อ่านได้ค่ะ"]
    wants_tabs = bool(re.search(r"แท็บ|เว็บ|\b(?:tabs?|websites?)\b", command, re.I))
    items = value.get("tabs") if wants_tabs else value.get("applications")
    names = []
    for item in (items if isinstance(items, list) else [])[:80]:
        if not isinstance(item, dict):
            continue
        name = str(item.get("title") or item.get("domain") or "") if wants_tabs else str(item.get("appName") or "")
        name = " ".join(name.split())[:200]
        if name and name not in names:
            names.append(name)
    lines.extend(f"- {name}" for name in names)
    if not names:
        lines.append("ยังไม่มีรายชื่อในข้อมูลชุดนี้ จึงยังสรุปไม่ได้ว่าไม่มีโปรแกรมหรือแท็บเปิดอยู่ค่ะ")
    lines.append("รายการอาจไม่ครบตามสิทธิ์และตัวเชื่อมที่พร้อมใช้งาน ไม่ได้หมายความว่าอ่านเนื้อหาทุกโปรแกรมแล้วค่ะ")
    return "\n".join(lines)


def current_inventory(value, now=None):
    if not isinstance(value, dict) or value.get("available") is not True:
        return None
    try:
        observed = datetime.fromisoformat(str(value.get("observedAt")).replace("Z", "+00:00"))
        age = ((now or datetime.now(UTC)) - observed).total_seconds()
    except (ValueError, TypeError):
        return None
    return value if 0 <= age <= 30 else None
