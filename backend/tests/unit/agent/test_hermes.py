import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.agent import hermes
from app.planner.models import Plan, Task, Action


@pytest.fixture
def registered(monkeypatch):
    monkeypatch.setattr(hermes.tool_registry, 'get', lambda name: SimpleNamespace(
        schema={'properties': {'action': {'enum': ['read']}}}) if name == 'test' else None)


def plan(action_type='test.read', **inputs):
    return Plan(goal='Read', reasoning='Need evidence', tasks=[Task(id=1, title='Read',
        description='Read', capability='test', actions=[Action(type=action_type, input=inputs, retry=5)])])


@pytest.mark.parametrize('command', ['ใช้ Hermes อ่านรายงานแล้วสรุป', 'นี่ว่า ใช้ Hermes อ่านรายงานแล้วสรุป', 'Hermes ช่วย อ่านรายงาน'])
def test_explicit_request(command):
    assert hermes.explicit_hermes_goal(command)


@pytest.mark.parametrize('command', ['Hermes คืออะไร', 'อธิบาย ใช้ Hermes อ่านรายงาน', 'อย่าใช้ Hermes อ่านรายงาน', 'หาเพลงให้หน่อย'])
def test_not_a_goal(command):
    assert not hermes.explicit_hermes_goal(command)


def test_validation_resets_retry_and_status(registered):
    value = plan()
    value.tasks[0].status = 'completed'
    assert hermes.validate_plan(value).tasks[0].status == 'pending'
    assert value.tasks[0].actions[0].retry == 0


@pytest.mark.parametrize('action,inputs', [('terminal', {}), ('test.delete', {}),
    ('test.read', {'approved': True}), ('test.read', {'trusted_approval': True}),
    ('test.read', {'action': 'delete'})])
def test_reject_native_unknown_or_forged_actions(registered, action, inputs):
    with pytest.raises(ValueError):
        hermes.validate_plan(plan(action, **inputs))


def test_invalid_dependency_and_action_budget(registered):
    value = plan()
    value.tasks[0].depends_on = [1]
    with pytest.raises(ValueError):
        hermes.validate_plan(value)
    value.tasks[0].depends_on = []
    value.tasks[0].actions *= 13
    with pytest.raises(ValueError):
        hermes.validate_plan(value)


async def relay_request(relay, payload, token=None):
    from urllib.parse import urlsplit
    endpoint = urlsplit(relay.base_url)
    reader, writer = await asyncio.open_connection('127.0.0.1', endpoint.port)
    data = json.dumps(payload).encode()
    writer.write((f'POST /v1/chat/completions HTTP/1.1\r\nAuthorization: Bearer {token or relay.token}\r\n'
                  f'Content-Length: {len(data)}\r\n\r\n').encode() + data)
    await writer.drain()
    response = await reader.read()
    writer.close()
    await writer.wait_closed()
    return response


def envelope(**extra):
    return {'model': 'niva-hermes-planner', 'messages': [{'role': 'user', 'content': 'Plan'}], **extra}


@pytest.mark.asyncio
async def test_relay_auth_budget_and_hidden_drafts():
    async def chat(messages, format=None):
        assert hermes.response_reporter.get() is None
        assert format == 'json'
        return '{"tasks": []}'
    fake = AsyncMock(side_effect=chat)
    async with hermes.ModelRelay(chat=fake) as relay:
        assert b'401' in (await relay_request(relay, envelope(), token='wrong')).split(b'\r\n')[0]
        assert b'200' in (await relay_request(relay, envelope(stream=True))).split(b'\r\n')[0]
        assert b'502' in (await relay_request(relay, envelope())).split(b'\r\n')[0]
    assert fake.await_count == 1


@pytest.mark.asyncio
@pytest.mark.parametrize('payload', [envelope(model='paid-provider'), envelope(tools=[{'name': 'shell'}]),
    envelope(messages=[{'role': 'tool', 'content': 'execute'}])])
async def test_relay_rejects_overrides(payload):
    fake = AsyncMock()
    async with hermes.ModelRelay(chat=fake) as relay:
        assert b'502' in (await relay_request(relay, payload)).split(b'\r\n')[0]
    fake.assert_not_awaited()


@pytest.mark.asyncio
async def test_provider_failure_is_not_retried_or_leaked():
    fake = AsyncMock(side_effect=RuntimeError('private credential quota error'))
    async with hermes.ModelRelay(chat=fake) as relay:
        result = await relay_request(relay, envelope())
    assert b'502' in result and b'private credential' not in result
    fake.assert_awaited_once()


def test_relay_captures_provider_without_service_fallback(monkeypatch):
    provider = SimpleNamespace(chat=AsyncMock())
    monkeypatch.setattr(hermes, 'get_llm_provider', lambda: provider)
    assert hermes.ModelRelay().chat == provider.chat


@pytest.mark.asyncio
async def test_worker_cancel_terminates_process(monkeypatch):
    started = asyncio.Event()
    class Process:
        returncode = None
        terminated = False
        async def communicate(self, data):
            started.set()
            await asyncio.Future()
        def terminate(self):
            self.terminated = True
            self.returncode = -15
        async def wait(self):
            return self.returncode
    process = Process()
    monkeypatch.setattr(asyncio, 'create_subprocess_exec', AsyncMock(return_value=process))
    task = asyncio.create_task(hermes.HermesPlanner()._worker(
        {'python': '/test/python', 'source': '/test/hermes'}, SimpleNamespace(base_url='http://127.0.0.1:1234/v1', token='test')))
    await started.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert process.terminated
