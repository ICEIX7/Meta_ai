from app.automation.models import DesktopAutomationResult
from app.automation.models import DesktopAutomationStep
from app.executor.service import executor_service
from app.planner.models import Action
from app.planner.models import Plan
from app.planner.models import Task


class DesktopAutomationService:
    def __init__(
        self,
        executor=executor_service,
    ):
        self.executor = executor

    def build_plan(
        self,
        goal: str,
        steps: list[DesktopAutomationStep],
    ) -> Plan:
        tasks = []

        for index, step in enumerate(steps, start=1):
            action_input = dict(step.input)
            action_input["approved"] = step.approved

            tasks.append(
                Task(
                    id=index,
                    title=step.title or f"Desktop automation step {index}",
                    description=step.action,
                    capability="desktop",
                    actions=[
                        Action(
                            type=f"desktop.{step.action}",
                            input=action_input,
                        )
                    ],
                )
            )

        return Plan(
            goal=goal,
            reasoning="Desktop automation plan built from explicit steps.",
            tasks=tasks,
        )

    async def run(
        self,
        goal: str,
        steps: list[DesktopAutomationStep],
    ) -> DesktopAutomationResult:
        plan = self.build_plan(
            goal,
            steps,
        )
        results = await self.executor.execute(plan)

        return DesktopAutomationResult(
            goal=goal,
            results=results,
        )


desktop_automation_service = DesktopAutomationService()
