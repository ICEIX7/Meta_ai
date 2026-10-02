import asyncio
import json

import pytest

from app.ai_os.models import AIOSResult
from app.streaming.execution import ExecutionStreamService


@pytest.mark.asyncio
async def test_execution_stream_emits_lifecycle(monkeypatch):
    async def fake_run_text(command, **kwargs):
        return AIOSResult(command=command, response="done")

    monkeypatch.setattr("app.streaming.execution.ai_os_service.run_text", fake_run_text)
    service = ExecutionStreamService()
    session = service.create("do it")
    session.task = asyncio.create_task(service.run(session))
    events = [json.loads(line)["event"] async for line in service.events(session)]

    assert events == ["started", "planning", "verified", "completed", "closed"]
