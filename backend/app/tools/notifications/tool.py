import asyncio
import platform
import subprocess
import re

from app.tools.base import Tool


SCRIPT = '''tell application "System Events"
if not (exists process "NotificationCenter") then return ""
tell process "NotificationCenter"
set rows to {}
try
repeat with itemText in (value of every static text of entire contents)
set cleanText to itemText as text
if cleanText is not "" then set end of rows to cleanText
end repeat
end try
set AppleScript's text item delimiters to linefeed
return rows as text
end tell
end tell'''


class NotificationsTool(Tool):
    name = "notifications"
    capability = "notifications"
    description = "Read visible macOS Notification Center text, including Instagram notifications"
    schema = {"type": "object", "required": ["action"], "properties": {
        "action": {"const": "read"}, "app": {"type": "string"}, "limit": {"type": "integer"},
    }}

    async def execute(self, arguments: dict):
        if arguments.get("action") != "read":
            raise ValueError(f"Unknown notifications action: {arguments.get('action')}")
        if platform.system() != "Darwin":
            return {"available": False, "notifications": []}
        return await asyncio.to_thread(self._read, arguments)

    @staticmethod
    def _read(arguments: dict):
        result = subprocess.run(["osascript", "-e", SCRIPT], capture_output=True, text=True, timeout=10, check=False)
        if result.returncode:
            raise PermissionError("Notification access requires macOS Accessibility permission")
        lines = [line.strip() for line in result.stdout.splitlines() if line.strip()]
        app_filter = str(arguments.get("app") or "").lower()
        parsed = []
        for index, line in enumerate(lines):
            if "instagram" not in line.lower() and line.lower() != "ig":
                continue
            following = lines[index + 1:index + 5]
            combined = next((item for item in following if re.match(r"^[^:：]{1,80}[:：]\s*.+", item)), "")
            match = re.match(r"^([^:：]{1,80})[:：]\s*(.+)$", combined)
            if match:
                parsed.append({"app": "Instagram", "sender": match.group(1).strip(), "text": match.group(2).strip()})
            elif following:
                parsed.append({"app": "Instagram", "sender": following[0], "text": following[1] if len(following) > 1 else "มีการแจ้งเตือนใหม่"})
        if app_filter and app_filter not in {"ig", "instagram"}:
            lines = [line for line in lines if app_filter in line.lower()]
            parsed = [item for item in parsed if app_filter in item["app"].lower()]
        limit = min(100, int(arguments.get("limit") or 30))
        return {"available": True, "notifications": parsed[:limit], "raw_text": lines[:limit]}


notifications_tool = NotificationsTool()
