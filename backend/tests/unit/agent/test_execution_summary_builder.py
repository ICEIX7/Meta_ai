from app.agent.builders.execution_summary import (
    execution_summary_builder,
)

from app.executor.models import (
    ExecutorResult,
    ExecutorStatus,
)


def test_execution_summary_builder():

    result = ExecutorResult(
        status=ExecutorStatus.SUCCESS,
        output="Opened Chrome",
    )

    summary = execution_summary_builder.build([result])

    assert "Opened Chrome" in summary

    assert "SUCCESS" in summary
