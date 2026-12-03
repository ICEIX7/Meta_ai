"""Narrow reference resolution for edits to the immediately preceding answer."""

import re


_SHORT_REPLY_MARKERS = re.compile(
    r"(?:อัน(?:นี้|นั้น)|มัน|ตัวนี้|ตัวนั้น|อย่างนี้|แบบนี้|แบบนั้น|ที่ว่า|เมื่อกี้|"
    r"แล้ว|ล่ะ|ละ|ต่อ|อีก|ก็|เลย|จริง|เอา|อยาก|ชอบ|ไม่ชอบ|ดี|อร่อย|โอเค|"
    r"this|that|it|them|one|ones|then|also|more)",
    re.I,
)


def _message_field(item, field: str) -> str:
    if isinstance(item, dict):
        return str(item.get(field, ""))
    return str(getattr(item, field, ""))


def is_contextual_comparison_followup(command: str, history=None) -> bool:
    """Keep a short comparison on alternatives established in recent chat."""
    text = re.sub(r"\s+", " ", command.strip().lower())
    text = re.sub(r"^(?:(?:นีว่า|นี่ว่า|นี้ว่า|นิวา|niva)[, ]*)+", "", text)
    if not text or not history or len(text) > 140:
        return False
    if re.search(
        r"(?:โรค|อาการ|ปวด|เจ็บ|ไข้|แพ้|ลมพิษ|มะเร็ง|เบาหวาน|ลูปัส|sle|"
        r"ยา|รักษา|แพทย์|หมอ|โรงพยาบาล|วินิจฉัย|ฉุกเฉิน|dose|dosage|"
        r"symptom|disease|medicine|medication|treatment|doctor|hospital)", text, re.I,
    ):
        return False
    if not re.search(
        r"(?:อันไหน|ตัวไหน|อย่างไหน|แบบไหน|ไหน).*(?:ดีกว่า|เหมาะกว่า|มากกว่า|น้อยกว่า|"
        r"คุ้มกว่า|อร่อยกว่า|สุขภาพดีกว่า|มีผลดี)|(?:ดีกว่า|เหมาะกว่า|มากกว่า|น้อยกว่า).*(?:อันไหน|ตัวไหน|ไหน)|"
        r"\bwhich\b.*\b(?:better|healthier|more|less)\b", text, re.I,
    ):
        return False
    recent = list(history)[-8:]
    if not any(_message_field(item, "role").lower() == "assistant" for item in recent):
        return False
    for item in reversed(recent):
        if _message_field(item, "role").lower() != "user":
            continue
        prior = re.sub(r"\s+", " ", _message_field(item, "content").strip().lower())
        if re.search(
            r"(?:ระหว่าง\s*.+?(?:กับ|หรือ)\s*.+|.+?(?:กับ|หรือ).+?(?:เอาอะไร|เลือก|ไหนดี|ดีกว่า))",
            prior, re.I,
        ):
            return True
    return False


def is_conversational_followup(command: str, history=None) -> bool:
    """Recognize short social continuations without pretending they authorize actions.

    This is intentionally history-aware.  A short everyday sentence can contain
    an explicit noun (for example a product name) while still answering or
    refining the immediately preceding subject.
    """
    text = re.sub(r"\s+", " ", command.strip().lower())
    text = re.sub(r"^(?:(?:นีว่า|นี่ว่า|นี้ว่า|นิวา|niva)[, ]*)+", "", text)
    if not text or not history or len(text) > 80:
        return False
    if re.search(
        r"(?:เปิด|ปิด|ลบ|ส่ง|โอน|ซื้อ|สั่งซื้อ|ติดตั้ง|รัน|ดาวน์โหลด|บันทึก|กรอก|"
        r"ค้นหา|เสิร์ช|ตั้งเตือน|โทร|โพสต์|เผยแพร่|\b(?:open|close|delete|send|buy|run|search)\b)",
        text, re.I,
    ):
        return False
    has_recent_exchange = any(_message_field(item, "role") == "user" for item in history[-4:]) and any(
        _message_field(item, "role") == "assistant" for item in history[-4:]
    )
    if not has_recent_exchange:
        return False
    question_or_reaction = bool(re.search(
        r"(?:ไหม|มั้ย|หรือเปล่า|เหรอ|หรอ|ล่ะ|ละ|อะไร|ไหน|ยังไง|อย่างไร|ทำไม|"
        r"จริง(?:ดิ|เหรอ|หรอ)?|อ๋อ|อืม|เออ|โอเค|แล้ว|ต่อ|อีก|ชอบ|อยาก|เอา|"
        r"\b(?:why|how|what|which|really|okay|yes|no)\b)", text, re.I,
    ))
    return question_or_reaction or bool(_SHORT_REPLY_MARKERS.search(text))


