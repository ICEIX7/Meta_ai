from app.intent.router import IntentRouter


def test_intent_router_opens_youtube_alias():
    intent = IntentRouter().route("ช่วยเปิด yt หน่อย")

    assert intent.intent == "open_url"
    assert intent.target == "https://www.youtube.com"
    assert intent.should_use_llm is False
    assert intent.actions[0].type == "browser.navigate_to_url"


def test_intent_router_opens_site_from_casual_sentence():
    intent = IntentRouter().route("เอาจี้เปิด YouTube ให้ได้ไหม")

    assert intent.intent == "open_url"
    assert intent.target == "https://www.youtube.com"
    assert intent.should_use_llm is False


def test_intent_router_opens_facebook_from_embedded_sentence():
    intent = IntentRouter().route("ช่วยเปิดเว็บ facebook ให้หน่อย")

    assert intent.intent == "open_url"
    assert intent.target == "https://www.facebook.com"
    assert intent.should_use_llm is False


def test_intent_router_searches_music_on_youtube_by_default():
    intent = IntentRouter().route("เปิดเพลงให้หน่อยขอ the weekend")

    assert intent.intent == "open_url"
    assert intent.target == "https://www.youtube.com/results?search_query=the+weekend"
    assert intent.actions[0].input["platform"] == "youtube"
    assert intent.actions[0].input["query"] == "the weekend"
    assert intent.actions[0].input["autoPlayFirst"] is True


def test_intent_router_cleans_casual_music_picker_words():
    intent = IntentRouter().route("เปิดเพลงของ theweekend ให้หน่อยเอาสักเพลงอะไรก็ได้")

    assert intent.intent == "open_url"
    assert intent.target == "https://www.youtube.com/results?search_query=theweekend"
    assert intent.actions[0].input["query"] == "theweekend"
    assert intent.actions[0].input["autoPlayFirst"] is True


def test_intent_router_searches_music_on_requested_platform():
    intent = IntentRouter().route("เปิดเพลง blinding lights ใน spotify")

    assert intent.intent == "open_url"
    assert intent.target == "https://open.spotify.com/search/blinding+lights"
    assert intent.actions[0].input["platform"] == "spotify"


def test_intent_router_analyzes_browser_context():
    intent = IntentRouter().route(
        "วิเคราะห์หน้านี้ให้หน่อย",
        context={
            "url": "https://example.com",
            "title": "Example",
            "pageText": "hello",
        },
    )

    assert intent.intent == "browser_analyze"
    assert intent.should_use_llm is True


def test_intent_router_routes_desktop_app_with_approval():
    intent = IntentRouter().route("เปิดโปรแกรม chrome")

    assert intent.intent == "desktop_app"
    assert intent.actions[0].type == "desktop.open_app"
    assert intent.actions[0].requires_approval is True


def test_intent_router_routes_attached_image_questions_to_vision():
    intent = IntentRouter().route(
        "วิเคราะห์ป้ายทะเบียนในรูปที่แนบ",
        context={
            "attachments": [
                {
                    "path": "plate.jpg",
                    "type": "image/jpeg",
                }
            ],
        },
    )

    assert intent.intent == "vision_command"
    assert intent.actions[0].type == "vision.analyze_attachment"


def test_intent_router_keeps_questions_for_llm():
    intent = IntentRouter().route("qwen 3:8b เร็วพอไหม")

    assert intent.intent == "question"
    assert intent.should_use_llm is True
