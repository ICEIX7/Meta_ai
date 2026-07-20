import pytest
import httpx

from app.ai_os.service import AIOSService
from app.checkpoints.models import CheckpointStatus
from app.checkpoints.store import CheckpointStore
from app.executor.models import ExecutorResult
from app.executor.models import ExecutorStatus
from app.planner.models import Plan


class FakeAgent:
    async def run(self, command):
        return f"ran: {command}"

    async def ask(self, command):
        return f"ran: {command}"

    async def execute(self, plan):
        return [
            ExecutorResult(
                status=ExecutorStatus.SUCCESS,
                output=plan.goal,
            )
        ]


class FailingAgent:
    async def run(self, command):
        raise RuntimeError("provider unavailable")

    async def ask(self, command):
        raise RuntimeError("provider unavailable")

    async def execute(self, plan):
        return []


class TimeoutAgent:
    async def run(self, command):
        raise httpx.ReadTimeout("provider timed out")

    async def ask(self, command):
        raise httpx.ReadTimeout("provider timed out")

    async def execute(self, plan):
        return []


class OllamaNotFoundAgent:
    async def run(self, command):
        request = httpx.Request("POST", "http://127.0.0.1:11434/api/chat")
        response = httpx.Response(404, request=request)
        raise httpx.HTTPStatusError("not found", request=request, response=response)

    async def ask(self, command):
        request = httpx.Request("POST", "http://127.0.0.1:11434/api/chat")
        response = httpx.Response(404, request=request)
        raise httpx.HTTPStatusError("not found", request=request, response=response)

    async def execute(self, plan):
        return []


class TrackingAgent:
    def __init__(self):
        self.asked = 0
        self.ran = 0

    async def ask(self, command):
        self.asked += 1
        return f"answer: {command}"

    async def run(self, command):
        self.ran += 1
        return [
            ExecutorResult(
                status=ExecutorStatus.FAILED,
                error="Unknown tool: set_alarm",
            )
        ]

    async def execute(self, plan):
        return []


class FakeContext:
    async def snapshot(self):
        return {
            "desktop": {
                "focused_app": "Codex",
            }
        }


class FailingContext:
    async def snapshot(self):
        raise RuntimeError("desktop permission denied")


@pytest.mark.asyncio
async def test_ai_os_run_text_can_create_checkpoint():
    checkpoints = CheckpointStore()
    service = AIOSService(
        agent=FakeAgent(),
        context=FakeContext(),
        checkpoints=checkpoints,
    )

    result = await service.run_text(
        "hello",
        checkpoint=True,
    )

    assert result.response == "ran: hello"
    assert result.context["desktop"]["focused_app"] == "Codex"
    assert result.checkpoint_id is not None
    checkpoint = checkpoints.get(result.checkpoint_id)
    assert checkpoint.plan.goal == "hello"
    assert checkpoint.status == CheckpointStatus.COMPLETED


@pytest.mark.asyncio
async def test_ai_os_run_text_handles_navigation_without_llm():
    service = AIOSService(
        agent=FailingAgent(),
        context=FakeContext(),
        checkpoints=CheckpointStore(),
    )

    result = await service.run_text("เปิด yt")

    assert result.ok is True
    assert result.response == "เปิดสำเร็จแล้ว: https://www.youtube.com"
    assert result.intent["intent"] == "open_url"
    assert result.actions[0]["type"] == "browser.navigate_to_url"


@pytest.mark.asyncio
async def test_ai_os_run_text_answers_questions_without_planner_tools():
    agent = TrackingAgent()
    service = AIOSService(
        agent=agent,
        context=FakeContext(),
        checkpoints=CheckpointStore(),
    )

    result = await service.run_text("ช่วงนอนต้องทำยังไง")

    assert result.ok is True
    assert result.response == "answer: ช่วงนอนต้องทำยังไง"
    assert agent.asked == 1
    assert agent.ran == 0
    assert result.intent["intent"] == "question"


@pytest.mark.asyncio
async def test_ai_os_run_text_returns_failure_result_when_agent_fails():
    checkpoints = CheckpointStore()
    service = AIOSService(
        agent=FailingAgent(),
        context=FakeContext(),
        checkpoints=checkpoints,
    )

    result = await service.run_text(
        "hello",
        checkpoint=True,
    )

    checkpoint = checkpoints.get(result.checkpoint_id)

    assert result.ok is False
    assert "NIVA สะดุด" in result.error
    assert "provider unavailable" in result.error
    assert checkpoint.status == CheckpointStatus.FAILED


@pytest.mark.asyncio
async def test_ai_os_run_text_returns_timeout_guidance():
    service = AIOSService(
        agent=TimeoutAgent(),
        context=FakeContext(),
        checkpoints=CheckpointStore(),
    )

    result = await service.run_text("hello")

    assert result.ok is False
    assert "โมเดลตอบช้าเกินเวลา" in result.error
    assert "LLM_TIMEOUT_SECONDS" in result.error


@pytest.mark.asyncio
async def test_ai_os_run_text_explains_missing_ollama_model():
    service = AIOSService(
        agent=OllamaNotFoundAgent(),
        context=FakeContext(),
        checkpoints=CheckpointStore(),
    )

    result = await service.run_text("hello")

    assert result.ok is False
    assert "ยังใช้โมเดลนี้ไม่ได้ครับ" in result.error
    assert "ollama pull" in result.error


@pytest.mark.asyncio
async def test_ai_os_run_text_keeps_running_when_context_snapshot_fails():
    service = AIOSService(
        agent=FakeAgent(),
        context=FailingContext(),
        checkpoints=CheckpointStore(),
    )

    result = await service.run_text("hello")

    assert result.ok is True
    assert result.response == "ran: hello"
    assert result.context["available"] is False
    assert "Context snapshot unavailable" in result.context["error"]


@pytest.mark.asyncio
async def test_ai_os_run_plan_completes_checkpoint():
    checkpoints = CheckpointStore()
    service = AIOSService(
        agent=FakeAgent(),
        context=FakeContext(),
        checkpoints=checkpoints,
    )

    result = await service.run_plan(
        Plan(
            goal="execute plan",
            reasoning="test",
        )
    )

    checkpoint = checkpoints.get(result.checkpoint_id)

    assert result.results[0].output == "execute plan"
    assert checkpoint.status == CheckpointStatus.COMPLETED
