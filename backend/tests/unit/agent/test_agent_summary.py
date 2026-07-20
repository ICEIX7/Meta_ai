from app.agent.summary import agent_summary
from app.executor.models import (
    ExecutorResult,
    ExecutorStatus,
)


def test_agent_summary():

    result = ExecutorResult(
        status=ExecutorStatus.SUCCESS,
        output="Opened Chrome",
    )

    summary = agent_summary.build([result])

    assert "Opened Chrome" in summary
