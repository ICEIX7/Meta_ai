import pytest

from app.checkpoints.models import CheckpointStatus
from app.checkpoints.resume import ResumeService
from app.checkpoints.store import CheckpointStore
from app.executor.models import ExecutorResult, ExecutorStatus
from app.planner.models import Plan, Task, TaskStatus


class FakeExecutor:

    async def execute(
        self,
        plan,
    ):
        return [
            ExecutorResult(
                status=ExecutorStatus.SUCCESS,
                output=plan.goal,
            )
        ]


@pytest.mark.asyncio
async def test_resume_service_executes_pending_checkpoint():
    store = CheckpointStore()
    checkpoint = store.create(
        Plan(
            goal="resume",
            reasoning="",
        )
    )

    resumed = await ResumeService(
        store=store,
        executor=FakeExecutor(),
    ).resume(checkpoint.id)

    assert resumed.status == CheckpointStatus.COMPLETED
    assert resumed.results[0].output == "resume"


@pytest.mark.asyncio
async def test_resume_service_returns_completed_checkpoint():
    store = CheckpointStore()
    checkpoint = store.create(
        Plan(
            goal="done",
            reasoning="",
        )
    )
    store.complete(checkpoint.id, [])

    resumed = await ResumeService(
        store=store,
        executor=FakeExecutor(),
    ).resume(checkpoint.id)

    assert resumed.status == CheckpointStatus.COMPLETED


@pytest.mark.asyncio
async def test_resume_service_raises_for_missing_checkpoint():
    with pytest.raises(KeyError):
        await ResumeService(
            store=CheckpointStore(),
            executor=FakeExecutor(),
        ).resume("missing")


@pytest.mark.asyncio
async def test_resume_skips_tasks_already_completed_before_restart():
    class CapturingExecutor(FakeExecutor):
        def __init__(self):
            self.task_ids = []

        async def execute(self, plan, progress_callback=None):
            self.task_ids = [task.id for task in plan.tasks]
            for task in plan.tasks:
                task.status = TaskStatus.COMPLETED
            if progress_callback:
                progress_callback(plan, [])
            return []

    store = CheckpointStore()
    checkpoint = store.create(Plan(goal="resume safely", reasoning="", tasks=[
        Task(id=1, title="done", description="", capability="test", status=TaskStatus.COMPLETED),
        Task(id=2, title="pending", description="", capability="test", depends_on=[1]),
    ]))
    executor = CapturingExecutor()

    resumed = await ResumeService(store=store, executor=executor).resume(checkpoint.id)

    assert executor.task_ids == [2]
    assert resumed.status == CheckpointStatus.COMPLETED
