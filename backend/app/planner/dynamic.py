from pydantic import BaseModel, Field

from app.capability.engine import CapabilityEngine, capability_engine
from app.planner.cost import CostEstimator, PlanCost, cost_estimator
from app.planner.models import Plan, Task


class DynamicPlan(BaseModel):
    plan: Plan
    cost: PlanCost
    ready: bool = True
    missing_capabilities: list[str] = Field(default_factory=list)
    executable_tasks: list[int] = Field(default_factory=list)
    blocked_tasks: list[int] = Field(default_factory=list)


class DynamicPlanner:

    def __init__(
        self,
        capabilities: CapabilityEngine | None = None,
        costs: CostEstimator | None = None,
    ):
        self.capabilities = capabilities or capability_engine
        self.costs = costs or cost_estimator

    def analyze(
        self,
        plan: Plan,
    ) -> DynamicPlan:

        executable_tasks: list[int] = []

        blocked_tasks: list[int] = []

        missing_capabilities: list[str] = []

        for task in plan.tasks:
            match = self.capabilities.match_task(task)

            if match.matched:
                executable_tasks.append(task.id)
                continue

            blocked_tasks.append(task.id)

            if task.capability not in missing_capabilities:
                missing_capabilities.append(task.capability)

        return DynamicPlan(
            plan=plan,
            cost=self.costs.estimate_plan(plan),
            ready=len(blocked_tasks) == 0,
            missing_capabilities=missing_capabilities,
            executable_tasks=executable_tasks,
            blocked_tasks=blocked_tasks,
        )

    def executable_only(
        self,
        plan: Plan,
    ) -> Plan:

        analysis = self.analyze(plan)

        allowed = set(analysis.executable_tasks)

        tasks = [
            self._trim_dependencies(task, allowed)
            for task in plan.tasks
            if task.id in allowed
        ]

        return Plan(
            goal=plan.goal,
            reasoning=plan.reasoning,
            tasks=tasks,
        )

    def _trim_dependencies(
        self,
        task: Task,
        allowed: set[int],
    ) -> Task:

        data = task.model_dump()

        data["depends_on"] = [
            dependency
            for dependency in task.depends_on
            if dependency in allowed
        ]

        return Task.model_validate(data)


dynamic_planner = DynamicPlanner()
