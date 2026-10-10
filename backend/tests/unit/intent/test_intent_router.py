import pytest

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


@pytest.mark.parametrize("command", ["เปิดเว็บ roblox", "เปิดเว็บไซต์โรบล็อกซ์", "เปิดไซต์โรบล็อก"])
def test_intent_router_opens_roblox_without_search_prefix(command):
    intent = IntentRouter().route(command)

    assert intent.intent == "open_url"
    assert intent.actions[0].input["url"] == "https://www.roblox.com"


def test_intent_router_resolves_unknown_site_name_without_google_fallback():
    intent = IntentRouter().route("เปิดเว็บไซต์ pantip")

    assert intent.intent == "browser_search"
    assert intent.actions[0].type == "browser.resolve_best_url"
    assert intent.actions[0].input["query"] == "pantip"


def test_intent_router_searches_music_on_youtube_by_default():
    intent = IntentRouter().route("เปิดเพลงให้หน่อยขอ the weekend")

    assert intent.intent == "open_url"
    assert intent.target == "https://www.youtube.com/results?search_query=the+weekend+official+music+video"
    assert intent.actions[0].input["platform"] == "youtube"
    assert intent.actions[0].input["query"] == "the weekend"
    assert intent.actions[0].input["autoPlayFirst"] is True
    assert intent.actions[0].input["musicRequest"] is True
    assert intent.actions[0].input["genericMusicRequest"] is False


def test_intent_router_preserves_requested_thai_song_title():
    intent = IntentRouter().route("นีว่าเปิดเพลง รักนะแต่ว่า")

    assert intent.intent == "open_url"
    assert intent.actions[0].input["query"] == "รักนะแต่ว่า"
    assert intent.actions[0].input["genericMusicRequest"] is False


def test_intent_router_marks_casual_thai_music_request_for_autoplay():
    intent = IntentRouter().route("นีว่าเปิดเพลงชื่นใจให้หน่อย")

    assert intent.intent == "open_url"
    assert intent.actions[0].input["query"] == "ชื่นใจ"
    assert intent.actions[0].input["musicRequest"] is True
    assert intent.actions[0].input["autoPlayFirst"] is True


def test_intent_router_does_not_store_misheard_wake_prefix_before_music_command():
    intent = IntentRouter().route("จำไว้ว่า ให้เปิดเพลง กรุณาอยู่ในระยะของความคิดถึง remix")

    assert intent.intent == "open_url"
    assert intent.actions[0].input["query"] == "กรุณาอยู่ในระยะของความคิดถึง remix"


def test_intent_router_marks_generic_music_request_for_random_selection():
    intent = IntentRouter().route("เปิดเพลงให้หน่อย")

    assert intent.intent == "open_url"
    assert intent.actions[0].input["query"] == "เพลงฮิต"
    assert intent.actions[0].input["genericMusicRequest"] is True


def test_intent_router_cleans_casual_music_picker_words():
    intent = IntentRouter().route("เปิดเพลงของ theweekend ให้หน่อยเอาสักเพลงอะไรก็ได้")

    assert intent.intent == "open_url"
    assert intent.target == "https://www.youtube.com/results?search_query=theweekend+official+music+video"
    assert intent.actions[0].input["query"] == "theweekend"
    assert intent.actions[0].input["autoPlayFirst"] is True


def test_intent_router_searches_music_on_requested_platform():
    intent = IntentRouter().route("เปิดเพลง blinding lights ใน spotify")

    assert intent.intent == "open_url"
    assert intent.target == "https://open.spotify.com/search/blinding+lights"
    assert intent.actions[0].input["platform"] == "spotify"


def test_intent_router_searches_explicit_platform_without_extra_words():
    intent = IntentRouter().route("ค้นหาใน youtube valorant")

    assert intent.intent == "browser_search"
    assert intent.target == "https://www.youtube.com/results?search_query=valorant"
    assert intent.actions[0].input["platform"] == "youtube"
    assert intent.actions[0].input["query"] == "valorant"


def test_intent_router_opens_site_then_searches_without_forcing_page_read():
    intent = IntentRouter().route("เปิดเว็บ github แล้วค้นหา fastapi")

    assert intent.intent == "browser_search"
    assert intent.actions[0].input["platform"] == "github"
    assert intent.actions[0].input["query"] == "fastapi"
    assert intent.actions[0].input["readAfterOpen"] is False


