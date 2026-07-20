from app.planner.cost import CostEstimator
from app.planner.models import Action, Plan, Task


def test_cost_estimator_estimates_plan_cost():
    plan = Plan(
        goal="test",
        reasoning="",
        tasks=[
            Task(
                id=1,
                title="Summarize",
                description="",
                capability="llm",
                actions=[
                    Action(type="llm.summary"),
                    Action(type="llm.extract"),
                ],
            ),
            Task(
                id=2,
                title="Run",
                description="",
                capability="terminal",
            ),
        ],
    )

    cost = CostEstimator().estimate_plan(plan)

    assert cost.total_cost == 14
    assert cost.task_costs[0].estimated_cost == 10
    assert cost.task_costs[1].estimated_cost == 4
