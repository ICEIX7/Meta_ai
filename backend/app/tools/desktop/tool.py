import subprocess

from app.interfaces.desktop import DesktopProvider
from app.tools.base import Tool


class DesktopTool(Tool):

    name = "desktop"

    capability = "desktop"

    description = "Inspect and control desktop applications"

    schema = {
        "required": [
            "action",
        ],
    }

    def __init__(
        self,
        provider: DesktopProvider,
    ):
        self.provider = provider

    async def execute(
        self,
        arguments: dict,
    ):

        action = arguments.get("action")

        if action == "focused_app":
            return await self.provider.focused_app()

        if action == "running_apps":
            return await self.provider.running_apps()

        if action == "open_app":
            return self._open_app(arguments)

        if action == "close_app":
            return self._close_app(arguments)

        if action == "clipboard_get":
            return self._clipboard_get()

        if action == "clipboard_set":
            return self._clipboard_set(arguments)

        if action == "notification":
            return self._notification(arguments)

        if action == "keystroke":
            return self._keystroke(arguments)

        if action == "hotkey":
            return self._hotkey(arguments)

        if action == "mouse_click":
            return self._mouse_click(arguments)

        if action == "window_names":
            return self._window_names(arguments)

        raise ValueError(f"Unknown desktop action: {action}")

    def _open_app(
        self,
        arguments: dict,
    ) -> str:

        app = arguments.get("app")

        if not app:
            raise ValueError("Missing required argument: app")

        subprocess.run(
            [
                "open",
                "-a",
                app,
            ],
            check=True,
        )

        return f"{app} opened"

    def _close_app(
        self,
        arguments: dict,
    ) -> str:

        app = arguments.get("app")

        if not app:
            raise ValueError("Missing required argument: app")

        self._run_osascript(
            f'tell application "{app}" to quit'
        )

        return f"{app} closed"

    def _clipboard_get(
        self,
    ) -> str:

        result = subprocess.run(
            [
                "pbpaste",
            ],
            check=True,
            capture_output=True,
            text=True,
        )

        return result.stdout

    def _clipboard_set(
        self,
        arguments: dict,
    ) -> str:

        text = arguments.get("text")

        if text is None:
            raise ValueError("Missing required argument: text")

        subprocess.run(
            [
                "pbcopy",
            ],
            input=text,
            check=True,
            text=True,
        )

        return "clipboard updated"

    def _notification(
        self,
        arguments: dict,
    ) -> str:

        message = arguments.get("message")

        if not message:
            raise ValueError("Missing required argument: message")

        title = arguments.get("title", "AI-OS")

        self._run_osascript(
            f'display notification "{self._escape(message)}" with title "{self._escape(title)}"'
        )

        return "notification sent"

    def _keystroke(
        self,
        arguments: dict,
    ) -> str:

        text = arguments.get("text")

        if text is None:
            raise ValueError("Missing required argument: text")

        self._run_osascript(
            f'tell application "System Events" to keystroke "{self._escape(text)}"'
        )

        return "keystroke sent"

    def _hotkey(
        self,
        arguments: dict,
    ) -> str:

        key = arguments.get("key")

        if not key:
            raise ValueError("Missing required argument: key")

        modifiers = arguments.get("modifiers", [])

        using = ""

        if modifiers:
            using = " using {" + ", ".join(f"{modifier} down" for modifier in modifiers) + "}"

        self._run_osascript(
            f'tell application "System Events" to keystroke "{self._escape(key)}"{using}'
        )

        return "hotkey sent"

    def _mouse_click(
        self,
        arguments: dict,
    ) -> str:

        x = arguments.get("x")

        y = arguments.get("y")

        if x is None or y is None:
            raise ValueError("Missing required arguments: x, y")

        self._run_osascript(
            f'tell application "System Events" to click at {{{int(x)}, {int(y)}}}'
        )

        return "mouse clicked"

    def _window_names(
        self,
        arguments: dict,
    ) -> list[str]:

        app = arguments.get("app")

        if not app:
            raise ValueError("Missing required argument: app")

        script = f'''
        tell application "System Events"
            tell process "{self._escape(app)}"
                get name of every window
            end tell
        end tell
        '''

        result = self._run_osascript(
            script,
            capture_output=True,
        )

        text = result.stdout.strip()

        if not text:
            return []

        return [
            name.strip()
            for name in text.split(",")
            if name.strip()
        ]

    def _run_osascript(
        self,
        script: str,
        capture_output: bool = False,
    ):

        return subprocess.run(
            [
                "osascript",
                "-e",
                script,
            ],
            check=True,
            capture_output=capture_output,
            text=True,
        )

    def _escape(
        self,
        value: str,
    ) -> str:

        return str(value).replace("\\", "\\\\").replace('"', '\\"')
