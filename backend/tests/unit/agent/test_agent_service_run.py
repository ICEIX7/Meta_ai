import pytest

from app.agent import service as agent_module
from app.agent.service import AgentService
from app.context.context import AIContext
from app.context.models import BrowserState
from app.context.models import DesktopState
from app.context.models import TerminalState
from app.context.models import VSCodeState
from app.executor.models import ExecutorResult, ExecutorStatus
from app.memory.service import memory_service
from app.memory.models import MemoryMessage
from app.planner.models import Action, Plan, Task


@pytest.mark.asyncio
async def test_agent_run_executes_planned_tasks(monkeypatch):
    plan = Plan(
        goal="open",
        reasoning="test",
        tasks=[
            Task(
                id=1,
                title="Tabs",
                description="",
                capability="browser",
                actions=[
                    Action(type="browser.tabs"),
                ],
            )
        ],
    )

    async def fake_plan(user: str):
        return plan

    async def fake_execute(received_plan: Plan):
        assert received_plan is plan
        return [
            ExecutorResult(
                status=ExecutorStatus.SUCCESS,
                output="ok",
            )
        ]

    monkeypatch.setattr(agent_module.planner_service, "plan", fake_plan)
    monkeypatch.setattr(agent_module.executor_service, "execute", fake_execute)

    result = await AgentService().run("open tabs")

    assert result[0].output == "ok"


@pytest.mark.asyncio
async def test_agent_run_falls_back_to_ask_for_empty_plan(monkeypatch):
    async def fake_plan(user: str):
        return Plan(
            goal="chat",
            reasoning="no tools",
            tasks=[],
        )

    async def fake_ask(self, user: str):
        return f"asked: {user}"

    monkeypatch.setattr(agent_module.planner_service, "plan", fake_plan)
    monkeypatch.setattr(AgentService, "ask", fake_ask)

    result = await AgentService().run("hello")

    assert result == "asked: hello"


@pytest.mark.asyncio
async def test_agent_run_falls_back_to_answer_when_planner_json_is_malformed(monkeypatch):
    async def malformed_plan(user: str):
        raise ValueError("Expecting ',' delimiter")

    async def fake_ask(self, user: str):
        return f"asked safely: {user}"

    monkeypatch.setattr(agent_module.planner_service, "plan", malformed_plan)
    monkeypatch.setattr(AgentService, "ask", fake_ask)

    result = await AgentService().run("อยากเขียน code")

    assert result == "asked safely: อยากเขียน code"


@pytest.mark.asyncio
async def test_agent_run_falls_back_to_ask_for_plain_response_plan(monkeypatch):
    async def fake_plan(user: str):
        return Plan(
            goal="chat",
            reasoning="model invented response action",
            tasks=[
                Task(
                    id=1,
                    title="Respond",
                    description="Answer directly",
                    capability="response",
                    actions=[
                        Action(type="response"),
                    ],
                )
            ],
        )

    async def fake_ask(self, user: str):
        return f"asked: {user}"

    monkeypatch.setattr(agent_module.planner_service, "plan", fake_plan)
    monkeypatch.setattr(AgentService, "ask", fake_ask)

    result = await AgentService().run("hello")

    assert result == "asked: hello"


@pytest.mark.asyncio
async def test_agent_ask_answers_without_planning(monkeypatch):
    memory_service.clear()

    async def fail_plan(user: str):
        raise AssertionError("ask should not call planner")

    async def fake_snapshot():
        return AIContext(
            desktop=DesktopState(),
            browser=BrowserState(),
            vscode=VSCodeState(),
            terminal=TerminalState(),
            memory=[],
        )

    async def fake_chat(messages):
        assert messages[-1]["content"] == "hello"
        return "hi"

    monkeypatch.setattr(agent_module.planner_service, "plan", fail_plan)
    monkeypatch.setattr(agent_module.context_manager, "snapshot", fake_snapshot)
    monkeypatch.setattr(agent_module.llm_service, "chat", fake_chat)

    result = await AgentService().ask("hello")

    assert result == "hi"
    memory_service.clear()


