import re
from typing import Any


class PrivacyService:
    secret_keys = {"password", "passcode", "token", "api_key", "apikey", "authorization", "secret", "cookie"}
    patterns = (
        (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "[redacted-email]"),
        (re.compile(r"\b(?:\d[ -]*?){13,19}\b"), "[redacted-number]"),
        (re.compile(r"(?i)bearer\s+[A-Za-z0-9._~+/-]+=*"), "Bearer [redacted-token]"),
        (re.compile(r"(?i)(api[_-]?key\s*[:=]\s*)[^\s,;]+"), r"\1[redacted]"),
    )

    def redact(self, value: Any, key: str = "") -> Any:
        if key.lower() in self.secret_keys:
            return "[redacted]"
        if isinstance(value, dict):
            return {item_key: self.redact(item, str(item_key)) for item_key, item in value.items()}
        if isinstance(value, list):
            return [self.redact(item, key) for item in value]
        if not isinstance(value, str):
            return value
        if value.startswith("data:image/") or len(value) > 100_000:
            return "[redacted-large-payload]"
        result = value
        for pattern, replacement in self.patterns:
            result = pattern.sub(replacement, result)
        return result


privacy_service = PrivacyService()
