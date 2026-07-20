from app.agent.correction import AgentSelfCorrection
from app.agent.models import AgentReflection
from app.planner.models import Action, Plan, Task


def test_agent_self_correction_adds_retry_to_actions():
    plan = Plan(
        goal="test",
        reasoning="",
        tasks=[
            Task(
                id=1,
                title="Run",
                description="",
                capability="terminal",
                actions=[
                    Action(
                        type="terminal.run",
                    )
                ],
            )
        ],
    )

    corrected = AgentSelfCorrection().correct(
        plan,
        AgentReflection(
            success=False,
            should_retry=True,
            failures=[
                "failed",
            ],
        ),
    )

    assert corrected is not plan
    assert corrected.tasks[0].actions[0].retry == 1
    assert plan.tasks[0].actions[0].retry == 0


def test_agent_self_correction_keeps_plan_when_retry_not_needed():
    plan = Plan(
        goal="test",
        reasoning="",
        tasks=[
            Task(
                id=1,
                title="Run",
                description="",
                capability="terminal",
            )
        ],
    )

    corrected = AgentSelfCorrection().correct(
        plan,
        AgentReflection(
            success=True,
            should_retry=False,
        ),
    )

    assert corrected == plan
