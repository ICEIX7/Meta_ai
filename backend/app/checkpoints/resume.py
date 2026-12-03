from app.checkpoints.models import CheckpointStatus, ExecutionCheckpoint
from app.checkpoints.store import CheckpointStore, checkpoint_store
from app.executor.service import ExecutorService, executor_service
from app.planner.models import Plan, TaskStatus
import inspect


class ResumeService:

    def __init__(
        self,
        store: CheckpointStore | None = None,
        executor: ExecutorService | None = None,
    ):
        self.store = store or checkpoint_store
        self.executor = executor or executor_service

    async def resume(
        self,
        checkpoint_id: str,
    ) -> ExecutionCheckpoint:

        checkpoint = self.store.get(checkpoint_id)

        if checkpoint is None:
            raise KeyError(checkpoint_id)

        if checkpoint.status == CheckpointStatus.COMPLETED:
            return checkpoint

        # The executor records task status directly on the persisted plan.
        # Resume only tasks that were not observably completed, and remove
        # dependencies already satisfied before the restart.
        completed = {task.id for task in checkpoint.plan.tasks if task.status == TaskStatus.COMPLETED}
        remaining = [task.model_copy(update={
            "status": TaskStatus.PENDING,
            "depends_on": [item for item in task.depends_on if item not in completed],
        }) for task in checkpoint.plan.tasks if task.id not in completed]
        if checkpoint.plan.tasks and not remaining:
            return self.store.complete(checkpoint.id, checkpoint.results)
        resume_plan = Plan(goal=checkpoint.plan.goal, reasoning=checkpoint.plan.reasoning, tasks=remaining)
        checkpoint.plan.tasks = [*[
            task for task in checkpoint.plan.tasks if task.id in completed
        ], *resume_plan.tasks]
        self.store.running(checkpoint.id)
        previous_results = list(checkpoint.results)

        try:
            progress = lambda _plan, partial: (
                setattr(checkpoint, "results", [*previous_results, *partial]),
                self.store.sync(checkpoint.id),
            )
            parameters = inspect.signature(self.executor.execute).parameters
            results = await self.executor.execute(resume_plan, progress_callback=progress) \
                if "progress_callback" in parameters else await self.executor.execute(resume_plan)
        except Exception:
            return self.store.fail(checkpoint.id, checkpoint.results)

        return self.store.complete(
            checkpoint.id,
            [*previous_results, *results],
        )


resume_service = ResumeService()
