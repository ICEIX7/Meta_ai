from app.agent.reflection import AgentReflectionService
from app.executor.models import ExecutorResult, ExecutorStatus


def test_agent_reflection_success():
    reflection = AgentReflectionService().reflect(
        [
            ExecutorResult(
                status=ExecutorStatus.SUCCESS,
                output="ok",
            )
        ]
    )

    assert reflection.success is True
    assert reflection.should_retry is False
    assert reflection.failures == []


def test_agent_reflection_failure_requests_retry():
    reflection = AgentReflectionService().reflect(
        [
            ExecutorResult(
                status=ExecutorStatus.FAILED,
                error="tool failed",
            )
        ]
    )

    assert reflection.success is False
    assert reflection.should_retry is True
    assert reflection.failures == [
        "tool failed",
    ]
