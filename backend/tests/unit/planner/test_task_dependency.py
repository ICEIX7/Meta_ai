from app.planner.models import Task


def test_task_dependency():

    task = Task(
        id=2,
        title="Summary",
        description="",
        capability="llm",
        depends_on=[1],
    )

    assert task.depends_on == [1]
