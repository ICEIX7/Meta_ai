"""Explicit owner-confirmed spelling, scoped to a complete music title only."""
import re


def music_title_spelling(title: str) -> str:
    # The owner explicitly confirmed these spellings of this title. Unknown
    # titles and ordinary Thai sentences must never be guessed from similarity.
    if re.fullmatch(r"ลอส(?:ต์)?\s*สตา(?:ร์ส?)?|ลอสตา(?:ร์ส?)?|lost\s*stars", title.strip(), re.IGNORECASE):
        return "Lost Stars"
    return title


def music_artist_spelling(artist: str) -> str:
    """Exact transliterations only, and only for an explicit artist request."""
    if re.fullmatch(r"(?:เคตตี้|เคตตี|เคที|เคที่|เคทตี้|เคที่ย์)\s*(?:เพอร์รี|เพอร์รี่|เพอรี|เพอรี่)|katy\s+perry", artist.strip(), re.IGNORECASE):
        return "Katy Perry"
    return artist


def music_command_spelling(text: str) -> str:
    match = re.fullmatch(
        r"(?P<prefix>(?:(?:นีว่า|นี่ว่า|นี้ว่า|นิวา|ในว่า|niva)\s*)?(?:ช่วย\s*)?(?:อยาก\s*)?(?:เปิด|เล่น|ฟัง)\s*เพลง\s*)"
        r"(?P<title>.+?)(?P<suffix>\s*(?:ให้หน่อย|หน่อย|ด้วย|ครับ|ค่ะ)?[.!?]?)", text, re.IGNORECASE)
    if not match:
        return text
    title = music_title_spelling(match["title"])
    if title == match["title"]:
        return text
    suffix = match["suffix"].strip()
    return match["prefix"].rstrip() + " " + title + (" " + suffix if suffix else "")
