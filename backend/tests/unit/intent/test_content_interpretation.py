import pytest
from app.intent.router import IntentRouter


@pytest.mark.parametrize("text", [
    "ช่วยดูแปลเนื้อหาของเพลง Lost Stars ให้หน่อย",
    "แปลเพลงนี้", "สรุปความหมายเพลงที่เปิดอยู่", "translate the song Lost Stars",
    "อธิบายเนื้อหาบทความนี้",
    "เพลง Cool for the Summer เนื้อหาสื่อถึงอะไร",
    "เพลง Lost Stars หมายความว่าอะไร",
    "what is the song Cool for the Summer about",
])
def test_content_requests_never_authorize_playback(text):
    result = IntentRouter().route(text, context={}, source="voice")
    assert result.intent == "question"
    assert result.actions == []


def test_actual_playback_still_routes_to_music():
    result = IntentRouter().route("เปิดเพลง Lost Stars", context={}, source="voice")
    assert result.actions
    assert result.actions[0].type == "browser.navigate_to_url"


def test_content_substring_is_not_a_search_command():
    result = IntentRouter().route("เนื้อหาของเพลง Lost Stars", context={}, source="voice")
    assert not any(action.type == "browser.navigate_to_url" for action in result.actions)
