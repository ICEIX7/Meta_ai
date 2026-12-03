import pytest
from app.agent.goals import execute_goal
from app.planner.models import Plan, Task, Action
from app.executor.models import ExecutorResult, ExecutorStatus


def plan(action="browser.tabs"):
    return Plan(goal="Goal", reasoning="Test", tasks=[Task(id=1, title="Read", description="Read",
        capability="browser", actions=[Action(type=action)])])


@pytest.mark.asyncio
async def test_goal_replans_with_evidence_but_does_not_repeat_effects():
    prompts, calls = [], []

    class Planner:
        async def plan(self, prompt):
            prompts.append(prompt)
            return plan()

    async def execute(value):
        calls.append(value)
        return [ExecutorResult(status=ExecutorStatus.SUCCESS, output="Tabs evidence", verification={"passed": True})]

    result = await execute_goal("Inspect tabs and finish the task", Planner(), execute)
    assert len(calls) == 1
    assert "Tabs evidence" in prompts[1]
    assert result["stop_reason"] == "repeated_action_requires_review"
    assert result["objective_complete"] is False


@pytest.mark.asyncio
async def test_goal_can_search_then_read_reference_without_replaying_search():
    number = 0
    actions = []

    class Planner:
        async def plan(self, prompt):
            nonlocal number
            number += 1
            if number == 1:
                return plan("research.search_web")
            if number == 2:
                assert "Reference URL" in prompt
                return plan("research.read_url")
            return Plan(goal="Goal", reasoning="Review needed")

    async def execute(value):
        actions.extend(a.type for t in value.tasks for a in t.actions)
        return [ExecutorResult(status=ExecutorStatus.SUCCESS, output="Reference URL", verification={"passed": True})]

    result = await execute_goal("Research the task", Planner(), execute)
    assert actions == ["research.search_web", "research.read_url"]
    assert len(result["rounds"]) == 2
    assert result["stop_reason"] == "no_more_actions_requires_review"


@pytest.mark.asyncio
async def test_failure_prevents_replanning_or_retry_of_effect():
    class Planner:
        async def plan(self, prompt):
            return plan("browser.click")

    async def execute(value):
        return [ExecutorResult(status=ExecutorStatus.FAILED, error="Approval required")]

    result = await execute_goal("Do work", Planner(), execute)
    assert len(result["rounds"]) == 1
    assert result["stop_reason"] == "tool_failed_or_unverified_requires_review"


@pytest.mark.asyncio
async def test_empty_plan_never_means_objective_complete():
    class Planner:
        async def plan(self, prompt):
            return Plan(goal="Goal", reasoning="No tools")

    async def unexpected(plan):
        pytest.fail("Empty plan must not execute")

    result = await execute_goal("Do work", Planner(), unexpected)
    assert result["action_count"] == 0
    assert result["objective_complete"] is False


@pytest.mark.asyncio
async def test_cancelled_goal_never_starts_a_tool():
    from app.executor.safety import RunScope, run_scope
    token = run_scope.set(RunScope("cancelled", cancelled=True))
    try:
        with pytest.raises(RuntimeError, match="cancelled"):
            await execute_goal("Work", None, None)
    finally:
        run_scope.reset(token)


@pytest.mark.asyncio
async def test_timeout_retains_attempted_actions_as_unknown_not_success():
    class Planner:
        async def plan(self, prompt):
            return plan("browser.click")

    async def execute(value):
        raise TimeoutError("unknown effect")

    result = await execute_goal("Work", Planner(), execute)
    assert result["stop_reason"] == "timeout_inspect_state_before_retry"
    assert result["rounds"][0]["status"] == "started_outcome_unknown"
    assert result["objective_complete"] is False
