from app.executor.scheduler import DependencyScheduler
from app.planner.models import Plan, Task


def test_scheduler_groups():

    scheduler = DependencyScheduler()

    plan = Plan(
        goal="group",
        reasoning="",
        tasks=[
            Task(
                id=1,
                title="A",
                description="",
                capability="browser",
            ),
            Task(
                id=2,
                title="B",
                description="",
                capability="browser",
            ),
            Task(
                id=3,
                title="C",
                description="",
                capability="browser",
                depends_on=[1],
            ),
            Task(
                id=4,
                title="D",
                description="",
                capability="browser",
                depends_on=[2],
            ),
            Task(
                id=5,
                title="E",
                description="",
                capability="browser",
                depends_on=[3, 4],
            ),
        ],
    )

    groups = scheduler.group(plan)

    assert [[t.id for t in g] for g in groups] == [
        [1, 2],
        [3, 4],
        [5],
    ]
