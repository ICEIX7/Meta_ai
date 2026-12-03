"""Hermes proposes; NIVA owns provider policy, tool permissions and execution."""
import asyncio
import contextlib
import json
import os
from pathlib import Path
import re
import secrets
import tempfile

from app.executor.safety import check_scope
from app.llm.factory import get_llm_provider
from app.planner.parser import planner_parser
from app.planner.prompt import planner_prompt
from app.streaming.response import response_reporter
from app.tools.registry import tool_registry

MANIFEST = Path(__file__).resolve().parents[2] / 'local-hermes.json'
REVISION = 'bf0203a794a07aac3ff764972ab9087baa4e4f4e'


def configuration():
    if MANIFEST.stat().st_size > 4096:
        raise ValueError('Invalid Hermes manifest')
    value = json.loads(MANIFEST.read_text())
    if value.get('enabled') is not True or value.get('revision') != REVISION:
        raise ValueError('Hermes disabled or unreviewed revision')
    for key in ('python', 'source'):
        path = Path(value[key])
        if not path.is_absolute() or not path.exists():
            raise ValueError('Hermes assets missing')
    if not (Path(value['source']) / 'run_agent.py').is_file():
        raise ValueError('Hermes source missing')
    if (Path(value['source']) / '.git' / 'HEAD').read_text().strip() != REVISION:
        raise ValueError('Hermes checkout must remain at the pinned revision')
    return value


def hermes_status():
    try:
        configuration()
        ready = True
    except (OSError, ValueError, KeyError, TypeError):
        ready = False
    return {'configured': ready, 'version': 'v0.22.5', 'role': 'goal_planner_only',
            'native_tools_enabled': False, 'model_route': 'existing_niva_provider_policy',
            'runs_for': 'explicit_multistep_goals_not_chat_or_audio',
            'ready_means': 'assets_present_not_a_live_model_check'}


def explicit_hermes_goal(command):
    from app.intent.understanding import request_contract
    from app.intent.music_request import strip_music_wake_prefix
    return request_contract(command)['mode_hint'] != 'explain' and bool(re.match(
        r'^(?:ช่วย\s*)?(?:ใช้\s+hermes|ให้\s+hermes|hermes\s+ช่วย)\s+\S', strip_music_wake_prefix(command), re.I))


def validate_plan(plan):
    if len(plan.tasks) > 6 or sum(len(task.actions) for task in plan.tasks) > 12:
        raise ValueError('Hermes plan exceeds the action budget')
    seen = set()
    for task in plan.tasks:
        task.status = 'pending'
        if task.id in seen or not set(task.depends_on) <= seen:
            raise ValueError('Invalid Hermes task dependencies')
        seen.add(task.id)
        for action in task.actions:
            name, _, operation = action.type.partition('.')
            tool = tool_registry.get(name)
            if tool is None:
                raise ValueError('Hermes proposed an unregistered tool')
            if action.input.get('approved') or action.input.get('trusted_approval'):
                raise ValueError('Hermes cannot grant approval')
            if operation and action.input.get('action', operation) != operation:
                raise ValueError('Hermes tool action conflicts with its input')
            rule = (getattr(tool, 'schema', {}) or {}).get('properties', {}).get('action', {})
            declared = rule.get('enum', [])
            if declared and (operation or action.input.get('action')) not in declared:
                raise ValueError('Hermes proposed an undeclared operation')
            if 'const' in rule and (operation or action.input.get('action')) != rule['const']:
                raise ValueError('Hermes proposed an undeclared operation')
            action.retry = 0
    return plan


