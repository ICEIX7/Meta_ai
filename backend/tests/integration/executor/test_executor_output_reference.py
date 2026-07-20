import pytest

from app.executor.context import ExecutionContext
from app.executor.executor import Executor
from app.executor.models import ExecutorResult, ExecutorStatus

from app.planner.models import (
    Action,
    Plan,
    Task,
)


class FakeDispatcher:

    async def dispatch(
        self,
        action,
    ):

        if action.type == "browser.tabs":

            return ExecutorResult(
                status=ExecutorStatus.SUCCESS,
                output=["google.com"],
            )

        if action.type == "llm.summary":

            assert action.input["tabs"] == ["google.com"]

            return ExecutorResult(
                status=ExecutorStatus.SUCCESS,
                output="Summary",
            )

        raise AssertionError("Unexpected action")


@pytest.mark.asyncio
async def test_output_reference():

    context = ExecutionContext()

    executor = Executor(
        FakeDispatcher(),
        context=context,
    )

    plan = Plan(
        goal="summary",
        reasoning="",
        tasks=[
            Task(
                id=1,
                title="tabs",
                description="",
                capability="browser",
                actions=[
                    Action(
                        type="browser.tabs",
                    )
                ],
            ),
            Task(
                id=2,
                title="summary",
                description="",
                capability="llm",
                actions=[
                    Action(
                        type="llm.summary",
                        input={
                            "tabs": "${browser.tabs}",
                        },
                    )
                ],
            ),
        ],
    )

    await executor.execute(plan)
