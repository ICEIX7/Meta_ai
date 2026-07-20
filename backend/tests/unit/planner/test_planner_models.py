from app.planner.models import (
    Action,
    Plan,
    Task,
)


def test_plan_model():

    plan = Plan(
        goal="Open Facebook",
        reasoning="User requested Facebook",
        tasks=[
            Task(
                id=1,
                title="Open Browser",
                description="Open browser",
                capability="browser",
                actions=[
                    Action(
                        type="browser.open",
                        input={
                            "url": "...",
                        },
                    )
                ],
            )
        ],
    )

    assert plan.goal == "Open Facebook"

    assert len(plan.tasks) == 1

    assert plan.tasks[0].depends_on == []

    assert plan.tasks[0].actions[0].type == "browser.open"