def test_intent_router_searches_current_context_platform():
    intent = IntentRouter().route(
        "ในหน้า web roblox หา valorant ให้หน่อย",
        context={"url": "https://www.roblox.com/home"},
    )

    assert intent.intent == "browser_search"
    assert intent.target == "https://www.roblox.com/discover/?Keyword=valorant"
    assert intent.actions[0].input["platform"] == "roblox"
    assert intent.actions[0].input["query"] == "valorant"


def test_intent_router_uses_google_when_search_destination_is_missing():
    intent = IntentRouter().route("หา valorant ให้หน่อย")

    assert intent.intent == "browser_search"
    assert intent.actions[0].type == "browser.navigate_to_url"
    assert intent.actions[0].input["platform"] == "google"
    assert intent.actions[0].input["query"] == "valorant"
    assert "google.com/search" in intent.actions[0].input["url"]


@pytest.mark.parametrize("command", ["มาหาแล้ว", "เรามีเขากันเลย", "ตามหาแล้วเจอ"])
def test_intent_router_does_not_search_for_ha_inside_conversation(command):
    intent = IntentRouter().route(command)

    assert intent.intent != "browser_search"


@pytest.mark.parametrize(
    ("command", "platform", "query"),
    [
        ("อยากดูหนัง resident evil", "google", "resident evil"),
        ("อยากดู resident evil รีวิว", "youtube", "resident evil รีวิว"),
        ("หาตัวอย่างหนัง Dune ให้หน่อย", "youtube", "Dune"),
    ],
)
def test_intent_router_searches_for_media_instead_of_clicking_active_page(command, platform, query):
    intent = IntentRouter().route(command)

    assert intent.intent == "browser_search"
    assert intent.actions[0].type == "browser.navigate_to_url"
    assert intent.actions[0].input["platform"] == platform
    assert intent.actions[0].input["query"] == query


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


def test_intent_router_opens_a_pasted_url_without_command_prefix():
    intent = IntentRouter().route("https://example.com/article")

    assert intent.intent == "open_url"
    assert intent.actions[0].input["url"] == "https://example.com/article"


def test_intent_router_learns_explicit_niva_teaching():
    intent = IntentRouter().route("สอนนีว่าว่าเวลาขอเพลงให้เปิดใน YouTube")

    assert intent.intent == "remember"
    assert intent.target == "เวลาขอเพลงให้เปิดใน YouTube"
    assert intent.actions[0].type == "memory.remember"


def test_intent_router_saves_music_link_as_reusable_alias():
    intent = IntentRouter().route("จำไว้ เพลงดาว คือ https://www.youtube.com/watch?v=abc123")

    assert intent.intent == "remember"
    assert intent.confidence == 0.98
    assert intent.actions[0].input["metadata"] == {
        "memory_type": "command_alias",
        "alias": "ดาว",
        "url": "https://www.youtube.com/watch?v=abc123",
        "action": "browser.navigate_to_url",
    }


def test_intent_router_learns_asr_correction_before_coding_route():
    intent = IntentRouter().route("ไม่ใช่ Mishone แต่เป็น Visual Studio Code")

    assert intent.intent == "remember"
    assert intent.actions[0].type == "memory.remember"
    assert intent.actions[0].input["metadata"] == {
        "memory_type": "asr_correction",
        "heard": "Mishone",
        "correct": "Visual Studio Code",
    }


@pytest.mark.parametrize("command", ["ตอนนี้กี่โมง", "เวลาเท่าไหร่", "what time is it"])
def test_intent_router_handles_current_time_without_llm(command):
    intent = IntentRouter().route(command)

    assert intent.intent == "time_query"
    assert intent.should_use_llm is False
    assert intent.matched_rule == "time_query"
    assert intent.rule_priority == 1050


@pytest.mark.parametrize(
    ("command", "intent_name", "action_type", "rule_name"),
    [
        ("เช็กอุณหภูมิเครื่องให้หน่อย", "system_query", "system.metrics", "system_metrics"),
        ("พยากรณ์อากาศวันนี้", "weather_query", "weather.forecast", "weather"),
        ("ตอนนี้ฝนตกไหม", "weather_query", "weather.current", "weather"),
        ("ยกเลิกเรื่องนี้", "conversation_control", "conversation.reset_topic", "conversation_control"),
    ],
)
def test_high_confidence_rules_bypass_model(command, intent_name, action_type, rule_name):
    intent = IntentRouter().route(command)

    assert intent.intent == intent_name
    assert intent.actions[0].type == action_type
    assert intent.matched_rule == rule_name
    assert intent.should_use_llm is False


