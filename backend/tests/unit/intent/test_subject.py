from app.intent.subject import factual_subject, missing_factual_subject
from app.intent.router import IntentRouter
from app.ai_os.service import AIOSService


def test_screenshot_subject_is_whole_brand_not_its_suffix():
    command = 'นี่ว่าคิทแคทมีกี่ประเภท'
    assert factual_subject(command) == 'คิทแคท'
    assert missing_factual_subject(command, 'แคทมีหลายประเภท Cat ในระบบคอมพิวเตอร์')
    assert not missing_factual_subject(command, 'คิทแคทมีหลายรูปแบบ ต้องแยกว่าหมายถึงรสชาติหรือขนาด')
    assert not missing_factual_subject(command, 'Kit Kat has several product formats')
    assert IntentRouter().route(command).intent == 'question'
    assert not AIOSService._is_casual_conversation(command)
    assert AIOSService._requires_web_research(command)


def test_anchor_is_not_added_to_commands_or_unresolved_references():
    for command in ['เปิดเพลง KitKat', 'ตัวนี้มีกี่ประเภท', 'แล้วอันนี้คืออะไร', 'คุยเล่น']:
        assert factual_subject(command) is None
        assert not missing_factual_subject(command, 'คำตอบทั่วไป')


def test_entity_names_are_not_globally_rewritten():
    assert factual_subject('แคทคืออะไร') == 'แคท'
    assert factual_subject('Excel มีกี่รุ่น') == 'Excel'
    assert missing_factual_subject('Excel มีกี่รุ่น', 'Word มีหลายรุ่น')
