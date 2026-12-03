import asyncio
from unittest.mock import AsyncMock

import pytest

from app.ai_os.service import AIOSService
from app.intent.models import RoutedIntent


@pytest.mark.parametrize("mode", ["auto", "work", "code", "chat"])
@pytest.mark.parametrize("command", [
    "วันนี้เหนื่อยมาก คุยเป็นเพื่อนหน่อย", "ไม่อยากเขียนโค้ดแล้ว เบื่อ", "ช่วยคุยเรื่องอื่นหน่อย",
    "พักเรื่องงานก่อน เล่าเรื่องตลกให้ฟัง", "อยากกินหมูกรอบ", "วันนี้เป็นไงบ้าง",
])
def test_open_editor_never_turns_social_conversation_into_coding(mode, command):
    context = {"request": {"assistant_mode": mode, "project_workspace": "/tmp/project",
                           "editor_context": {"path": "main.py"}, "task_focus": {"kind": "editor"}}}
    original = RoutedIntent(intent="coding_task", confidence=.8, reasoning="keyword code")
    result = AIOSService._apply_assistant_mode(command, original, context)
    assert result.intent == "question"
    assert result.actions == []
    assert context["request"]["project_workspace"] == "/tmp/project"


def test_feelings_do_not_cancel_an_explicit_coding_request():
    command = "เหนื่อย ช่วยแก้โค้ดนี้ให้หน่อย"
    original = RoutedIntent(intent="question", confidence=.8, reasoning="question")
    result = AIOSService._apply_assistant_mode(command, original, {"request": {"assistant_mode": "auto", "project_workspace": "/tmp/project"}})
    assert result.intent == "coding_task"


def test_social_turn_keeps_history_but_does_not_inject_unrelated_work():
    request = {"conversation": [{"role": "user", "content": "อยากกินหมูกรอบ"}],
               "project_workspace": "/tmp/project", "pageText": "UNRELATED_SCREEN_SENTINEL",
               "work_activity": {"file": "UNRELATED_WORK_SENTINEL"},
               "context_inventory": {"applications": [{"appName": "UNRELATED_APP_SENTINEL"}]}}
    selected = AIOSService._conversation_request_context({"request": request}, "หิวเหมือนกันเลย")
    assert selected["conversation"] == request["conversation"]
    assert "pageText" not in selected and "project_workspace" not in selected
    guidance = AIOSService()._niva_conversation_guidance({"request": request}, "หิวเหมือนกันเลย")
    assert "UNRELATED_SCREEN_SENTINEL" not in guidance
    assert "UNRELATED_WORK_SENTINEL" not in guidance
    assert "UNRELATED_APP_SENTINEL" not in guidance
    assert request["pageText"] == "UNRELATED_SCREEN_SENTINEL"


def test_discussing_current_page_keeps_actual_content():
    request = {"context_share_approved": True, "pageText": "VISIBLE_PAGE_EVIDENCE", "url": "https://example.com"}
    selected = AIOSService._conversation_request_context({"request": request}, "นีว่าคิดยังไงกับบทความนี้")
    assert selected["pageText"] == "VISIBLE_PAGE_EVIDENCE"
    guidance = AIOSService()._niva_conversation_guidance({"request": request}, "นีว่าคิดยังไงกับบทความนี้")
    assert "VISIBLE_PAGE_EVIDENCE" in guidance


@pytest.mark.parametrize('command', ['มีเวลาว่างแล้วทำอะไรดี', 'What can I do in my free time?'])
def test_free_time_chat_uses_compact_guidance_without_desktop_payload(command):
    service = AIOSService()
    request = {'context_share_approved': True,
               'context_inventory': {'text': 'UNRELATED_SCREEN_SENTINEL' * 1000},
               'conversation': [{'role': 'user', 'content': 'ชอบเดินเล่นและฟังเพลง'}]}
    assert service._social_turn_without_screen(command)
    guidance = service._niva_conversation_guidance({'request': request}, command)
    assert len(guidance) < 5500
    assert 'UNRELATED_SCREEN_SENTINEL' not in guidance
    assert 'WORK EXCEPTION' in guidance
    assert service._conversation_history({'request': request}, command)[0].content == 'ชอบเดินเล่นและฟังเพลง'


@pytest.mark.parametrize('command', [
    'มีเวลาว่าง ช่วยแก้โค้ดนี้', 'เวลาว่าง เปิดเพลงให้หน่อย',
    'มีเวลาว่างแล้ว บทความนี้เกี่ยวกับอะไร', 'อาการแน่นหน้าอกเวลาว่างเกิดจากอะไร',
])
def test_free_time_does_not_override_actions_screen_or_health(command):
    assert not AIOSService._social_turn_without_screen(command)


@pytest.mark.asyncio
async def test_social_turn_does_not_wait_for_project_lock_or_bind_stale_workspace(monkeypatch):
    service = AIOSService()
    lock = asyncio.Lock()
    await lock.acquire()
    monkeypatch.setattr(service, "_project_command_lock", lock)
    run = AsyncMock(return_value="conversation")
    monkeypatch.setattr(service, "_run_with_coding_model_scope", run)
    request = {"assistant_mode": "work", "project_workspace": "/deleted/old/project",
               "conversation": [{"role": "user", "content": "คุยด้วยหน่อย"}]}
    try:
        result = await asyncio.wait_for(service._run_text_scoped("วันนี้เหนื่อย คุยเรื่องอื่นหน่อย", request_context=request), .2)
    finally:
        lock.release()
    assert result == "conversation"
    incoming = run.call_args.args[2]
    assert "project_workspace" not in incoming
    assert incoming["conversation"] == request["conversation"]
    assert request["project_workspace"] == "/deleted/old/project"