def test_weather_words_inside_coding_request_do_not_steal_the_route():
    intent = IntentRouter().route("ช่วยแก้โค้ด weather API ใน Python")

    assert intent.intent == "coding_task"
    assert intent.matched_rule == "coding"


def test_intent_router_routes_desktop_app_with_approval():
    intent = IntentRouter().route("เปิดโปรแกรม chrome")

    assert intent.intent == "desktop_app"
    assert intent.actions[0].type == "desktop.open_app"
    assert intent.actions[0].requires_approval is True


def test_intent_router_keeps_explicit_app_and_website_destinations_separate():
    app_intent = IntentRouter().route("เปิดโปรแกรม Discord")
    website_intent = IntentRouter().route("เปิดเว็บไซต์ Discord")

    assert app_intent.intent == "desktop_app"
    assert app_intent.actions[0].type == "desktop.open_app"
    assert app_intent.actions[0].input["app"] == "Discord"
    assert website_intent.intent == "open_url"
    assert website_intent.actions[0].type == "browser.navigate_to_url"
    assert website_intent.actions[0].input["url"] == "https://discord.com/app"


def test_intent_router_routes_casual_app_open_to_desktop():
    intent = IntentRouter().route("เปิด excel ให้หน่อย")

    assert intent.intent == "desktop_app"
    assert intent.target == "Microsoft Excel"
    assert intent.actions[0].input["app"] == "Microsoft Excel"
    assert intent.actions[0].requires_approval is True


def test_intent_router_routes_thai_vscode_name_to_desktop():
    intent = IntentRouter().route("เปิดวิชวลสตูดิโอโค้ดให้หน่อย")

    assert intent.intent == "desktop_app"
    assert intent.target == "Visual Studio Code"
    assert intent.actions[0].input["app"] == "Visual Studio Code"


@pytest.mark.parametrize("spoken_name", ["vsโค้ด", "วีเอสโคด", "มีว่า vsโค้ด"])
def test_intent_router_resolves_mixed_thai_english_vscode_name(spoken_name):
    intent = IntentRouter().route(f"เปิดโปรแกรม {spoken_name} ให้หน่อย")

    assert intent.intent == "desktop_app"
    assert intent.target == "Visual Studio Code"
    assert intent.actions[0].input["app"] == "Visual Studio Code"
    assert intent.actions[0].input["resolverConfidence"] == 1.0


@pytest.mark.parametrize(
    ("command", "app"),
    [
        ("เปิดไฟร์ฟอกซ์", "Firefox"),
        ("เปิด Slack ให้หน่อย", "Slack"),
        ("เปิดซูม", "zoom.us"),
        ("เปิด Docker", "Docker"),
        ("เปิด GitHub Desktop", "GitHub Desktop"),
    ],
)
def test_intent_router_routes_common_desktop_apps(command, app):
    intent = IntentRouter().route(command)

    assert intent.intent == "desktop_app"
    assert intent.actions[0].input["app"] == app


def test_intent_router_routes_spreadsheet_edit_with_approval():
    intent = IntentRouter().route("แก้ไฟล์ excel รายรับให้หน่อย")

    assert intent.intent == "spreadsheet_edit"
    assert intent.actions[0].type == "spreadsheet.prepare_edit"
    assert intent.actions[0].requires_approval is True


def test_intent_router_routes_medical_question_with_reference_action():
    intent = IntentRouter().route("ปวดหัวมากต้องทำยังไง")

    assert intent.intent == "medical_reference"
    assert intent.should_use_llm is True
    assert intent.actions[0].type == "browser.navigate_to_url"
    assert intent.actions[0].input["purpose"] == "medical_references"


def test_intent_router_uses_direct_authoritative_cough_reference():
    intent = IntentRouter().route("มีอาการไอทำยังไงได้บ้าง")

    assert intent.intent == "medical_reference"
    assert intent.actions[0].input["url"] == "https://www.nhs.uk/symptoms/cough/"


def test_intent_router_opens_direct_authoritative_cancer_reference():
    intent = IntentRouter().route("เปิดเว็บไซต์ที่เกี่ยวกับมะเร็งหน่อย")

    assert intent.intent == "medical_reference"
    assert intent.actions[0].input["url"] == "https://www.who.int/news-room/fact-sheets/detail/cancer"


