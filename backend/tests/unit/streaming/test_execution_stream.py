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


@pytest.mark.asyncio
async def test_cancel_before_task_starts_does_not_hang():
    service = ExecutionStreamService()
    session = service.create("stop")
    session.task = asyncio.create_task(service.run(session))
    assert service.cancel(session.id)
    async def consume():
        return [json.loads(line)["event"] async for line in service.events(session)]
    assert await asyncio.wait_for(consume(), 1) == ["closed"]
    assert session.id not in service._sessions


@pytest.mark.asyncio
async def test_disconnect_cancels_active_backend_task(monkeypatch):
    started = asyncio.Event()
    stopped = asyncio.Event()
    async def blocked(*args, **kwargs):
        started.set()
        try:
            await asyncio.sleep(60)
        finally:
            stopped.set()
    monkeypatch.setattr("app.streaming.execution.ai_os_service.run_text", blocked)
    service = ExecutionStreamService()
    session = service.create("work")
    session.task = asyncio.create_task(service.run(session))
    await started.wait()
    events = service.events(session)
    await anext(events)
    await events.aclose()
    assert stopped.is_set()
    assert session.id not in service._sessions
