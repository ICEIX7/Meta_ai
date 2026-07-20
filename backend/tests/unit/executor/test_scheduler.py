import pytest
from app.executor.scheduler import DependencyScheduler

from app.planner.models import (
    Plan,
    Task,
)


def test_scheduler():

    plan = Plan(
        goal="test",
        reasoning="",
        tasks=[
            Task(
                id=2,
                title="Summary",
                description="",
                capability="llm",
                depends_on=[1],
            ),
            Task(
                id=1,
                title="Tabs",
                description="",
                capability="browser",
            ),
        ],
    )
    
    ordered = DependencyScheduler().schedule(plan)

    assert ordered[0].id == 1

    assert ordered[1].id == 2
    
def test_circular_dependency():

    plan = Plan(

        goal="",

        reasoning="",

        tasks=[

            Task(

                id=1,

                title="A",

                description="",

                capability="x",

                depends_on=[2],

            ),

            Task(

                id=2,

                title="B",

                description="",

                capability="x",

                depends_on=[1],

            ),

        ],

    )

    with pytest.raises(ValueError):

        DependencyScheduler().schedule(plan)
    
    
