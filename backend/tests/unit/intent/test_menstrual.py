import pytest
from app.intent.menstrual import menstrual_clarification, PERIOD_REFERENCE
from app.intent.router import IntentRouter
from app.intent.models import RoutedIntent
from app.ai_os.service import AIOSService


@pytest.mark.parametrize("text", ["นีว่าเมนส์ไม่มามีวิธีแก้ยังไง", "ประจำเดือนมาช้าทำยังไง", "why is my period late?", "missed period"])
def test_latest_menstrual_subject_routes_to_health_despite_battery_context(text):
    intent = IntentRouter().route(text, context={"request": {"conversation": [
        {"role": "assistant", "content": "โหมดประหยัดพลังงานเปิดอยู่แล้ว แบตเตอรี่ 15%"}
    ]}}, source="voice")
    assert intent.intent == "medical_reference"
    assert intent.actions[0].input["url"] == PERIOD_REFERENCE


def test_ambiguous_spoken_word_asks_without_silent_correction():
    assert menstrual_clarification("นีว่าเม็นไม่มามีวิธีแก้ยังไง")
    assert menstrual_clarification("เมนส์ไม่มา") is None
    assert menstrual_clarification("เมนูในโปรแกรมไม่มา") is None
    assert menstrual_clarification("main ไม่มาใน code") is None


def test_medical_fallback_rejects_battery_answer_and_asks_missing_details():
    service = AIOSService()
    intent = RoutedIntent(intent="medical_reference", confidence=.9, target="เมนส์ไม่มา", reasoning="Test")
    result = service._ensure_medical_answer("ลองเปิดโหมดประหยัดพลังงาน", intent)
    assert "ขาดไปกี่วัน" in result
    assert "ประหยัดพลังงาน" not in result
    assert "ยังระบุสาเหตุ" in result
    assert PERIOD_REFERENCE in result
