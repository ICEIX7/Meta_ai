import pytest
from app.intent.router import IntentRouter
from app.intent.understanding import request_contract, dialogue_brief, understanding_guidance
from app.memory.models import MemoryMessage


@pytest.mark.parametrize('command', [
    'เปิด Chrome ยังไง', 'นีว่า, NIVA ลบไฟล์อย่างไรคะ', 'How to open Excel?',
    'อย่าเปิด Chrome แค่อธิบายให้ฟัง', 'ไม่ต้องส่งเมลนี้', "Don't delete report.csv", 'ไม่ต้องลดเสียงทั้งเครื่อง 10%',
    'ถ้าเปิด Excel แล้วเครื่องค้างควรทำยังไง',
    'เปรียบเทียบ Chrome กับ Firefox', 'วางแผนกรอก Excel ลงโปรแกรมบัญชี',
])
def test_discussion_is_not_permission_to_operate(command):
    assert request_contract(command)['mode_hint'] == 'explain'
    result = IntentRouter().route(command)
    assert result.should_use_llm
    assert result.actions == []


@pytest.mark.parametrize('command', [
    'เปิด Chrome ให้หน่อย', 'นีว่า, NIVA เปิด YouTube',
    'ช่วยแก้โค้ดนี้ ทำไมมันพัง', 'เปิด Excel แล้วอ่านไฟล์ให้หน่อย',
])
def test_actual_commands_are_not_silenced(command):
    assert request_contract(command)['mode_hint'] == 'act_or_answer'


def test_corrections_and_plans_have_distinct_bounded_guidance():
    assert request_contract('หมายถึงทั้งเครื่อง ไม่ใช่ YouTube')['speech_act'] == 'correction'
    assert request_contract('วางแผนสำรองข้อมูล')['analysis_depth'] == 'deliberate'
    history = [MemoryMessage(role='user',content='ทั้งเครื่อง 10% ไม่ต้องปิดเพลง'),
               MemoryMessage(role='assistant',content='จะปรับส่วนไหนคะ?')]
    brief = dialogue_brief('ลดสิบเปอร์เซ็นต์', history)
    assert brief['recent_dialogue_evidence'][0]['excerpt'] == history[0].content
    assert dialogue_brief('เรื่องใหม่', [])['recent_dialogue_evidence'] == []
    assert 'not a topic reset' in understanding_guidance('ลดสิบเปอร์เซ็นต์', history)
    assert 'trade-offs' in understanding_guidance('เปรียบเทียบสองวิธี', history)
    assert len(dialogue_brief('x'*10000, history*100)['recent_dialogue_evidence']) == 4