class ModelRelay:
    """Ephemeral authenticated endpoint. One generation, no provider overrides."""
    def __init__(self, chat=None):
        # Capture the policy-selected provider directly: never use LLMService's fallback.
        self.chat = chat or get_llm_provider().chat
        self.token = secrets.token_urlsafe(32)
        self.calls = 0
        self.handlers = set()

    async def __aenter__(self):
        self.server = await asyncio.start_server(self._handle, '127.0.0.1', 0, limit=150000)
        self.base_url = f'http://127.0.0.1:{self.server.sockets[0].getsockname()[1]}/v1'
        return self

    async def __aexit__(self, *args):
        self.server.close()
        await self.server.wait_closed()
        for task in list(self.handlers):
            task.cancel()
        for task in list(self.handlers):
            with contextlib.suppress(asyncio.CancelledError):
                await task

    async def _handle(self, reader, writer):
        task = asyncio.current_task()
        self.handlers.add(task)
        status, content_type = 400, 'application/json'
        body = json.dumps({'error': 'Invalid NIVA planner relay request'}).encode()
        try:
            raw = await asyncio.wait_for(reader.readuntil(b'\r\n\r\n'), 5)
            lines = raw.decode('ascii').split('\r\n')
            headers = dict(line.lower().split(':', 1) for line in lines[1:] if ':' in line)
            # Header names are case-insensitive; bearer credentials are not.
            authorization = next((line.split(':', 1)[1].strip() for line in lines[1:] if line.lower().startswith('authorization:')), '')
            if not secrets.compare_digest(authorization, f'Bearer {self.token}'):
                status = 401
            elif lines[0] != 'POST /v1/chat/completions HTTP/1.1':
                status = 404
            else:
                size = int(headers.get('content-length', '0').strip())
                if not 0 < size <= 140000 or 'transfer-encoding' in headers:
                    raise ValueError('Invalid body size')
                request = json.loads(await asyncio.wait_for(reader.readexactly(size), 5))
                messages = request.get('messages')
                if request.get('model') != 'niva-hermes-planner' or request.get('tools') or not isinstance(messages, list) or not 1 <= len(messages) <= 20:
                    raise ValueError('Invalid planner envelope')
                if any(not isinstance(item, dict) or item.get('role') not in {'system', 'user', 'assistant'} or not isinstance(item.get('content'), str) for item in messages):
                    raise ValueError('Invalid planner messages')
                if self.calls:
                    raise ValueError('Planner generation budget exhausted')
                self.calls += 1
                check_scope()
                reporter = response_reporter.set(None)  # Plans are not spoken answer drafts.
                try:
                    answer = await asyncio.wait_for(self.chat(messages, format='json'), 35)
                finally:
                    response_reporter.reset(reporter)
                check_scope()
                envelope = {'id': 'niva-hermes-plan', 'object': 'chat.completion', 'model': 'niva-hermes-planner',
                    'choices': [{'index': 0, 'message': {'role': 'assistant', 'content': answer}, 'finish_reason': 'stop'}]}
                status = 200
                if request.get('stream'):
                    content_type = 'text/event-stream'
                    chunk = {'id': envelope['id'], 'object': 'chat.completion.chunk', 'model': envelope['model'],
                             'choices': [{'index': 0, 'delta': {'role': 'assistant', 'content': answer}, 'finish_reason': 'stop'}]}
                    body = ('data: ' + json.dumps(chunk, ensure_ascii=False) + '\n\ndata: [DONE]\n\n').encode()
                else:
                    body = json.dumps(envelope, ensure_ascii=False).encode()
        except Exception:
            status = 502
            body = b'{"error":"NIVA planning unavailable; no automatic provider fallback"}'
        finally:
            try:
                writer.write(f'HTTP/1.1 {status} Response\r\nContent-Type: {content_type}\r\nContent-Length: {len(body)}\r\nConnection: close\r\n\r\n'.encode() + body)
                await writer.drain()
            except (OSError, RuntimeError):
                pass
            writer.close()
            self.handlers.discard(task)


class HermesPlanner:
    async def plan(self, prompt):
        config = configuration()
        check_scope()
        async with ModelRelay() as relay:
            response = await self._worker(config, relay, prompt)
        check_scope()
        return validate_plan(planner_parser.parse(response['plan']))

    async def _worker(self, config, relay, prompt='', probe=False):
        with tempfile.TemporaryDirectory(prefix='niva-hermes-') as home:
            environment = {'PATH': os.defpath, 'HOME': home, 'HERMES_HOME': home,
                'HERMES_DISABLE_LAZY_INSTALLS': '1', 'PYTHONDONTWRITEBYTECODE': '1',
                'PYTHONUNBUFFERED': '1', 'NO_PROXY': '127.0.0.1', 'LANG': 'en_US.UTF-8'}
            process = await asyncio.create_subprocess_exec(config['python'], str(Path(__file__).with_name('hermes_worker.py')),
                stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
                cwd=home, env=environment)
            try:
                payload = {'source': config['source'], 'base_url': relay.base_url, 'token': relay.token, 'probe': probe,
                    'system': planner_prompt.system() + '\nYou are the Hermes planning component of NIVA. Propose only a plan; NIVA executes and verifies. Never grant approval or claim execution. Return JSON only.\nAvailable NIVA tools:\n' + planner_prompt.tools(),
                    'prompt': prompt[:45000]}
                data = json.dumps(payload, ensure_ascii=False).encode()
                if len(data) > 140000:
                    raise ValueError('Hermes planning context exceeds budget')
                output, _ = await asyncio.wait_for(process.communicate(data), 45)
                if process.returncode or len(output) > 70000:
                    raise ValueError('Hermes runtime failed; no tools were executed')
                result = json.loads(output)
                if result.get('error') or result.get('native_tools') != 0:
                    raise ValueError('Hermes planner contract failed')
                return result
            finally:
                if process.returncode is None:
                    process.terminate()
                    try:
                        await asyncio.wait_for(process.wait(), 2)
                    except TimeoutError:
                        process.kill()
                        await process.wait()


hermes_planner = HermesPlanner()
