"""Conservative Thai/English normalization used only to compare ASR candidates.

The returned value is evidence for agreement.  It is never shown to the user
and never replaces the transcript selected by the multilingual recognizer.
"""
import re
import unicodedata


_DIGITS = {
    "ศูนย์": "0", "หนึ่ง": "1", "สอง": "2", "สาม": "3", "สี่": "4",
    "ห้า": "5", "หก": "6", "เจ็ด": "7", "แปด": "8", "เก้า": "9",
    "zero": "0", "one": "1", "two": "2", "three": "3", "four": "4",
    "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9",
}
_THAI_VALUES = {"ศูนย์": 0, "หนึ่ง": 1, "สอง": 2, "สาม": 3, "สี่": 4,
                "ห้า": 5, "หก": 6, "เจ็ด": 7, "แปด": 8, "เก้า": 9,
                "สิบ": 10, "ยี่": 2, "ร้อย": 100, "พัน": 1000,
                "หมื่น": 10000, "แสน": 100000, "ล้าน": 1000000}
_NUMBER_WORD = "|".join(sorted(_THAI_VALUES, key=len, reverse=True))

_LETTER_NAMES = {
    "เอ": "a", "บี": "b", "ซี": "c", "ดี": "d", "อี": "e", "เอฟ": "f",
    "จี": "g", "เอช": "h", "ไอ": "i", "เจ": "j", "เค": "k", "แอล": "l",
    "เอ็ม": "m", "เอ็น": "n", "โอ": "o", "พี": "p", "คิว": "q", "อาร์": "r",
    "เอส": "s", "ที": "t", "ยู": "u", "วี": "v", "ดับเบิลยู": "w",
    "เอ็กซ์": "x", "วาย": "y", "แซด": "z",
}
_LETTER_WORD = "|".join(sorted(_LETTER_NAMES, key=len, reverse=True))

_ALIASES = (
    (r"(?:กูเกิ้ล\s*โครม|กูเกิล\s*โครม)", "googlechrome"),
    (r"(?:วี\s*เอส\s*โค้ด|วี\s*เอส\s*โคด)", "vscode"),
    (r"(?:ยูทูบ|ยูทูป)", "youtube"),
    (r"(?:กิตฮับ|กิทฮับ|กิดฮับ)", "github"),
    (r"(?:สปอติฟาย|สปอติไฟ)", "spotify"),
    (r"\bvs\s*code\b", "vscode"),
    (r"\besp\s+(?=\d)", "esp"),
)


def _thai_integer(value: str) -> str | None:
    words = re.findall(_NUMBER_WORD, value)
    if not words or "".join(words) != value:
        return None
    # A sequence made only of digit names preserves leading zeroes and IDs.
    if all(word in _DIGITS for word in words):
        return "".join(_DIGITS[word] for word in words)
    total = section = 0
    pending = None
    for word in words:
        number = _THAI_VALUES[word]
        if word == "ล้าน":
            total += (section + (pending or 0)) * number
            section, pending = 0, None
        elif number >= 100:
            section += (pending or 1) * number
            pending = None
        elif word == "สิบ":
            section += (pending or 1) * 10
            pending = None
        else:
            pending = number
    return str(total + section + (pending or 0))


def _replace_numbers(text: str) -> str:
    # Thai normally has no spaces inside a number phrase.
    text = re.sub(rf"(?:{_NUMBER_WORD})+", lambda m: _thai_integer(m.group(0)) or m.group(0), text)
    # English and spaced Thai digit-by-digit IDs ("zero zero one", "ศูนย์ หนึ่ง").
    token_pattern = "|".join(sorted((re.escape(key) for key in _DIGITS), key=len, reverse=True))
    sequence = re.compile(rf"(?<![A-Za-zก-๙])(?:{token_pattern})(?:\s+(?:{token_pattern}))+(?![A-Za-zก-๙])", re.I)
    return sequence.sub(lambda m: "".join(_DIGITS[token.casefold()] for token in m.group(0).split()), text)


def _replace_spelled_letters(text: str) -> str:
    # Require at least two letter names so ordinary Thai words such as "เอ" do
    # not become an acronym by themselves.
    pattern = re.compile(
        rf"(?<![ก-๙])({_LETTER_WORD})(?:\s*)({_LETTER_WORD})(?:(?:\s*)({_LETTER_WORD}))*"
        rf"(?=(?:{_NUMBER_WORD})|\d|[^ก-๙]|$)"
    )
    def replacement(match):
        names = re.findall(_LETTER_WORD, match.group(0))
        return "".join(_LETTER_NAMES[name] for name in names)
    return pattern.sub(replacement, text)


def comparable_code_switch(text: str) -> str:
    value = unicodedata.normalize("NFC", text).casefold().translate(
        str.maketrans("๐๑๒๓๔๕๖๗๘๙", "0123456789"))
    for pattern, replacement in _ALIASES:
        value = re.sub(pattern, replacement, value)
    value = _replace_spelled_letters(value)
    value = _replace_numbers(value)
    value = re.sub(r"\s+", " ", value).strip()
    return re.sub(r"[.!?。！？]+$", "", value).rstrip()


def extracted_numbers(text: str) -> list[str]:
    value = comparable_code_switch(text)
    return re.findall(r"[+-]?\d+(?:[.:,/-]\d+)*%?", value)


def preferred_code_switch_transcript(candidates: list[dict]) -> dict | None:
    """Prefer explicit Latin spelling/digits only after semantic agreement.

    This cannot vote between different meanings: all candidates must reduce to
    the same conservative comparison form first.
    """
    usable = [item for item in candidates if str(item.get("text", "")).strip()]
    if not usable:
        return None
    forms = {comparable_code_switch(str(item["text"])) for item in usable}
    if len(forms) != 1:
        return None
    return max(usable, key=lambda item: (
        len(re.findall(r"[A-Za-z]+(?:[A-Za-z0-9._+-]*[A-Za-z0-9])?", str(item["text"]))),
        len(re.findall(r"\d", str(item["text"]))),
        item.get("provider") == "qwen3-asr-1.7b-local",
    ))
