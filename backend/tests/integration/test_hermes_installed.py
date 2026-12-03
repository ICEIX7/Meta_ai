"""Opt-in official Hermes process smoke test; provider and execution stay fake."""
import json
import os

import pytest

from app.agent.hermes import configuration, HermesPlanner, ModelRelay, validate_plan
from app.planner.parser import planner_parser


@pytest.mark.asyncio
@pytest.mark.skipif(os.environ.get('NIVA_TEST_INSTALLED_HERMES') != '1', reason='Requires local pinned Hermes assets')
async def test_official_hermes_through_loopback_without_native_tools():
    import app.tools  # Populate the normal application registry.
    calls = []
    async def fake_provider(messages, format=None):
        calls.append(messages)
        assert format == 'json'
        return json.dumps({'goal': 'Inspect system metrics', 'reasoning': 'Read only',
            'tasks': [{'id': 1, 'title': 'Read', 'description': 'Inspect metrics',
                'capability': 'system_metrics', 'actions': [{'type': 'system.metrics', 'input': {}}]}]})
    async with ModelRelay(chat=fake_provider) as relay:
        worker = HermesPlanner()
        assert (await worker._worker(configuration(), relay, probe=True))['native_tools'] == 0
        result = await worker._worker(configuration(), relay, 'Plan inspecting system metrics; do not execute')
    parsed = validate_plan(planner_parser.parse(result['plan']))
    assert parsed.tasks[0].actions[0].type == 'system.metrics'
    assert result['native_tools'] == 0
    assert len(calls) == 1
