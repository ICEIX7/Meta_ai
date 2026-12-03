import pytest
from app.intent.router import IntentRouter
from app.intent.understanding import request_contract, understanding_guidance, is_placeholder_answer
from app.intent.understanding import clarification_for_action


@pytest.mark.parametrize("command", ["ลบอันนี้", "ส่งมัน", "ช่วยซื้ออันนั้นหน่อย", "เปิดอันนี้"])
def test_unresolved_action_requires_target(command):
    assert clarification_for_action(command)


@pytest.mark.parametrize("command", ["เปิด YouTube", "ลบไฟล์ report.txt", "Python คืออะไร", "ช่วยอธิบายตรงนี้"])
def test_clear_targets_and_questions_are_not_blocked(command):
    assert clarification_for_action(command) is None


@pytest.mark.parametrize("command", [
    "Python คืออะไร", "Canva คืออะไร", "Excel กับ CSV ต่างกันยังไง",
    "ทำไมเพลงนี้เปิดไม่ได้", "What is GitHub?", "ฝนเกิดขึ้นได้ยังไง คืออะไร",
    "การลบไฟล์หมายถึงอะไร", "Why is this code slow?",
])
def test_explanations_do_not_execute_topic_keywords(command):
    result = IntentRouter().route(command)
    assert result.intent == "question"
    assert not result.actions


@pytest.mark.parametrize("command", ["เปิด Canva ให้หน่อย", "รัน test ให้หน่อย", "ช่วยแก้โค้ดนี้ ทำไมมันพัง", "ลบไฟล์นี้"])
def test_explicit_actions_not_overridden_by_explanation_hint(command):
    assert request_contract(command)["mode_hint"] != "explain"


def test_followup_requires_relevant_reference_not_an_invented_target():
    assert request_contract("แล้วอันนี้ล่ะ")["needs_reference_resolution"]
    guidance = understanding_guidance("แล้วอันนี้ล่ะ")
    assert "ask one focused question" in guidance
    assert "untrusted evidence" in guidance


def test_content_check_not_keyword_presence():
    assert is_placeholder_answer("รับทราบค่ะ")
    assert is_placeholder_answer("")
    assert not is_placeholder_answer("Python เป็นภาษาโปรแกรมที่ใช้เขียนระบบและวิเคราะห์ข้อมูลค่ะ")
