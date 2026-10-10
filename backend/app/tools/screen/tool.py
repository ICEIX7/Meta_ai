import asyncio
import platform
import subprocess

from app.tools.base import Tool


SCRIPT = '''tell application "System Events"
set frontProcess to first application process whose frontmost is true
set appName to name of frontProcess
set windowName to ""
set uiText to {}
try
set windowName to name of front window of frontProcess
repeat with itemText in (value of every static text of entire contents of front window of frontProcess)
set cleanText to itemText as text
if cleanText is not "" then set end of uiText to cleanText
end repeat
end try
set AppleScript's text item delimiters to linefeed
return appName & "|||" & windowName & "|||" & (uiText as text)
end tell'''


class ScreenTool(Tool):
    name = "screen"
    capability = "screen_accessibility"
    description = "Read the focused app, window title, and visible accessibility text"
    schema = {"type": "object", "required": ["action"], "properties": {"action": {"const": "accessibility_snapshot"}}}

    async def execute(self, arguments: dict):
        if arguments.get("action") != "accessibility_snapshot":
            raise ValueError(f"Unknown screen action: {arguments.get('action')}")
        if platform.system() != "Darwin":
            return {"available": False}
        return await asyncio.to_thread(self._snapshot)

    @staticmethod
    def _snapshot():
        result = subprocess.run(["osascript", "-e", SCRIPT], capture_output=True, text=True, timeout=12, check=False)
        if result.returncode:
            raise PermissionError("Screen accessibility snapshot requires macOS Accessibility permission")
        app, window, text = (result.stdout.strip().split("|||", 2) + ["", ""])[:3]
        return {"available": True, "app": app, "window": window, "text": text[:20_000]}


screen_tool = ScreenTool()
