import pytest
from app.intent.music_request import generic_music_request, strip_music_wake_prefix, generic_music_playback
from app.intent.understanding import clarification_for_action


@pytest.mark.parametrize('query', [
    'แนวสนุก', 'แนวเพลงสนุก', 'แนวเพลงร็อก', 'ประเภทป๊อป',
    'สนุก คึกคัก', 'สบาย ผ่อนคลาย', 'ป๊อป', 'สำหรับทำงานและโฟกัส',
])
def test_categories_do_not_require_literal_song_titles(query):
    from app.intent.music_request import music_category_query
    assert music_category_query(query)


@pytest.mark.parametrize('query', ['Lost Stars', 'ชื่อสนุก', 'สนุกมากนะเธอ', 'Katy Perry', 'สนุกแล้วส่งเมล'])
def test_names_and_mixed_commands_are_not_music_categories(query):
    from app.intent.music_request import music_category_query
    assert not music_category_query(query)


@pytest.mark.parametrize('command', [
    'นีว่า, นี่ว่า, NIVA, ไอ้นีว่า เปิดเพลง',
    'นี่ว่าหาเพลงให้หน่อย', 'play some music',
])
def test_bare_music_asks_for_target(command):
    assert generic_music_request(command)
    assert bool(clarification_for_action(command)) is not generic_music_playback(command)


@pytest.mark.parametrize('title', ['Lost Stars', 'NIVA 123', 'นีว่า', '1989', 'Please Please Please'])
def test_strip_only_address_before_action(title):
    command = f'นีว่า, นี่ว่า, NIVA, ไอ้นีว่า เปิดเพลง {title}'
    assert strip_music_wake_prefix(command) == f'เปิดเพลง {title}'
    assert not generic_music_request(command)
    assert clarification_for_action(command) is None