def test_intent_router_recognizes_named_disease_without_medical_prefix():
    intent = IntentRouter().route("เปิดเว็บไซต์เกี่ยวกับเบาหวาน")

    assert intent.intent == "medical_reference"
    assert intent.actions[0].input["purpose"] == "medical_references"


@pytest.mark.parametrize("command", ["รู้จักโรคพุ่มพวงไหม", "SLE คืออะไร", "โรคลูปัสรักษายังไง"])
def test_intent_router_uses_direct_lupus_reference(command):
    intent = IntentRouter().route(command)

    assert intent.intent == "medical_reference"
    assert intent.actions[0].input["url"] == "https://www.nhs.uk/conditions/lupus/"


def test_intent_router_reduces_active_browser_media_volume():
    intent = IntentRouter().route("ลดเสียงเพลงเหลือ 25 เปอร์เซ็นต์")

    assert intent.intent == "browser_control"
    assert intent.actions[0].type == "browser.media_volume"
    assert intent.actions[0].input["volume"] == 25


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ("ลดเสียงเพลงเหลือสิบเปอร์เซ็นต์", 10),
        ("ลดเสียง YouTube ยี่สิบห้าเปอร์เซ็นต์", 25),
        ("ลดเสียง YouTube twenty five percent", 25),
    ],
)
def test_intent_router_accepts_spoken_volume_numbers(command, expected):
    intent = IntentRouter().route(command)

    assert intent.intent == "browser_control"
    assert intent.actions[0].input["volume"] == expected


def test_intent_router_adjusts_and_closes_music_session():
    louder = IntentRouter().route("เพิ่มเสียงเพลง")
    softer = IntentRouter().route("ลดเสียงเพลง")
    closed = IntentRouter().route("ปิดแท็บเพลง")

    assert louder.actions[0].input["delta"] == 10
    assert softer.actions[0].input["delta"] == -10
    assert closed.actions[0].type == "browser.music_close"


def test_intent_router_pauses_and_resumes_browser_music():
    paused = IntentRouter().route("ปิดเพลง")
    resumed = IntentRouter().route("เล่นต่อ")

    assert paused.intent == "browser_control"
    assert paused.actions[0].type == "browser.media_pause"
    assert resumed.intent == "browser_control"
    assert resumed.actions[0].type == "browser.media_play"


def test_intent_router_resolves_descriptive_website_before_opening():
    intent = IntentRouter().route("เปิดเว็บไซต์เกี่ยวกับการเรียนภาษาไทย")

    assert intent.intent == "browser_search"
    assert intent.target == "การเรียนภาษาไทย"
    assert intent.actions[0].type == "browser.resolve_best_url"


def test_intent_router_opens_direct_website_without_forcing_page_read():
    intent = IntentRouter().route("เปิดเว็บ facebook ให้หน่อย")

    assert intent.actions[0].input["readAfterOpen"] is False


def test_intent_router_does_not_treat_thai_name_ice_as_cough():
    intent = IntentRouter().route("ผมชื่อไอซ์")

    assert intent.intent == "question"


def test_intent_router_searches_google_maps_directly():
    intent = IntentRouter().route("หาโรงพยาบาลใกล้ฉันใน google maps")

    assert intent.intent == "browser_search"
    assert intent.target == "https://www.google.com/maps/search/%E0%B9%82%E0%B8%A3%E0%B8%87%E0%B8%9E%E0%B8%A2%E0%B8%B2%E0%B8%9A%E0%B8%B2%E0%B8%A5%E0%B9%83%E0%B8%81%E0%B8%A5%E0%B9%89%E0%B8%89%E0%B8%B1%E0%B8%99"
    assert intent.actions[0].input["platform"] == "maps"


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
def test_routes_coding_requests_to_coding_agent():
    routed = IntentRouter().route("ช่วยแก้บั๊ก Python ใน repo นี้")
    assert routed.intent == "coding_task"
    assert routed.actions[0].type == "coding.inspect"


def test_routes_project_status_to_persistent_project_agent():
    routed = IntentRouter().route("ขอดูสถานะโปรเจกต์")
    assert routed.intent == "coding_task"
    assert routed.actions[0].type == "project_agent.status"


