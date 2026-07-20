from pydantic import BaseModel, Field

from app.planner.models import Plan, Task


class TaskCost(BaseModel):
    task_id: int
    capability: str
    action_count: int = 0
    estimated_cost: int = 0


class PlanCost(BaseModel):
    total_cost: int = 0
    task_costs: list[TaskCost] = Field(default_factory=list)


class CostEstimator:

    capability_weights = {
        "browser": 2,
        "desktop": 3,
        "filesystem": 2,
        "llm": 5,
        "terminal": 4,
        "vscode": 2,
    }

    def estimate_task(
        self,
        task: Task,
    ) -> TaskCost:

        action_count = len(task.actions)

        weight = self.capability_weights.get(
            task.capability,
            3,
        )

        return TaskCost(
            task_id=task.id,
            capability=task.capability,
            action_count=action_count,
            estimated_cost=max(
                1,
                action_count,
            )
            * weight,
        )

    def estimate_plan(
        self,
        plan: Plan,
    ) -> PlanCost:

        task_costs = [
            self.estimate_task(task)
            for task in plan.tasks
        ]

        return PlanCost(
            total_cost=sum(task.estimated_cost for task in task_costs),
            task_costs=task_costs,
        )


cost_estimator = CostEstimator()
