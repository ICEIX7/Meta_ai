import pytest

import app.language.thai_assistant as thai_module
from app.config.settings import settings
from app.language.thai_assistant import ThaiLanguageAssistant


class FakeProvider:
    def __init__(self, response: str):
        self.response = response
        self.messages = []

    async def chat(self, messages, format=None):
        self.messages = messages
        assert format == "json"
        return self.response


@pytest.mark.asyncio
async def test_thai_assistant_normalizes_colloquial_thai_without_answering(monkeypatch):
    provider = FakeProvider(
        '{"normalized":"ช่วยเปิด Visual Studio Code ให้หน่อย",'
        '"confidence":0.94,"ambiguous":false,"alternatives":[],"notes":["spacing"]}'
    )
    monkeypatch.setattr(settings, "thai_assistant_enabled", True)
    monkeypatch.setattr(settings, "thai_assistant_provider", "typhoon")
    monkeypatch.setattr(thai_module, "get_llm_provider_by_name", lambda _name: provider)

    result = await ThaiLanguageAssistant().understand("ช่วยเปิด Visual Studio Code ให้หน่อย")

    assert result.can_replace is True
    assert result.normalized == "ช่วยเปิด Visual Studio Code ให้หน่อย"
    assert "Do not answer the user" in provider.messages[0]["content"]


@pytest.mark.asyncio
async def test_thai_assistant_rejects_changed_english_or_numbers(monkeypatch):
    provider = FakeProvider(
        '{"normalized":"ตั้งเสียง YouTube 80 เปอร์เซ็นต์",'
        '"confidence":0.99,"ambiguous":false,"alternatives":[],"notes":[]}'
    )
    monkeypatch.setattr(settings, "thai_assistant_enabled", True)
    monkeypatch.setattr(thai_module, "get_llm_provider_by_name", lambda _name: provider)

    result = await ThaiLanguageAssistant().understand("ตั้งเสียง Spotify 50 เปอร์เซ็นต์")

    assert result.can_replace is False
    assert result.normalized == "ตั้งเสียง Spotify 50 เปอร์เซ็นต์"
    assert result.notes == ["critical_tokens_changed"]


@pytest.mark.asyncio
async def test_thai_assistant_skips_non_thai_input(monkeypatch):
    monkeypatch.setattr(settings, "thai_assistant_enabled", True)

    result = await ThaiLanguageAssistant().understand("open VS Code 7")

    assert result.provider == "disabled"
    assert result.normalized == "open VS Code 7"


@pytest.mark.asyncio
@pytest.mark.parametrize('payload', [
    '{"normalized":"ทดสอบ","confidence":"high"}',
    '{"normalized":"ทดสอบ","confidence":NaN}',
    '{"normalized":"ทดสอบ","confidence":0.9,"ambiguous":"false"}',
    '{"normalized":"ทดสอบ","confidence":0.9,"alternatives":"other"}',
])
async def test_malformed_understanding_never_crashes_or_rewrites(monkeypatch, payload):
    monkeypatch.setattr(settings, 'thai_assistant_enabled', True)
    monkeypatch.setattr(thai_module, 'get_llm_provider_by_name', lambda _: FakeProvider(payload))
    result = await ThaiLanguageAssistant().understand('ทดสอบ')
    assert result.normalized == 'ทดสอบ'
    assert not result.can_replace
    assert result.alternatives == []


@pytest.mark.parametrize('original,changed', [
    ('อย่าลบไฟล์', 'ลบไฟล์'), ('ลดเสียงสิบเปอร์เซ็นต์', 'ลดเสียงยี่สิบเปอร์เซ็นต์'),
    ('เปิดเพลงลอสตา', 'เปิดเพลงลอสสตาร์'),
])
def test_thai_negation_and_spoken_numbers_cannot_be_rewritten(original, changed):
    assert not ThaiLanguageAssistant._preserves_critical_tokens(original, changed)
