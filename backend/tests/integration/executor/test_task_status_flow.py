import pytest

from app.executor.context import ExecutionContext
from app.executor.executor import Executor
from app.executor.models import ExecutorResult, ExecutorStatus
from app.planner.models import Action, Plan, Task, TaskStatus


class FakeDispatcher:

    async def dispatch(self, action):

        return ExecutorResult(
            status=ExecutorStatus.SUCCESS,
            output="ok",
        )


@pytest.mark.asyncio
async def test_task_status_flow():

    executor = Executor(
        FakeDispatcher(),
        context=ExecutionContext(),
    )

    plan = Plan(
        goal="test",
        reasoning="",
        tasks=[
            Task(
                id=1,
                title="Browser",
                description="",
                capability="browser",
                actions=[
                    Action(
                        type="browser.tabs",
                    )
                ],
            )
        ],
    )

    assert plan.tasks[0].status == TaskStatus.PENDING

    await executor.execute(plan)

    assert plan.tasks[0].status == TaskStatus.COMPLETED
