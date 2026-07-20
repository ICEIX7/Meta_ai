import pytest

from app.tools.desktop import tool as desktop_module
from app.tools.desktop.tool import DesktopTool


class FakeDesktopProvider:

    async def focused_app(self):
        return "Code"

    async def running_apps(self):
        return [
            "Code",
            "Chrome",
        ]


@pytest.mark.asyncio
async def test_desktop_tool_reads_focused_app_and_running_apps():
    tool = DesktopTool(FakeDesktopProvider())

    focused = await tool.execute(
        {
            "action": "focused_app",
        }
    )

    running = await tool.execute(
        {
            "action": "running_apps",
        }
    )

    assert focused == "Code"
    assert running == [
        "Code",
        "Chrome",
    ]


@pytest.mark.asyncio
async def test_desktop_tool_opens_app(monkeypatch):
    calls = []

    def fake_run(command, check=False):
        calls.append(
            {
                "command": command,
                "check": check,
            }
        )

    monkeypatch.setattr(desktop_module.subprocess, "run", fake_run)

    tool = DesktopTool(FakeDesktopProvider())

    result = await tool.execute(
        {
            "action": "open_app",
            "app": "Calculator",
        }
    )

    assert result == "Calculator opened"
    assert calls[0]["command"] == [
        "open",
        "-a",
        "Calculator",
    ]
    assert calls[0]["check"] is True


@pytest.mark.asyncio
async def test_desktop_tool_rejects_unknown_action():
    tool = DesktopTool(FakeDesktopProvider())

    with pytest.raises(ValueError):
        await tool.execute(
            {
                "action": "drag",
            }
        )


@pytest.mark.asyncio
async def test_desktop_tool_close_app(monkeypatch):
    calls = []

    def fake_run(command, **kwargs):
        calls.append(
            {
                "command": command,
                "kwargs": kwargs,
            }
        )

    monkeypatch.setattr(desktop_module.subprocess, "run", fake_run)

    tool = DesktopTool(FakeDesktopProvider())

    result = await tool.execute(
        {
            "action": "close_app",
            "app": "Calculator",
        }
    )

    assert result == "Calculator closed"
    assert calls[0]["command"][0] == "osascript"
    assert 'tell application "Calculator" to quit' in calls[0]["command"]


@pytest.mark.asyncio
async def test_desktop_tool_clipboard_set_and_get(monkeypatch):
    calls = []

    class FakeCompleted:
        stdout = "copied text"

    def fake_run(command, **kwargs):
        calls.append(
            {
                "command": command,
                "kwargs": kwargs,
            }
        )
        return FakeCompleted()

    monkeypatch.setattr(desktop_module.subprocess, "run", fake_run)

    tool = DesktopTool(FakeDesktopProvider())

    set_result = await tool.execute(
        {
            "action": "clipboard_set",
            "text": "hello",
        }
    )
    get_result = await tool.execute(
        {
            "action": "clipboard_get",
        }
    )

    assert set_result == "clipboard updated"
    assert get_result == "copied text"
    assert calls[0]["command"] == [
        "pbcopy",
    ]
    assert calls[1]["command"] == [
        "pbpaste",
    ]


@pytest.mark.asyncio
async def test_desktop_tool_notification_keyboard_mouse_and_windows(monkeypatch):
    calls = []

    class FakeCompleted:
        stdout = "Main, Settings"

    def fake_run(command, **kwargs):
        calls.append(
            {
                "command": command,
                "kwargs": kwargs,
            }
        )
        return FakeCompleted()

    monkeypatch.setattr(desktop_module.subprocess, "run", fake_run)

    tool = DesktopTool(FakeDesktopProvider())

    assert await tool.execute(
        {
            "action": "notification",
            "message": "Done",
            "title": "AI-OS",
        }
    ) == "notification sent"
    assert await tool.execute(
        {
            "action": "keystroke",
            "text": "hello",
        }
    ) == "keystroke sent"
    assert await tool.execute(
        {
            "action": "hotkey",
            "key": "c",
            "modifiers": [
                "command",
            ],
        }
    ) == "hotkey sent"
    assert await tool.execute(
        {
            "action": "mouse_click",
            "x": 10,
            "y": 20,
        }
    ) == "mouse clicked"
    assert await tool.execute(
        {
            "action": "window_names",
            "app": "Code",
        }
    ) == [
        "Main",
        "Settings",
    ]

    assert len(calls) == 5
