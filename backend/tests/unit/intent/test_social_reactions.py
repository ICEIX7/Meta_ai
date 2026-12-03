import pytest
from app.intent.understanding import casual_reaction_request
from app.intent.router import IntentRouter
from app.ai_os.service import AIOSService


@pytest.mark.parametrize('text', [
    'สมน้ำหน้า สมน้ำหน้า สมน้ำหน้าใคร สมน้ำหน้า', 'สมน้ำหน้า',
    'นีว่า สะใจว่ะ', 'เอาแล้วไง', 'อ้าว ซะงั้น', 'ไม่น่าเลย', 'จริงดิ',
])
def test_social_reactions_are_conversation_not_missing_targets(text):
    assert casual_reaction_request(text)
    assert AIOSService._social_turn_without_screen(text)
    assert not AIOSService._requires_web_research(text)
    routed = IntentRouter().route(text, source='voice-desktop')
    assert routed.should_use_llm
    assert routed.actions == []


@pytest.mark.parametrize('text', [
    'สมน้ำหน้า เปิด YouTube ให้หน่อย', 'สะใจ ช่วยลบไฟล์นี้',
    'สมน้ำหน้า ส่งเมลหาเขา', 'สมน้ำหน้าหุ้นตก', 'สมน้ำหน้าหมายถึงอะไร',
    'สมน้ำหน้าใคร เปิดเพลงให้หน่อย', 'แก้ไฟล์สมน้ำหน้า.txt',
])
def test_mixed_tasks_and_knowledge_questions_do_not_use_reaction_shortcut(text):
    assert not casual_reaction_request(text)
