import asyncio
import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.project_agent import codex_qwen as bridge


def output(plan=None):
    return '\n'.join(json.dumps(event) for event in [
        {"type": "item.completed", "item": {"type": "agent_message", "text": json.dumps(plan or {"goal": "fix", "reasoning": "inspect first", "tasks": []})}},
        {"type": "turn.completed"},
    ])


@pytest.mark.asyncio
@pytest.mark.parametrize("error", [TimeoutError, asyncio.CancelledError])
async def test_timeout_and_cancel_terminate_cli_process_group(monkeypatch, error):
    process = MagicMock(pid=12345)
    process.communicate = AsyncMock(side_effect=error)
    process.wait = AsyncMock()
    monkeypatch.setattr(bridge.asyncio, "create_subprocess_exec", AsyncMock(return_value=process))
    kill = MagicMock()
    monkeypatch.setattr(bridge.os, "killpg", kill)
    with pytest.raises(error):
        await bridge.run_cli(["codex"], "task")
    kill.assert_called_once_with(12345, bridge.signal.SIGKILL)
    process.wait.assert_awaited_once()


@pytest.mark.asyncio
async def test_consent_denied_never_starts_process(monkeypatch):
    run = AsyncMock()
    monkeypatch.setattr(bridge, "run_cli", run)
    with pytest.raises(ValueError, match="approval"):
        await bridge.CodexQwenPlanner(share_approved=False).plan("fix")
    run.assert_not_called()


@pytest.mark.asyncio
async def test_missing_login_stops_before_ollama(monkeypatch):
    monkeypatch.setattr(bridge, "codex_executable", lambda: "/bin/codex")
    run = AsyncMock(side_effect=ValueError("Sign in"))
    monkeypatch.setattr(bridge, "run_cli", run)
    with pytest.raises(ValueError, match="Sign in"):
        await bridge.CodexQwenPlanner(share_approved=True).plan("fix")
    assert run.await_count == 1


@pytest.mark.asyncio
async def test_qwen_advice_then_restricted_codex_plan(monkeypatch):
    monkeypatch.setattr(bridge, "codex_executable", lambda: "/bin/codex")
    run = AsyncMock(side_effect=["Logged in using ChatGPT", output()])
    monkeypatch.setattr(bridge, "run_cli", run)
    response = MagicMock()
    response.status_code = 200
    response.json.return_value = {"message": {"content": "Check the related test"}}
    client = AsyncMock()
    client.post.return_value = response
    manager = MagicMock()
    manager.__aenter__ = AsyncMock(return_value=client)
    manager.__aexit__ = AsyncMock(return_value=None)
    monkeypatch.setattr(bridge.httpx, "AsyncClient", lambda **kwargs: manager)
    result = await bridge.CodexQwenPlanner(share_approved=True).plan("fix")
    assert result.goal == "fix"
    assert client.post.call_args.args[0] == "http://127.0.0.1:11434/api/chat"
    assert client.post.call_args.kwargs["json"]["model"] == "qwen3:8b"
    args, payload = run.call_args.args
    assert args[args.index("--sandbox") + 1] == "read-only"
    assert "--ignore-user-config" in args and "features.shell_tool=false" in args
    assert not any("claude" in arg.lower() or "bypass" in arg.lower() for arg in args)
    assert "Check the related test" in payload


@pytest.mark.parametrize("raw", [
    '{"type":"turn.failed"}',
    '{"type":"item.completed","item":{"type":"agent_message","text":"{}"}}',
    '{"type":"item.completed","item":{"type":"command_execution"}}',
    '{"type":"item.completed","item":{"type":"file_change"}}',
    '{"type":"item.completed","item":{"type":"mcp_tool_call"}}',
])
def test_failed_incomplete_or_executing_plan_rejected(raw):
    with pytest.raises(ValueError):
        bridge.parse_codex_plan(raw)


@pytest.mark.asyncio
async def test_missing_qwen_never_calls_codex_or_changes_models(monkeypatch):
    monkeypatch.setattr(bridge, "codex_executable", lambda: "/bin/codex")
    run = AsyncMock(return_value="Logged in")
    monkeypatch.setattr(bridge, "run_cli", run)
    client = AsyncMock()
    client.post.side_effect = bridge.httpx.ConnectError("unavailable")
    manager = MagicMock()
    manager.__aenter__ = AsyncMock(return_value=client)
    manager.__aexit__ = AsyncMock(return_value=None)
    monkeypatch.setattr(bridge.httpx, "AsyncClient", lambda **kwargs: manager)
    with pytest.raises(ValueError, match="Qwen is unavailable"):
        await bridge.CodexQwenPlanner(share_approved=True).plan("fix")
    assert run.await_count == 1
