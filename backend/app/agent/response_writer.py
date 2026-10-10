import re
from typing import Any


class ResponseWriter:
    """Final response boundary shared by direct and tool-backed answers."""

    def write(self, response: Any, verification: dict | None = None) -> str:
        text = str(response or "").strip()
        if verification and not verification.get("passed", True):
            return text or "งานยังไม่ผ่านการตรวจผลค่ะ"
        lines = []
        seen = set()
        for line in text.splitlines():
            normalized = re.sub(r"\s+", " ", line).strip()
            fingerprint = re.sub(r"[^\w\u0E00-\u0E7F]+", "", normalized.lower())
            if normalized and fingerprint not in seen:
                lines.append(normalized)
                seen.add(fingerprint)
        return "\n".join(lines).strip()


response_writer = ResponseWriter()