@pytest.mark.asyncio
async def test_agent_guidance_is_system_context_and_memory_stays_clean(monkeypatch):
    memory_service.clear()
    captured_messages = []

    async def fake_snapshot():
        return AIContext(
            desktop=DesktopState(),
            browser=BrowserState(),
            vscode=VSCodeState(),
            terminal=TerminalState(),
            memory=[],
        )

    async def fake_chat(messages):
        captured_messages.append(messages)
        return "ได้เลยค่ะ"

    monkeypatch.setattr(agent_module.context_manager, "snapshot", fake_snapshot)
    monkeypatch.setattr(agent_module.llm_service, "chat", fake_chat)

    await AgentService().ask_with_guidance(
        "แซวเราได้ไหม",
        "Banter gently when appropriate.",
    )
    await AgentService().ask("เอาสิ")

    first_messages = captured_messages[0]
    assert first_messages[-1] == {"role": "user", "content": "แซวเราได้ไหม"}
    assert any(
        message["role"] == "system"
        and message["content"] == "Banter gently when appropriate."
        for message in first_messages
    )

    second_messages = captured_messages[1]
    assert {"role": "user", "content": "แซวเราได้ไหม"} in second_messages[:-1]
    assert {"role": "assistant", "content": "ได้เลยค่ะ"} in second_messages[:-1]
    assert not any(message["role"] == "system" and "User: แซวเราได้ไหม" in message["content"] for message in second_messages)
    assert not any("Banter gently" in message["content"] for message in second_messages)
    assert second_messages[-1] == {"role": "user", "content": "เอาสิ"}

    memory_service.clear()


@pytest.mark.asyncio
async def test_request_scoped_history_does_not_include_global_chat(monkeypatch):
    memory_service.clear()
    memory_service.add_user("หัวข้อเก่าที่ไม่เกี่ยวข้อง")
    captured_messages = []

    async def fake_snapshot():
        return AIContext(
            desktop=DesktopState(),
            browser=BrowserState(),
            vscode=VSCodeState(),
            terminal=TerminalState(),
            memory=[],
        )

    async def fake_chat(messages):
        captured_messages.extend(messages)
        return "คำตอบใหม่ค่ะ"

    monkeypatch.setattr(agent_module.context_manager, "snapshot", fake_snapshot)
    monkeypatch.setattr(agent_module.llm_service, "chat", fake_chat)

    await AgentService().ask_with_guidance(
        "คำถามใหม่",
        history=[MemoryMessage(role="user", content="บริบทเฉพาะแชท")],
    )

    rendered = "\n".join(message["content"] for message in captured_messages)
    assert "บริบทเฉพาะแชท" in rendered
    assert "หัวข้อเก่าที่ไม่เกี่ยวข้อง" not in rendered
    memory_service.clear()


@pytest.mark.asyncio
async def test_agent_execute_self_corrects_failed_results(monkeypatch):
    plan = Plan(
        goal="retry",
        reasoning="",
        tasks=[
            Task(
                id=1,
                title="Run",
                description="",
                capability="terminal",
                actions=[
                    Action(
                        type="browser.tabs",
                    )
                ],
            )
        ],
    )
    calls = []

    async def fake_execute(received_plan: Plan):
        calls.append(received_plan)
        if len(calls) == 1:
            return [
                ExecutorResult(
                    status=ExecutorStatus.FAILED,
                    error="temporary failure",
                )
            ]
        return [
            ExecutorResult(
                status=ExecutorStatus.SUCCESS,
                output="ok",
            )
        ]

    monkeypatch.setattr(agent_module.executor_service, "execute", fake_execute)

    result = await AgentService().execute(plan)

    assert result[0].status == ExecutorStatus.SUCCESS
    assert len(calls) == 2
    assert calls[1].tasks[0].actions[0].retry == 1
