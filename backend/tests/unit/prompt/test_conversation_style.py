import pytest
from app.prompt.conversation_style import style_guidance, recycled_chat_pattern
from app.memory.models import MemoryMessage


def test_style_signals_do_not_quote_bad_openings_as_examples_to_copy():
    previous = 'ไอซ์... แม่งงงไปหมดแล้วว่ะ นี่มึงพูดว่า “เสียงทางเครื่อง” แล้วก็ไม่บอกว่าจะให้ทำอะไร'
    guidance = style_guidance([MemoryMessage(role='assistant', content=previous)])
    assert previous not in guidance
    assert 'not a response template' in guidance
    assert 'optional, never a quota' in guidance
    assert '1 name/swear-led openings' in guidance
    assert 'not a roast' in guidance or 'without a roast' in guidance


def test_recycled_scolding_detected_even_when_quoted_subject_changes():
    template = 'ไอซ์... แม่งงงไปหมดแล้วว่ะ นี่มึงพูดว่า “{}” แล้วก็ไม่บอกว่าจะให้กูทำอะไร นี่มึงจะให้กูเดาเหรอ หรือว่ามึงแค่พูดลอยๆ ถ้ามึงอยากให้กูช่วยอะไรบอกมาดีๆ หน่อยสิวะ ไม่งั้นคงต้องนั่งตีความกันไปเรื่อยๆ แบบไม่มีจุดจบ นีว่าพร้อมรับมือทุกสถานการณ์ แต่ก็อย่าลืมว่าไม่ใช่ตัวละครในเรื่องของมึง'
    history = [MemoryMessage(role='assistant',content=template.format('เสียงทางเครื่อง'))]
    assert recycled_chat_pattern(template.format('เขาจะทำ เขาอยู่บ้านนะ'), history)
    assert not recycled_chat_pattern('ตอนนี้อยู่บ้านเหรอ วันนี้ได้พักบ้างไหม', history)


@pytest.mark.parametrize('response', ['เปิดเพลง Lost Stars แล้วค่ะ', 'ลดเสียงทั้งเครื่องลง 10% แล้วค่ะ', 'อยากให้ปรับลงกี่เปอร์เซ็นต์คะ'])
def test_required_confirmations_and_short_clarifications_may_repeat(response):
    assert not recycled_chat_pattern(response, [MemoryMessage(role='assistant',content=response)])


def test_work_answers_are_not_length_limited_by_style_policy():
    assert 'requested long answers must retain necessary details' in style_guidance([])
    assert 'Never vary names, numbers, confirmed results' in style_guidance([])
