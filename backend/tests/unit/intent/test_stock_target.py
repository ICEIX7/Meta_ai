from app.intent.understanding import stock_target_clarification


def test_bare_stock_request_asks_for_symbol_without_guessing():
    assert stock_target_clarification("นีว่าช่วยเช็คหุ้นให้หน่อย", [])
    assert stock_target_clarification("ดูหุ้น SOUN ให้หน่อย", []) is None
    assert stock_target_clarification("ดูอากาศให้หน่อย", []) is None


def test_existing_stock_subject_can_continue():
    history = [{"role": "user", "content": "ดูหุ้น SOUN ให้หน่อย"},
               {"role": "assistant", "content": "SOUN คือ SoundHound AI"}]
    assert stock_target_clarification("ช่วยเช็คหุ้นให้หน่อย", history) is None


def test_unrelated_recent_topic_does_not_reuse_old_stock():
    history = [{"role": "user", "content": "ดูหุ้น SOUN"},
               {"role": "assistant", "content": "ข้อมูลหุ้น"},
               {"role": "user", "content": "ฝนจะตกไหม"},
               {"role": "assistant", "content": "ข้อมูลอากาศ"}]
    assert stock_target_clarification("เช็คหุ้นให้หน่อย", history)