def test_autopilot_mode_requires_an_explicit_confirmation_phrase():
    unconfirmed = IntentRouter().route("เปลี่ยนโปรเจกต์เป็นโหมด autopilot")
    confirmed = IntentRouter().route("เปลี่ยนโปรเจกต์เป็นโหมด autopilot และยืนยัน")
    assert unconfirmed.actions[0].type == "project_agent.set_mode"
    assert unconfirmed.actions[0].input["approved"] is False
    assert confirmed.actions[0].input["approved"] is True


@pytest.mark.parametrize(
    ("command", "action_type", "approval"),
    [
        ("คลิกปุ่ม เข้าสู่ระบบ", "browser.click_text", True),
        ("กรอก สมชาย ในช่อง ชื่อ", "browser.fill", True),
        ("เลื่อนลง", "browser.scroll", False),
        ("ย้อนกลับหน้าก่อน", "browser.go_back", False),
        ("รีโหลดหน้าเว็บ", "browser.reload", False),
    ],
)
def test_routes_browser_control_commands(command, action_type, approval):
    routed = IntentRouter().route(command)

    assert routed.intent == "browser_control"
    assert routed.actions[0].type == action_type
    assert routed.actions[0].requires_approval is approval


def test_routes_browser_page_inspection_without_approval():
    routed = IntentRouter().route("ตรวจหน้านี้ว่ามีปุ่มกับช่องกรอกอะไรบ้าง")

    assert routed.intent == "browser_control"
    assert routed.actions[0].type == "browser.inspect_context"
    assert routed.actions[0].requires_approval is False


@pytest.mark.parametrize(
    "command",
    [
        "นีว่ารู้จักดอกไม้ไหม",
        "รู้จักดอกไม้หรือเปล่า",
        "อยากรู้จักดอกไม้ชนิดนี้",
    ],
)
def test_does_not_treat_cross_word_thai_characters_as_click_command(command):
    routed = IntentRouter().route(command)

    assert routed.intent != "browser_control"


def test_accepts_niva_prefixed_click_command():
    routed = IntentRouter().route("นีว่า ช่วยกดปุ่มเข้าสู่ระบบให้หน่อย")

    assert routed.intent == "browser_control"
    assert routed.actions[0].type == "browser.click_text"
    assert routed.actions[0].input["text"] == "เข้าสู่ระบบ"


@pytest.mark.parametrize(
    ("command", "action_type"),
    [
        ("จำใบหน้าฉัน", "biometric.enroll_face"),
        ("นีว่า จดจำเสียงของฉัน", "biometric.enroll_voice"),
    ],
)
def test_routes_biometric_enrollment(command, action_type):
    routed = IntentRouter().route(command, source="voice-desktop")

    assert routed.intent == "biometric_enroll"
    assert routed.actions[0].type == action_type


@pytest.mark.parametrize(
    ("command", "action_type", "category", "query"),
    [
        ("มีน้ำท่วมแถวบางนาไหม", "traffic.events", "flood", "บางนา"),
        ("เช็กอุบัติเหตุแถวพระราม 9", "traffic.events", "accident", "พระราม 9"),
        ("รถติดบริเวณลาดพร้าวไหม", "traffic.events", "congestion", "ลาดพร้าว"),
        ("เปิดแผนที่จราจร Longdo", "traffic.map", None, "เปิดแผนที่จราจร Longdo"),
    ],
)
def test_intent_router_routes_realtime_longdo_traffic(command, action_type, category, query):
    routed = IntentRouter().route(command)

    assert routed.intent == "traffic_query"
    assert routed.actions[0].type == action_type
    assert routed.actions[0].input.get("category") == category
    assert routed.actions[0].input.get("query") == query
    assert routed.matched_rule == "realtime_traffic"


def test_intent_router_routes_realtime_route_between_places():
    routed = IntentRouter().route("ดูเส้นทางจากบางนาไปสีลม รถติดไหม")

    assert routed.intent == "traffic_query"
    assert routed.actions[0].type == "traffic.route"
    assert routed.actions[0].input == {"origin": "บางนา", "destination": "สีลม"}


def test_traffic_flood_query_wins_over_weather_rule():
    routed = IntentRouter().route("ฝนตกแล้วถนนแถวบางนาน้ำท่วมไหม")

    assert routed.intent == "traffic_query"
    assert routed.actions[0].type == "traffic.events"
