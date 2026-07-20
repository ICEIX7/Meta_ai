import pytest

from app.automation.models import DesktopAutomationStep
from app.automation.service import DesktopAutomationService
from app.executor.models import ExecutorResult
from app.executor.models import ExecutorStatus


class FakeExecutor:
    def __init__(self):
        self.plan = None

    async def execute(self, plan):
        self.plan = plan
        return [
            ExecutorResult(
                status=ExecutorStatus.SUCCESS,
                output="done",
            )
        ]


def test_desktop_automation_builds_approved_desktop_plan():
    service = DesktopAutomationService()

    plan = service.build_plan(
        "open notes",
        [
            DesktopAutomationStep(
                action="open_app",
                input={
                    "name": "Notes",
                },
            )
        ],
    )

    action = plan.tasks[0].actions[0]

    assert plan.goal == "open notes"
    assert plan.tasks[0].capability == "desktop"
    assert action.type == "desktop.open_app"
    assert action.input == {
        "name": "Notes",
        "approved": True,
    }


@pytest.mark.asyncio
async def test_desktop_automation_runs_executor():
    executor = FakeExecutor()
    service = DesktopAutomationService(executor=executor)

    result = await service.run(
        "notify me",
        [
            DesktopAutomationStep(
                action="notification",
                input={
                    "message": "hello",
                },
            )
        ],
    )

    assert result.results[0].status == ExecutorStatus.SUCCESS
    assert executor.plan.tasks[0].actions[0].type == "desktop.notification"
