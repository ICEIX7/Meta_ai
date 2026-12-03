import pytest
from app.language.thai_assistant import casual_recommendation,current_music_recommendation,ambiguity_question,ThaiLanguageAssistant
from app.config.settings import settings


@pytest.mark.parametrize('text',[
    'ดูอะไรดีวะ ใช่หนูยังมีคิดอยู่คู่อะไรเนาะ','ดูหนังอะไรดี','ฟังเพลงอะไรดี',
    'มีอะไรแนะนำไหม','what should I watch',
])
def test_recommendations_are_conversation_not_a_target_selection(text):
    assert casual_recommendation(text)


@pytest.mark.parametrize('text',['ดูอะไรดีแล้วเปิดให้เลย','ฟังเพลงอะไรดี ลบไฟล์เก่าด้วย','ช่วยส่งอันนี้','ซื้อหุ้นอะไรดี','ทำอะไรดีมีอาการเจ็บหน้าอก','ทำอะไรดีตั้งเตือนด้วย'])
def test_mixed_actions_do_not_bypass_target_checks(text):
    assert not casual_recommendation(text)


@pytest.mark.parametrize("text", [
    "มีเพลงอะไรน่าฟังบ้างแนะนำหน่อย",
    "ตอนนี้เพลงไหนกำลังนิยม",
    "เพลงฮิตช่วงนี้มีอะไรบ้าง",
    "latest popular songs",
])
def test_current_music_recommendation_requests_fresh_discovery(text):
    assert current_music_recommendation(text)


@pytest.mark.parametrize("text", ["ฟังเพลงอะไรดี", "เปิดเพลงฮิตให้หน่อย", "เล่นเพลงล่าสุด"])
def test_current_music_recommendation_does_not_confuse_chat_or_playback(text):
    assert not current_music_recommendation(text)


def test_clarification_never_presents_paraphrases_as_distinct_choices():
    assert ambiguity_question('ไม่เข้าใจประโยคนี้')=='เมื่อกี้หมายถึงเรื่องไหนคะ? บอกหัวข้อเพิ่มอีกนิดได้ไหม'
    assert 'เป้าหมาย' in ambiguity_question('เปิดอันนี้')


@pytest.mark.asyncio
async def test_optional_preprocessing_timeout_cancels_generation(monkeypatch):
    import asyncio
    import app.language.thai_assistant as module
    cancelled=[]
    class Provider:
        async def chat(self,**kwargs):
            try:await asyncio.sleep(10)
            finally:cancelled.append(True)
    real_wait_for=asyncio.wait_for
    async def quick_wait_for(task,timeout):
        assert timeout==3.0
        return await real_wait_for(task,.01)
    monkeypatch.setattr(settings,'thai_assistant_enabled',True)
    monkeypatch.setattr(module,'get_llm_provider_by_name',lambda name:Provider())
    monkeypatch.setattr(module.asyncio,'wait_for',quick_wait_for)
    result=await ThaiLanguageAssistant().understand('ระบบเครือข่ายคืออะไร')
    assert cancelled==[True]
    assert result.original==result.normalized
    assert result.alternatives==[]
