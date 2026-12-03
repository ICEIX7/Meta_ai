from datetime import datetime, UTC, timedelta

import pytest

from app.context.inventory import is_inventory_question, inventory_reply
from app.intent.router import IntentRouter
from app.ai_os.service import AIOSService


@pytest.mark.parametrize("command", ["ตอนนี้ผมเปิดโปรแกรมอะไรบ้าง", "เปิดแอปอะไรอยู่", "มีแท็บไหนบ้าง", "list running apps", "ดูโปรแกรมที่เปิดในเครื่อง", "ช่วยดูโปรแกรมที่เปิดในเครื่องหน่อย", "แสดงแอปที่เปิด", "ดูโปรแกรมในเครื่องที่เปิดอยู่",
    "นีว่าตอนนี้เปิดโปรแกรมอะไรไว้บ้าง?", "ตอนนี้เปิดแอปอะไรเอาไว้บ้าง", "ตอนนี้เปิดโปรแกรมไหนไว้ บ้าง", "นีว่าเปิดแท็บไหนค้างไว้บ้างใน Chrome"])
def test_inventory_questions_never_launch_apps(command):
    assert is_inventory_question(command)
    intent = IntentRouter().route(command)
    assert intent.intent == "question"
    assert not intent.actions
    intent = AIOSService._apply_assistant_mode(command, intent, {"request": {"assistant_mode": "code", "project_workspace": "/tmp/project"}})
    assert intent.intent == "question"
    assert not intent.actions


@pytest.mark.parametrize("command", ["เปิดโปรแกรม Chrome ให้หน่อย", "ช่วยเปิดแอปทั้งหมด", "ปิดทุกโปรแกรม", "เปิดเพลง"])
def test_real_commands_are_not_inventory_queries(command):
    assert not is_inventory_question(command)


def test_inventory_answer_requires_fresh_approved_observation():
    value = {"available": True, "observedAt": datetime.now(UTC).isoformat(),
             "applications": [{"appName": "Code"}, {"appName": "Chrome"}],
             "tabs": [{"title": "Project README", "domain": "github.com"}]}
    request = {"context_share_approved": True, "context_inventory": value}
    assert "Code" in inventory_reply("เปิดโปรแกรมอะไรบ้าง", request)
    assert "Project README" in inventory_reply("มีแท็บไหนบ้าง", request)
    assert inventory_reply("เปิดโปรแกรมอะไรบ้าง", {**request, "context_share_approved": False}) is None
    value["observedAt"] = (datetime.now(UTC) - timedelta(minutes=1)).isoformat()
    assert inventory_reply("เปิดโปรแกรมอะไรบ้าง", request) is None


@pytest.mark.asyncio
async def test_missing_inventory_returns_no_actions_or_success():
    service = AIOSService()
    command = "ตอนนี้ผมเปิดโปรแกรมอะไรบ้าง"
    intent = IntentRouter().route(command)
    result = await service._handle_routed_intent(command, intent, {"request": {}}, None)
    assert not result.ok
    assert result.error == "clarification_required"
    assert not result.actions


@pytest.mark.asyncio
async def test_screenshot_wording_reads_code_from_inventory_without_model():
    service = AIOSService()
    command = "นีว่าตอนนี้เปิดโปรแกรมอะไรไว้บ้าง?"
    request = {"context_share_approved": True, "context_inventory": {"available": True,
        "observedAt": datetime.now(UTC).isoformat(), "applications": [{"appName": "Code"}, {"appName": "Google Chrome"}]}}
    result = await service._handle_routed_intent(command, IntentRouter().route(command), {"request": request}, None)
    assert result.ok
    assert "Code" in result.response
    assert "Google Chrome" in result.response
    assert not result.actions
