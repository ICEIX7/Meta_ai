"""Select evidence for the current task without granting execution authority."""
import re
from datetime import datetime, UTC


def task_focus(request, now=None):
    empty = {"kind": "none", "readable": False, "permission": "context_only"}
    if request.get("context_share_approved") is not True:
        return empty
    desktop = request.get("desktop_context") or {}
    if not isinstance(desktop, dict) or desktop.get("redacted"):
        return empty
    try:
        age = ((now or datetime.now(UTC)) - datetime.fromisoformat(str(desktop.get("observedAt")).replace("Z", "+00:00"))).total_seconds()
    except (ValueError, TypeError):
        return empty
    if not desktop.get("available") or not 0 <= age <= 60:
        return empty
    app = str(desktop.get("appName") or "")
    base = {"app": app, "title": str(desktop.get("windowTitle") or "")[:240],
            "observed_at": desktop.get("observedAt"), "permission": "context_only"}
    editor = request.get("editor_context") or {}
    if re.search(r"visual studio code|^code$|cursor|xcode|intellij|pycharm|webstorm", app, re.I) and editor.get("workspace"):
        return {**base, "kind": "editor", "readable": True, "workspace": editor["workspace"], "file": editor.get("path")}
    if app in {"Google Chrome", "Safari", "Microsoft Edge", "Brave Browser"}:
        return {**base, "kind": "browser", "readable": bool(request.get("pageText") or request.get("selectedText")), "url": request.get("url")}
    excerpts = [value for value in request.get("application_contexts", [])
                if value.get("appName") == app and value.get("text")]
    if excerpts:
        return {**base, "kind": "application", "readable": True, "coverage": "accessibility_excerpt"}
    return {**base, "kind": "metadata_only", "readable": False}


def work_review_target(command):
    match = re.fullmatch(r"(?:(?:นีว่า|นี่ว่า|นิวา|niva|neva)\s*)?(?:ช่วย\s*)?(?:ดู|ตรวจ|เช็ค|เช็ก)\s*(?:งาน|code|โค้ด|โปรเจค|โปรเจกต์)\s*(.*?)(?:ให้หน่อย|หน่อย|ที|ดิ|สิ|ครับ|ค่ะ|คะ|[.!?]|\s)*", command.strip(), re.I)
    if not match:
        return None
    target = re.sub(r"^(?:(?:ใน|ของ)\s*)?(?:(?:โปรเจค|โปรเจกต์)\s*)?", "", match.group(1).strip()).strip()
    return "" if target in {"ที่เปิด", "ที่เปิดอยู่", "นี้", "ปัจจุบัน"} else target


def focus_clarification(command, focus):
    review = work_review_target(command)
    if review is None and not re.fullmatch(r"(?:นีว่า\s*)?(?:ช่วย)?(?:ดู|ตรวจ|อธิบาย)(?:ตรงนี้|อันนี้|ส่วนนี้)(?:ให้หน่อย|หน่อย|ที|ครับ|ค่ะ|\s)*[.!?]*", command.strip()):
        return None
    if review:
        return f"ยังระบุงาน {review} จากบริบทที่อ่านได้ไม่ได้ค่ะ ขอเลือกโปรเจกต์หรือเปิดงานนั้นให้ตัวเชื่อมอ่านได้ก่อน แล้วจะตรวจจากไฟล์จริงค่ะ"
    if focus.get("readable"):
        return None
    if focus.get("app"):
        return f"พบโปรแกรม {focus['app']} แต่ยังอ่านเนื้อหาที่ต้องการตรวจไม่ได้ค่ะ ต้องการให้ดูส่วนไหน หรืออนุญาตตัวเชื่อมของโปรแกรมนี้ก่อนคะ?"
    return "ต้องการให้ดูงานในโปรแกรมไหนคะ? ยังไม่มีบริบทล่าสุดที่อ่านได้ จึงยังไม่เลือกงานแทนคุณค่ะ"