def conversational_focus(history, limit: int = 6):
    """Keep the latest coherent exchange for an ordinary short follow-up."""
    if not history:
        return []
    end = len(history)
    start = max(0, end - limit)
    # Start at a user turn so the model sees what the assistant was answering.
    while start < end and _message_field(history[start], "role") != "user":
        start += 1
    return history[start:end] or history[-2:]


def is_answer_followup(command: str) -> bool:
    text = re.sub(r"\s+", " ", command.strip().lower())
    text = re.sub(r"^(?:(?:นีว่า|niva)[, ]*|ช่วย\s*|ขอ\s*|please\s*)+", "", text)
    text = re.sub(r"(?:ให้หน่อย|หน่อย|ด้วย|ได้มั้ย|ได้ไหม|ไหม|มั้ย|ครับ|ค่ะ|คะ|นะ|ที|please|[.!?])+\s*$", "", text).strip()
    return bool(re.fullmatch(
        r"(?:แยกหัวข้อ(?:มา)?|แยก(?:เป็น)?(?:ข้อ|หัวข้อ|ประเด็น)(?: ๆ|ๆ)?|"
        r"(?:จัด|ทำ|เขียน)(?:ใหม่)?(?:ให้)?เป็น(?:ข้อ|หัวข้อ|ตาราง|รายการ|bullet)(?: ๆ|ๆ)?|"
        r"(?:สรุป|ย่อ)(?:เรื่องนี้|คำตอบ(?:นี้|ล่าสุด)?|ที่บอกมา|เมื่อกี้|อันนี้)?(?:ให้)?(?:สั้น(?:ลง)?|อีกที|อีกรอบ)?|"
        r"(?:อธิบาย|ขยายความ)(?:เพิ่ม(?:เติม)?|ต่อ|อีก|ให้ละเอียด(?:ขึ้น)?|ละเอียดขึ้น)|"
        r"ยกตัวอย่าง(?:เพิ่ม)?|ต่อ(?:เลย)?|แล้ว(?:ข้อ|ส่วน|อัน|ประเด็น)(?:ที่)?\s*\d+ล่ะ|"
        r"(?:summarize|shorten|continue|elaborate)(?: (?:it|that|this|more))?|"
        r"(?:make|put|turn) (?:it|that|this)(?: into)? (?:a table|bullets|bullet points|a list)|"
        r"(?:explain|expand)(?: (?:it|that|this))? (?:more|further)|give (?:an example|examples))",
        text, re.I,
    ))


def answer_focus(history):
    """Keep the last answered user turn, not a nearby unrelated old topic."""
    for index in range(len(history) - 1, -1, -1):
        if _message_field(history[index], "role") == "assistant":
            start = index
            if index and _message_field(history[index - 1], "role") == "user":
                start -= 1
            return history[start:index + 1]
    return history[-1:]


def is_topic_followup(command: str) -> bool:
    text = re.sub(r"\s+", " ", command.strip().lower())
    text = re.sub(r"(?<=[ก-๙])\s+(?=[ก-๙])", "", text)
    text = re.sub(r"(?:ครับ|ค่ะ|คะ|หน่อย|[.!?])+\s*$", "", text).strip()
    return bool(re.fullmatch(
        r"(?:ขอ)?เนื้อเพลง(?:นี้|นั้น|ที่เปิด(?:อยู่)?)?|"
        r"(?:แล้ว)?(?:มี)?แนวโน้ม(?:จะ)?(?:ไป)?(?:ทิศทางไหน|เป็นยังไง|เป็นอย่างไร|ยังไง|อย่างไร)|"
        r"(?:แล้ว)?(?:มัน|อันนี้|ตัวนี้)?(?:จะ)?(?:ไปทิศทางไหน|เป็นยังไงต่อ|เป็นอย่างไรต่อ)|"
        r"(?:แล้ว)?(?:มี)?(?:ความเสี่ยง|ข้อดี|ข้อเสีย)(?:อะไรบ้าง|ล่ะ)|"
        r"what (?:is the outlook|are the risks)|where is it headed|what happens next",
        text, re.I))


def topic_focus(history):
    end = next((index for index in range(len(history) - 1, -1, -1) if history[index].role == "assistant"), -1)
    if end < 0:
        return []
    for index in range(end - 1, -1, -1):
        item = history[index]
        if item.role == "user" and not is_topic_followup(item.content) and not is_answer_followup(item.content):
            return history[index:end + 1]
    return []


def followup_query(command: str, history):
    focused = topic_focus(history) if is_topic_followup(command) else []
    if not focused:
        return None
    return f"{focused[0].content[:700]} — {command} — ข้อมูลล่าสุด"
