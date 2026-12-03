from datetime import datetime, UTC
from app.context.focus import task_focus, focus_clarification
from app.ai_os.service import AIOSService
from app.intent.models import RoutedIntent
from app.context.focus import work_review_target


def test_work_review_requires_readable_target_instead_of_generic_chat():
    assert work_review_target("ดูงานให้หน่อย") == ""
    assert work_review_target("ตรวจงาน ai os ให้หน่อย") == "ai os"
    assert focus_clarification("ดูงานให้หน่อย", {"kind": "none"})
    assert focus_clarification("ตรวจงาน ai os ให้หน่อย", {"kind": "browser", "readable": True})
    assert focus_clarification("ดูงานให้หน่อย", {"kind": "application", "readable": True}) is None
    assert work_review_target("อยากกินหมูกรอบ") is None


def test_spoken_code_review_and_current_work_targets():
    assert work_review_target("ดู code โปรเจค smart farm ให้หน่อย") == "smart farm"
    assert work_review_target("ตรวจ code ให้หน่อย") == ""
    assert work_review_target("ดูงานที่เปิดให้หน่อย") == ""
    assert work_review_target("ตรวจโค้ดโปรเจกต์ ai os หน่อย") == "ai os"
    assert work_review_target("นีว่าตรวจโค้ดดิ") == ""
    assert work_review_target("นีว่าเช็กโค้ดสิ") == ""
    assert work_review_target("นี่ว่าช่วยดูโค้ดในสมาร์ทฟาร์ม IOT หน่อย") == "สมาร์ทฟาร์ม IOT"
    assert work_review_target("นีว่า ช่วยดูโค้ดของโปรเจกต์ smart farm IOT ให้หน่อย") == "smart farm IOT"


def test_work_review_uses_resolved_project_even_in_chat_mode():
    intent = RoutedIntent(intent="question", confidence=.8, reasoning="review")
    result = AIOSService._apply_assistant_mode("ตรวจงาน ai os ให้หน่อย", intent, {"request": {
        "assistant_mode": "chat", "project_workspace": "/owner/ai-os"}})
    assert result.intent == "coding_task"
    assert result.target == "/owner/ai-os"


def request(app):
    return {"context_share_approved": True, "desktop_context": {"available": True,
            "appName": app, "observedAt": "2026-10-16T03:00:00Z"}}


def test_application_focus_does_not_use_background_editor():
    value = request("Pages")
    value["editor_context"] = {"workspace": "/other", "path": "app.py"}
    value["application_contexts"] = [{"appName": "Pages", "text": "Report excerpt"}]
    focus = task_focus(value, datetime(2026, 10, 16, 3, tzinfo=UTC))
    assert focus["kind"] == "application"
    assert focus["readable"]
    assert "workspace" not in focus
    assert focus_clarification("ช่วยดูตรงนี้", focus) is None


def test_stale_or_unshared_focus_does_not_select_a_target():
    value = request("Pages")
    assert task_focus(value, datetime(2026, 10, 16, 4, tzinfo=UTC))["kind"] == "none"
    value["context_share_approved"] = False
    assert task_focus(value)["kind"] == "none"
    assert focus_clarification("ช่วยดูตรงนี้", {"kind": "none"})
    assert focus_clarification("สวัสดี", {"kind": "none"}) is None


def test_work_mode_with_application_focus_is_not_forced_into_old_project():
    original = RoutedIntent(intent="question", confidence=.8, reasoning="Context request")
    result = AIOSService._apply_assistant_mode("ช่วยดูตรงนี้", original, {"request": {
        "assistant_mode": "work", "project_workspace": "/old", "task_focus": {"kind": "application"}}})
    assert result is original
