"""Remove address prefixes, never vocabulary inside a music target."""
import re


def strip_music_wake_prefix(text: str) -> str:
    return re.sub(
        r'^(?:(?:(?:ไอ้\s*)?(?:นีว่า|นิวา|นี่ว่า|นี้ว่า|มีว่า|ในว่า)|niva\b|ช่วย|รบกวน|please\b)[\s,，:!?.]*)+',
        '', text.strip(), flags=re.I,
    )


def generic_music_request(command: str) -> bool:
    text = strip_music_wake_prefix(command).lower()
    return bool(re.fullmatch(
        r'(?:(?:เปิด|เล่น|ฟัง|หา|ค้นหา)\s*(?:เพลง|music|song)|(?:play|open|find|search(?:\s+for)?)\s+(?:some\s+)?(?:music|a song|songs?))'
        r'(?:\s*(?:ให้หน่อย|หน่อย|ด้วย|ที|ค่ะ|คะ|ครับ|คับ))*\s*(?:please)?[.!?\s]*', text, re.I))


def generic_music_playback(command: str) -> bool:
    return generic_music_request(command) and bool(re.match(r'^(?:เปิด|เล่น|ฟัง|play|open)\b|^(?:เปิด|เล่น|ฟัง)', strip_music_wake_prefix(command), re.I))


def music_category_query(query: str) -> bool:
    # Match the longest prefix first. Otherwise ``แนวเพลงสนุก`` loses only
    # ``แนว`` and leaves ``เพลงสนุก``, which is then mistaken for a song title.
    value = re.sub(r'^(?:แนวเพลง|แนว|ประเภท)\s*', '', query.strip(), flags=re.I)
    if not re.sub(r'และ|\s', '', value):
        return False
    return bool(re.fullmatch(
        r'(?:(?:สนุก|คึกคัก|ป๊อป|pop|ร็อก|ร๊อก|rock|ฮิปฮอป|hip\s*hop|rap|R&B|แจ๊ส|jazz|คลาสสิก|classical|อินดี้|indie|ลูกทุ่ง|หมอลำ|โลไฟ|lo[ -]?fi|สบาย|ผ่อนคลาย|ชิล|chill|relax|เศร้า|sad|party|upbeat|ให้กำลังใจ|สำหรับทำงาน|โฟกัส|สำหรับอ่านหนังสือ|สำหรับออกกำลังกาย|สำหรับขับรถ|สำหรับก่อนนอน|ไทย|สากล|เกาหลี|ญี่ปุ่น|ยุค\s*(?:90|2000))|และ|\s)+',
        value, re.I))
