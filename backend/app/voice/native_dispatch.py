"""Native audio may propose a command; only the normal executor may perform it."""
import json
import re


def plain_native_text(text):
    # The upstream renderer parses Speech/file and chat-header tags in strings.
    # References and prior answers must never introduce new file input tokens.
    return text.replace("<", "[").replace(">", "]").replace("\x00", "")


def native_turn_dispatch(text, wake_required=False):
    """A closed wake window requires an explicit native audio envelope."""
    if not wake_required:
        return native_dispatch(text)
    try:
        data = json.loads(text)
    except (ValueError, TypeError):
        return {"kind": "ignore"}
    if not isinstance(data, dict) or data.pop("addressed", None) is not True:
        return {"kind": "ignore"}
    if data == {"action": "wake"}:
        return {"kind": "wake", "text": "ว่าไงคะ"}
    if set(data) == {"action", "text"} and data["action"] == "chat":
        content = data["text"]
        if isinstance(content, str) and 0 < len(content) <= 300 and native_dispatch(content)["kind"] == "chat":
            return {"kind": "chat", "text": plain_native_text(content)}
        return {"kind": "repeat"}
    return structured_dispatch(data)


def native_wake_label(text, allow_stop=False):
    value = text.strip().strip('"')
    if allow_stop and re.fullmatch(r"(?:หยุดพูด|เงียบก่อน|stop speaking)[\s.!?]*", value, re.I):
        return "ADDRESSED"
    match = re.match(r"^(?:(?:สวัสดี|เฮ้|hey)\s*)?(?:นีว่า|นี่ว่า|นี้ว่า|นิวา|นีวา|นี\s+ว่า|niva\b|neva\b)", value, re.I)
    if not match:
        return "IGNORE"
    rest = value[match.end():].strip(" \t\r\n,.!?ค่ะครับ")
    return "WAKE_ONLY" if not rest else "ADDRESSED"


def native_dispatch(text):
    text = text.strip()
    if text.startswith(("{", "```")):
        try:
            data = json.loads(text)
        except (ValueError, TypeError):
            return {"kind": "repeat"}
        if isinstance(data, dict) and "action" in data:
            return structured_dispatch(data)
        command = data.get("command") if isinstance(data, dict) and set(data) == {"command"} else None
        if not isinstance(command, str) or not 1 <= len(command.strip()) <= 1000 or "\x00" in command:
            return {"kind": "repeat"}
        return {"kind": "command", "command": command.strip(),
                "proposal": {"action": "delegate", "command": command.strip()}}
    # Do not play an unverified claim of an action instead of dispatching it.
    if not text or re.search(r"(?:เปิด|ปิด|ปรับเสียง|ลบไฟล์|ตั้งเตือน|บันทึกไฟล์).{0,100}แล้ว|(?:เพลง|วิดีโอ)จะ(?:หยุด|เล่น)", text):
        return {"kind": "repeat"}
    return {"kind": "chat"}


def structured_dispatch(data):
    action = data.get("action")
    fields = {
        "open_app": {"action", "target"}, "close_app": {"action", "target"},
        "pause_media": {"action", "target"}, "play_media": {"action", "target", "query"},
        "volume": {"action", "target", "delta"}, "delegate": {"action", "command"},
        "clarify": {"action", "question"},
    }
    if not isinstance(action, str) or action not in fields or set(data) - fields[action]:
        return {"kind": "repeat"}
    for key, value in data.items():
        if key != "delta" and (not isinstance(value, str) or len(value) > 1000 or any(c in value for c in "\x00\r\n")):
            return {"kind": "repeat"}
    target = str(data.get("target") or "").strip()
    question = None
    command = ""
    if action in {"open_app", "close_app"}:
        if not target:
            question = "ต้องการเปิดแอปไหนคะ" if action == "open_app" else "ต้องการปิดแอปไหนคะ"
        else:
            command = ("เปิดแอป " if action == "open_app" else "ปิดแอป ") + target
    elif action == "pause_media":
        if not target:
            question = "ต้องการหยุดเพลงหรือวิดีโอในแอปไหนคะ"
        elif target.casefold() not in {"youtube", "ยูทูบ"}:
            question = "ตอนนี้ควบคุมสื่อได้ใน YouTube ค่ะ ต้องการหยุดแท็บ YouTube ไหมคะ"
        else:
            command = f"หยุดเพลงใน {target}"
    elif action == "play_media":
        query = str(data.get("query") or "").strip()
        if not query:
            question = "อยากฟังเพลงอะไรคะ"
        elif not target:
            question = "ต้องการเปิดเพลงใน YouTube หรือแอปไหนคะ"
        elif target.casefold() not in {"youtube", "ยูทูบ"}:
            question = "ตอนนี้เปิดเพลงได้ใน YouTube ค่ะ ต้องการใช้ YouTube ไหมคะ"
        else:
            command = f"เปิดเพลง {query} ใน {target}"
    elif action == "volume":
        delta = data.get("delta")
        if target not in {"system", "youtube"}:
            question = "ปรับเสียงทั้งเครื่องหรือ YouTube คะ"
        elif delta is None:
            question = "ต้องการเพิ่มหรือลดเสียงกี่เปอร์เซ็นต์คะ"
        elif type(delta) is not int or not -100 <= delta <= 100 or delta == 0:
            return {"kind": "repeat"}
        else:
            command = f'{"เพิ่ม" if delta > 0 else "ลด"}เสียง{"ทั้งเครื่อง" if target == "system" else " YouTube"} {abs(delta)} เปอร์เซ็นต์'
    elif action == "delegate":
        command = str(data.get("command") or "").strip()
    elif action == "clarify":
        question = str(data.get("question") or "").strip()[:200] or "ต้องการให้นีว่าทำอะไรคะ"
    if question:
        return {"kind": "clarify", "question": question}
    if not command or len(command) > 1000:
        return {"kind": "repeat"}
    return {"kind": "command", "command": command, "proposal": data}


def proposal_matches_route(proposal, actions):
    """Pin typed app/media proposals before the legacy executor sees them."""
    if not isinstance(proposal, dict):
        return False
    parsed = structured_dispatch(proposal)
    if parsed.get("kind") != "command":
        return False
    kind = proposal["action"]
    if kind == "delegate":
        return True
    if kind in {"open_app", "close_app"}:
        if len(actions) != 1 or actions[0].type != f"desktop.{kind}":
            return False
        actual = actions[0].input.get("spokenApp") or actions[0].input.get("app") or ""
        return str(actual).strip().casefold() == proposal["target"].strip().casefold()
    if kind == "pause_media":
        return len(actions) == 1 and actions[0].type == "browser.media_pause"
    if kind == "play_media" and len(actions) == 1:
        action = actions[0]
        return (action.type == "browser.navigate_to_url"
                and action.input.get("platform") == "youtube"
                and str(action.input.get("query", "")).strip().casefold() == proposal["query"].strip().casefold())
    return False
