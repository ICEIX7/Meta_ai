import pytest

from app.executor.context import ExecutionContext
from app.executor.executor import Executor
from app.planner.models import (
    Action,
    Plan,
    Task,
    TaskStatus,
)


class FakeDispatcher:

    def __init__(self):
        self.calls = []

    async def dispatch(self, action):

        self.calls.append(action.type)

        if action.type == "browser.tabs":
            raise RuntimeError("Browser crashed")

        return None


@pytest.mark.asyncio
async def test_stop_on_failure():

    dispatcher = FakeDispatcher()

    executor = Executor(
        dispatcher,
        context=ExecutionContext(),
    )

    plan = Plan(
        goal="summary",
        reasoning="",
        tasks=[
            Task(
                id=1,
                title="Tabs",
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
                title="Summary",
                description="",
                capability="llm",
                depends_on=[1],
                actions=[
                    Action(
                        type="llm.summary",
                    )
                ],
            ),
        ],
    )

    with pytest.raises(RuntimeError):
        await executor.execute(plan)

    assert dispatcher.calls == [
        "browser.tabs",
    ]

    assert plan.tasks[0].status == TaskStatus.FAILED

    assert plan.tasks[1].status == TaskStatus.PENDING
