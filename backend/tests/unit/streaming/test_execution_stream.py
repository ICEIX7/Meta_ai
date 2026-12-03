import asyncio
import json

import pytest

from app.ai_os.models import AIOSResult
from app.streaming.execution import ExecutionStreamService


@pytest.mark.asyncio
async def test_client_actions_are_not_reported_as_verified_before_execution(monkeypatch):
    async def fake(command, **kwargs):
        return AIOSResult(command=command, response='pending', actions=[
            {'type': 'browser.navigate_to_url', 'input': {'url': 'https://www.youtube.com'}}])
    monkeypatch.setattr('app.streaming.execution.ai_os_service.run_text', fake)
    service = ExecutionStreamService()
    session = service.create('play music')
    session.task = asyncio.create_task(service.run(session))
    events = [json.loads(line) async for line in service.events(session)]
    checked = next(event for event in events if event['event'] == 'verified')
    assert checked['pending_client_actions'] is True
    assert checked['ok'] is False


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
async def test_drafts_are_scoped_events_not_completed_results(monkeypatch):
    from app.streaming.response import report_response, response_reporter
    async def fake(command, **kwargs):
        await report_response('response_reset')
        await report_response('response_delta', 'draft')
        return AIOSResult(command=command,response='corrected final')
    monkeypatch.setattr('app.streaming.execution.ai_os_service.run_text',fake)
    service=ExecutionStreamService()
    session=service.create('hello')
    session.task=asyncio.create_task(service.run(session))
    events=[json.loads(line) async for line in service.events(session)]
    assert [item['text'] for item in events if item['event']=='response_delta'] == ['draft']
    assert next(item['result']['response'] for item in events if item['event']=='completed') == 'corrected final'
    assert response_reporter.get() is None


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


@pytest.mark.asyncio
async def test_heartbeat_means_connection_alive_not_task_completion(monkeypatch):
    async def blocked(*args,**kwargs):
        await asyncio.Event().wait()
    monkeypatch.setattr('app.streaming.execution.ai_os_service.run_text',blocked)
    service=ExecutionStreamService(heartbeat_seconds=.01)
    session=service.create('long task')
    session.task=asyncio.create_task(service.run(session))
    stream=service.events(session)
    events=[json.loads(await anext(stream)) for _ in range(3)]
    assert [event['event'] for event in events]==['started','planning','heartbeat']
    assert 'result' not in events[-1]
    await stream.aclose()
    assert session.id not in service._sessions
