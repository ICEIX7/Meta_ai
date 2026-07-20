from app.executor.context import ExecutionContext
from app.executor.executor import Executor
from app.executor.dispatcher import ExecutorDispatcher
from app.executor.models import ExecutorResult, ExecutorStatus

from app.planner.models import (
    Plan,
    Task,
    Action,
)


class FakeDispatcher(ExecutorDispatcher):

    async def dispatch(self, action):

        return ExecutorResult(
            status=ExecutorStatus.SUCCESS,
            output=f"output-{action.type}",
        )


async def test_context_flow():

    context = ExecutionContext()

    executor = Executor(
        FakeDispatcher(),
        context=context,
    )

    plan = Plan(
        goal="Test",
        reasoning="Test",
        tasks=[
            Task(
                id=1,
                title="Browser",
                description="Browser",
                capability="browser",
                actions=[
                    Action(type="browser.tabs"),
                    Action(type="browser.active_tab"),
                ],
            )
        ],
    )

    await executor.execute(plan)

    assert context.data == {
        "browser.tabs": "output-browser.tabs",
        "browser.active_tab": "output-browser.active_tab",
    }