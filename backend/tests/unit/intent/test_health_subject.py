import pytest
from app.intent.health_subject import health_subject
from app.intent.router import IntentRouter
from app.ai_os.service import AIOSService
from app.intent.models import RoutedIntent


@pytest.mark.parametrize("query,subject", [
    ("แมวเป็นมะเร็งได้มั้ย", "cat"), ("สุนัขเป็นมะเร็งได้ไหม", "dog"),
    ("Can cats get cancer?", "cat"), ("Can a dog get cancer?", "dog"),
    ("คนเป็นมะเร็งได้ไหม", "unspecified"), ("What is a CAT scan?", "unspecified"),
    ("มะเร็งหมายถึงอะไร", "unspecified"),
])
def test_health_subject(query, subject):
    assert health_subject(query) == subject


def test_cat_question_uses_veterinary_source_and_direct_answer():
    intent = IntentRouter().route("แมวเป็นมะเร็งได้มั้ย")
    assert intent.intent == "medical_reference"
    assert "vet.cornell.edu" in intent.actions[0].input["url"]
    assert intent.actions[0].input["health_subject"] == "cat"
    service = AIOSService()
    answer = service._ensure_medical_answer("แนวทางการรักษา ควรพบแพทย์ แหล่งอ้างอิง", intent)
    assert answer.startswith("เป็นได้ค่ะ แมว")
    assert "สัตวแพทย์" in answer
    assert "who.int" not in answer
    assert "Health subject explicitly mentioned in this question: cat" in service._medical_reference_guidance(intent)


def test_animal_cough_does_not_use_human_cough_instructions():
    intent = RoutedIntent(intent="medical_reference", target="แมวไอ", confidence=0.8, reasoning="test")
    answer = AIOSService()._ensure_medical_answer("", intent)
    assert "สัตวแพทย์" in answer
    assert "จิบน้ำอุ่น" not in answer
