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
            output=f"result-{action.type}",
        )


async def test_executor_store_results():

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

    assert context.get("browser.tabs") == "result-browser.tabs"

    assert context.get("browser.active_tab") == "result-browser.active_tab"
